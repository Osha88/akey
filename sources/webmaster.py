# sources/webmaster.py
import os
from typing import Optional

import httpx
from dotenv import load_dotenv

load_dotenv()

WEBMASTER_API = "https://api.webmaster.yandex.net/v4"


class WebmasterClient:
    """Клиент API Яндекс.Вебмастера. При ошибке/недоступности — фолбэк на моки."""

    def __init__(self, token: Optional[str] = None):
        self.token = token or os.getenv("WEBMASTER_TOKEN")
        self.headers = {
            "Authorization": f"OAuth {self.token}" if self.token else "",
            "Content-Type": "application/json",
        }

    def _get(self, path: str) -> Optional[dict]:
        """GET-запрос к API. Возвращает None при ошибке (не падает)."""
        if not self.token:
            print("[webmaster] Нет WEBMASTER_TOKEN — работаем на моках")
            return None
        url = f"{WEBMASTER_API}{path}"
        try:
            with httpx.Client(timeout=20.0, headers=self.headers) as client:
                resp = client.get(url)
                if resp.status_code == 200:
                    return resp.json()
                print(f"[webmaster] {path} → HTTP {resp.status_code}")
                return None
        except Exception as e:
            print(f"[webmaster] {path} → ошибка: {e}")
            return None

    def get_user_id(self) -> Optional[int]:
        data = self._get("/user/")
        return data.get("user_id") if data else None

    def get_hosts(self, user_id: int) -> list[dict]:
        data = self._get(f"/user/{user_id}/hosts/")
        return data.get("hosts", []) if data else []

    def get_queries(self, user_id: int, host_id: str, limit: int = 100) -> list[dict]:
        """Популярные запросы по хосту (из Вебмастера)."""
        data = self._get(f"/user/{user_id}/hosts/{host_id}/search-queries/popular/?limit={limit}")
        return data.get("queries", []) if data else []

    # --- Моки (когда API недоступен) ---
    def mock_queries(self) -> list[dict]:
        """Тестовые запросы для дашборда, пока Вебмастер не ожил."""
        return [
            {"query": "установка окон", "shows": 1200, "clicks": 80, "position": 8},
            {"query": "пластиковые окна", "shows": 3400, "clicks": 150, "position": 12},
            {"query": "окна пвх купить", "shows": 900, "clicks": 40, "position": 15},
            {"query": "монтаж окон цена", "shows": 600, "clicks": 25, "position": 9},
        ]


if __name__ == "__main__":
    wm = WebmasterClient()
    user_id = wm.get_user_id()
    if user_id:
        print("user_id:", user_id)
        hosts = wm.get_hosts(user_id)
        print("Хосты:", [h.get("unicode_host_url") for h in hosts])
    else:
        print("API недоступен — моки:")
        for q in wm.mock_queries():
            print(q)