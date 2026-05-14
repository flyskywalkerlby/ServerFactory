# ServerFactory 下游调用说明

本文面向调用方。调用方不需要了解 ServerFactory 内部代码，也不需要知道模型文件路径；只需要知道服务地址、鉴权方式、接口地址和参数。

## 1. 运行环境

服务端启动环境使用 `vllm16`：

```bash
conda activate vllm16
cd /home/lby/GitHub/ServerFactory
uvicorn serverfactory.main:app --host 127.0.0.1 --port 8000
```

也可以不激活 shell，直接用：

```bash
conda run -n vllm16 python -m serverfactory.main
```

当前模型运行环境：

| 模型 | 服务端运行方式 | 说明 |
|---|---|---|
| `voxcpm2-tts` | `vllm16` 主进程 | 本地 TTS |
| `faster-whisper-large-v3` | `vllm16` 主进程 | 本地 ASR |
| `sam3-image` | `vllm16` 主进程 | 本地图片分割 |
| `indextts2` | 服务端自动调用 `conda run -n indextts` | 依赖和主进程隔离，下游不用关心 |

下游 client 不需要安装模型环境，也不需要 `vllm16`。只要能访问 ServerFactory 的 HTTP 地址，并能运行普通 Python 脚本即可。

## 2. 服务地址

默认本机地址：

```text
http://127.0.0.1:8000
```

通过 SSH 隧道访问时，下游机器仍然使用：

```text
http://127.0.0.1:8000
```

如果服务端已绑定局域网地址，则使用：

```text
http://服务端IP:8000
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
  http://127.0.0.1:8000/v1/models
```

## 4. 直接可用 Client

Client 按模型拆分，一个模型一个文件。当前可直接复制使用的 client 是：

```text
clients/voxcpm2-tts.py
clients/indextts2.py
clients/sam3-image.py
```

VoxCPM2 直接传文本：

```bash
python voxcpm2-tts.py \
  --base-url http://127.0.0.1:8000 \
  --text '到！这是语音合成测试。' \
  --output tts.wav
```

如果服务在其他机器上，把 `base_url` 改成服务端 IP：

```bash
python voxcpm2-tts.py \
  --base-url http://192.168.1.10:8000 \
  --text '到！这是语音合成测试。' \
  --output tts.wav
```

默认 token 已写在 client 内部，一般不需要传。需要覆盖时再加：

```bash
--token serverfactory-token
```

IndexTTS2 需要额外传一个参考音频路径 `prompt_wav`。这个路径是服务端机器能访问到的路径：

```bash
python indextts2.py \
  --base-url http://127.0.0.1:8000 \
  --text '到！这是 IndexTTS2 语音合成测试。' \
  --prompt-wav /path/to/reference.wav \
  --output indextts2.wav
```

SAM3 传图片和文本 prompt，返回 mask PNG：

```bash
python sam3-image.py \
  --base-url http://127.0.0.1:8000 \
  --image input.png \
  --prompt 'person on the right' \
  --output-dir sam3-masks
```

## 5. 接口总览

| 用途 | 方法 | 路径 | 说明 |
|---|---:|---|---|
| 服务健康检查 | GET | `/health` | 判断 API 服务是否在线 |
| 模型列表 | GET | `/v1/models` | 查看当前可用模型 |
| 单模型健康检查 | GET | `/v1/models/{model}/health` | 查看指定模型路径和加载状态 |
| 文本转语音 | POST | `/v1/audio/speech` | 输入文本，返回 WAV 音频 |
| 语音转文字 | POST | `/v1/audio/transcriptions` | 上传音频文件，返回识别文本和分段 |
| 图片分割 | POST | `/v1/images/segments` | 上传图片和文本 prompt，返回 box、score、mask |

## 6. 健康检查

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

