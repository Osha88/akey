# scripts/check_candidates.py
# ============================================================
# AKey — проверка кандидатов: спарсится ли конкурент
# Использование:
#   python scripts/check_candidates.py
#   python scripts/check_candidates.py https://site1.ru https://site2.ru
#   python scripts/check_candidates.py --file candidates.txt
# ============================================================

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from parsers.html_parser import build_profile


def _clean_url(url: str) -> str:
    """Убирает BOM, пробелы и невидимые символы из начала/конца URL."""
    return url.strip().lstrip("\ufeff").strip()


def check(url: str, mode: str = "landing") -> str:
    """Возвращает 'OK' или текст ошибки."""
    p = build_profile(url, mode=mode)
    if p.error:
        return p.error
    return "OK"


def main() -> None:
    args = sys.argv[1:]

    # --file candidates.txt
    if args and args[0] == "--file":
        if len(args) < 2:
            print("Использование: python scripts/check_candidates.py --file candidates.txt")
            sys.exit(1)
        path = Path(args[1])
        if not path.exists():
            print(f"Файл не найден: {path}")
            sys.exit(1)
        urls = [_clean_url(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]
    elif args:
        urls = [_clean_url(u) for u in args]
    else:
        # По умолчанию — список из файла candidates.txt в корне проекта
        default = ROOT / "candidates.txt"
        if default.exists():
            urls = [_clean_url(line) for line in default.read_text(encoding="utf-8").splitlines() if line.strip()]
        else:
            print("Нет URL. Передай аргументами или создай candidates.txt")
            print("Пример: python scripts/check_candidates.py https://www.labirint.ru https://www.book24.ru")
            sys.exit(1)

    print(f"Проверяем {len(urls)} URL (mode=landing)\n")
    ok = 0
    fail = 0
    for url in urls:
        status = check(url)
        if status == "OK":
            ok += 1
            print(f"✅ {url}")
        else:
            fail += 1
            print(f"❌ {url} → {status}")

    print(f"\nИтого: {ok} спарсилось, {fail} не спарсилось")


if __name__ == "__main__":
    main()