# ServerFactory 下游调用说明

本文面向调用方。调用方不需要了解 ServerFactory 内部代码，也不需要知道模型文件路径；只需要知道服务地址、鉴权方式、接口地址和参数。

## 1. 服务地址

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

## 2. 鉴权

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

## 3. 直接可用 Python Client

仓库内提供了可直接复制的下游 client：

```text
clients/python/serverfactory_client.py
```

下游复制这个文件后，按下面方式使用：

```python
from serverfactory_client import ServerFactoryClient

client = ServerFactoryClient(base_url="http://127.0.0.1:8000")

print(client.health())
print(client.models())

client.tts("到！这是语音合成测试。", "tts.wav")

result = client.asr("tts.wav", language="zh")
print(result["text"])
```

如果服务在其他机器上，把 `base_url` 改成服务端 IP：

```python
client = ServerFactoryClient(base_url="http://192.168.1.10:8000")
```

## 4. 接口总览

| 用途 | 方法 | 路径 | 说明 |
|---|---:|---|---|
| 服务健康检查 | GET | `/health` | 判断 API 服务是否在线 |
| 模型列表 | GET | `/v1/models` | 查看当前可用模型 |
| 单模型健康检查 | GET | `/v1/models/{model}/health` | 查看指定模型路径和加载状态 |
| 文本转语音 | POST | `/v1/audio/speech` | 输入文本，返回 WAV 音频 |
| 语音转文字 | POST | `/v1/audio/transcriptions` | 上传音频文件，返回识别文本和分段 |

## 5. 健康检查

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

## 6. 查看模型列表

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
    }
  ]
}
```

`loaded` 表示模型是否已经被加载到运行时。第一次真实请求通常会触发加载，因此第一次调用会更慢。

## 7. 文本转语音 TTS

### 基本信息

| 项 | 值 |
|---|---|
| 方法 | POST |
| 路径 | `/v1/audio/speech` |
| Content-Type | `application/json` |
| 返回类型 | `audio/wav` |
| 当前模型 | `voxcpm2-tts` |

### 参数

| 参数 | 必填 | 类型 | 默认值 | 说明 |
|---|---:|---|---|---|
| `model` | 是 | string | 无 | 固定传 `voxcpm2-tts` |
| `input` | 是 | string | 无 | 要合成的文本 |
| `response_format` | 否 | string | `wav` | 当前只支持 `wav` |
| `cfg_value` | 否 | number | `2.0` | 语音生成引导强度，建议先用默认值 |
| `inference_timesteps` | 否 | integer | `10` | 推理步数，越高通常越慢 |
| `voice` | 否 | string | `null` | 预留参数，当前 VoxCPM2 本地 provider 不使用 |

### 最小请求体

```json
{
  "model": "voxcpm2-tts",
  "input": "到！这是 ServerFactory 的本地语音合成测试。"
}
```

### 带参数请求体

```json
{
  "model": "voxcpm2-tts",
  "input": "到！这是 ServerFactory 的本地语音合成测试。",
  "response_format": "wav",
  "cfg_value": 2.0,
  "inference_timesteps": 10
}
```

### 成功返回

成功时 HTTP 状态码为 `200`，响应体是 WAV 音频二进制内容。

调用方应把响应内容保存为：

```text
*.wav
```

### curl 示例

```bash
curl -X POST http://127.0.0.1:8000/v1/audio/speech \
  -H 'Authorization: Bearer serverfactory-token' \
  -H 'Content-Type: application/json' \
  -d '{"model":"voxcpm2-tts","input":"到！这是 ServerFactory 的本地语音合成测试。"}' \
  --output tts.wav
```

## 8. 语音转文字 ASR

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

## 9. 模型健康检查

请求：

```text
GET /v1/models/voxcpm2-tts/health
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

## 10. 错误返回格式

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

## 11. 调用建议

- 第一次调用某个模型会加载模型，耗时明显更长；后续同模型请求会复用已加载模型。
- TTS 返回的是音频二进制，不是 JSON。
- ASR 上传文件建议优先使用 WAV；其他格式是否可用取决于服务端音频解码环境。
- 长文本 TTS 和长音频 ASR 都可能耗时较长，下游请求超时时间建议设置到数分钟级。
- 当前每个模型 provider 内部串行执行请求，适合先保证稳定性；高并发场景后续再加队列或 worker。
