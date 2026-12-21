"""DongAI client using only the Python standard library.

Importing this module performs no network I/O.
"""
import base64
import hashlib
import http.client
import ipaddress
import json
import re
import socket
import ssl
import time
import uuid
from urllib.parse import quote, urlsplit

_DEFAULT_BASE = 'https://test.dongai.me'
_CACHE = {}
_VIDEO_TIMEOUT = 900
_MEDIA_LIMIT = 512 * 1024 * 1024
_RESPONSE_LIMIT = 128 * 1024 * 1024
_VIDEO_FAILURES = {'failed', 'error', 'cancelled', 'canceled'}
MAX_EDIT_IMAGES = 16
VIDEO_REFERENCE_LIMITS = {
    'doubao-seedance-2-0-260128': (9, 3),
    'doubao-seedance-2-0-fast-260128': (9, 3),
    'doubao-seedance-2-0-mini-260615': (9, 3),
    'doubao-seedance-2-5-260628': (30, 10),
    'doubao-seedance-2-5-flash-261115': (10, 5),
}

# Protocol routes documented by DongAI. The live /v1/models response remains
# the source of truth for which models an account may use.
_CHAT = {
    'openai': {'gpt-6.2-astra', 'gpt-6.2-sol', 'gpt-6.1-sol', 'grok-4.7', 'Kimi-k3',
               'glm-5.4', 'MiniMax-M4', 'deepseek-v4.1-flash', 'gpt-6.3-astra', 'magi-2'},
    'anthropic': {'claude-fable-5-2', 'claude-haiku-5-5', 'claude-sonnet-5-5', 'claude-opus-5-5'},
    'gemini': {'gemini-4-argon', 'gemini-4-carbon', 'gemini-4-hydrogen', 'gemini-4-neon'},
}
_VIDEO = {'doubao-seedance-2-0-260128', 'doubao-seedance-2-0-fast-260128',
          'doubao-seedance-2-0-mini-260615', 'doubao-seedance-2-5-260628'}


def _is_gemini_image(name):
    return (('gemini' in name and ('image' in name or 'banana' in name))
            or name.startswith('imagen'))


def _is_video(name):
    return (name in _VIDEO or 'seedance' in name
            or name.startswith('sora') or name.startswith('veo'))


def _validate_base(base_url):
    if not isinstance(base_url, str) or not base_url.strip():
        raise RuntimeError('请填写 DongAI API 地址，例如 https://test.dongai.me')
    value = base_url.strip().rstrip('/')
    parts = urlsplit(value)
    host = (parts.hostname or '').lower()
    if (parts.scheme != 'https' or not host
            or parts.username is not None or parts.password is not None
            or parts.path not in ('', '/') or parts.query or parts.fragment
            or parts.port not in (None, 443)):
        raise RuntimeError('API 地址必须是 https://test.dongai.me 形式的 DongAI 地址')
    if host != 'dongai.me' and not host.endswith('.dongai.me'):
        raise RuntimeError('API 地址必须属于 dongai.me 域名')
    return value, host, 443


def _routes(model, metadata):
    name = model.lower()
    if name.startswith('gpt-image'):
        return {'image': 'images', 'edit': 'images'}
    if _is_gemini_image(name):
        return {'gemini_image': 'gemini', 'gemini_edit': 'gemini'}
    if _is_video(name):
        return {'t2v': 'video', 'i2v': 'video'}
    for protocol, names in _CHAT.items():
        if model in names:
            return {'chat': protocol}
    endpoints = metadata if isinstance(metadata, list) else []
    for protocol in _CHAT:
        if protocol in endpoints:
            return {'chat': protocol}
    return {}


