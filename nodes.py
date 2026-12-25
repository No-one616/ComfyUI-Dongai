import re
from io import BytesIO
from pathlib import Path
from uuid import uuid4

from .client import Client, MAX_EDIT_IMAGES

# Static fallback lists shown before the live /v1/models list is fetched.
# The frontend replaces these with the live list returned by DongAI.
CHAT_MODELS = [
    'gpt-6.2-sol', 'gpt-6.2-astra', 'gpt-6.3-astra', 'gpt-6.1-sol',
    'claude-fable-5-2', 'claude-haiku-5-5', 'claude-sonnet-5-5', 'claude-opus-5-5',
    'gemini-4-argon', 'gemini-4-carbon', 'gemini-4-hydrogen', 'gemini-4-neon',
    'glm-5.4', 'MiniMax-M4', 'deepseek-v4.1-flash', 'grok-4.7', 'Kimi-k3', 'magi-2',
]
GPT_IMAGE_MODELS = [
    'gpt-image-2.6-c', 'gpt-image-2.5-c', 'gpt-image-2.6-1k', 'gpt-image-2.5-1k',
    'gpt-image-2.6', 'gpt-image-2.6-sunburst', 'gpt-image-2.6-1.5k',
]
GEMINI_IMAGE_MODELS = ['gemini-nano-banana-3']
VIDEO_MODELS = [
    'doubao-seedance-2-0-260128', 'doubao-seedance-2-0-fast-260128',
    'doubao-seedance-2-0-mini-260615', 'doubao-seedance-2-5-260628',
]

SIZE_LABELS = [
    '自动',
    '1:1 · 1024×1024',
    '3:2 · 1536×1024', '2:3 · 1024×1536',
    '4:3 · 1536×1152', '3:4 · 1152×1536',
    '5:4 · 1600×1280', '4:5 · 1280×1600',
    '16:9 · 1536×864', '9:16 · 864×1536',
    '21:9 · 3360×1440',
    '1:1 · 2048×2048', '16:9 · 2048×1152',
    '9:16 · 1152×2048', '16:9 · 3840×2160', '9:16 · 2160×3840',
    '自定义尺寸',
]
SIZE_VALUES = {
    '自动': 'auto',
    '1:1 · 1024×1024': '1024x1024',
    '3:2 · 1536×1024': '1536x1024',
    '2:3 · 1024×1536': '1024x1536',
    '4:3 · 1536×1152': '1536x1152',
    '3:4 · 1152×1536': '1152x1536',
    '5:4 · 1600×1280': '1600x1280',
    '4:5 · 1280×1600': '1280x1600',
    '16:9 · 1536×864': '1536x864',
    '9:16 · 864×1536': '864x1536',
    '21:9 · 3360×1440': '3360x1440',
    '1:1 · 2048×2048': '2048x2048',
    '16:9 · 2048×1152': '2048x1152',
    '9:16 · 1152×2048': '1152x2048',
    '16:9 · 3840×2160': '3840x2160',
    '9:16 · 2160×3840': '2160x3840',
}
IMAGE_QUALITIES = ['auto', 'low', 'medium', 'high', 'xhigh', 'max']
OUTPUT_FORMATS = ['PNG', 'JPG']
RESPONSE_FORMATS = ['b64_json', 'url']
GEMINI_ASPECT_RATIOS = ['1:1', '16:9', '9:16', '4:3', '3:4', '2:3', '3:2', '4:5', '5:4', '21:9']
GEMINI_RESOLUTIONS = ['1K', '2K', '4K', '8K']
VIDEO_RESOLUTIONS = ['480p', '720p', '1080p', '4k']
VIDEO_ASPECT_RATIOS = ['adaptive', '16:9', '9:16', '1:1', '4:3', '3:4', '21:9']
EXTRA_IMAGE_INPUTS = tuple(f'image_{i}' for i in range(2, MAX_EDIT_IMAGES + 1))
_SIZE_PATTERN = re.compile(r'(?P<width>\d{2,4})x(?P<height>\d{2,4})')
_SIZE_MIN_PIXELS = 655_360
_SIZE_MAX_PIXELS = 8_294_400
_SIZE_MAX_SIDE = 3840


def image_input_spec(index=1):
    """Return an IMAGE socket that stays connectable in all ComfyUI frontends.

    Newer frontends can expose a widget and a socket for the same input type.
    Explicitly forcing these inputs to sockets avoids a loaded image being
    treated as a widget and also makes the optional reference sockets usable.
    """
    label = '主图' if index == 1 else f'参考图 {index}'
    return ('IMAGE', {
        'forceInput': True,
        'tooltip': f'{label}，可连接 LoadImage、ImageBatch 或其他 IMAGE 输出',
    })


