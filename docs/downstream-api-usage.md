# ServerFactory 下游调用说明

本文面向调用方。调用方不需要了解 ServerFactory 内部代码，也不需要知道模型文件路径；只需要知道服务地址、鉴权方式、接口地址和参数。

## 1. 运行环境

服务端启动环境使用 `vllm16`。服务端机器上直接用项目脚本启动，不需要传参数：

```bash
cd /home/lby/GitHub/ServerFactory
./scripts/start_server.sh
```

脚本内部固定使用：

| 项 | 值 |
|---|---|
| Python 环境 | `/home/lby/miniforge3/envs/vllm16/bin/python` |
| 监听地址 | `0.0.0.0:8866` |
| 默认 token | `serverfactory-token` |
| 日志路径 | `/home/lby/GitHub/ServerFactory/logs/YYYY-MM-DD.log` |

服务端管理脚本：

```bash
./scripts/status_server.sh
./scripts/tail_server_log.sh
./scripts/restart_server.sh
./scripts/stop_server.sh
```

查看当天日志：

```bash
./scripts/tail_server_log.sh
```

当前模型运行环境：

| 模型 | 服务端运行方式 | 说明 |
|---|---|---|
| `voxcpm2-tts` | `vllm16` 主进程 | 本地 TTS |
| `faster-whisper-large-v3` | `vllm16` 主进程 | 本地 ASR |
| `sam3-image` | `vllm16` 主进程 | 本地图片分割 |
| `zimage-t2i` | `vllm16` 主进程调用 Windows ComfyUI API | 固定访问 `http://127.0.0.1:8188`，下游不用直连 ComfyUI |
| `zimage-i2i` | `vllm16` 主进程调用 Windows ComfyUI API | 下游上传图片文件，ServerFactory 暂存到 ComfyUI input 目录，不传下游本机路径 |
| `flux2-klein` | `vllm16` 主进程调用 Windows ComfyUI API | FLUX.2 Klein 4B 图像编辑；下游上传图片文件，不传下游本机路径 |
| `ltx23-video` | `vllm16` 主进程调用 Windows ComfyUI API | 支持文生视频，也支持下游上传图片做图生视频/关键帧控制；下游不用直连 ComfyUI |
| `blender-python` | `vllm16` 主进程调用 Windows Blender 子进程 | 下游上传 Blender Python 脚本和素材文件；服务端归档到项目 `runs/blender/<run_id>/`，返回输出文件 base64 |
| `comfyui-workflow` | `vllm16` 主进程调用 Windows ComfyUI API | 默认通过 PowerShell bridge 访问 `http://127.0.0.1:8188` |
| `indextts2` | 服务端启动常驻 `indextts` worker | 依赖和主进程隔离，模型可保持加载，下游不用关心 |

下游 client 不需要安装模型环境，也不需要 `vllm16`。只要能访问 ServerFactory 的 HTTP 地址，并能运行普通 Python 脚本即可。

## 2. 服务地址

默认本机地址：

```text
http://127.0.0.1:8866
```

通过 SSH 隧道访问时，下游机器仍然使用：

```text
http://127.0.0.1:8866
```

如果服务端已绑定局域网地址，则使用：

```text
http://服务端IP:8866
```

## 3. 鉴权

默认 token 已定义为：

```text
serverfactory-token
```

调用 `/v1/...` 接口时必须带请求头：

```text
Authorization: Bearer serverfactory-token
```

`/health` 不需要鉴权。

curl 请求示例：

```bash
curl -H 'Authorization: Bearer serverfactory-token' \
  http://127.0.0.1:8866/v1/models
```

## 4. Help 入口

服务启动后可以直接打开浏览器页面：

```text
http://127.0.0.1:8866/help
```

这个页面会列出当前模型、每个模型对应的 endpoint、必填参数、可选参数、client 命令、health、load 和 unload 地址。

程序也可以读取 JSON 版本：

```bash
curl -H 'Authorization: Bearer serverfactory-token' \
  http://127.0.0.1:8866/v1/help
```

另外 FastAPI 自动提供 OpenAPI：

```text
http://127.0.0.1:8866/openapi.json
http://127.0.0.1:8866/docs
```

## 5. 直接可用 Client

Client 按模型拆分，一个模型一个文件。当前可直接复制使用的 client 是：

```text
clients/voxcpm2-tts.py
clients/indextts2.py
clients/sam3-image.py
clients/comfyui-workflow.py
clients/zimage-t2i.py
clients/zimage-i2i.py
clients/flux2-klein.py
clients/ltx23-video.py
clients/blender-python.py
```

VoxCPM2 直接传文本：

```bash
python voxcpm2-tts.py \
  --base-url http://127.0.0.1:8866 \
  --text '到！这是语音合成测试。' \
  --output tts.wav
```

VoxCPM2 参考音频克隆传本机音频文件，client 会上传文件内容，不会把本机路径字符串发给服务端：

```bash
python voxcpm2-tts.py \
  --base-url http://127.0.0.1:8866 \
  --text '到！这是参考音频克隆测试。' \
  --reference-audio speaker.wav \
  --voice-instruction '年轻女性，温柔，语速稍慢' \
  --output voxcpm2-clone.wav
```

如果有参考音频逐字稿，可以同时传 prompt audio 和 prompt text：

```bash
python voxcpm2-tts.py \
  --base-url http://127.0.0.1:8866 \
  --text '这是新的目标文本。' \
  --prompt-audio prompt.wav \
  --prompt-text '这是 prompt 音频里的原文。' \
  --output voxcpm2-prompt.wav
```

如果服务在其他机器上，把 `base_url` 改成服务端 IP：

```bash
python voxcpm2-tts.py \
  --base-url http://192.168.1.10:8866 \
  --text '到！这是语音合成测试。' \
  --output tts.wav
```

默认 token 已写在 client 内部，一般不需要传。需要覆盖时再加：

```bash
--token serverfactory-token
```

IndexTTS2 需要额外传参考音频。推荐传本机音频文件，client 会上传文件内容，不会把本机路径字符串发给服务端：

```bash
python indextts2.py \
  --base-url http://127.0.0.1:8866 \
  --text '到！这是 IndexTTS2 语音合成测试。' \
  --prompt-audio reference.wav \
  --emotion calm \
  --output indextts2.wav
```

可选 8 个预设情绪：`happy`、`angry`、`sad`、`fear`、`disgust`、`melancholy`、`surprise`、`calm`。需要更细控制时，可以继续传 `--emo-vector`、`--emo-alpha`、`--emo-audio`、`--use-emo-text`、`--emo-text`、`--delivery`、`--intensity`。

旧兼容参数 `--prompt-wav /server/path/to/reference.wav` 只用于参考音频已经在服务端机器上的特殊情况。跨机器调用不要用它。

```bash
--prompt-wav /server/path/to/reference.wav
```

SAM3 传图片和文本 prompt，返回 mask PNG：

```bash
python sam3-image.py \
  --base-url http://127.0.0.1:8866 \
  --image input.png \
  --prompt 'person on the right' \
  --output-dir sam3-masks
```

ZImage 传最终 prompt 和生成参数，返回 PNG：

```bash
python zimage-t2i.py \
  --base-url http://127.0.0.1:8866 \
  --prompt 'YOUR CONTEXT: You are a Japanese anime background artist. YOUR DRAWING: A quiet mountain shrine at dusk, no people are present.' \
  --width 768 \
  --height 432 \
  --seed 20260515 \
  --output-dir zimage-outputs
```

