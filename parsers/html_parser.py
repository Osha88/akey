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
PLAYWRIGHT_TIMEOUT = 60000  # ms (60 сек — Литрес тяжёлый)


def _clean_html(html: str) -> str:
    """Убирает BOM и мусор в начале HTML."""
    return html.lstrip("\ufeff").strip()


def _make_soup(html: str) -> BeautifulSoup:
    """Толерантный парсер (html.parser), чистит BOM."""
    return BeautifulSoup(_clean_html(html), "html.parser")


def fetch_html(url: str) -> Optional[str]:
    try:
        with httpx.Client(headers=HEADERS, timeout=TIMEOUT, follow_redirects=True) as client:
            resp = client.get(url)
            resp.raise_for_status()
            return resp.text
    except Exception as e:
        print(f"[fetch_html] Ошибка {url}: {e}")
        return None


def fetch_html_playwright(url: str) -> Optional[str]:
    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        print("[playwright] Не установлен. Установи: pip install playwright && playwright install chromium")
        return None

    try:
        with sync_playwright() as p:
            browser = p.chromium.launch(headless=True)
            context = browser.new_context(
                user_agent=HEADERS["User-Agent"],
                ignore_https_errors=True,
            )
            page = context.new_page()
            page.goto(url, timeout=PLAYWRIGHT_TIMEOUT, wait_until="domcontentloaded")
            page.wait_for_timeout(3000)
            html = page.content()
            browser.close()
            return html
    except Exception as e:
        print(f"[playwright] Ошибка {url}: {e}")
        return None


def _text(el) -> str:
    return el.get_text(" ", strip=True) if el else ""


def _is_question(text: str) -> bool:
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
    for tag in soup(["script", "style", "noscript"]):
        tag.decompose()

    text = soup.get_text(" ", strip=True)
    if not text:
        return 0.0

    sentences = re.split(r"[.!?]+", text)
    sentences = [s.strip() for s in sentences if len(s.strip()) > 15]
    if not sentences:
        return 0.0

    with_facts = sum(1 for s in sentences if re.search(r"\d", s))
    return with_facts / len(sentences)


def extract_profile(url: str, html: str) -> CitationProfile:
    soup = _make_soup(html)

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
        mode="article",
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


# ------------------------------------------------------------
# ЛЕНДИНГ
# ------------------------------------------------------------
CTA_RE = re.compile(
    r"(купить|заказать|попробовать|начать|оставить заявку|получить|"
    r"записаться|скачать|подписаться|узнать|рассчитать|забронировать)",
    re.IGNORECASE,
)

BENEFIT_RE = re.compile(
    r"(\d+\s*(%|₽|руб|дней|день|часов|час|минут|лет|год|мес|изданий|книг|авторов)|"
    r"бесплатно|скидк|выгод|экономи|быстрее|дешевле|гарант|"
    r"трилоги|серии|коллекци|автор)",
    re.IGNORECASE,
)

SOCIAL_PROOF_RE = re.compile(
    r"(отзыв|кейс|клиент|нам доверяют|рекомендуют|логотип|партнёр|партнер|"
    r"в цифрах|изданий|книг|читателей|покупателей|рейтинг|оценк)",
    re.IGNORECASE,
)


def _find_cta(soup: BeautifulSoup) -> tuple[int, str]:
    found = []
    for el in soup.find_all(["a", "button"]):
        txt = _text(el)
        if txt and CTA_RE.search(txt):
            found.append(txt)
    return len(found), (found[0] if found else "")


def _find_hero(soup: BeautifulSoup) -> tuple[bool, bool]:
    h1_el = soup.find("h1")
    if not h1_el:
        return False, False
    hero = h1_el.find_parent()
    if not hero:
        return False, False
    hero_text = _text(hero)
    has_benefit = bool(BENEFIT_RE.search(hero_text))
    sub = h1_el.find_next(["p", "h2"])
    has_sub = bool(sub and _text(sub))
    return has_benefit, has_sub