def validate_size_value(value):
    """Validate an API size and return its normalized WIDTHxHEIGHT form."""
    match = _SIZE_PATTERN.fullmatch((value or '').strip())
    if not match:
        raise ValueError('尺寸必须是 WIDTHxHEIGHT，例如 1152x1536')
    width = int(match.group('width'))
    height = int(match.group('height'))
    if width % 16 or height % 16:
        raise ValueError('宽度和高度必须是 16 的倍数，例如 1152x1536')
    if width > _SIZE_MAX_SIDE or height > _SIZE_MAX_SIDE:
        raise ValueError('宽度和高度不能超过 3840')
    pixels = width * height
    if pixels < _SIZE_MIN_PIXELS or pixels > _SIZE_MAX_PIXELS:
        raise ValueError('图片总像素必须在 655360 到 8294400 之间')
    ratio = max(width / height, height / width)
    if ratio > 3:
        raise ValueError('宽高比例必须在 1:3 到 3:1 之间')
    return f'{width}x{height}'


def resolve_size(size, size_custom):
    if size == '自定义尺寸':
        custom = (size_custom or '').strip()
        if not _SIZE_PATTERN.fullmatch(custom):
            raise ValueError('已选择「自定义尺寸」，请在 size_custom 填写 WIDTHxHEIGHT，例如 1200x1200')
        return validate_size_value(custom)
    if size in SIZE_VALUES:
        value = SIZE_VALUES[size]
        return value if value == 'auto' else validate_size_value(value)
    if size in set(SIZE_VALUES.values()):
        return size if size == 'auto' else validate_size_value(size)
    raise ValueError('不支持的 size 选项，请从下拉框选择尺寸或使用自定义尺寸')


def resolve_output_format(value):
    mapping = {'PNG': 'png', 'JPG': 'jpeg', 'png': 'png', 'jpeg': 'jpeg'}
    if value not in mapping:
        raise ValueError('不支持的输出格式，请选择 PNG 或 JPG')
    return mapping[value]


class Base:
    FUNCTION = 'run'
    CATEGORY = 'DongAI'
    RETURN_TYPES = ('STRING',)

    @classmethod
    def VALIDATE_INPUTS(cls, **kwargs):
        # Model lists are replaced at runtime from DongAI's /v1/models, so the
        # static fallback list must not block models returned by the API.
        return True

    def client(self, config):
        if not isinstance(config, dict) or 'base_url' not in config or 'api_key' not in config:
            raise RuntimeError('请连接「DongAI API 配置」节点')
        return Client(config['base_url'], config['api_key'])

    @staticmethod
    def check_model(model):
        if not isinstance(model, str) or not model.strip():
            raise RuntimeError('请先选择 DongAI 模型')
        return model.strip()


class Key(Base):
    title = 'API 配置'
    RETURN_TYPES = ('DONGAI_CONFIG',)
    RETURN_NAMES = ('配置',)

    @classmethod
    def INPUT_TYPES(cls):
        return {'required': {
            'base_url': ('STRING', {
                'default': 'https://www.dongai.me',
                'tooltip': 'DongAI API 地址，默认正式站 https://www.dongai.me；测试站为 https://test.dongai.me',
            }),
            'api_key': ('STRING', {
                'default': '',
                'tooltip': '填写 DongAI API Key。密钥会保存在工作流 JSON 中，请勿分享含密钥的工作流。',
            }),
        }}

    def run(self, base_url, api_key):
        client = Client(base_url, api_key)
        return ({'base_url': client.base_url, 'api_key': client.api_key},)


class Models(Base):
    title = '模型列表'
    OUTPUT_NODE = True

    @classmethod
    def INPUT_TYPES(cls):
        return {'required': {'config': ('DONGAI_CONFIG',)}}

    def run(self, config):
        client = self.client(config)
        ids = client.models(refresh=True)
        labels = {'chat': '对话', 'image': '文生图', 'edit': '图生图',
                  'gemini_image': 'Gemini 文生图', 'gemini_edit': 'Gemini 图生图',
                  't2v': '文生视频', 'i2v': '图生视频'}
        capabilities = {label: set(client.supported(k)) for k, label in labels.items()}
        text = '\n'.join(
            model + ' · ' + (' / '.join(label for label, group in capabilities.items() if model in group)
                             or '能力未确认')
            for model in ids)
        return {'ui': {'text': [text or '暂无可用模型']}, 'result': (text,)}


