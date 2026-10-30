# parsers/html_parser.py
import re
import json
from typing import Optional

import httpx
from bs4 import BeautifulSoup

from core.models import CitationProfile

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/124.0.0.0 Safari/537.36"
    ),
    "Accept-Language": "ru-RU,ru;q=0.9,en;q=0.8",
}

TIMEOUT = 15.0


def fetch_html(url: str) -> Optional[str]:
    """Скачивает HTML страницы. Возвращает None при ошибке."""
    try:
        with httpx.Client(headers=HEADERS, timeout=TIMEOUT, follow_redirects=True) as client:
            resp = client.get(url)
            resp.raise_for_status()
            return resp.text
    except Exception as e:
        print(f"[fetch_html] Ошибка {url}: {e}")
        return None


def _text(el) -> str:
    return el.get_text(" ", strip=True) if el else ""


def _is_question(text: str) -> bool:
    """Заголовок в форме вопроса: начинается с вопросительного слова или кончается на '?'."""
    t = text.strip().lower()
    if not t:
        return False
    if t.endswith("?"):
        return True
    q_words = (
        "что", "как", "почему", "зачем", "когда", "где",
        "какой", "какая", "какие", "сколько", "можно ли", "стоит ли",
    )
    return any(t.startswith(w) for w in q_words)


def _extract_schema(soup: BeautifulSoup) -> list[str]:
    """Собирает типы из JSON-LD."""
    types = []
    for script in soup.find_all("script", type="application/ld+json"):
        raw = script.string or script.get_text()
        if not raw:
            continue
        try:
            data = json.loads(raw)
        except Exception:
            continue
        items = []
        if isinstance(data, list):
            items = data
        elif isinstance(data, dict):
            if "@graph" in data and isinstance(data["@graph"], list):
                items = data["@graph"]
            else:
                items = [data]
        for item in items:
            if isinstance(item, dict):
                t = item.get("@type")
                if isinstance(t, str):
                    types.append(t)
                elif isinstance(t, list):
                    types.extend([x for x in t if isinstance(x, str)])
    seen = set()
    result = []
    for t in types:
        if t not in seen:
            seen.add(t)
            result.append(t)
    return result


def _find_faq(soup: BeautifulSoup) -> tuple[bool, int]:
    """Ищет FAQ-блок. Возвращает (present, count)."""
    details = soup.find_all("details")
    if details:
        return True, len(details)

    faq_count = 0
    for h in soup.find_all(["h2", "h3", "h4"]):
        txt = _text(h).lower()
        if "faq" in txt or "вопрос" in txt or "частые вопросы" in txt:
            parent = h.find_parent()
            if parent:
                q_marks = parent.find_all(string=re.compile(r"\?$"))
                faq_count = max(faq_count, len(q_marks))
            if faq_count == 0:
                faq_count = 1
    return (faq_count > 0), faq_count


def _facts_density(soup: BeautifulSoup) -> float:
    """
    Доля предложений с цифрами от общего числа предложений.
    Считает ВЕСЬ видимый текст (не только <p>), чтобы ловить цифры
    в <strong>, <li>, <td> и т.д.
    """
    # Убираем script/style, чтобы не считать код
    for tag in soup(["script", "style", "noscript"]):
        tag.decompose()

    text = soup.get_text(" ", strip=True)
    if not text:
        return 0.0

    # Режем на предложения по . ! ?
    sentences = re.split(r"[.!?]+", text)
    # Отбрасываем слишком короткие «предложения» (обрывки меню, футера)
    sentences = [s.strip() for s in sentences if len(s.strip()) > 15]
    if not sentences:
        return 0.0

    with_facts = sum(1 for s in sentences if re.search(r"\d", s))
    return with_facts / len(sentences)


def extract_profile(url: str, html: str) -> CitationProfile:
    """Собирает CitationProfile из HTML."""
    soup = BeautifulSoup(html, "lxml")

    h1_el = soup.find("h1")
    h1 = _text(h1_el)

    h2s = soup.find_all("h2")
    h3s = soup.find_all("h3")
    question_headings = sum(1 for h in h2s + h3s if _is_question(_text(h)))

    direct_answer_present = False
    direct_answer_length = 0
    if h1_el:
        paragraphs = []
        for sib in h1_el.find_all_next("p", limit=5):
            txt = _text(sib)
            if txt:
                paragraphs.append(txt)
            if len(paragraphs) >= 3:
                break
        if paragraphs:
            combined = " ".join(paragraphs)
            words = combined.split()
            direct_answer_length = len(words)
            direct_answer_present = 10 <= direct_answer_length <= 80

    faq_present, faq_count = _find_faq(soup)

    tables = soup.find_all("table")
    tables_count = len(tables)
    tables_with_numbers = False
    for t in tables:
        if re.search(r"\d", t.get_text(" ", strip=True)):
            tables_with_numbers = True
            break

    schema_types = _extract_schema(soup)
    has_faq_schema = "FAQPage" in schema_types
    has_howto_schema = "HowTo" in schema_types

    facts_density = _facts_density(soup)

    return CitationProfile(
        url=url,
        direct_answer_present=direct_answer_present,
        direct_answer_length=direct_answer_length,
        h1=h1,
        h2_count=len(h2s),
        h3_count=len(h3s),
        question_headings=question_headings,
        faq_present=faq_present,
        faq_count=faq_count,
        tables_count=tables_count,
        tables_with_numbers=tables_with_numbers,
        schema_types=schema_types,
        has_faq_schema=has_faq_schema,
        has_howto_schema=has_howto_schema,
        facts_density=facts_density,
    )


def build_profile(url: str) -> CitationProfile:
    """Главная точка входа: fetch + extract."""
    html = fetch_html(url)
    if not html:
        return CitationProfile(url=url, error="fetch_failed")
    try:
        return extract_profile(url, html)
    except Exception as e:
        return CitationProfile(url=url, error=f"parse_failed: {e}")


if __name__ == "__main__":
    import sys
    import json
    if len(sys.argv) < 2:
        print("Использование: python -m parsers.html_parser <URL>")
        sys.exit(1)
    profile = build_profile(sys.argv[1])
    print(json.dumps(profile.to_dict(), ensure_ascii=False, indent=2))