def _public_url(url):
    try:
        if not isinstance(url, str) or '\\' in url or any(c.isspace() for c in url):
            raise ValueError
        parts = urlsplit(url)
        if parts.scheme != 'https' or not parts.hostname or parts.username is not None:
            raise ValueError
        addresses = socket.getaddrinfo(parts.hostname, parts.port or 443, type=socket.SOCK_STREAM)
        ips = [ipaddress.ip_address(info[4][0]) for info in addresses]
        if not ips or any(not ip.is_global or ip.is_multicast for ip in ips):
            raise ValueError
        return parts, str(ips[0])
    except (ValueError, OSError):
        raise RuntimeError('媒体地址必须是可访问的公网 HTTPS 链接') from None


class _PinnedHTTPSConnection(http.client.HTTPSConnection):
    """Connect to a validated address while verifying TLS for the original host."""

    def __init__(self, host, port, address, **kwargs):
        super().__init__(host, port, **kwargs)
        self._address = address

    def _create_connection(self, address, timeout, source_address):
        return socket.create_connection((self._address, self.port), timeout, source_address)


def _new_connection(host, port, timeout):
    return http.client.HTTPSConnection(host, port, timeout=timeout,
                                       context=ssl.create_default_context())


def _read_response(connection):
    response = connection.getresponse()
    status = response.status
    raw = response.read(_RESPONSE_LIMIT + 1)
    if len(raw) > _RESPONSE_LIMIT:
        raise RuntimeError('DongAI 响应过大，无法处理')
    return status, raw


def download(url):
    parts, address = _public_url(url)
    target = (parts.path or '/') + ('?' + parts.query if parts.query else '')
    connection = _PinnedHTTPSConnection(parts.hostname, parts.port or 443, address,
                                        timeout=60, context=ssl.create_default_context())
    try:
        connection.request('GET', target, headers={'Host': parts.netloc})
        response = connection.getresponse()
        if response.status != 200:
            raise RuntimeError('媒体下载失败，请检查链接是否过期')
        data = response.read(_MEDIA_LIMIT + 1)
        if not data or len(data) > _MEDIA_LIMIT:
            raise RuntimeError('媒体为空或超过 512 MiB')
        return data
    except RuntimeError:
        raise
    except (OSError, http.client.HTTPException, ValueError):
        raise RuntimeError('媒体下载网络错误，请检查连接') from None
    finally:
        connection.close()


def _normalize_pngs(png):
    if png is None:
        return None
    if isinstance(png, (bytes, bytearray, memoryview)):
        pngs = [bytes(png)]
    elif isinstance(png, (list, tuple)):
        pngs = list(png)
    else:
        raise ValueError('参考图必须是 PNG 字节或 PNG 字节列表')
    if not pngs:
        raise ValueError('图生图至少需要一张参考图')
    if len(pngs) > MAX_EDIT_IMAGES:
        raise ValueError('图生图最多支持 16 张参考图')
    if any(not isinstance(data, (bytes, bytearray, memoryview)) or not data for data in pngs):
        raise ValueError('参考图数据不能为空')
    return [bytes(data) for data in pngs]


def _reference_urls(urls, label):
    if urls is None:
        return []
    if isinstance(urls, str):
        urls = [urls]
    elif isinstance(urls, (list, tuple)):
        urls = list(urls)
    else:
        raise ValueError(f'{label}必须是 URL 列表')
    result = []
    for url in urls:
        if not isinstance(url, str) or not url.strip():
            raise ValueError(f'{label}不能为空')
        result.append(url.strip())
    return result


def _check_video_reference_limits(model, images, videos):
    limits = VIDEO_REFERENCE_LIMITS.get(model)
    if limits is None:
        return
    max_images, max_videos = limits
    if len(images) > max_images:
        raise ValueError(f'模型 {model} 最多支持 {max_images} 张参考图片')
    if len(videos) > max_videos:
        raise ValueError(f'模型 {model} 最多支持 {max_videos} 个参考视频')