class Chat(Base):
    title = '对话'
    OUTPUT_NODE = True

    @classmethod
    def INPUT_TYPES(cls):
        return {'required': {
            'config': ('DONGAI_CONFIG',),
            'model': (CHAT_MODELS, {'default': CHAT_MODELS[0], 'tooltip': '模型列表来自 DongAI /v1/models'}),
            'prompt': ('STRING', {'multiline': True}),
            'temperature': ('FLOAT', {
                'default': 0.7, 'min': 0, 'max': 2, 'step': 0.1,
                'tooltip': '采样温度，通常 0～2；值越高回复越随机',
            }),
            'max_tokens': ('INT', {
                'default': 4096, 'min': 1, 'max': 131072, 'step': 1,
                'tooltip': '本次回复最多生成的 token 数',
            }),
        }}

    def run(self, config, model, prompt, temperature=0.7, max_tokens=4096):
        text = self.client(config).chat(
            self.check_model(model), prompt, temperature=float(temperature), max_tokens=int(max_tokens))
        return {'ui': {'text': [text]}, 'result': (text,)}


def tensor(data):
    import numpy as np
    import torch
    from PIL import Image, ImageOps
    with Image.open(BytesIO(data)) as img:
        rgb = ImageOps.exif_transpose(img).convert('RGB')
        return torch.from_numpy(np.asarray(rgb, dtype=np.float32) / 255.0).unsqueeze(0)


def tensor_batch(items):
    import torch
    return torch.cat([tensor(item) for item in items], dim=0)


def _image_preview_items(items):
    """Save temporary PNG previews for ComfyUI's history and node output panel."""
    try:
        import folder_paths
        from PIL import Image, ImageOps
    except ImportError:
        # Unit tests and lightweight API imports may not provide ComfyUI modules.
        return []
    temp_dir = Path(folder_paths.get_temp_directory())
    temp_dir.mkdir(parents=True, exist_ok=True)
    previews = []
    for index, data in enumerate(items):
        filename = f'DongAI_{uuid4().hex}_{index:02d}.png'
        path = temp_dir / filename
        with Image.open(BytesIO(data)) as source:
            image = ImageOps.exif_transpose(source).convert('RGB')
            image.save(path, format='PNG')
        previews.append({'filename': filename, 'subfolder': '', 'type': 'temp'})
    return previews


def image_output(items):
    """Return an IMAGE batch and a ComfyUI preview for API image bytes."""
    images = tensor_batch(items)
    return {
        'ui': {'images': _image_preview_items(items)},
        'result': (images,),
    }


def _image_frame_to_png(frame):
    from PIL import Image
    buf = BytesIO()
    Image.fromarray(frame.detach().cpu().clamp(0, 1).mul(255).round().byte().numpy()).save(buf, 'PNG')
    return buf.getvalue()


def image_tensors_to_pngs(image, extra=()):
    tensors = [image] + [value for value in extra if value is not None]
    pngs = []
    for tensor in tensors:
        if tensor is None or len(tensor) == 0:
            continue
        for frame in tensor:
            if len(pngs) >= MAX_EDIT_IMAGES:
                raise ValueError('图生图最多支持 16 张参考图')
            pngs.append(_image_frame_to_png(frame))
    if not pngs:
        raise ValueError('图生图至少需要一张参考图')
    return pngs


def parse_reference_urls(value):
    if not value:
        return []
    if not isinstance(value, str):
        raise ValueError('参考素材必须是每行一个 URL 的文本')
    return [line.strip() for line in value.splitlines() if line.strip()]