ZImage 图生图传本机图片文件和 prompt，返回 PNG。这里传的是文件内容，不是路径字符串，适合下游机器和服务端不在同一台机器的情况：

```bash
python zimage-i2i.py \
  --base-url http://127.0.0.1:8866 \
  --image input.png \
  --prompt '保持原图构图，改成夜晚雨景，动漫风格' \
  --denoise 0.45 \
  --output-dir zimage-i2i-outputs
```

FLUX.2 Klein 传本机图片文件和编辑 prompt，返回 PNG。这里传的是文件内容，不是路径字符串：

```bash
python flux2-klein.py \
  --base-url http://127.0.0.1:8866 \
  --image input.png \
  --prompt '保持主体和姿势，把背景改成夜晚雨景动漫风格' \
  --megapixels 1.0 \
  --output-dir flux2-klein-outputs
```

LTX2.3 传最终 prompt 和视频参数，返回 MP4：

```bash
python ltx23-video.py \
  --base-url http://127.0.0.1:8866 \
  --prompt 'A cinematic camera move through a quiet mountain shrine at dusk.' \
  --seconds 3 \
  --fps 30 \
  --width 960 \
  --height 544 \
  --seed 20260515 \
  --output-dir ltx23-outputs
```

Blender Python 传脚本、素材和 JSON 参数，返回脚本写出的文件：

```bash
python blender-python.py \
  --base-url http://127.0.0.1:8866 \
  --script scene.py \
  --asset texture.png \
  --params '{"camera":"front","resolution":[1920,1080]}' \
  --output-dir blender-outputs
```

ComfyUI 传 API workflow JSON，返回图片、音频等输出文件：

```bash
python comfyui-workflow.py \
  --base-url http://127.0.0.1:8866 \
  --workflow workflow_api.json \
  --output-dir comfyui-outputs
```

如果 workflow 里 `LoadImage` 或 `LoadAudio` 使用相对路径，传服务端可访问的基准目录：

```bash
python comfyui-workflow.py \
  --base-url http://127.0.0.1:8866 \
  --workflow workflow_api.json \
  --workflow-base-dir /path/to/workflow-assets \
  --output-dir comfyui-outputs
```

## 6. 接口总览

| 用途 | 方法 | 路径 | 说明 |
|---|---:|---|---|
| 服务健康检查 | GET | `/health` | 判断 API 服务是否在线 |
| 浏览器帮助 | GET | `/help` | 查看模型用法、client、endpoint |
| JSON 帮助 | GET | `/v1/help` | 程序读取模型用法说明 |
| 模型列表 | GET | `/v1/models` | 查看当前可用模型 |
| 单模型健康检查 | GET | `/v1/models/{model}/health` | 查看指定模型路径和加载状态 |
| 单模型加载 | POST | `/v1/models/{model}/load` | 加载或预检查指定模型，所有已注册模型都支持 |
| 单模型卸载 | POST | `/v1/models/{model}/unload` | 释放指定模型占用的内存或显存 |
| 全部模型卸载 | POST | `/v1/models/unload` | 释放所有已注册模型 |
| 文本转语音 | POST | `/v1/audio/speech` | 输入文本，返回 WAV 音频 |
| VoxCPM2 增强 TTS | POST | `/v1/audio/speech/voxcpm2` | 上传参考音频或 prompt 音频，返回 WAV 音频 |
| IndexTTS2 上传 TTS | POST | `/v1/audio/speech/indextts2` | 上传参考音频，返回 WAV 音频 |
| 语音转文字 | POST | `/v1/audio/transcriptions` | 上传音频文件，返回识别文本和分段 |
| 图片分割 | POST | `/v1/images/segments` | 上传图片和文本 prompt，返回 box、score、mask |
| 图片生成 | POST | `/v1/images/generations` | 传 prompt 和生成参数，返回生成图片 |
| 图片编辑/图生图 | POST | `/v1/images/edits` | 上传原图文件和 prompt，返回编辑后的图片 |
| 视频生成 | POST | `/v1/videos/generations` | 传 prompt 和视频参数，返回生成视频 |
| Blender 脚本 | POST | `/v1/blender/scripts` | 上传 Blender Python 脚本和素材，返回输出文件 |
| ComfyUI workflow | POST | `/v1/comfyui/workflows` | 上传 ComfyUI API workflow JSON，返回生成结果 |

## 7. 健康检查

请求：

```text
GET /health
```

成功返回：

```json
{
  "status": "ok"
}
```

## 8. 查看模型列表

请求：

```text
GET /v1/models
```

成功返回示例：

```json
{
  "object": "list",
  "data": [
    {
      "id": "blender-python",
      "object": "model",
      "modality": "blender",
      "backend": "blender-subprocess",
      "loaded": false
    },
    {
      "id": "comfyui-workflow",
      "object": "model",
      "modality": "workflow",
      "backend": "comfyui",
      "loaded": false
    },
    {
      "id": "faster-whisper-large-v3",
      "object": "model",
      "modality": "asr",
      "backend": "faster-whisper",
      "loaded": false
    },
    {
      "id": "flux2-klein",
      "object": "model",
      "modality": "image-edit",
      "backend": "comfyui-flux2-klein",
      "loaded": false
    },
    {
      "id": "indextts2",
      "object": "model",
      "modality": "tts",
      "backend": "indextts2",
      "loaded": false
    },
    {
      "id": "ltx23-video",
      "object": "model",
      "modality": "video",
      "backend": "comfyui-ltx23",
      "loaded": false
    },
    {
      "id": "sam3-image",
      "object": "model",
      "modality": "vision",
      "backend": "sam3",
      "loaded": false
    },
    {
      "id": "voxcpm2-tts",
      "object": "model",
      "modality": "tts",
      "backend": "voxcpm",
      "loaded": false
    },
    {
      "id": "zimage-i2i",
      "object": "model",
      "modality": "image-edit",
      "backend": "comfyui-zimage-i2i",
      "loaded": false
    },
    {
      "id": "zimage-t2i",
      "object": "model",
      "modality": "image-generation",
      "backend": "comfyui-zimage",
      "loaded": false
    }
  ]
}
```

`loaded` 表示模型是否已经被加载到运行时。第一次真实请求通常会触发加载，因此第一次调用会更慢。

## 9. 文本转语音 TTS

### 基本信息

| 项 | 值 |
|---|---|
| 方法 | POST |
| 路径 | `/v1/audio/speech` |
| Content-Type | `application/json` |
| 返回类型 | `audio/wav` |
| 当前模型 | `voxcpm2-tts`、`indextts2` |

### VoxCPM2 参数

| 参数 | 必填 | 类型 | 默认值 | 说明 |
|---|---:|---|---|---|
| `model` | 是 | string | 无 | 固定传 `voxcpm2-tts` |
| `input` | 是 | string | 无 | 要合成的文本 |
| `response_format` | 否 | string | `wav` | 当前只支持 `wav` |
| `cfg_value` | 否 | number | `2.0` | 语音生成引导强度，建议先用默认值 |
| `inference_timesteps` | 否 | integer | `10` | 推理步数，越高通常越慢 |
| `voice` | 否 | string | `null` | 预留参数，当前 VoxCPM2 本地 provider 不使用 |

### VoxCPM2 参考音频/高级参数

只合成文本时走通用 JSON 接口 `/v1/audio/speech`。需要上传参考音频、prompt 音频或使用更完整 VoxCPM2 控制参数时，走专用 multipart 接口：