def _find_social_proof(soup: BeautifulSoup) -> int:
    bqs = soup.find_all("blockquote")
    if bqs:
        return len(bqs)

    class_pattern = re.compile(r"social[-_]?proof|testimonial|review", re.I)
    class_els = soup.find_all(class_=class_pattern)
    if class_els:
        top_level = [
            el for el in class_els
            if not el.find_parent(class_=class_pattern)
        ]
        if top_level:
            return len(top_level)

    count = 0
    for tag in soup.find_all(["section", "div"]):
        txt = _text(tag)
        if txt and SOCIAL_PROOF_RE.search(txt) and len(txt) < 2000:
            if not tag.find_parent(["section", "div"]):
                count += 1
    return count


def _find_video(soup: BeautifulSoup) -> bool:
    if soup.find("video"):
        return True
    for iframe in soup.find_all("iframe"):
        src = (iframe.get("src") or "").lower()
        if any(x in src for x in ("youtube", "youtu.be", "vk.com/video", "vimeo", "rutube")):
            return True
    return False


def _find_images(soup: BeautifulSoup) -> tuple[int, int]:
    imgs = soup.find_all("img")
    total = len(imgs)
    with_alt = sum(1 for i in imgs if (i.get("alt") or "").strip())
    return total, with_alt


def _find_meta(soup: BeautifulSoup) -> tuple[str, str]:
    title = ""
    if soup.title and soup.title.string:
        title = soup.title.string.strip()
    desc = ""
    m = soup.find("meta", attrs={"name": "description"})
    if m and m.get("content"):
        desc = m["content"].strip()
    return title, desc


def _count_blocks(soup: BeautifulSoup) -> int:
    count = 0
    for tag in soup.find_all(["section", "header", "footer"]):
        if len(_text(tag)) > 100:
            count += 1
    return count


def extract_landing_profile(url: str, html: str) -> CitationProfile:
    soup = _make_soup(html)

    h1 = _text(soup.find("h1"))
    cta_count, cta_text = _find_cta(soup)
    hero_benefit, hero_sub = _find_hero(soup)
    social = _find_social_proof(soup)
    video = _find_video(soup)
    imgs_total, imgs_alt = _find_images(soup)
    meta_title, meta_desc = _find_meta(soup)
    blocks = _count_blocks(soup)

    h2s = soup.find_all("h2")
    h3s = soup.find_all("h3")
    faq_present, faq_count = _find_faq(soup)

    return CitationProfile(
        url=url,
        mode="landing",
        h1=h1,
        h2_count=len(h2s),
        h3_count=len(h3s),
        faq_present=faq_present,
        faq_count=faq_count,
        facts_density=_facts_density(soup),
        landing_cta_count=cta_count,
        landing_cta_text=cta_text,
        landing_hero_has_benefit=hero_benefit,
        landing_hero_has_subheadline=hero_sub,
        landing_social_proof_count=social,
        landing_video_present=video,
        landing_images_count=imgs_total,
        landing_images_with_alt=imgs_alt,
        landing_blocks_count=blocks,
        landing_meta_title=meta_title,
        landing_meta_description=meta_desc,
        landing_meta_desc_length=len(meta_desc),
    )


def build_profile(url: str, mode: str = "article") -> CitationProfile:
    html = fetch_html(url)
    if not html:
        if mode == "landing":
            print(f"[build_profile] httpx не смог, пробуем Playwright: {url}")
            html = fetch_html_playwright(url)
        if not html:
            return CitationProfile(url=url, mode=mode, error="fetch_failed")
    try:
        if mode == "landing":
            soup = _make_soup(html)
            if not soup.find("h1"):
                print(f"[build_profile] нет <h1> в httpx, пробуем Playwright: {url}")
                html2 = fetch_html_playwright(url)
                if html2:
                    soup2 = _make_soup(html2)
                    if soup2.find("h1"):
                        return extract_landing_profile(url, html2)
                return CitationProfile(url=url, mode=mode, error="js_render_required")
            return extract_landing_profile(url, html)
        return extract_profile(url, html)
    except Exception as e:
        return CitationProfile(url=url, mode=mode, error=f"parse_failed: {e}")


if __name__ == "__main__":
    import sys
    if len(sys.argv) < 2:
        print("Использование: python -m parsers.html_parser <URL> [article|landing]")
        sys.exit(1)
    mode = sys.argv[2] if len(sys.argv) > 2 else "article"
    profile = build_profile(sys.argv[1], mode=mode)
    print(json.dumps(profile.to_dict(), ensure_ascii=False, indent=2))