## 7. 查看模型列表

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
      "id": "faster-whisper-large-v3",
      "object": "model",
      "modality": "asr",
      "backend": "faster-whisper",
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
      "id": "indextts2",
      "object": "model",
      "modality": "tts",
      "backend": "indextts2",
      "loaded": false
    },
    {
      "id": "sam3-image",
      "object": "model",
      "modality": "vision",
      "backend": "sam3",
      "loaded": false
    }
  ]
}
```

`loaded` 表示模型是否已经被加载到运行时。第一次真实请求通常会触发加载，因此第一次调用会更慢。

## 8. 文本转语音 TTS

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

### IndexTTS2 参数

| 参数 | 必填 | 类型 | 默认值 | 说明 |
|---|---:|---|---|---|
| `model` | 是 | string | 无 | 固定传 `indextts2` |
| `input` | 是 | string | 无 | 要合成的文本 |
| `response_format` | 否 | string | `wav` | 当前只支持 `wav` |
| `prompt_wav` | 是 | string | 无 | 参考说话人音频路径，必须是服务端机器可访问的路径 |
| `emo_vector` | 否 | number[] | `null` | 8 个数字的情绪向量，例如 `[0,0,0,0,0,0,0,0.9]` |
| `emo_alpha` | 否 | number | `0.55` | 情绪控制强度，建议先用默认值 |
| `use_emo_text` | 否 | boolean | `false` | 是否启用情绪文本控制 |
| `emo_text` | 否 | string | `null` | 情绪文本，例如 `请开心地说。` |
| `max_text_tokens_per_segment` | 否 | integer | `120` | 每段最大文本 token 数，长文本时可调 |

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

### IndexTTS2 最小请求体

```json
{
  "model": "indextts2",
  "input": "到！这是 ServerFactory 的 IndexTTS2 语音合成测试。",
  "prompt_wav": "/path/to/reference.wav"
}
```

### IndexTTS2 带参数请求体

```json
{
  "model": "indextts2",
  "input": "到！这是 ServerFactory 的 IndexTTS2 语音合成测试。",
  "response_format": "wav",
  "prompt_wav": "/path/to/reference.wav",
  "emo_vector": [0, 0, 0, 0, 0, 0, 0, 0.9],
  "emo_alpha": 0.7,
  "use_emo_text": true,
  "emo_text": "请开心地说。",
  "max_text_tokens_per_segment": 120
}
```

### 成功返回

成功时 HTTP 状态码为 `200`，响应体是 WAV 音频二进制内容。

调用方应把响应内容保存为：

```text
*.wav
```

### VoxCPM2 curl 示例

```bash
curl -X POST http://127.0.0.1:8000/v1/audio/speech \
  -H 'Authorization: Bearer serverfactory-token' \
  -H 'Content-Type: application/json' \
  -d '{"model":"voxcpm2-tts","input":"到！这是 ServerFactory 的本地语音合成测试。"}' \
  --output tts.wav
```

### IndexTTS2 curl 示例

```bash
curl -X POST http://127.0.0.1:8000/v1/audio/speech \
  -H 'Authorization: Bearer serverfactory-token' \
  -H 'Content-Type: application/json' \
  -d '{"model":"indextts2","input":"到！这是 ServerFactory 的 IndexTTS2 语音合成测试。","prompt_wav":"/path/to/reference.wav"}' \
  --output indextts2.wav
```

## 9. 图片分割 SAM3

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
curl -X POST http://127.0.0.1:8000/v1/images/segments \
  -H 'Authorization: Bearer serverfactory-token' \
  -F model=sam3-image \
  -F prompt='person on the right' \
  -F file=@input.png
```

## 10. 语音转文字 ASR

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
curl -X POST http://127.0.0.1:8000/v1/audio/transcriptions \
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

## 11. 模型健康检查

请求：

```text
GET /v1/models/voxcpm2-tts/health
GET /v1/models/indextts2/health
GET /v1/models/sam3-image/health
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

## 12. 错误返回格式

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
| 401 | `unauthorized` | 缺少 token 或 token 错误 |
| 404 | `unknown_model` | 模型 ID 不存在 |
| 422 | FastAPI validation error | 必填参数缺失或类型错误 |
| 500 | internal error | 推理过程出现未预期错误 |

## 13. 调用建议

- 第一次调用某个模型会加载模型，耗时明显更长；后续同模型请求会复用已加载模型。
- TTS 返回的是音频二进制，不是 JSON。
- SAM3 返回的是 JSON，mask 在 `mask_png_base64` 字段里；直接用 client 会自动写成 PNG 文件。
- ASR 上传文件建议优先使用 WAV；其他格式是否可用取决于服务端音频解码环境。
- 长文本 TTS 和长音频 ASR 都可能耗时较长，下游请求超时时间建议设置到数分钟级。
- 当前每个模型 provider 内部串行执行请求，适合先保证稳定性；高并发场景后续再加队列或 worker。
