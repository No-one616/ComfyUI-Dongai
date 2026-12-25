import { app } from '../../scripts/app.js';
import { api } from '../../scripts/api.js';

const kinds = {
  DongAIChat: 'chat',
  DongAIGenerate: 'image',
  DongAIEdit: 'edit',
  DongAIGeminiGenerate: 'gemini_image',
  DongAIGeminiEdit: 'gemini_edit',
  DongAIVideo: 't2v',
  DongAIAnimate: 'i2v',
};
const kindLabels = {
  chat: '对话',
  image: '文生图',
  edit: '图生图',
  gemini_image: 'Gemini 文生图',
  gemini_edit: 'Gemini 图生图',
  t2v: '文生视频',
  i2v: '图生视频',
};

const GPT_IMAGE_SIZES_BASIC = [
  '自动',
  '1:1 · 1024×1024', '3:2 · 1536×1024', '2:3 · 1024×1536',
  '4:3 · 1536×1152', '3:4 · 1152×1536',
  '5:4 · 1600×1280', '4:5 · 1280×1600',
  '16:9 · 1536×864', '9:16 · 864×1536', '21:9 · 3360×1440',
  '自定义尺寸',
];
const GPT_IMAGE_SIZES_FULL = [
  '自动',
  '1:1 · 1024×1024', '3:2 · 1536×1024', '2:3 · 1024×1536',
  '4:3 · 1536×1152', '3:4 · 1152×1536',
  '5:4 · 1600×1280', '4:5 · 1280×1600',
  '16:9 · 1536×864', '9:16 · 864×1536', '21:9 · 3360×1440',
  '1:1 · 2048×2048', '16:9 · 2048×1152', '9:16 · 1152×2048',
  '16:9 · 3840×2160', '9:16 · 2160×3840',
  '自定义尺寸',
];
const GPT_QUALITY_BASIC = ['auto', 'low', 'medium', 'high'];
const GPT_QUALITY_FULL = ['auto', 'low', 'medium', 'high', 'xhigh', 'max'];
const ALL_RESOLUTIONS = ['480p', '720p', '1080p', '4k'];
const VIDEO_MODEL_RESOLUTIONS = {
  'doubao-seedance-2-0-260128': ['480p', '720p', '1080p', '4k'],
  'doubao-seedance-2-0-fast-260128': ['480p', '720p'],
  'doubao-seedance-2-0-mini-260615': ['480p', '720p'],
  'doubao-seedance-2-5-260628': ['480p', '720p', '1080p'],
};
const VIDEO_MODEL_MAX_DURATION = {
  'doubao-seedance-2-0-260128': 15,
  'doubao-seedance-2-0-fast-260128': 15,
  'doubao-seedance-2-0-mini-260615': 15,
  'doubao-seedance-2-5-260628': 30,
};

function allLinks(graph) {
  const links = graph?.links;
  if (!links) return [];
  if (typeof links.values === 'function') return [...links.values()];
  if (Array.isArray(links)) return links.filter(Boolean);
  return Object.values(links).filter(Boolean);
}

function getLink(graph, id) {
  if (!graph || id == null) return null;
  if (typeof id === 'object') return id;
  const links = graph.links;
  if (links) {
    if (typeof links.get === 'function') {
      const hit = links.get(id);
      if (hit) return hit;
    }
    if (links[id]) return links[id];
    for (const link of allLinks(graph)) {
      if ((link.id ?? link[0]) === id) return link;
    }
  }
  return null;
}

function originOf(graph, link) {
  if (!link) return null;
  const originId = link.origin_id ?? link.originId ?? link[1];
  if (originId == null) return null;
  return graph?.getNodeById?.(originId) ?? graph?._nodes_by_id?.[originId] ?? null;
}

function getConfig(node) {
  const graph = node.graph || app.graph;
  const input = node.inputs?.find(i => i.name === 'config')
    || node.inputs?.find(i => i.type === 'DONGAI_CONFIG');
  let link = input?.link;
  if (link != null && typeof link !== 'object') link = getLink(graph, link);
  let origin = originOf(graph, link);
  if (!origin) {
    const candidates = (graph?._nodes || []).filter(
      n => (n.comfyClass || n.type) === 'DongAIKey');
    if (candidates.length === 1) origin = candidates[0];
  }
  if (!origin) return null;
  const widget = name => origin.widgets?.find(w => w.name === name)?.value;
  const baseUrl = String(widget('base_url') || '').trim();
  const apiKey = String(widget('api_key') || '').trim();
  if (!baseUrl || !apiKey) return null;
  return {base_url: baseUrl, api_key: apiKey};
}