class Generate(Base):
    title = '文生图'
    RETURN_TYPES = ('IMAGE',)
    OUTPUT_NODE = True

    @classmethod
    def INPUT_TYPES(cls):
        return {'required': {
            'config': ('DONGAI_CONFIG',),
            'model': (GPT_IMAGE_MODELS, {'default': GPT_IMAGE_MODELS[0],
                                         'tooltip': 'GPT Image 模型；下拉列表来自 DongAI /v1/models，尺寸与画质选项随模型变化'}),
            'prompt': ('STRING', {'multiline': True}),
            'size': (SIZE_LABELS, {'default': '1:1 · 1024×1024',
                                   'tooltip': '输出尺寸；不同模型支持的尺寸不同，也可选择「自定义尺寸」后填写宽高'}),
            'size_custom': ('STRING', {'default': '', 'tooltip': '选择「自定义尺寸」时填写 WIDTHxHEIGHT（如 1200x1200，宽高为 16 的倍数，比例 1:3～3:1）'}),
            'quality': (IMAGE_QUALITIES, {'default': 'auto', 'tooltip': '画质；不同模型支持的档位不同'}),
            'n': ('INT', {'default': 1, 'min': 1, 'max': 10, 'step': 1, 'tooltip': '生成图片数量（1～10）'}),
            'output_format': (OUTPUT_FORMATS, {'default': 'PNG', 'tooltip': '输出文件格式：PNG 或 JPG'}),
            'response_format': (RESPONSE_FORMATS, {'default': 'b64_json', 'tooltip': '接口返回格式：b64_json 或图片 URL'}),
        }}

    def run(self, config, model, prompt, size='1:1 · 1024×1024', size_custom='', quality='auto',
            n=1, output_format='PNG', response_format='b64_json'):
        params = {
            'size': resolve_size(size, size_custom), 'quality': quality, 'n': int(n),
            'output_format': resolve_output_format(output_format),
            'response_format': response_format,
        }
        images = self.client(config).images(self.check_model(model), prompt, **params)
        return image_output(images)


class Edit(Generate):
    title = '图生图'

    @classmethod
    def INPUT_TYPES(cls):
        fields = super().INPUT_TYPES()
        fields['required']['image'] = image_input_spec()
        fields['optional'] = {
            name: image_input_spec(index)
            for index, name in enumerate(EXTRA_IMAGE_INPUTS, start=2)
        }
        return fields

    def run(self, config, model, prompt, image, size='1:1 · 1024×1024', size_custom='', quality='auto',
            n=1, output_format='PNG', response_format='b64_json', **extra_images):
        params = {
            'size': resolve_size(size, size_custom), 'quality': quality, 'n': int(n),
            'output_format': resolve_output_format(output_format),
            'response_format': response_format,
        }
        pngs = image_tensors_to_pngs(
            image, (extra_images.get(name) for name in EXTRA_IMAGE_INPUTS))
        images = self.client(config).images(self.check_model(model), prompt,
                                           png=pngs, **params)
        return image_output(images)


class GeminiGenerate(Base):
    title = 'Gemini 文生图'
    RETURN_TYPES = ('IMAGE',)
    OUTPUT_NODE = True

    @classmethod
    def INPUT_TYPES(cls):
        return {'required': {
            'config': ('DONGAI_CONFIG',),
            'model': (GEMINI_IMAGE_MODELS, {'default': GEMINI_IMAGE_MODELS[0],
                                            'tooltip': 'Gemini 图片模型；下拉列表来自 DongAI /v1/models'}),
            'prompt': ('STRING', {'multiline': True}),
            'aspect_ratio': (GEMINI_ASPECT_RATIOS, {'default': '1:1', 'tooltip': '输出图片比例（1:1、16:9、9:16 等）'}),
            'resolution': (GEMINI_RESOLUTIONS, {'default': '1K',
                                                'tooltip': '输出分辨率档位：1K / 2K / 4K / 8K；不同模型支持范围可能不同'}),
        }}

    def run(self, config, model, prompt, aspect_ratio='1:1', resolution='1K'):
        images = self.client(config).gemini_images(
            self.check_model(model), prompt,
            aspect_ratio=aspect_ratio, resolution=resolution)
        return image_output(images)


class GeminiEdit(GeminiGenerate):
    title = 'Gemini 图生图'

    @classmethod
    def INPUT_TYPES(cls):
        fields = super().INPUT_TYPES()
        fields['required']['image'] = image_input_spec()
        fields['optional'] = {
            name: image_input_spec(index)
            for index, name in enumerate(EXTRA_IMAGE_INPUTS, start=2)
        }
        return fields

    def run(self, config, model, prompt, image, aspect_ratio='1:1', resolution='1K',
            **extra_images):
        pngs = image_tensors_to_pngs(
            image, (extra_images.get(name) for name in EXTRA_IMAGE_INPUTS))
        images = self.client(config).gemini_images(
            self.check_model(model), prompt, png=pngs,
            aspect_ratio=aspect_ratio, resolution=resolution)
        return image_output(images)


