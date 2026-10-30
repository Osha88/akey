# core/generator.py
# ============================================================
# AKey — генератор фрагментов (под конкурента или паттерн)
# Блоки:
#   1. Импорты
#   2. Модели данных
#   3. Промпты для Qwen
#   4. Извлечение текста
#   5. Генерация под разрыв
#   6. Главная точка входа: generate() (под конкурента)
#   7. Генерация под паттерн: generate_for_pattern()
#   8. CLI-запуск
# ============================================================

# ------------------------------------------------------------
# 1. ИМПОРТЫ
# ------------------------------------------------------------
import os
from dataclasses import dataclass, field
from typing import Optional

from bs4 import BeautifulSoup

from core.deconstructor import DeconstructionResult, Gap, _load_pattern, _compare_profiles
from core.models import CitationProfile
from llm.qwen_client import QwenClient
from parsers.html_parser import fetch_html, build_profile


# ------------------------------------------------------------
# 2. МОДЕЛИ ДАННЫХ
# ------------------------------------------------------------
@dataclass
class GeneratedFragment:
    factor: str
    title: str
    content: str
    gap_before: str


@dataclass
class GenerationResult:
    url: str
    fragments: list[GeneratedFragment] = field(default_factory=list)
    raw_llm_response: Optional[str] = None
    error: Optional[str] = None


# ------------------------------------------------------------
# 3. ПРОМПТЫ ДЛЯ QWEN
# ------------------------------------------------------------
PROMPTS = {
    "facts_density": """Ты — редактор новостного текста. Задача: повысить плотность фактов.
Дан текст (ниже). Добавь 3–5 конкретных фактов: цифры, даты, суммы, проценты, версии, названия компаний.
Правила:
- Не выдумывай факты, которых нет в тексте. Если фактов нет — напиши «фактов в тексте недостаточно, нужно добавить источник».
- Верни 3–5 предложений, каждое — с цифрой или датой.
- Без вступлений и пояснений, только готовые предложения.

Текст:
{text}
""",
    "h2_structure": """Ты — редактор текста. Задача: разбить текст на логические блоки с H2-подзаголовками.
Дан текст (ниже). Предложи 2–4 H2-подзаголовка (короткие, 2–5 слов), которые отражают структуру.
Правила:
- Подзаголовки должны быть по содержанию текста, не выдумывай новые темы.
- Не пиши про редакцию, условия использования, контакты.
- Верни список: каждый подзаголовок с новой строки, без нумерации.
- Без вступлений и пояснений.

Текст:
{text}
""",
    "h3_structure": """Ты — редактор текста. Задача: разбить блоки на подразделы H3.
Дан текст (ниже). Предложи 3–5 H3-подзаголовков (короткие, 2–5 слов), которые дробят существующие блоки на подразделы.
Правила:
- Подзаголовки должны быть по содержанию текста, не выдумывай новые темы.
- Не пиши про редакцию, условия использования, контакты.
- Верни список: каждый H3 с новой строки, без нумерации.
- Без вступлений и пояснений.

Текст:
{text}
""",
}


# ------------------------------------------------------------
# 4. ИЗВЛЕЧЕНИЕ ТЕКСТА
# ------------------------------------------------------------
SELECTORS = [
    "article", "main article", "[itemprop='articleBody']",
    ".article-body", ".post-content", ".entry-content",
    ".news-text", ".news-detail__text", "main",
]


def _extract_paragraphs(node) -> str:
    paragraphs = [p.get_text(" ", strip=True) for p in node.find_all("p")]
    return "\n".join(p for p in paragraphs if p).strip()


def _densest_block(soup: BeautifulSoup) -> Optional[str]:
    best_text, best_len = "", 0
    for tag in soup.find_all(["div", "section", "article", "main"]):
        ps = tag.find_all("p", recursive=False)
        if not ps:
            continue
        total = sum(len(p.get_text(strip=True)) for p in ps)
        if total > best_len:
            best_len = total
            best_text = "\n".join(p.get_text(" ", strip=True) for p in ps).strip()
    return best_text if best_len > 200 else None


