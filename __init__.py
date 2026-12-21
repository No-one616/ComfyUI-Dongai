import asyncio
import logging
import threading
import time

from . import nodes

WEB_DIRECTORY = './web'
NODE_CLASS_MAPPINGS = {'DongAI' + cls.__name__: cls for cls in (
    nodes.Key, nodes.Models, nodes.Chat, nodes.Generate, nodes.Edit,
    nodes.GeminiGenerate, nodes.GeminiEdit, nodes.Video, nodes.Animate)}
NODE_DISPLAY_NAME_MAPPINGS = {name: 'DongAI · ' + cls.title for name, cls in NODE_CLASS_MAPPINGS.items()}

MODEL_KINDS = ('chat', 'image', 'edit', 'gemini_image', 'gemini_edit', 't2v', 'i2v')


def _register_routes():
    if getattr(PromptServer, 'instance', None) is None:
        return False
    if getattr(PromptServer, '_dongai_models_route', False):
        return True
    from aiohttp import web

    async def catalog(request):
        try:
            data = await request.json()
        except Exception:
            return web.json_response({'error': '请求格式错误'}, status=400)
        kind = data.get('kind') if isinstance(data, dict) else None
        if kind not in MODEL_KINDS:
            return web.json_response({'error': '不支持的模型类型'}, status=400)
        try:
            client = nodes.Client(data.get('base_url', ''), data.get('api_key', ''))
            ids = await asyncio.to_thread(client.supported, kind, bool(data.get('refresh')))
            return web.json_response({'models': ids}, headers={'Cache-Control': 'no-store'})
        except (RuntimeError, ValueError) as exc:
            return web.json_response({'error': str(exc)}, status=400)
        except Exception:
            logging.exception('DongAI model list request failed')
            return web.json_response({'error': '模型列表获取失败，请查看 ComfyUI 启动日志'}, status=500)

    PromptServer.instance.routes.post('/dongai/models')(catalog)
    PromptServer._dongai_models_route = True
    return True


# No remote requests happen during ComfyUI startup.
try:
    from server import PromptServer
except ImportError:
    PromptServer = None

if PromptServer is not None:
    try:
        if not _register_routes():
            # Some hosts load custom nodes before PromptServer.instance exists.
            def _deferred_registration():
                for _ in range(120):
                    if _register_routes():
                        return
                    time.sleep(0.5)

            threading.Thread(target=_deferred_registration, daemon=True,
                             name='dongai-routes').start()
    except Exception:
        logging.exception('DongAI route registration failed')
