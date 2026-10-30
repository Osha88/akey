import os
import json
from dotenv import load_dotenv
from openai import OpenAI

load_dotenv()

client = OpenAI(
    api_key=os.getenv("YANDEX_API_KEY"),
    base_url="https://ai.api.cloud.yandex.net/v1",
)

folder = os.getenv("YANDEX_FOLDER_ID")
model_uri = f"gpt://{folder}/qwen3.6-35b-a3b/latest"

resp = client.chat.completions.create(
    model=model_uri,
    messages=[{"role": "user", "content": "Скажи одно слово: работает"}],
    max_tokens=200,
    extra_body={"reasoning_effort": "none"},
)

print("Content:", resp.choices[0].message.content)
print("Finish:", resp.choices[0].finish_reason)