| 项 | 值 |
|---|---|
| 方法 | POST |
| 路径 | `/v1/audio/speech/voxcpm2` |
| Content-Type | `multipart/form-data` |
| 返回类型 | `audio/wav` |

| 参数 | 必填 | 类型 | 默认值 | 说明 |
|---|---:|---|---|---|
| `model` | 是 | string | 无 | 固定传 `voxcpm2-tts` |
| `input` | 是 | string | 无 | 要合成的目标文本 |
| `reference_audio` | 否 | file | `null` | 参考说话人音频。下游上传文件内容，不传路径字符串 |
| `prompt_audio` | 否 | file | `null` | prompt 音频，通常和 `prompt_text` 一起使用 |
| `prompt_text` | 否 | string | `null` | `prompt_audio` 的逐字稿 |
| `voice_instruction` | 否 | string | `null` | 语音/风格指令，服务端会自动包装成半角括号 `(...)` 加到文本前 |
| `response_format` | 否 | string | `wav` | 当前只支持 `wav` |
| `cfg_value` | 否 | number | `2.0` | 语音生成引导强度 |
| `inference_timesteps` | 否 | integer | `10` | 推理步数 |
| `normalize` | 否 | boolean | VoxCPM2 默认 | 是否启用文本 normalize |
| `denoise` | 否 | boolean | VoxCPM2 默认 | 是否对 prompt/reference 音频做 denoise，取决于服务端是否加载 denoiser |
| `min_len` | 否 | integer | VoxCPM2 默认 | 最小生成长度控制 |
| `max_len` | 否 | integer | VoxCPM2 默认 | 最大生成长度控制 |
| `retry_badcase` | 否 | boolean | VoxCPM2 默认 | 是否启用 badcase retry |
| `retry_badcase_max_times` | 否 | integer | VoxCPM2 默认 | badcase retry 最大次数 |
| `retry_badcase_ratio_threshold` | 否 | number | VoxCPM2 默认 | badcase ratio 阈值 |

上传的 `reference_audio` 和 `prompt_audio` 会归档到服务端项目目录：

```text
/home/lby/GitHub/ServerFactory/runs/voxcpm2/<run_id>/inputs/
```

调用方不需要知道 VoxCPM2 模型路径，也不能把下游机器上的本地路径直接当参数传给服务端。跨机器调用时必须上传文件内容。

本地探索结果显示，VoxCPM2 的语音控制提示更适合使用半角 ASCII 括号，例如：

```text
(年轻女性，温柔，语速稍慢)目标文本
```

因此下游使用 `voice_instruction='年轻女性，温柔，语速稍慢'` 即可，服务端会自动加半角括号；不要手写全角中文括号 `（...）`。

### IndexTTS2 上传参考音频

IndexTTS2 的说话人参考音频是模型必需输入，但来源不是固定 `prompt_audio`。跨机器下游正式用法是上传 `prompt_audio` 文件内容；`prompt_wav` 只用于文件已经在服务端机器上的兼容场景。

| 项 | 值 |
|---|---|
| 方法 | POST |
| 路径 | `/v1/audio/speech/indextts2` |
| Content-Type | `multipart/form-data` |
| 返回类型 | `audio/wav` |

| 参数 | 必填 | 类型 | 默认值 | 说明 |
|---|---:|---|---|---|
| `model` | 是 | string | 无 | 固定传 `indextts2` |
| `input` | 是 | string | 无 | 要合成的文本 |
| `prompt_audio` | 二选一 | file | 无 | 参考说话人音频。下游上传文件内容，不传路径字符串 |
| `prompt_wav` | 二选一 | string | 无 | 服务端本机已存在的参考说话人音频路径。跨机器调用不要用 |
| `response_format` | 否 | string | `wav` | 当前只支持 `wav` |
| `emotion` | 否 | string | `null` | 8 个预设情绪之一：`happy`、`angry`、`sad`、`fear`、`disgust`、`melancholy`、`surprise`、`calm` |
| `emo_vector` | 否 | string | `null` | 8 个逗号分隔数字，例如 `0,0,0,0,0,0,0,0.9` |
| `emo_audio` | 否 | file | `null` | 上传情绪参考音频文件内容 |
| `emo_audio_prompt` | 否 | string | `null` | 服务端本机已存在的情绪参考音频路径 |
| `emo_alpha` | 否 | number | `0.55` | 情绪控制强度 |
| `delivery` | 否 | string | `null` | `normal`、`whisper`、`shout`、`scream`、`trembling`、`crying`、`urgent`、`exhausted`；配合 `emotion` 自动生成 `emo_text` |
| `intensity` | 否 | string | `null` | `low`、`medium`、`high`；配合 `emotion` 自动设置情绪强度 |
| `use_emo_text` | 否 | boolean | `false` | 是否启用情绪文本控制 |
| `emo_text` | 否 | string | `null` | 情绪文本，例如 `请开心地说。` |
| `use_random` | 否 | boolean | `false` | 启用 IndexTTS2 随机情绪采样 |
| `interval_silence` | 否 | integer | `200` | 多段文本之间的静音毫秒数 |
| `max_text_tokens_per_segment` | 否 | integer | `120` | 每段最大文本 token 数 |
| `top_p` / `top_k` / `temperature` / `num_beams` / `repetition_penalty` / `max_mel_tokens` | 否 | number/integer | 模型默认 | 透传给 IndexTTS2 的生成参数 |

上传的 `prompt_audio` 和 `emo_audio` 会归档到服务端项目目录：

```text
/home/lby/GitHub/ServerFactory/runs/indextts2/<run_id>/inputs/
```

### VoxCPM2 最小请求体

```json
{
  "model": "voxcpm2-tts",
  "input": "到！这是 ServerFactory 的本地语音合成测试。"
}
```

### VoxCPM2 带参数请求体

```json
{
  "model": "voxcpm2-tts",
  "input": "到！这是 ServerFactory 的本地语音合成测试。",
  "response_format": "wav",
  "cfg_value": 2.0,
  "inference_timesteps": 10
}
```

### VoxCPM2 参考音频请求

Client 示例：

```bash
python voxcpm2-tts.py \
  --base-url http://127.0.0.1:8866 \
  --text '到！这是参考音频克隆测试。' \
  --reference-audio speaker.wav \
  --voice-instruction '年轻女性，温柔，语速稍慢' \
  --cfg-value 2.0 \
  --inference-timesteps 10 \
  --output voxcpm2-clone.wav
```

curl 示例：

```bash
curl -X POST http://127.0.0.1:8866/v1/audio/speech/voxcpm2 \
  -H 'Authorization: Bearer serverfactory-token' \
  -F model=voxcpm2-tts \
  -F input='到！这是参考音频克隆测试。' \
  -F reference_audio=@speaker.wav \
  -F voice_instruction='年轻女性，温柔，语速稍慢' \
  -F cfg_value=2.0 \
  -F inference_timesteps=10 \
  --output voxcpm2-clone.wav
```

prompt audio 示例：

```bash
curl -X POST http://127.0.0.1:8866/v1/audio/speech/voxcpm2 \
  -H 'Authorization: Bearer serverfactory-token' \
  -F model=voxcpm2-tts \
  -F input='这是新的目标文本。' \
  -F prompt_audio=@prompt.wav \
  -F prompt_text='这是 prompt 音频里的原文。' \
  --output voxcpm2-prompt.wav
```

### IndexTTS2 legacy JSON

