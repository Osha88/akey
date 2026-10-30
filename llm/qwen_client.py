# llm/qwen_client.py
import os
from typing import Optional

from dotenv import load_dotenv
from openai import OpenAI

load_dotenv()


class QwenClient:
    """Обёртка над Qwen через Yandex AI Studio (OpenAI-совместимый endpoint)."""

    def __init__(
        self,
        api_key: Optional[str] = None,
        folder_id: Optional[str] = None,
        model: str = "qwen3.6-35b-a3b",
        base_url: str = "https://ai.api.cloud.yandex.net/v1",
    ):
        self.api_key = api_key or os.getenv("YANDEX_API_KEY")
        self.folder_id = folder_id or os.getenv("YANDEX_FOLDER_ID")
        if not self.api_key or not self.folder_id:
            raise ValueError("Не заданы YANDEX_API_KEY или YANDEX_FOLDER_ID в .env")
        self.model = model
        self.model_uri = f"gpt://{self.folder_id}/{self.model}/latest"
        self.client = OpenAI(api_key=self.api_key, base_url=base_url)

    def ask(
        self,
        prompt: str,
        system: Optional[str] = None,
        max_tokens: int = 500,
        temperature: float = 0.2,
    ) -> str:
        """Задаёт вопрос модели. Возвращает чистый content (без reasoning)."""
        messages = []
        if system:
            messages.append({"role": "system", "content": system})
        messages.append({"role": "user", "content": prompt})

        resp = self.client.chat.completions.create(
            model=self.model_uri,
            messages=messages,
            max_tokens=max_tokens,
            temperature=temperature,
            extra_body={"reasoning_effort": "none"},
        )
        content = resp.choices[0].message.content
        return content or ""

    def ask_json(
        self,
        prompt: str,
        system: Optional[str] = None,
        max_tokens: int = 800,
        temperature: float = 0.0,
    ) -> str:
        """Просит модель вернуть JSON. Возвращает сырую строку — парсинг на стороне вызывающего."""
        sys = system or "Ты отвечаешь только валидным JSON без markdown-обёрток и комментариев."
        return self.ask(prompt=prompt, system=sys, max_tokens=max_tokens, temperature=temperature)


if __name__ == "__main__":
    q = QwenClient()
    print("Модель:", q.model_uri)
    print("Ответ:", q.ask("Скажи одно слово: работает"))