class Video(Base):
    title = '文生视频'
    OUTPUT_NODE = True
    RETURN_TYPES = ('STRING', 'STRING', 'STRING')
    RETURN_NAMES = ('任务 ID', '视频链接', '本地路径')

    @classmethod
    def INPUT_TYPES(cls):
        return {'required': {
            'config': ('DONGAI_CONFIG',),
            'model': (VIDEO_MODELS, {'default': VIDEO_MODELS[0], 'tooltip': '视频模型；列表来自 DongAI /v1/models'}),
            'prompt': ('STRING', {'multiline': True}),
            'duration': ('INT', {'default': 5, 'min': -1, 'max': 30, 'step': 1,
                                  'tooltip': '视频时长（秒）；-1 表示由模型自动选择时长；不同模型上限不同（常见 15s / 30s）'}),
            'resolution': (VIDEO_RESOLUTIONS, {'default': '720p',
                                                'tooltip': '视频分辨率；选项随所选模型更新，以接口返回为准'}),
            'aspect_ratio': (VIDEO_ASPECT_RATIOS, {'default': 'adaptive',
                                                    'tooltip': '视频画面比例；adaptive 表示由模型自动选择'}),
            'reference_images': ('STRING', {
                'default': '', 'multiline': True,
                'tooltip': '参考图片 URL，一行一个并按顺序作为图片1、图片2…；仅支持公网 HTTPS；数量上限随模型变化',
            }),
            'reference_videos': ('STRING', {
                'default': '', 'multiline': True,
                'tooltip': '参考视频 URL，一行一个并按顺序作为视频1、视频2…；仅支持公网 HTTPS；数量上限随模型变化',
            }),
        }}

    def run(self, config, model, prompt, duration=5, resolution='720p',
            aspect_ratio='adaptive', image_url=None, reference_images='', reference_videos=''):
        import folder_paths
        import comfy.model_management as management
        from comfy.utils import ProgressBar
        first_frame = image_url.strip() if isinstance(image_url, str) else image_url
        first_frame = first_frame or None
        image_urls = parse_reference_urls(reference_images)
        video_urls = parse_reference_urls(reference_videos)
        if first_frame is not None and (image_urls or video_urls):
            raise ValueError('首帧图片 image_url 不能与参考图片或参考视频同时使用')
        client = self.client(config)
        check = management.throw_exception_if_processing_interrupted
        bar = ProgressBar(100)
        task, url = client.video(self.check_model(model), prompt, png=first_frame, check=check,
                                 progress=bar.update_absolute, duration=int(duration),
                                 resolution=resolution, aspect_ratio=aspect_ratio,
                                 reference_images=image_urls, reference_videos=video_urls)
        check()
        path = Path(folder_paths.get_output_directory()) / ('DongAI_' + uuid4().hex + '.mp4')
        try:
            path.write_bytes(client.download(url))
        except (OSError, RuntimeError):
            return {'ui': {'text': [f'任务 {task} 已完成，下载失败，请用视频链接手动保存，勿重复提交。\n{url}']},
                    'result': (task, url, '')}
        preview = {
            'filename': path.name,
            'subfolder': '',
            'type': 'output',
            'format': 'video/mp4',
        }
        return {
            'ui': {'text': [f'{task}\n{path}'], 'gifs': [preview]},
            'result': (task, url, str(path)),
        }


class Animate(Video):
    title = '图生视频'

    @classmethod
    def INPUT_TYPES(cls):
        fields = super().INPUT_TYPES()
        required = fields['required']
        required['image_url'] = ('STRING', {
            'default': '',
            'tooltip': '旧版首帧图片 URL（公网 HTTPS）；留空时可只填参考图片/参考视频。首帧不能与参考素材同时使用',
        })
        # Keep image_url before the newly added reference widgets so existing
        # saved workflows retain their original widgets_values positions.
        ordered = {}
        for name, spec in required.items():
            if name == 'image_url':
                continue
            if name == 'reference_images':
                ordered['image_url'] = required['image_url']
            ordered[name] = spec
        fields['required'] = ordered
        return fields

    def run(self, config, model, prompt, duration=5, resolution='720p',
            aspect_ratio='adaptive', image_url='', reference_images='', reference_videos=''):
        first_frame = image_url.strip()
        if not first_frame and not parse_reference_urls(reference_images) \
                and not parse_reference_urls(reference_videos):
            raise ValueError('请至少填写首帧图片 URL、一张参考图片或一个参考视频')
        return super().run(config, model, prompt, duration=duration, resolution=resolution,
                           aspect_ratio=aspect_ratio, image_url=first_frame or None,
                           reference_images=reference_images, reference_videos=reference_videos)