`/v1/audio/speech` 的 JSON `prompt_wav` 只做旧兼容，要求这个路径在服务端机器上可访问。跨机器下游不要用这个方式。

### 成功返回

成功时 HTTP 状态码为 `200`，响应体是 WAV 音频二进制内容。

调用方应把响应内容保存为：

```text
*.wav
```

### VoxCPM2 curl 示例

```bash
curl -X POST http://127.0.0.1:8866/v1/audio/speech \
  -H 'Authorization: Bearer serverfactory-token' \
  -H 'Content-Type: application/json' \
  -d '{"model":"voxcpm2-tts","input":"到！这是 ServerFactory 的本地语音合成测试。"}' \
  --output tts.wav
```

### IndexTTS2 curl 示例

上传参考音频：

```bash
curl -X POST http://127.0.0.1:8866/v1/audio/speech/indextts2 \
  -H 'Authorization: Bearer serverfactory-token' \
  -F model=indextts2 \
  -F input='到！这是 ServerFactory 的 IndexTTS2 语音合成测试。' \
  -F prompt_audio=@reference.wav \
  -F emotion=calm \
  --output indextts2.wav
```

旧兼容：如果参考音频文件本来就在服务端机器上，可以用 JSON 路径方式。跨机器下游不要用这一段：

```bash
curl -X POST http://127.0.0.1:8866/v1/audio/speech \
  -H 'Authorization: Bearer serverfactory-token' \
  -H 'Content-Type: application/json' \
  -d '{"model":"indextts2","input":"到！这是 ServerFactory 的 IndexTTS2 语音合成测试。","prompt_wav":"/path/to/reference.wav"}' \
  --output indextts2.wav
```

## 10. 图片分割 SAM3

### 基本信息

| 项 | 值 |
|---|---|
| 方法 | POST |
| 路径 | `/v1/images/segments` |
| Content-Type | `multipart/form-data` |
| 返回类型 | `application/json` |
| 当前模型 | `sam3-image` |

### 参数

| 参数 | 必填 | 类型 | 默认值 | 说明 |
|---|---:|---|---|---|
| `model` | 是 | string | 无 | 固定传 `sam3-image` |
| `file` | 是 | file | 无 | 要分割的图片，推荐 PNG 或 JPG |
| `prompt` | 是 | string | 无 | 文本目标，例如 `doctor`、`person on the right` |
| `confidence_threshold` | 否 | number | `0.35` | 置信度阈值，越高结果越少 |

### 成功返回示例

```json
{
  "model": "sam3-image",
  "prompt": "person on the right",
  "width": 1024,
  "height": 768,
  "count": 1,
  "segments": [
    {
      "index": 0,
      "score": 0.875,
      "box": [120.0, 30.0, 420.0, 730.0],
      "mask_png_base64": "..."
    }
  ]
}
```

`mask_png_base64` 是单通道 PNG 的 base64 字符串。直接使用 client 时会自动保存为 `mask_00.png`、`mask_01.png`。

### curl 示例

```bash
curl -X POST http://127.0.0.1:8866/v1/images/segments \
  -H 'Authorization: Bearer serverfactory-token' \
  -F model=sam3-image \
  -F prompt='person on the right' \
  -F file=@input.png
```

## 11. 图片生成 ZImage

### 基本信息

| 项 | 值 |
|---|---|
| 方法 | POST |
| 路径 | `/v1/images/generations` |
| Content-Type | `application/x-www-form-urlencoded` 或 `multipart/form-data` |
| 返回类型 | `application/json` |
| 当前模型 | `zimage-t2i` |

### 参数

| 参数 | 必填 | 类型 | 默认值 | 说明 |
|---|---:|---|---|---|
| `model` | 是 | string | 无 | 固定传 `zimage-t2i` |
| `prompt` | 是 | string | 无 | 最终送入 ZImage 的完整 prompt |
| `negative_prompt` | 否 | string | `""` | 负向 prompt |
| `width` | 否 | integer | `1280` | 输出宽度 |
| `height` | 否 | integer | `720` | 输出高度 |
| `seed` | 否 | integer | 随机 | 生成 seed |
| `steps` | 否 | integer | `8` | 采样步数 |
| `cfg` | 否 | number | `1.0` | CFG 值 |
| `denoise` | 否 | number | `1.0` | 去噪强度 |
| `batch_size` | 否 | integer | `1` | 批量数量 |
| `filename_prefix` | 否 | string | `serverfactory/zimage` | ComfyUI 输出文件前缀 |
| `return_files` | 否 | boolean | `true` | 是否把图片 base64 放进响应 |
| `timeout` | 否 | number | 服务端配置 | 单次生成等待超时秒数 |

### Client 示例

```bash
python zimage-t2i.py \
  --base-url http://127.0.0.1:8866 \
  --prompt 'YOUR CONTEXT: You are a Japanese anime background artist. YOUR DRAWING: A quiet mountain shrine at dusk, no people are present.' \
  --width 768 \
  --height 432 \
  --seed 20260515 \
  --output-dir zimage-outputs
```

### curl 示例

```bash
curl -X POST http://127.0.0.1:8866/v1/images/generations \
  -H 'Authorization: Bearer serverfactory-token' \
  -F model=zimage-t2i \
  -F prompt='YOUR CONTEXT: You are a Japanese anime background artist. YOUR DRAWING: A quiet mountain shrine at dusk, no people are present.' \
  -F width=768 \
  -F height=432 \
  -F seed=20260515
```

### 成功返回示例

```json
{
  "model": "zimage-t2i",
  "prompt_id": "prompt-1",
  "status": {
    "status_str": "success"
  },
  "parameters": {
    "prompt": "...",
    "negative_prompt": "",
    "width": 768,
    "height": 432,
    "seed": 20260515,
    "steps": 8,
    "cfg": 1.0,
    "denoise": 1.0,
    "batch_size": 1,
    "filename_prefix": "serverfactory/zimage"
  },
  "outputs": [
    {
      "node_id": "22",
      "kind": "images",
      "filename": "zimage_00001_.png",
      "subfolder": "serverfactory\\zimage",
      "type": "output",
      "size_bytes": 123456,
      "content_base64": "..."
    }
  ]
}
```

直接使用 client 时，`content_base64` 会自动保存成 PNG，完整响应会保存到 `run_manifest.json`。

## 12. 图片编辑 / 图生图 ZImage

### 基本信息

| 项 | 值 |
|---|---|
| 方法 | POST |
| 路径 | `/v1/images/edits` |
| Content-Type | `multipart/form-data` |
| 返回类型 | `application/json` |
| 当前模型 | `zimage-i2i` |

### 传图方式

下游必须上传图片文件内容，不要把本机路径字符串传给服务端。

正确方式：

```bash
-F image=@input.png
```

错误方式：

```bash
-F image_path=/home/user/input.png
```

原因是下游机器的路径通常不是服务端路径。ServerFactory 收到图片 bytes 后，会把它暂存到服务端 ComfyUI input 目录：

```text
/mnt/d/StableDiffusion/ComfyUI_windows_portable_nvidia/ComfyUI/input/serverfactory/zimage-i2i/<uuid>.png
```

workflow 内部 `LoadImage.image` 使用 ComfyUI 可读的相对路径：

```text
serverfactory/zimage-i2i/<uuid>.png
```

任务成功结束后，ServerFactory 会清理这张暂存输入图。任务超时或异常时可能保留，方便排查。

### 参数