function setComboValues(widget, values) {
  if (!widget || !values?.length) return;
  if (!widget.options || Array.isArray(widget.options)) widget.options = {};
  widget.options.values = [...values];
  if (!values.includes(widget.value)) widget.value = values[0];
}

function gptSizes(model) {
  const name = String(model || '').toLowerCase();
  return (name.includes('1k') || name.includes('2.5'))
    ? GPT_IMAGE_SIZES_BASIC : GPT_IMAGE_SIZES_FULL;
}

function gptQualities(model) {
  const name = String(model || '').toLowerCase();
  return (name.includes('1k') || name.includes('2.5'))
    ? GPT_QUALITY_BASIC : GPT_QUALITY_FULL;
}

function applyModelOptions(node) {
  const type = node.comfyClass || node.type;
  const modelWidget = node.widgets?.find(w => w.name === 'model');
  const modelOptions = modelWidget?.options?.values;
  if (modelWidget && Array.isArray(modelOptions) && modelOptions.length
      && !modelOptions.includes(modelWidget.value)) {
    modelWidget.value = modelOptions[0];
  }
  const model = modelWidget?.value;
  if (type === 'DongAIGenerate' || type === 'DongAIEdit') {
    setComboValues(node.widgets?.find(w => w.name === 'size'), gptSizes(model));
    setComboValues(node.widgets?.find(w => w.name === 'quality'), gptQualities(model));
  }
  if (type === 'DongAIVideo' || type === 'DongAIAnimate') {
    setComboValues(node.widgets?.find(w => w.name === 'resolution'),
      VIDEO_MODEL_RESOLUTIONS[model] || ALL_RESOLUTIONS);
    const duration = node.widgets?.find(w => w.name === 'duration');
    if (duration) {
      const max = VIDEO_MODEL_MAX_DURATION[model] || 30;
      if (!duration.options || Array.isArray(duration.options)) duration.options = {};
      duration.options.max = max;
      if (Number(duration.value) > max) duration.value = max;
    }
  }
  node.setDirtyCanvas?.(true, true);
}

function setStatus(node, text) {
  let widget = node.widgets?.find(w => w.name === '模型状态');
  if (!widget) {
    const box = document.createElement('div');
    box.style.cssText = 'width:100%;min-height:18px;max-height:64px;overflow:auto;'
      + 'padding:2px 6px;font-size:12px;line-height:1.4;color:#9fb4d6;white-space:pre-wrap;box-sizing:border-box;';
    widget = node.addDOMWidget('模型状态', 'text', box, {
      serialize: false,
      getValue: () => box.textContent,
      setValue: v => { box.textContent = v; },
    });
    widget._dongaiBox = box;
  }
  if (widget._dongaiBox) {
    widget._dongaiBox.textContent = text;
    widget._dongaiBox.style.color = text.startsWith('获取失败') || text.startsWith('自动刷新失败')
      || text.startsWith('模型接口') || text.startsWith('请先') ? '#ffb86b' : '#9fb4d6';
  } else {
    widget.value = text;
  }
  node.setDirtyCanvas?.(true, true);
}

function setModels(node, models) {
  const widget = node.widgets?.find(w => w.name === 'model');
  if (!widget) return;
  const values = [...models];
  if (!widget.options || Array.isArray(widget.options)) widget.options = {};
  widget.options.values = values;
  if (!values.includes(widget.value)) widget.value = values[0] ?? '';
  applyModelOptions(node);
  node.setDirtyCanvas?.(true, true);
  app.graph?.change?.();
}

async function refreshModels(node, silent, force = false) {
  const kind = kinds[node.comfyClass] || kinds[node.type];
  if (!kind) return { ok: false, error: '未知节点类型' };
  const config = getConfig(node);
  if (!config) {
    const message = '请先在「DongAI API 配置」节点填写 API 地址和 API Key，并确认已连接';
    setStatus(node, message);
    if (!silent) alert(message);
    return { ok: false, error: message };
  }
  setStatus(node, '正在从 DongAI 获取模型列表…');
  try {
    const response = await api.fetchApi('/dongai/models', {
      method: 'POST',
      headers: {'Content-Type': 'application/json'},
      body: JSON.stringify({...config, kind, refresh: Boolean(force)}),
    });
    const text = await response.text();
    let body = null;
    try { body = JSON.parse(text); } catch { /* handled below */ }
    if (!response.ok) {
      throw new Error((body && body.error) || `模型接口返回 HTTP ${response.status}`);
    }
    if (!body || !Array.isArray(body.models)) {
      throw new Error('模型接口返回格式异常');
    }
    if (!body.models.length) {
      const label = kindLabels[kind] || kind;
      throw new Error(`当前 API Key 下没有可用于「${label}」的模型：请确认 API 地址（测试站与正式站模型不同），以及密钥分组或模型限制包含该类型模型，然后点击「刷新模型」重试`);
    }
    setModels(node, body.models);
    setStatus(node, `已加载 ${body.models.length} 个模型：${body.models.slice(0, 3).join('、')}${body.models.length > 3 ? ' 等' : ''}`);
    return { ok: true };
  } catch (err) {
    const message = err?.message || '获取模型失败，请检查配置和网络';
    setStatus(node, `${silent ? '自动刷新失败：' : '获取失败：'}${message}`);
    if (!silent) alert(`获取模型失败：${message}`);
    return { ok: false, error: message };
  }
}