def _get_news_text(url: str) -> str:
    html = fetch_html(url)
    if not html:
        return ""
    soup = BeautifulSoup(html, "lxml")

    custom = os.getenv("NEWS_SELECTOR")
    if custom:
        node = soup.select_one(custom)
        if node:
            text = _extract_paragraphs(node)
            if len(text) > 200:
                return text[:4000]

    for sel in SELECTORS:
        node = soup.select_one(sel)
        if not node:
            continue
        text = _extract_paragraphs(node)
        if len(text) > 200:
            return text[:4000]

    densest = _densest_block(soup)
    if densest:
        return densest[:4000]

    for tag in soup(["footer", "nav", "aside", "script", "style", "noscript"]):
        tag.decompose()
    paragraphs = [p.get_text(" ", strip=True) for p in soup.find_all("p")[:15]]
    return "\n".join(paragraphs)[:4000]


# ------------------------------------------------------------
# 5. ГЕНЕРАЦИЯ ПОД РАЗРЫВ
# ------------------------------------------------------------
def _generate_for_gap(gap: Gap, text: str, qwen: QwenClient) -> Optional[GeneratedFragment]:
    prompt_template = PROMPTS.get(gap.factor)
    if not prompt_template:
        return None

    prompt = prompt_template.format(text=text)
    content = qwen.ask(prompt=prompt, max_tokens=600, temperature=0.2)
    if not content:
        return None

    titles = {
        "facts_density": "Факты для добавления в текст",
        "h2_structure": "H2-подзаголовки для структуры",
        "h3_structure": "H3-подзаголовки для структуры",
    }
    return GeneratedFragment(
        factor=gap.factor,
        title=titles.get(gap.factor, gap.factor),
        content=content.strip(),
        gap_before=f"у тебя = {gap.yours}, у конкурента = {gap.theirs}",
    )


# ------------------------------------------------------------
# 6. ГЕНЕРАЦИЯ ПОД КОНКУРЕНТА (старая)
# ------------------------------------------------------------
def generate(result: DeconstructionResult, qwen: Optional[QwenClient] = None) -> GenerationResult:
    out = GenerationResult(url=result.your_url)
    if result.error:
        out.error = result.error
        return out
    if not result.gaps:
        out.error = "Разрывов нет — генерировать нечего"
        return out

    qwen = qwen or QwenClient()
    text = _get_news_text(result.your_url)
    if not text:
        out.error = "Не удалось извлечь текст"
        return out

    for gap in result.gaps:
        frag = _generate_for_gap(gap, text, qwen)
        if frag:
            out.fragments.append(frag)

    return out


# ------------------------------------------------------------
# 7. ГЕНЕРАЦИЯ ПОД ПАТТЕРН (новая)
# ------------------------------------------------------------
def generate_for_pattern(
    your_profile: CitationProfile,
    pattern_name: str,
    your_text: str,
    qwen: Optional[QwenClient] = None,
) -> GenerationResult:
    """Генерирует фрагменты под паттерн (H2, H3, факты)."""
    out = GenerationResult(url=your_profile.url)

    try:
        pattern_profile = _load_pattern(pattern_name)
    except FileNotFoundError as e:
        out.error = str(e)
        return out

    gaps = _compare_profiles(your_profile, pattern_profile)
    if not gaps:
        out.error = "Разрывов с паттерном нет — генерировать нечего"
        return out

    qwen = qwen or QwenClient()
    if not your_text or len(your_text) < 100:
        out.error = "Текст слишком короткий для генерации"
        return out

    text = your_text[:4000]

    for gap in gaps:
        # Генерируем только H2, H3, факты
        if gap.factor not in ("facts_density", "h2_structure", "h3_structure"):
            continue
        frag = _generate_for_gap(gap, text, qwen)
        if frag:
            # Меняем заголовок для паттерна
            frag.gap_before = f"у тебя = {gap.yours}, в паттерне = {gap.theirs}"
            out.fragments.append(frag)

    return out