| 参数 | 必填 | 类型 | 默认值 | 说明 |
|---|---:|---|---|---|
| `model` | 是 | string | 无 | 固定传 `zimage-i2i` |
| `image` | 是 | file | 无 | 上传的原图文件，使用 multipart 文件字段 |
| `prompt` | 是 | string | 无 | 图生图编辑指令 |
| `negative_prompt` | 否 | string | `""` | 负向 prompt |
| `seed` | 否 | integer | 随机 | 生成 seed |
| `steps` | 否 | integer | `8` | 采样步数 |
| `cfg` | 否 | number | `1.0` | CFG 值 |
| `denoise` | 否 | number | `0.45` | 图生图改动强度；越高越容易偏离原图 |
| `filename_prefix` | 否 | string | `serverfactory/zimage-i2i` | ComfyUI 输出文件前缀 |
| `return_files` | 否 | boolean | `true` | 是否把图片 base64 放进响应 |
| `timeout` | 否 | number | 服务端配置 | 单次任务等待超时秒数 |

### Client 示例

```bash
python zimage-i2i.py \
  --base-url http://127.0.0.1:8866 \
  --image input.png \
  --prompt '保持原图构图，改成夜晚雨景，动漫风格' \
  --denoise 0.45 \
  --seed 20260516 \
  --output-dir zimage-i2i-outputs
```

只想看任务元数据、不把 PNG 放进 HTTP 响应：

```bash
python zimage-i2i.py \
  --base-url http://127.0.0.1:8866 \
  --image input.png \
  --prompt '保持原图构图，改成夜晚雨景，动漫风格' \
  --output-dir zimage-i2i-outputs \
  --no-return-files
```

### curl 示例

```bash
curl -X POST http://127.0.0.1:8866/v1/images/edits \
  -H 'Authorization: Bearer serverfactory-token' \
  -F model=zimage-i2i \
  -F image=@input.png \
  -F prompt='保持原图构图，改成夜晚雨景，动漫风格' \
  -F denoise=0.45 \
  -F seed=20260516
```

### 成功返回示例

```json
{
  "model": "zimage-i2i",
  "prompt_id": "prompt-1",
  "status": {
    "status_str": "success"
  },
  "parameters": {
    "prompt": "...",
    "negative_prompt": "",
    "seed": 20260516,
    "steps": 8,
    "cfg": 1.0,
    "denoise": 0.45,
    "filename_prefix": "serverfactory/zimage-i2i",
    "staged_input": "serverfactory/zimage-i2i/<uuid>.png"
  },
  "outputs": [
    {
      "node_id": "22",
      "kind": "images",
      "filename": "zimage_i2i_00001_.png",
      "subfolder": "serverfactory\\zimage-i2i",
      "type": "output",
      "size_bytes": 123456,
      "content_base64": "..."
    }
  ]
}
```

直接使用 client 时，`content_base64` 会自动保存成 PNG，完整响应会保存到 `run_manifest.json`。

## 13. 图片编辑 FLUX.2 Klein

### 基本信息

| 项 | 值 |
|---|---|
| 方法 | POST |
| 路径 | `/v1/images/edits` |
| Content-Type | `multipart/form-data` |
| 返回类型 | `application/json` |
| 当前模型 | `flux2-klein` |

### 传图方式

下游上传图片文件内容，不传路径字符串：

```bash
-F image=@input.png
```

ServerFactory 会把上传图片暂存到 ComfyUI input 目录：

```text
/mnt/d/StableDiffusion/ComfyUI_windows_portable_nvidia/ComfyUI/input/serverfactory/flux2-klein/<uuid>.png
```

workflow 内部 `LoadImage.image` 使用 ComfyUI 可读的相对路径：

```text
serverfactory/flux2-klein/<uuid>.png
```

任务结束后会清理暂存输入图。

### 参数

| 参数 | 必填 | 类型 | 默认值 | 说明 |
|---|---:|---|---|---|
| `model` | 是 | string | 无 | 固定传 `flux2-klein` |
| `image` | 是 | file | 无 | 上传的原图文件，使用 multipart 文件字段 |
| `prompt` | 是 | string | 无 | 图像编辑指令 |
| `negative_prompt` | 否 | string | `""` | 负向 prompt |
| `seed` | 否 | integer | 随机 | 生成 seed |
| `steps` | 否 | integer | `4` | FLUX.2 Klein 采样步数 |
| `cfg` | 否 | number | `1.0` | CFG 值 |
| `megapixels` | 否 | number | `1.0` | 输入图缩放后的总像素目标，保持原图比例 |
| `batch_size` | 否 | integer | `1` | 一次输出张数 |
| `filename_prefix` | 否 | string | `serverfactory/flux2-klein` | ComfyUI 输出文件前缀 |
| `return_files` | 否 | boolean | `true` | 是否把图片 base64 放进响应 |
| `timeout` | 否 | number | 服务端配置 | 单次任务等待超时秒数 |

`flux2-klein` 不使用 `denoise`；如果需要控制改动幅度，优先调 prompt、`cfg`、`steps` 和输入图质量。

### Client 示例

```bash
python flux2-klein.py \
  --base-url http://127.0.0.1:8866 \
  --image input.png \
  --prompt '保持主体和姿势，把背景改成夜晚雨景动漫风格' \
  --megapixels 1.0 \
  --seed 20260517 \
  --output-dir flux2-klein-outputs
```

### curl 示例

```bash
curl -X POST http://127.0.0.1:8866/v1/images/edits \
  -H 'Authorization: Bearer serverfactory-token' \
  -F model=flux2-klein \
  -F image=@input.png \
  -F prompt='保持主体和姿势，把背景改成夜晚雨景动漫风格' \
  -F megapixels=1.0 \
  -F seed=20260517
```

直接使用 client 时，`content_base64` 会自动保存成 PNG，完整响应会保存到 `run_manifest.json`。

## 14. 视频生成 LTX2.3

### 基本信息

| 项 | 值 |
|---|---|
| 方法 | POST |
| 路径 | `/v1/videos/generations` |
| Content-Type | `application/x-www-form-urlencoded` 或 `multipart/form-data` |
| 返回类型 | `application/json` |
| 当前模型 | `ltx23-video` |

### 参数

| 参数 | 必填 | 类型 | 默认值 | 说明 |
|---|---:|---|---|---|
| `model` | 是 | string | 无 | 固定传 `ltx23-video` |
| `positive_prompt` | 是 | string | 无 | 最终送入 LTX2.3 的正向 prompt |
| `negative_prompt` | 否 | string | `blurry, low resolution, watermark` | 负向 prompt |
| `seconds` | 否 | integer | `3` | 视频时长秒数；未传 `frames` 时用它计算帧数 |
| `frames` | 否 | integer | 根据 `seconds` 和 `fps` 计算 | 精确帧数，LTX 要求 `8n+1`，例如 `89` |
| `fps` | 否 | number | `30` | 视频帧率 |
| `width` | 否 | integer | `1280` | 输出宽度 |
| `height` | 否 | integer | `720` | 输出高度 |
| `seed` | 否 | integer | 随机 | 生成 seed |
| `steps` | 否 | integer | `8` | 采样步数 |
| `images` | 否 | file[] | 无 | 可重复的 multipart 文件字段，最多 5 张；不传则是文生视频 |
| `image_frames` | 否 | string | 自动分布到视频首尾 | 逗号分隔的帧序号，数量必须和 `images` 一致，例如 `0,88` |
| `image_strengths` | 否 | string | `0.8` | 逗号分隔的图片控制强度，数量必须和 `images` 一致，例如 `1.0,0.75` |
| `filename_prefix` | 否 | string | `serverfactory/ltx23` | ComfyUI 输出文件前缀 |
| `return_files` | 否 | boolean | `true` | 是否把视频 base64 放进响应 |
| `timeout` | 否 | number | 服务端配置 | 单次生成等待超时秒数 |

