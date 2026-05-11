# ServerFactory Python Client

下游只需要复制 `serverfactory_client.py` 到自己的项目里，然后改服务地址即可。

默认 token 已写好：

```python
TOKEN = "serverfactory-token"
```

## 最小用法

```python
from serverfactory_client import ServerFactoryClient

client = ServerFactoryClient(base_url="http://127.0.0.1:8000")

print(client.health())
print(client.models())

client.tts("到！这是语音合成测试。", "tts.wav")

result = client.asr("tts.wav", language="zh")
print(result["text"])
```

## 局域网用法

把 `base_url` 改成服务端 IP：

```python
client = ServerFactoryClient(base_url="http://192.168.1.10:8000")
```

## 可用方法

```python
client.health()
client.models()
client.model_health("voxcpm2-tts")
client.model_health("faster-whisper-large-v3")
client.tts("文本", "output.wav")
client.asr("audio.wav", language="zh")
```

## 自定义 Token

正常不需要改。需要换 token 时：

```python
client = ServerFactoryClient(
    base_url="http://127.0.0.1:8000",
    token="新的token",
)
```
