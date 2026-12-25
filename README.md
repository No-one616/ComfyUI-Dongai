# ComfyUI-DongAI

在 ComfyUI 中调用 DongAI 的对话、图片和视频模型。默认 API 地址为 `https://www.dongai.me`。

> 模型调用可能产生费用，请先确认账户余额和模型价格。API Key 请勿提交到公开仓库或分享给他人。

## 功能

- 对话，调用 DongAI 对话模型。
- 图片，支持 GPT Image 和 Gemini 的文生图、图生图。
- 视频，支持 Seedance 文生视频、图生视频和多参考素材。
- 模型，从 DongAI `/v1/models` 获取模型列表，并按节点类型过滤。

## 安装

### ZIP 安装

1. 下载插件 ZIP 并解压到 `ComfyUI/custom_nodes/`。
2. 确认文件路径为 `ComfyUI/custom_nodes/ComfyUI-DongAI/__init__.py`。
3. 完全重启 ComfyUI，然后刷新浏览器。
4. 导入 `examples/dongai-workflow.json`，或从节点搜索中查找 `DongAI`。

插件使用 ComfyUI 自带的 Python 环境，不需要额外安装 HTTP 依赖。出现缺少依赖时，请使用 ComfyUI 自带 Python 执行 `python -m pip install -r ComfyUI-DongAI/requirements.txt`。

### Git 安装

```bash
cd ComfyUI/custom_nodes
git clone https://github.com/No-one616/ComfyUI-Dongai.git ComfyUI-DongAI
```

## 快速使用

1. 在 [DongAI 控制台](https://www.dongai.me) 登录，进入「API 密钥」创建密钥并复制完整 Key。
2. 在「DongAI · API 配置」节点填写 `api_key`。`base_url` 默认保持 `https://www.dongai.me`。
3. 在业务节点选择模型，填写提示词，点击运行。
4. 需要其他分支时，启用对应输出节点，避免一次运行多个付费任务。

## 节点说明

### 图片节点

- 文生图节点只调用 `/v1/images/generations`，用于根据提示词生成图片。
- 图生图节点同时支持 `prompt` 和参考图片。把「加载图像」的 `IMAGE` 输出连接到 `image`，节点会调用 `/v1/images/edits`。
- 多图可以组成一个 IMAGE 批次，也可以连接 `image_2` 到 `image_16`，最多 16 张参考图。
- `size` 支持 1:1、3:2、2:3、4:3、3:4、4:5、5:4、16:9、9:16、21:9 等常见比例。自定义宽高必须是 16 的倍数。

### 输出结果

- `response_format` 只控制接口请求格式。插件会解码 `b64_json`，也会下载 `url` 指向的图片，然后通过 ComfyUI 的 `IMAGE` 输出。
- 把图片节点的 `图像` 输出连接到 `Preview Image` 或 `Save Image`。综合工作流已经连接保存节点。
- 视频节点会把结果下载到 `ComfyUI/output/DongAI_*.mp4`，并在任务结果和 ComfyUI 历史中提供播放入口。

### 视频节点

- `image_url` 用作图生视频的首帧，必须是公网 HTTPS 地址。
- 多参考素材填写 `reference_images` 和 `reference_videos`，每行一个公网 HTTPS 地址。
- 使用参考素材时请留空 `image_url`。

### 工作流文件

- [综合工作流](examples/dongai-workflow.json)
- [对话工作流](examples/chat.json)
- [图片工作流](examples/image.json)
- [视频工作流](examples/video.json)

## 常见问题

### 节点显示 UNKNOWN 或红色

确认插件目录中直接存在 `__init__.py`，完全重启 ComfyUI，并重新导入工作流。只刷新浏览器不会加载新节点。

### 模型列表为空

检查 `base_url`、`api_key` 和密钥分组。模型列表只显示当前密钥有权限使用的模型。修改密钥后点击「刷新模型」。

### 视频模型不可用

确认密钥分组包含 Seedance 模型，并让 `base_url` 与 API Key 属于同一站点。

### 云端 ComfyUI

只上传工作流不会安装插件。需要在云端环境安装 ComfyUI-DongAI，或使用本地 ComfyUI。

## 更新记录

以后每次修改在表格末尾新增一行。

| 日期 | 版本 | 内容 |
| --- | --- | --- |
| 2026-12-24 | v0.7.0 | 图像编辑支持多图参考，并增加常见比例和 16 倍数尺寸校验。 |
| 2026-12-24 | 文档 | 简化安装、使用和排错说明。 |
| 2026-12-24 | v0.7.0 | 明确文生图使用 generations，图生图使用 edits，并支持提示词与多图参考。 |
| 2026-12-24 | v0.7.0 | 增加图片预览和视频播放结果，自动处理 base64、图片 URL 与 MP4 文件。 |