`images` 是上传图片字节，不是传本机路径。ServerFactory 会把图片暂存到 ComfyUI input 目录，然后把相对路径写进 LTX2.3 workflow。`image_frames` 的合法范围是 `0` 到 `frames - 1`；例如 `frames=89` 时，末帧序号是 `88`。

### Client 示例

```bash
python ltx23-video.py \
  --base-url http://127.0.0.1:8866 \
  --prompt 'A cinematic camera move through a quiet mountain shrine at dusk.' \
  --seconds 3 \
  --fps 30 \
  --width 960 \
  --height 544 \
  --seed 20260515 \
  --output-dir ltx23-outputs
```

图生视频/关键帧控制：

```bash
python ltx23-video.py \
  --base-url http://127.0.0.1:8866 \
  --prompt 'A cinematic camera move from the first image toward the second image.' \
  --image start.png \
  --image end.png \
  --image-frames 0,88 \
  --image-strengths 1.0,0.75 \
  --frames 89 \
  --fps 30 \
  --width 960 \
  --height 544 \
  --output-dir ltx23-i2v-outputs
```

只想看任务元数据、不把 MP4 放进 HTTP 响应：

```bash
python ltx23-video.py \
  --base-url http://127.0.0.1:8866 \
  --prompt 'A cinematic camera move through a quiet mountain shrine at dusk.' \
  --seconds 3 \
  --fps 30 \
  --output-dir ltx23-outputs \
  --no-return-files
```

### curl 示例

```bash
curl -X POST http://127.0.0.1:8866/v1/videos/generations \
  -H 'Authorization: Bearer serverfactory-token' \
  -F model=ltx23-video \
  -F positive_prompt='A cinematic camera move through a quiet mountain shrine at dusk.' \
  -F seconds=3 \
  -F fps=30 \
  -F width=960 \
  -F height=544 \
  -F seed=20260515
```

图生视频 curl：

```bash
curl -X POST http://127.0.0.1:8866/v1/videos/generations \
  -H 'Authorization: Bearer serverfactory-token' \
  -F model=ltx23-video \
  -F positive_prompt='A cinematic camera move from the first image toward the second image.' \
  -F images=@start.png \
  -F images=@end.png \
  -F image_frames=0,88 \
  -F image_strengths=1.0,0.75 \
  -F frames=89 \
  -F fps=30
```

### 成功返回示例

```json
{
  "model": "ltx23-video",
  "prompt_id": "prompt-1",
  "status": {
    "status_str": "success"
  },
  "parameters": {
    "positive_prompt": "...",
    "negative_prompt": "blurry, low resolution, watermark",
    "frames": 89,
    "fps": 30.0,
    "width": 960,
    "height": 544,
    "seed": 20260515,
    "steps": 8,
    "filename_prefix": "serverfactory/ltx23",
    "images": [
      {
        "path": "serverfactory/ltx23/<uuid>.png",
        "frame": 0,
        "strength": 1.0
      }
    ]
  },
  "outputs": [
    {
      "node_id": "161",
      "kind": "gifs",
      "filename": "ltx23_00001.mp4",
      "subfolder": "serverfactory\\ltx23",
      "type": "output",
      "size_bytes": 1234567,
      "content_base64": "..."
    }
  ]
}
```

直接使用 client 时，`content_base64` 会自动保存成 MP4，完整响应会保存到 `run_manifest.json`。

## 15. Blender Python 脚本

### 基本信息

| 项 | 值 |
|---|---|
| 方法 | POST |
| 路径 | `/v1/blender/scripts` |
| Content-Type | `multipart/form-data` |
| 返回类型 | `application/json` |
| 当前模型 | `blender-python` |

### 输入方式

下游上传 Blender Python 脚本文件和可选素材文件，不传服务端路径：

```bash
-F script=@scene.py
-F assets=@texture.png
-F assets=@character.obj
-F params='{"camera":"front","resolution":[1920,1080]}'
```

ServerFactory 会为每次请求创建独立运行目录：

```text
/home/lby/GitHub/ServerFactory/runs/blender/<run_id>/
  script/      上传的 Blender Python 脚本
  inputs/      上传素材和 params.json
  outputs/     Blender 脚本应该写出的文件
  logs/        stdout.txt 和 stderr.txt
  manifest.json
```

运行 Blender 时会传命令行参数：

```text
-- --input-dir <inputs> --output-dir <outputs> --params-file <inputs/params.json>
```

并注入环境变量：

```text
SERVERFACTORY_RUN_DIR
SERVERFACTORY_INPUT_DIR
SERVERFACTORY_OUTPUT_DIR
SERVERFACTORY_PARAMS_JSON
```

脚本需要把所有希望返回给下游的文件写到 `SERVERFACTORY_OUTPUT_DIR`。API 会扫描这个目录，把文件信息放进 `outputs`；`return_files=true` 时同时返回 `content_base64`。

### 参数

| 参数 | 必填 | 类型 | 默认值 | 说明 |
|---|---:|---|---|---|
| `model` | 是 | string | 无 | 固定传 `blender-python` |
| `script` | 是 | file | 无 | 上传的 Blender Python 脚本 |
| `assets` | 否 | file[] | 无 | 可重复上传素材文件，脚本从 input dir 读取 |
| `params` | 否 | JSON object string | `{}` | 任务参数；服务端写入 `inputs/params.json` 并注入环境变量 |
| `return_files` | 否 | boolean | `true` | 是否把输出文件 base64 放进响应 |
| `timeout` | 否 | number | `7200` | 单次 Blender 子进程超时秒数 |

### Client 示例

```bash
python blender-python.py \
  --base-url http://127.0.0.1:8866 \
  --script scene.py \
  --asset texture.png \
  --params '{"camera":"front","resolution":[1920,1080]}' \
  --output-dir blender-outputs
```

### curl 示例

```bash
curl -X POST http://127.0.0.1:8866/v1/blender/scripts \
  -H 'Authorization: Bearer serverfactory-token' \
  -F model=blender-python \
  -F script=@scene.py \
  -F assets=@texture.png \
  -F params='{"camera":"front","resolution":[1920,1080]}' \
  -F return_files=true
```

### Blender 脚本最小写法

```python
import json
import os
from pathlib import Path

output_dir = Path(os.environ["SERVERFACTORY_OUTPUT_DIR"])
params = json.loads(os.environ.get("SERVERFACTORY_PARAMS_JSON") or "{}")

output_dir.mkdir(parents=True, exist_ok=True)
(output_dir / "result.json").write_text(
    json.dumps({"ok": True, "params": params}, ensure_ascii=False, indent=2),
    encoding="utf-8",
)
```

### 成功返回示例

```json
{
  "model": "blender-python",
  "run_id": "20260521_153012_ab12cd34",
  "status": "success",
  "exit_code": 0,
  "duration_seconds": 42.7,
  "run_dir": "/home/lby/GitHub/ServerFactory/runs/blender/20260521_153012_ab12cd34",
  "parameters": {
    "camera": "front",
    "resolution": [1920, 1080]
  },
  "outputs": [
    {
      "filename": "render.png",
      "relative_path": "render.png",
      "size_bytes": 123456,
      "server_path": "/home/lby/GitHub/ServerFactory/runs/blender/20260521_153012_ab12cd34/outputs/render.png",
      "content_base64": "..."
    }
  ],
  "stdout_tail": "...",
  "stderr_tail": ""
}
```

