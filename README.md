# ComfyUI-DongAI · 桌面正式版

默认连接正式站 https://www.dongai.me （当前正式站运行 new-api `v1.0.0-rc.50`），可在工作流的 API 配置节点中修改为 DongAI 的其他 API 地址（仅允许 dongai.me 域名）。模型列表和模型能力均从 DongAI 的 `/v1/models` 实时获取。模型调用可能扣费，请先确认价格与余额。

## 如何获取 API 地址和创建 API Key

### 1. 获取 API 地址

1. 打开 [https://www.dongai.me](https://www.dongai.me) 并登录（没有账号请先注册）。
2. 进入控制台，打开左侧的「API 密钥」页面（地址为 `https://www.dongai.me/keys`）。
3. 点击页面上方的「API地址」按钮，在弹窗中可以看到默认 API 地址 `https://www.dongai.me`，点击右侧复制图标即可复制。

![API 地址](images/api-address.png)

- 在 ComfyUI 插件的「DongAI · API 配置」节点中，`base_url` 默认已填正式站 `https://www.dongai.me`。测试环境可手动改为 `https://test.dongai.me`，但必须使用测试站签发的 API Key，且测试站旧定制版不保证支持全部多参考功能。
- 使用其他 OpenAI 兼容客户端/SDK 时，Base URL 通常填写 `https://www.dongai.me/v1`。

### 2. 创建 API Key

1. 在「API 密钥」页面点击右上角的「+ 创建 API 密钥」。
2. 在弹出的页面中填写名称（例如 `ComfyUI`），选择**分组**，按需设置额度和过期时间。插件通过 `GET /v1/models` 获取模型，接口只返回该密钥分组可用的模型，因此分组必须包含要使用的模型：
   - `auto` 只会在控制台「自动分组」设置列出的分组中选择，不等于全部分组。如果某个模型只对 `default` 分组开放、而 `default` 不在自动分组里，使用 `auto` 的密钥就看不到它。
   - 使用豆包 Seedance 视频模型时，请先在控制台确认模型开放的分组（当前正式站 `doubao-seedance-*` 仅对 `default` 分组开放）；创建密钥时直接选择包含该模型的分组（例如 `default`），或由管理员把对应分组加入「自动分组」，或把视频模型开放给自动分组里已有的分组。
   - 测试站与正式站各自维护模型和分组，`base_url` 和 API Key 必须属于同一站点。
3. 点击「保存更改」完成创建，返回列表。
4. 列表中 API 密钥一栏会脱敏显示（形如 `sk-xxxx**********abcd`）；点击旁边的复制按钮即可复制完整的 `sk-...` 密钥。

![创建 API 密钥](images/create-api-key.png)

![API 密钥列表](images/keys-page.png)

5. 把复制的完整 API Key 粘贴到 ComfyUI 节点的 `api_key` 输入框中，然后点击业务节点的「刷新模型」选择模型。

> API Key 相当于账户凭证，请勿把完整密钥截图、提交到公开仓库或发送给他人。怀疑泄露时请在 DongAI 控制台删除并重新创建。

## 安装与使用

1. 关闭 ComfyUI，将 ZIP 解压到 `ComfyUI/custom_nodes/`，确认 `ComfyUI/custom_nodes/ComfyUI-DongAI/__init__.py` 存在，不要多套一层目录。插件只使用 ComfyUI 自带的 Python 库与 Pillow、numpy、torch，无需额外安装 HTTP 依赖。若 ComfyUI 提示缺少依赖，使用 ComfyUI 自己的 Python 执行 `python -m pip install -r ComfyUI-DongAI/requirements.txt`。
2. 重新打开启动程序启动 ComfyUI，并刷新浏览器。
3. 优先导入 `examples/dongai-workflow.json`（综合工作流）：已连接好「API 配置」节点以及 GPT Image 的文生图/图生图、Gemini 的文生图/图生图、文生视频、图生视频共六个分支，并附带中文「使用说明」节点。将 JSON 拖入画布或用 ComfyUI 的「打开」导入（导入工作流不会自动安装插件）。也可以单独使用 `chat.json`、`image.json`、`video.json`。
   - 综合工作流默认只启用「文生图 · GPT Image」分支。使用其他分支前，选中对应分支的**输出节点**（保存图像节点或视频节点），按 `Ctrl+M`（Mac 为 `Cmd+M`）取消静音，并静音不需要的分支，避免一次运行同时发起多个付费任务。
   - 图生图分支请先在「加载图像」节点上传或选择图片。支持把多张图组成 IMAGE 批次，或连接额外的 `image_2`～`image_16` 可选输入，总数 1～16 张。图生视频分支的 `image_url` 仍是首帧入口，需填写公网 HTTPS 图片链接；多参考素材改填 `reference_images` / `reference_videos`，此时将 `image_url` 留空。
   - 导入后的节点可以像普通 ComfyUI 节点一样直接复制：选中节点按 `Ctrl+C` / `Ctrl+V`，或右键复制，无需重新从菜单添加。
4. 选中「DongAI · API 配置」节点，填写 API Key；API 地址默认已是正式站 `https://www.dongai.me`。API Key 会保存在工作流 JSON 中，请勿分享包含密钥的工作流、截图或日志。
5. 选中业务节点，模型下拉框会优先显示 DongAI 的 `/v1/models` 实时模型列表，同时在刷新前内置常用模型作为兜底。填写或修改 API Key 后，已连接的业务节点会自动刷新模型列表，也可以点击「刷新模型」或配置节点上的「同步模型列表」。节点下方会显示模型加载状态或错误原因。模型列表按节点类型过滤：对话、GPT Image 文生图/图生图、Gemini 文生图/图生图、文生视频/图生视频。
6. 节点参数按模型类型提供：
   - 对话：`temperature`（默认 0.7）、`max_tokens`（默认 4096）。
   - GPT Image 文生图 / 图生图：`size` 提供「自动」「1:1 · 1024×1024」「3:2 · 1536×1024」「2:3 · 1024×1536」「1:1 · 2048×2048」「16:9 · 2048×1152」「16:9 · 3840×2160」「9:16 · 2160×3840」「自定义尺寸」（在 `size_custom` 填写如 `1200x1200`）；`quality` 可选 `auto` / `low` / `medium` / `high` / `xhigh` / `max`；`n` 为张数（1～10）；`output_format` 为 `PNG` / `JPG`；`response_format` 为 `b64_json` / `url`。切换模型后尺寸与画质选项会按模型（如 2.6 / 2.5 / 1k）自动更新。图生图支持 1～16 张参考图：`image` 可接收一个 IMAGE 批次，也可另外连接 `image_2`～`image_16` 可选 IMAGE 接口；执行时按 `image`、`image_2`… 的顺序展开，逐张编码为 PNG。GPT Image 会把同一字段名 `image` 重复写入最多 16 次，由模型按多参考图/合成编辑处理。
   - Gemini 文生图 / 图生图：`aspect_ratio` 提供 `1:1`、`16:9`、`9:16`、`4:3`、`3:4`、`2:3`、`3:2`、`4:5`、`5:4`、`21:9`；`resolution` 提供 `1K`、`2K`、`4K`、`8K`。Gemini 图生图同样支持 `image` 批次及 `image_2`～`image_16` 可选接口，总数 1～16 张；每张图按顺序作为一个 `inlineData` 参考输入，再附提示词。
   - 文生视频 / 图生视频：`duration`（时长，秒；`-1` 表示由模型自动选择，不同模型上限为 15s / 30s）、`resolution`（分辨率，随所选模型提供支持的选项：2.0 为 480p/720p/1080p/4k，fast/mini 为 480p/720p，2.5 为 480p/720p/1080p）、`aspect_ratio`（画面比例：adaptive / 16:9 / 9:16 / 1:1 / 4:3 / 3:4 / 21:9）、`reference_images`（参考图片 URL，一行一个）、`reference_videos`（参考视频 URL，一行一个）。两类视频节点都可同时填写多张参考图与多个参考视频，顺序对应提示词中的图片1、图片2… / 视频1、视频2…，并使用 Seedance 的 `reference_image` / `reference_video` 角色。图生视频的 `image_url` 保留为单张**首帧**入口；首帧与参考图片/参考视频不能同时使用，要使用多参考素材时请把 `image_url` 留空。
7. 参考图片、参考视频与首帧 `image_url` 都必须是公网可访问的 HTTPS URL，接口不接收本地文件，本插件不会自动上传。Seedance 2.0 / fast / mini 最多 9 张参考图片、3 个参考视频；Seedance 2.5 最多 30 张参考图片、10 个参考视频。Seedance 2.5 带参考素材时插件自动设置 `omni_reference_task_type=reference`。视频任务成功后返回任务 ID、链接以及保存到 ComfyUI 输出目录的 MP4 路径；中断本地等待不一定取消云端任务。超时或下载失败请先核实任务状态，避免重复计费。
8. 模型列表缓存 5 分钟。对话、图片和视频的错误会以中文提示鉴权、余额、限流或参数问题，请处理后再手动重试。卸载时关闭 ComfyUI，移除 `ComfyUI/custom_nodes/ComfyUI-DongAI` 文件夹即可。

## 文生视频/图生视频提示「没有可用于该节点的模型」？

这说明该 API Key 的 `/v1/models` 返回值里没有插件识别为视频的模型（名称含 `seedance`，或以 `sora`、`veo` 开头），并不表示插件不支持豆包视频模型。按顺序检查：

1. **地址与站点**：插件默认指向正式站 `https://www.dongai.me`（new-api `v1.0.0-rc.50`）。如果手动改成了测试站 `https://test.dongai.me`，请确认该测试站已配置视频模型且版本支持多参考协议；`api_key` 必须来自 `base_url` 指向的同一站点。
2. **密钥分组与模型限制**：`/v1/models` 只返回密钥分组可用、且在密钥允许列表内的模型。正式站当前 `doubao-seedance-*` 模型只开放给 `default` 分组，而正式站的自动分组设置没有包含 `default`，所以分组为 `auto` 的密钥拿不到豆包视频模型。到控制台「API 密钥」把该密钥的分组改为 `default`（或让管理员把 `default` 加入自动分组，或把视频模型开放给已在自动分组中的分组）；如果密钥设置了模型限制，也要把视频模型加入允许列表。保存后回到插件点「刷新模型」。
3. **查看实际返回**：运行「DongAI · 模型列表」节点或查看业务节点底部的「模型状态」，确认该密钥实际拿到了哪些模型。若返回列表里已有 `doubao-seedance-*`，但视频节点仍为空，请换用最新插件 ZIP 并完全重启 ComfyUI。
4. 模型列表缓存 5 分钟；修改分组后如仍为空，点击「刷新模型」强制刷新。

## 导入后节点显示 UNKNOWN 或红色？

这表示 ComfyUI 没有识别到本插件的节点定义（不是工作流参数错误）。请依次检查：

1. 确认目录为 `ComfyUI/custom_nodes/ComfyUI-DongAI/__init__.py`，没有多套一层文件夹，且没有把 ZIP 文件本身直接放进 `custom_nodes`。
2. 完全关闭并重新启动 ComfyUI（只刷新浏览器无效）。RunningHub、RunComfy 等云端 ComfyUI 平台使用平台托管的节点环境，仅上传工作流 JSON 不会安装节点；需要由平台在云端节点库中安装本插件后才能运行，或改用本地 ComfyUI / 自己可管理的云端 ComfyUI 实例。
3. 重启后在节点搜索中输入 `DongAI`，应能看到 9 个 DongAI 节点；如果看不到，请查看 ComfyUI 启动日志中的 `IMPORT FAILED` 或 `DongAI` 相关报错。
4. 如果节点搜索已出现 DongAI 节点，但画布上仍是 UNKNOWN，请删除画布上的旧节点并重新导入最新版工作流 JSON。
5. 仅导入工作流 JSON 不会安装插件；插件 ZIP 与工作流 JSON 是两种不同的文件。