def _multipart(fields, files, content_type='image/png'):
    if isinstance(files, (bytes, bytearray, memoryview)):
        files = [bytes(files)]
    boundary = '----DongAI' + uuid.uuid4().hex
    chunks = []
    for name, value in fields.items():
        chunks.append(
            ('--%s\r\nContent-Disposition: form-data; name="%s"\r\n\r\n%s\r\n'
             % (boundary, name, value)).encode('utf-8'))
    for index, data in enumerate(files):
        filename = 'input.png' if index == 0 else f'input-{index + 1}.png'
        chunks.append(
            ('--%s\r\nContent-Disposition: form-data; name="image"; filename="%s"\r\n'
             'Content-Type: %s\r\n\r\n' % (boundary, filename, content_type)).encode('utf-8'))
        chunks.append(data)
        chunks.append(b'\r\n')
    chunks.append(('\r\n--%s--\r\n' % boundary).encode('ascii'))
    return b''.join(chunks), 'multipart/form-data; boundary=' + boundary


class Client:
    download = staticmethod(download)

    def __init__(self, base_url=_DEFAULT_BASE, api_key=''):
        self._base, self._host, self._port = _validate_base(base_url)
        key = api_key.strip() if isinstance(api_key, str) else ''
        if not key:
            raise RuntimeError('请填写 DongAI API Key')
        self._key = key
        self._scope = (self._base, hashlib.sha256(key.encode('utf-8')).digest())

    @property
    def base_url(self):
        return self._base

    @property
    def api_key(self):
        return self._key

    def _request(self, method, path, headers=None, payload=None, body=None, content_type=None):
        request_headers = dict(headers) if headers is not None else {
            'Authorization': 'Bearer ' + self._key}
        if body is None and payload is not None:
            body = json.dumps(payload).encode('utf-8')
            request_headers.setdefault('Content-Type', 'application/json')
        if content_type:
            request_headers['Content-Type'] = content_type
        connection = None
        try:
            connection = _new_connection(self._host, self._port,
                                         30 if method == 'GET' else 300)
            connection.request(method, path, body=body, headers=request_headers)
            status, raw = _read_response(connection)
        except (OSError, http.client.HTTPException, ValueError, RuntimeError) as exc:
            if isinstance(exc, RuntimeError) and '响应过大' in str(exc):
                raise
            if method == 'GET' and path == '/v1/models':
                raise RuntimeError('模型列表网络错误，请检查连接后重试') from None
            raise RuntimeError('网络错误，请检查连接。已提交的任务请先核实状态，避免重复计费') from None
        finally:
            if connection is not None:
                connection.close()
        try:
            result = json.loads(raw.decode('utf-8'))
        except (ValueError, UnicodeError):
            result = None
        if 200 <= status < 300 and isinstance(result, dict):
            # Failed jobs can include an error even when the poll itself succeeded.
            if not result.get('error') or (method == 'GET' and path.startswith('/v1/video/generations/')
                                           and result.get('status') in _VIDEO_FAILURES):
                return result
        if status in (401, 403):
            _CACHE.pop(self._scope, None)
        detail = str(result).lower()
        if status == 402 or any(word in detail for word in ('insufficient_quota', 'insufficient balance', '余额不足', '额度不足')):
            reason = '余额或额度不足'
        elif status in (401, 403):
            reason = '鉴权失败，请检查 API Key 和模型权限'
        elif status == 429:
            reason = '请求限流，请稍后重试'
        elif status in (400, 404, 422):
            reason = '请求参数或路径错误'
        else:
            reason = '服务或响应异常，请核实状态后重试'
        raise RuntimeError(f'DongAI {reason} (HTTP {status})')

    def _catalog(self, refresh=False):
        cached = _CACHE.get(self._scope)
        if cached and not refresh and time.monotonic() < cached[0]:
            return cached[1]
        rows = self._request('GET', '/v1/models').get('data')
        if not isinstance(rows, list):
            raise RuntimeError('模型列表响应异常，请重试')
        catalog = {}
        for row in rows:
            if not isinstance(row, dict) or not isinstance(row.get('id'), str) or not row['id']:
                raise RuntimeError('模型列表响应异常，请重试')
            catalog[row['id']] = _routes(row['id'], row.get('supported_endpoint_types'))
        _CACHE[self._scope] = (time.monotonic() + 300, catalog)
        return catalog

    def models(self, refresh=False):
        return list(self._catalog(refresh))

    def supported(self, kind, refresh=False):
        return [name for name, routes in self._catalog(refresh).items() if kind in routes]

    def _route(self, model, kind):
        route = self._catalog().get(model, {}).get(kind)
        if not route:
            raise RuntimeError('模型不可用或能力未知，请刷新模型列表并重新选择')
        return route

    def chat(self, model, prompt, temperature=None, max_tokens=None):
        protocol = self._route(model, 'chat')
        body = {'model': model, 'messages': [{'role': 'user', 'content': prompt}]}
        if temperature is not None:
            body['temperature'] = temperature
        if max_tokens is not None:
            body['max_tokens'] = max_tokens
        try:
            if protocol == 'anthropic':
                headers = {'x-api-key': self._key, 'anthropic-version': '2023-06-01'}
                payload = {**body, 'max_tokens': max_tokens if max_tokens is not None else 8192}
                result = self._request('POST', '/v1/messages', headers=headers, payload=payload)
                text = ''.join(p['text'] for p in result['content'] if p.get('type') == 'text')
            elif protocol == 'gemini':
                path = '/v1beta/models/' + quote(model, safe='') + ':generateContent'
                generation = {}
                if temperature is not None:
                    generation['temperature'] = temperature
                if max_tokens is not None:
                    generation['maxOutputTokens'] = max_tokens
                body = {'contents': [{'role': 'user', 'parts': [{'text': prompt}]}]}
                if generation:
                    body['generationConfig'] = generation
                result = self._request('POST', path, headers={'x-goog-api-key': self._key},
                                       payload=body)
                parts = result['candidates'][0]['content']['parts']
                text = ''.join(p.get('text', '') for p in parts if not p.get('thought'))
            else:
                result = self._request('POST', '/v1/chat/completions', payload=body)
                text = result['choices'][0]['message']['content']
            if isinstance(text, str) and text:
                return text
        except (KeyError, IndexError, TypeError, AttributeError):
            pass
        raise RuntimeError('对话响应缺少文本')

    IMAGE_PARAMS = ('size', 'quality', 'background', 'complexity', 'n', 'output_format',
                    'response_format', 'moderation', 'frame_count', 'frame_duration_ms',
                    'output_compression')

    def images(self, model, prompt, png=None, **params):
        pngs = _normalize_pngs(png)
        self._route(model, 'image' if pngs is None else 'edit')
        path = '/v1/images/' + ('generations' if pngs is None else 'edits')
        fields = {'model': model, 'prompt': prompt}
        for key in self.IMAGE_PARAMS:
            value = params.get(key)
            if value is not None:
                fields[key] = value
        if pngs is None:
            result = self._request('POST', path, payload=fields)
        else:
            body, content_type = _multipart(fields, pngs)
            result = self._request('POST', path, body=body, content_type=content_type)
        try:
            data = result['data']
            if not isinstance(data, list) or not data:
                raise ValueError
            images = []
            for item in data:
                if item.get('b64_json'):
                    images.append(base64.b64decode(item['b64_json'], validate=True))
                elif item.get('url'):
                    images.append(self.download(item['url']))
                else:
                    raise ValueError
            return images
        except (ValueError, TypeError, IndexError, KeyError, AttributeError):
            raise RuntimeError('图片响应格式异常') from None

    def image(self, model, prompt, png=None, **params):
        return self.images(model, prompt, png, **params)[0]

    def gemini_images(self, model, prompt, png=None, aspect_ratio='1:1', resolution='1K'):
        pngs = _normalize_pngs(png)
        self._route(model, 'gemini_image' if pngs is None else 'gemini_edit')
        parts = []
        if pngs is not None:
            for data in pngs:
                parts.append({'inlineData': {
                    'mimeType': 'image/png',
                    'data': base64.b64encode(data).decode('ascii'),
                }})
        parts.append({'text': prompt})
        body = {
            'contents': [{'role': 'user', 'parts': parts}],
            'generationConfig': {
                'responseModalities': ['TEXT', 'IMAGE'],
                'imageConfig': {'aspectRatio': aspect_ratio, 'imageSize': resolution},
            },
        }
        path = '/v1beta/models/' + quote(model, safe='') + ':generateContent'
        result = self._request('POST', path, headers={'x-goog-api-key': self._key}, payload=body)
        images = []
        for candidate in result.get('candidates') or []:
            content = candidate.get('content') or {}
            for part in content.get('parts') or []:
                inline = part.get('inlineData') or part.get('inline_data') or {}
                mime = str(inline.get('mimeType') or inline.get('mime_type') or '')
                data = inline.get('data')
                if isinstance(data, str) and mime.startswith('image/'):
                    try:
                        images.append(base64.b64decode(data, validate=True))
                    except (ValueError, TypeError):
                        raise RuntimeError('Gemini 图片数据格式异常') from None
        if not images:
            raise RuntimeError('Gemini 模型未返回图片（可能触发安全策略或该模型不支持图片输出）')
        return images

    def video(self, model, prompt, png=None, check=None, progress=None,
              duration=None, resolution=None, aspect_ratio=None,
              reference_images=None, reference_videos=None):
        reference_images = _reference_urls(reference_images, '参考图片')
        reference_videos = _reference_urls(reference_videos, '参考视频')
        _check_video_reference_limits(model, reference_images, reference_videos)
        has_references = bool(reference_images or reference_videos)
        if png is not None and has_references:
            raise ValueError('首帧图片 image_url 不能与参考图片或参考视频同时使用')
        if png is not None:
            _public_url(png)
        for url in reference_images + reference_videos:
            _public_url(url)
        self._route(model, 't2v' if png is None and not has_references else 'i2v')
        body = {'model': model, 'prompt': prompt}
        if png is not None:
            body['images'] = [png]
        if duration is not None:
            body['duration'] = int(duration)
        metadata = {}
        if resolution:
            metadata['resolution'] = resolution
        if aspect_ratio and aspect_ratio != 'adaptive':
            metadata['ratio'] = aspect_ratio
        if has_references:
            content = [
                {'type': 'image_url', 'role': 'reference_image',
                 'image_url': {'url': url}}
                for url in reference_images
            ] + [
                {'type': 'video_url', 'role': 'reference_video',
                 'video_url': {'url': url}}
                for url in reference_videos
            ]
            metadata['content'] = content
            if model.startswith('doubao-seedance-2-5'):
                metadata['omni_reference_task_type'] = 'reference'
        if metadata:
            body['metadata'] = metadata
        if check:
            check()
        path = '/v1/video/generations'
        task = self._request('POST', path, payload=body)
        task_id = task.get('id') or task.get('task_id')
        if not isinstance(task_id, str) or not re.fullmatch(r'[\w-]+', task_id):
            raise RuntimeError('视频响应缺少有效任务 ID')
        deadline = time.monotonic() + _VIDEO_TIMEOUT
        while time.monotonic() < deadline:
            if check:
                check()
            status = task.get('status')
            if status in _VIDEO_FAILURES:
                raise RuntimeError(f'视频生成失败，任务 ID {task_id}')
            if status == 'completed':
                metadata = task.get('metadata') or {}
                url = task.get('video_url') or task.get('url') or metadata.get('url')
                _public_url(url)
                if progress:
                    progress(100)
                return task_id, url
            if progress:
                percent = str(task.get('progress', 0)).rstrip('%')
                if percent.isdecimal():
                    progress(min(99, int(percent)))
            for _ in range(3):
                time.sleep(1)
                if check:
                    check()
            if time.monotonic() < deadline:
                task = self._request('GET', path + '/' + task_id)
        raise RuntimeError(f'视频查询超时，请核实任务 {task_id} 的状态，避免重复计费')