function downstreamNodes(node) {
  const graph = node.graph || app.graph;
  const result = [];
  for (const link of allLinks(graph)) {
    const originId = link.origin_id ?? link.originId ?? link[1];
    const targetId = link.target_id ?? link.targetId ?? link[3];
    if (originId !== node.id) continue;
    const target = graph?.getNodeById?.(targetId);
    if (target && kinds[target.comfyClass || target.type]) result.push(target);
  }
  return result;
}

async function syncDownstream(node) {
  const targets = downstreamNodes(node);
  if (!targets.length) {
    alert('请先将「DongAI API 配置」节点连接到业务节点');
    return;
  }
  const failures = [];
  for (const target of targets) {
    const result = await refreshModels(target, true, true);
    if (!result.ok) failures.push(`${target.title || target.type}: ${result.error}`);
  }
  if (failures.length) alert(`部分节点获取模型失败：\n${failures.join('\n')}`);
}

function addRefreshButton(node) {
  node.addWidget('button', '刷新模型', null, () => refreshModels(node, false, true), {serialize: false});
}

app.registerExtension({
  name: 'DongAI.Models',
  async beforeRegisterNodeDef(cls, data) {
    if (!data.name.startsWith('DongAI')) return;

    const created = cls.prototype.onNodeCreated;
    cls.prototype.onNodeCreated = function(...args) {
      created?.apply(this, args);
      const node = this;
      if (data.name === 'DongAIKey') {
        let timer = null;
        const schedule = () => {
          clearTimeout(timer);
          timer = setTimeout(() => syncDownstream(node), 600);
        };
        for (const widget of node.widgets || []) {
          if (!['base_url', 'api_key'].includes(widget.name)) continue;
          const original = widget.callback;
          widget.callback = function(...callbackArgs) {
            const result = original?.apply(this, callbackArgs);
            schedule();
            return result;
          };
        }
        const originalChanged = node.onWidgetChanged;
        node.onWidgetChanged = function(name, ...rest) {
          const result = originalChanged?.call(this, name, ...rest);
          if (name === 'base_url' || name === 'api_key') schedule();
          return result;
        };
        node.addWidget('button', '同步模型列表', null, () => syncDownstream(node), {serialize: false});
      }
      if (kinds[data.name]) {
        const model = node.widgets?.find(w => w.name === 'model');
        if (model) {
          const originalModel = model.callback;
          model.callback = function(...callbackArgs) {
            const result = originalModel?.apply(this, callbackArgs);
            applyModelOptions(node);
            return result;
          };
          addRefreshButton(node);
          setStatus(node, '等待从 DongAI 加载模型列表');
          const originalConfigure = node.onConfigure;
          node.onConfigure = function(info) {
            originalConfigure?.call(this, info);
            applyModelOptions(node);
            setTimeout(() => refreshModels(node, true), 300);
          };
          applyModelOptions(node);
          setTimeout(() => refreshModels(node, true), 800);
        }
      }
    };

    const executed = cls.prototype.onExecuted;
    cls.prototype.onExecuted = function(message) {
      executed?.call(this, message);
      if (!message?.text) return;
      let output = this.widgets?.find(w => w.name === 'DongAI 结果');
      if (!output) {
        const box = document.createElement('textarea');
        box.readOnly = true;
        box.style = 'width:100%;height:100%;min-height:90px';
        output = this.addDOMWidget('DongAI 结果', 'text', box, {
          serialize: false,
          getValue: () => box.value,
          setValue: v => { box.value = v; },
        });
        this.setSize([this.size[0], this.size[1] + 120]);
      }
      output.value = message.text.join('\n');
    };
  },
});