`server_path` 和 `run_dir` 只用于服务端排查。下游正式拿结果看 `outputs[].content_base64`；直接使用 client 时会自动解码保存到 `--output-dir`，完整响应保存为 `run_manifest.json`。

## 16. ComfyUI Workflow

### 基本信息

| 项 | 值 |
|---|---|
| 方法 | POST |
| 路径 | `/v1/comfyui/workflows` |
| Content-Type | `multipart/form-data` |
| 返回类型 | `application/json` |
| 当前模型 | `comfyui-workflow` |

### 参数

| 参数 | 必填 | 类型 | 默认值 | 说明 |
|---|---:|---|---|---|
| `model` | 是 | string | 无 | 固定传 `comfyui-workflow` |
| `workflow` | 是 | file | 无 | ComfyUI API workflow JSON，不是 UI graph JSON |
| `workflow_base_dir` | 否 | string | `null` | 相对 `LoadImage`、`LoadAudio` 输入的服务端基准目录 |
| `return_files` | 否 | boolean | `true` | 是否把输出文件以 base64 放进响应 |
| `timeout` | 否 | number | 服务端配置 | 单次 workflow 等待超时秒数 |

`workflow` 可以是 ComfyUI API prompt 对象，也可以是包含 `prompt` 字段的 wrapper。服务端会把 `LoadImage` 和 `LoadAudio` 中的外部路径复制到 ComfyUI `input` 目录，再提交给 ComfyUI。

### Client 示例

```bash
python comfyui-workflow.py \
  --base-url http://127.0.0.1:8866 \
  --workflow workflow_api.json \
  --output-dir comfyui-outputs
```

只要看元数据、不把文件塞进 HTTP 响应：

```bash
python comfyui-workflow.py \
  --base-url http://127.0.0.1:8866 \
  --workflow workflow_api.json \
  --output-dir comfyui-outputs \
  --no-return-files
```

### curl 示例

```bash
curl -X POST http://127.0.0.1:8866/v1/comfyui/workflows \
  -H 'Authorization: Bearer serverfactory-token' \
  -F model=comfyui-workflow \
  -F return_files=true \
  -F workflow=@workflow_api.json
```

### 成功返回示例

```json
{
  "model": "comfyui-workflow",
  "prompt_id": "prompt-1",
  "status": {
    "status_str": "success"
  },
  "staged_inputs": [
    {
      "node_id": "12",
      "field": "image",
      "source": "/path/to/input.png",
      "staged": "input.png"
    }
  ],
  "outputs": [
    {
      "node_id": "22",
      "kind": "images",
      "filename": "ComfyUI_00001_.png",
      "subfolder": "",
      "type": "output",
      "size_bytes": 123456,
      "content_base64": "..."
    }
  ]
}
```

直接使用 client 时，`content_base64` 会自动保存成输出文件，完整响应会保存到 `run_manifest.json`。

## 17. 语音转文字 ASR

### 基本信息

| 项 | 值 |
|---|---|
| 方法 | POST |
| 路径 | `/v1/audio/transcriptions` |
| Content-Type | `multipart/form-data` |
| 返回类型 | `application/json` |
| 当前模型 | `faster-whisper-large-v3` |

### 参数

| 参数 | 必填 | 类型 | 默认值 | 说明 |
|---|---:|---|---|---|
| `model` | 是 | string | 无 | 固定传 `faster-whisper-large-v3` |
| `file` | 是 | file | 无 | 要识别的音频文件，推荐 WAV |
| `language` | 否 | string | `zh` | 识别语言，例如 `zh`、`en`、`ja` |
| `beam_size` | 否 | integer | `5` | 搜索宽度，越高通常越慢 |

### 最小表单参数

```text
model = faster-whisper-large-v3
file = 你的音频文件
```

### 带参数表单

```text
model = faster-whisper-large-v3
file = 你的音频文件
language = zh
beam_size = 5
```

### 成功返回示例

```json
{
  "text": "到！这是 ServerFactory 的本地语音合成测试。",
  "language": "zh",
  "language_probability": 1.0,
  "duration": 4.96,
  "duration_after_vad": 4.784,
  "segments": [
    {
      "id": 1,
      "start": 0.0,
      "end": 4.3,
      "text": "到！这是 ServerFactory 的本地语音合成测试。"
    }
  ]
}
```

### curl 示例

```bash
curl -X POST http://127.0.0.1:8866/v1/audio/transcriptions \
  -H 'Authorization: Bearer serverfactory-token' \
  -F model=faster-whisper-large-v3 \
  -F language=zh \
  -F file=@sample.wav
```

### 返回字段说明

| 字段 | 类型 | 说明 |
|---|---|---|
| `text` | string | 完整识别文本 |
| `language` | string | 模型判断或使用的语言 |
| `language_probability` | number | 语言置信度 |
| `duration` | number | 原始音频时长，单位秒 |
| `duration_after_vad` | number/null | VAD 处理后的有效语音时长，单位秒 |
| `segments` | array | 分段识别结果 |

`segments` 中每一项：

| 字段 | 类型 | 说明 |
|---|---|---|
| `id` | integer | 分段序号 |
| `start` | number | 开始时间，单位秒 |
| `end` | number | 结束时间，单位秒 |
| `text` | string | 该分段文本 |

## 18. 模型健康检查

请求：

```text
GET /v1/models/voxcpm2-tts/health
GET /v1/models/indextts2/health
GET /v1/models/sam3-image/health
GET /v1/models/zimage-t2i/health
GET /v1/models/zimage-i2i/health
GET /v1/models/flux2-klein/health
GET /v1/models/ltx23-video/health
GET /v1/models/blender-python/health
GET /v1/models/comfyui-workflow/health
GET /v1/models/faster-whisper-large-v3/health
```

成功返回示例：

```json
{
  "model": "voxcpm2-tts",
  "health": {
    "ok": true,
    "path_exists": true,
    "loaded": false
  }
}
```

字段说明：

| 字段 | 说明 |
|---|---|
| `ok` | 模型目录是否可用 |
| `path_exists` | 服务端模型路径是否存在 |
| `loaded` | 模型是否已经加载 |

## 19. 模型加载和卸载

### 加载单个模型

请求：

```bash
curl -X POST http://127.0.0.1:8866/v1/models/voxcpm2-tts/load \
  -H 'Authorization: Bearer serverfactory-token'
```

成功返回示例：

```json
{
  "model": "voxcpm2-tts",
  "load": {
    "ok": true,
    "backend": "voxcpm",
    "action": "load",
    "loaded_before": false,
    "loaded_after": true,
    "load_scope": "model"
  }
}
```

所有已注册模型都有 `/v1/models/{model}/load`。下游只需要看返回里的 `loaded_after` 和 `load_scope`：

| 模型 | `load_scope` | 行为 |
|---|---|---|
| `voxcpm2-tts` | `model` | 在 ServerFactory 进程里加载 VoxCPM2，后续 TTS 复用 |
| `faster-whisper-large-v3` | `model` | 在 ServerFactory 进程里加载 faster-whisper，后续 ASR 复用 |
| `sam3-image` | `model` | 在 ServerFactory 进程里加载 SAM3 processor/model，后续分割复用 |
| `indextts2` | `worker` | 启动常驻 worker，并在 `indextts` conda 环境里加载模型 |
| `zimage-t2i` | `comfyui_backend` | 验证 ZImage workflow，启动或检查固定 ComfyUI 后端；ZImage 权重由 ComfyUI 在生图 workflow 执行时加载 |
| `zimage-i2i` | `comfyui_backend` | 验证 ZImage i2i workflow，启动或检查固定 ComfyUI 后端；ZImage 权重由 ComfyUI 在图生图 workflow 执行时加载 |
| `flux2-klein` | `comfyui_backend` | 验证 FLUX.2 Klein 4B edit workflow，启动或检查固定 ComfyUI 后端；权重由 ComfyUI 在图片编辑 workflow 执行时加载 |
| `ltx23-video` | `comfyui_backend` | 验证 LTX2.3 workflow，启动或检查固定 ComfyUI 后端；权重由 ComfyUI 在视频 workflow 执行时加载 |
| `blender-python` | `runtime_check` | 检查 Windows Blender 可执行文件是否存在；Blender 每次任务独立启动，跑完退出 |
| `comfyui-workflow` | `comfyui_backend` | 启动或检查固定 ComfyUI 后端；具体权重由上传的 workflow 决定 |

如果不提前调用 `/load`，第一次真实任务仍会 lazy load；只是第一次请求会更慢。ComfyUI 系列会先请求 `/system_stats`，如果固定 `8188` 后端未在线，并且启用了默认 Windows bridge，就调用 `start_windows_comfyui.ps1` 启动 ComfyUI，然后等待后端 ready 再提交 workflow。

`indextts2` 默认 `worker` 模式的返回会额外包含 `runtime` 和 `worker_pid`：

```json
{
  "model": "indextts2",
  "load": {
    "ok": true,
    "backend": "indextts2",
    "action": "load",
    "loaded_before": false,
    "loaded_after": true,
    "runtime": "worker",
    "load_scope": "worker",
    "worker_pid": 1234
  }
}
```

### 卸载单个模型

请求：

```bash
curl -X POST http://127.0.0.1:8866/v1/models/zimage-t2i/unload \
  -H 'Authorization: Bearer serverfactory-token'
```

成功返回示例：

```json
{
  "model": "zimage-t2i",
  "unload": {
    "ok": true,
    "backend": "comfyui",
    "action": "free_memory",
    "loaded_before": true,
    "loaded_after": false
  }
}
```

### 卸载全部模型

请求：

```bash
curl -X POST http://127.0.0.1:8866/v1/models/unload \
  -H 'Authorization: Bearer serverfactory-token'
```

成功返回示例：

```json
{
  "object": "list",
  "data": [
    {
      "model": "zimage-t2i",
      "unload": {
        "ok": true
      }
    }
  ]
}
```

### 卸载语义

本地常驻模型会释放 ServerFactory 进程里的 Python 引用，并尝试清理 CUDA cache：

```text
voxcpm2-tts
faster-whisper-large-v3
sam3-image
indextts2 in_process
```

`indextts2` 默认是 `worker` 模式，卸载会关闭常驻 worker。旧的 `subprocess` 模式仍可在配置中启用，但它没有常驻模型，卸载返回 `noop`。

ComfyUI-backed 模型会调用固定 ComfyUI `8188` 的 `/free`：

```text
zimage-t2i
zimage-i2i
flux2-klein
ltx23-video
comfyui-workflow
```

因为当前只有一个固定 ComfyUI server，卸载任意 ComfyUI-backed 模型都会释放整个 ComfyUI 模型缓存。这是预期行为，避免多个 ComfyUI 模型同时占显存。

## 20. 错误返回格式

错误统一返回 JSON：

```json
{
  "error": {
    "type": "unknown_model",
    "message": "Unknown model: missing"
  }
}
```

常见状态码：

| 状态码 | 类型 | 说明 |
|---:|---|---|
| 400 | `unsupported_model` / `wrong_modality` | 参数或模型用途不对 |
| 400 | `invalid_workflow` / `missing_workflow_input` | ComfyUI workflow JSON 无效，或输入文件路径不存在 |
| 400 | `invalid_video_request` | LTX2.3 参数无效，例如 `frames` 不是 `8n+1` |
| 400 | `invalid_blender_request` | Blender 参数无效，例如 `params` 不是 JSON object |
| 400 | `invalid_voxcpm2_request` | VoxCPM2 专用 TTS 请求参数无效 |
| 400 | `invalid_indextts2_request` | IndexTTS2 专用 TTS 请求参数无效 |
| 401 | `unauthorized` | 缺少 token 或 token 错误 |
| 404 | `unknown_model` | 模型 ID 不存在 |
| 422 | `validation_error` | 必填参数缺失、类型错误，或把 multipart 文件上传发到了 JSON-only 接口 |
| 504 | `workflow_timeout` | ComfyUI workflow 超时 |
| 504 | `video_generation_timeout` | 视频生成超时 |
| 504 | `blender_script_timeout` | Blender 脚本执行超时 |
| 500 | internal error | 推理过程出现未预期错误 |

## 21. 调用建议

- 第一次调用某个模型会加载模型，耗时明显更长；后续同模型请求会复用已加载模型。
- TTS 返回的是音频二进制，不是 JSON。
- VoxCPM2 只传文本时用 `/v1/audio/speech`；需要参考音频、prompt 音频或完整控制参数时用 `/v1/audio/speech/voxcpm2`。
- VoxCPM2 的上传音频会归档在 `/home/lby/GitHub/ServerFactory/runs/voxcpm2/<run_id>/inputs/`，方便追溯。
- IndexTTS2 推荐用 `/v1/audio/speech/indextts2` 上传参考音频；旧的 JSON `prompt_wav` 只适合传服务端已有路径。
- IndexTTS2 的上传音频会归档在 `/home/lby/GitHub/ServerFactory/runs/indextts2/<run_id>/inputs/`，方便追溯。
- SAM3 返回的是 JSON，mask 在 `mask_png_base64` 字段里；直接用 client 会自动写成 PNG 文件。
- ZImage 返回的是 JSON，图片在 `content_base64` 字段里；直接用 client 会自动写成 PNG 文件。
- FLUX.2 Klein 返回的是 JSON，图片在 `content_base64` 字段里；直接用 client 会自动写成 PNG 文件。
- LTX2.3 返回的是 JSON，视频在 `content_base64` 字段里；直接用 client 会自动写成 MP4 文件。
- Blender Python 返回的是 JSON，输出文件在 `content_base64` 字段里；服务端同时在 `/home/lby/GitHub/ServerFactory/runs/blender/<run_id>/` 保留脚本、输入、输出、日志和 manifest。
- ComfyUI workflow 可能耗时很长；下游 `--request-timeout` 应设置到覆盖完整生成时长。
- 显存紧张时，生成结束后可以调用 `/v1/models/zimage-t2i/unload`、`/v1/models/zimage-i2i/unload`、`/v1/models/flux2-klein/unload`、`/v1/models/ltx23-video/unload` 或 `/v1/models/unload`。
- ASR 上传文件建议优先使用 WAV；其他格式是否可用取决于服务端音频解码环境。
- 长文本 TTS 和长音频 ASR 都可能耗时较长，下游请求超时时间建议设置到数分钟级。
- 当前每个模型 provider 内部串行执行请求，适合先保证稳定性；高并发场景后续再加队列或 worker。
