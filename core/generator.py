# core/generator.py
# ============================================================
# AKey — генератор фрагментов (под конкурента или паттерн)
# Блоки:
#   1. Импорты
#   2. Модели данных
#   3. Промпты для Qwen (статья + лендинг)
#   4. Извлечение текста
#   5. Генерация под разрыв
#   6. generate() — под конкурента
#   7. generate_for_pattern() — под паттерн (article | landing)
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

LANDING_PROMPTS = {
    "landing_cta_count": """Ты — маркетолог. Дан текст лендинга (ниже). Предложи 3 варианта CTA-кнопки: короткие (2–4 слова), с глаголом действия.
Правила: без вступлений и пояснений, каждый вариант с новой строки.

Текст:
{text}
""",
    "landing_hero_has_benefit": """Ты — маркетолог. Дан текст лендинга (ниже). Перепиши первый экран так, чтобы в нём была конкретная выгода: цифра, срок, скидка или гарантия.
Верни один вариант H1 + подзаголовок. Без вступлений и пояснений.

Текст:
{text}
""",
    "landing_hero_has_subheadline": """Ты — маркетолог. Дан текст лендинга (ниже). Напиши 3 варианта подзаголовка под H1: одно предложение, раскрывающее оффер.
Правила: без вступлений, каждый вариант с новой строки.

Текст:
{text}
""",
    "landing_social_proof_count": """Ты — маркетолог. Дан текст лендинга (ниже). Предложи 3 варианта блока соцдоказательств: какие отзывы, кейсы или цифры добавить.
Правила: без вступлений, каждый вариант с новой строки.

Текст:
{text}
""",
    "landing_meta_desc_length": """Ты — SEO-специалист. Дан текст лендинга (ниже). Напиши meta description длиной 140–160 символов: выгода + призыв к действию.
Верни только текст description, без кавычек и пояснений.

Текст:
{text}
""",
    "landing_video_present": """Ты — маркетолог. Дан текст лендинга (ниже). Предложи 2–3 идеи для короткого видео (30–60 секунд), которое повысит доверие: что показать, какой сценарий.
Правила: без вступлений, каждый вариант с новой строки.

Текст:
{text}
""",
    "landing_blocks_count": """Ты — маркетолог. Дан текст лендинга (ниже). Предложи 2–3 новых смысловых блока, которые стоит добавить на страницу (например: «Как это работает», «Сравнение с конкурентами», «Гарантии»).
Правила: без вступлений, каждый блок с новой строки.

Текст:
{text}
""",
    "landing_images_with_alt": """Ты — SEO-специалист. Дан текст лендинга (ниже). Предложи 3–5 alt-текстов для картинок: короткие, описательные, с ключевым словом.
Правила: без вступлений, каждый alt с новой строки.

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

LANDING_SELECTORS = [
    "main", "section", "header", "body",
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


def _get_page_text(url: str, mode: str = "article") -> str:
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

    selectors = LANDING_SELECTORS if mode == "landing" else SELECTORS
    for sel in selectors:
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


# обратная совместимость со старым именем
def _get_news_text(url: str) -> str:
    return _get_page_text(url, mode="article")


# ------------------------------------------------------------
# 5. ГЕНЕРАЦИЯ ПОД РАЗРЫВ
# ------------------------------------------------------------
ARTICLE_GEN_FACTORS = ("facts_density", "h2_structure", "h3_structure")


def _generate_for_gap(
    gap: Gap,
    text: str,
    qwen: QwenClient,
    mode: str = "article",
) -> Optional[GeneratedFragment]:
    prompt_map = LANDING_PROMPTS if mode == "landing" else PROMPTS
    prompt_template = prompt_map.get(gap.factor)
    if not prompt_template:
        return None

    prompt = prompt_template.format(text=text)
    content = qwen.ask(prompt=prompt, max_tokens=600, temperature=0.2)
    if not content:
        return None

    titles = {
        # статья
        "facts_density": "Факты для добавления в текст",
        "h2_structure": "H2-подзаголовки для структуры",
        "h3_structure": "H3-подзаголовки для структуры",
        # лендинг
        "landing_cta_count": "Варианты CTA-кнопки",
        "landing_hero_has_benefit": "Переписанный первый экран (H1 + подзаголовок)",
        "landing_hero_has_subheadline": "Варианты подзаголовка под H1",
        "landing_social_proof_count": "Идеи для блока соцдоказательств",
        "landing_meta_desc_length": "Meta description 140–160 символов",
        "landing_video_present": "Идеи для видео",
        "landing_blocks_count": "Идеи для новых блоков",
        "landing_images_with_alt": "Alt-тексты для картинок",
    }
    return GeneratedFragment(
        factor=gap.factor,
        title=titles.get(gap.factor, gap.factor),
        content=content.strip(),
        gap_before=f"у тебя = {gap.yours}, у конкурента = {gap.theirs}",
    )


# ------------------------------------------------------------
# 6. ГЕНЕРАЦИЯ ПОД КОНКУРЕНТА
# ------------------------------------------------------------
def generate(
    result: DeconstructionResult,
    mode: str = "article",
    qwen: Optional[QwenClient] = None,
) -> GenerationResult:
    out = GenerationResult(url=result.your_url)
    if result.error:
        out.error = result.error
        return out
    if not result.gaps:
        out.error = "Разрывов нет — генерировать нечего"
        return out

    qwen = qwen or QwenClient()
    text = _get_page_text(result.your_url, mode=mode)
    if not text:
        out.error = "Не удалось извлечь текст"
        return out

    for gap in result.gaps:
        frag = _generate_for_gap(gap, text, qwen, mode=mode)
        if frag:
            out.fragments.append(frag)

    return out


# ------------------------------------------------------------
# 7. ГЕНЕРАЦИЯ ПОД ПАТТЕРН
# ------------------------------------------------------------
def generate_for_pattern(
    your_profile: CitationProfile,
    pattern_name: str,
    your_text: str,
    mode: str = "article",
    qwen: Optional[QwenClient] = None,
) -> GenerationResult:
    """Генерирует фрагменты под паттерн (article | landing)."""
    out = GenerationResult(url=your_profile.url)

    try:
        pattern_profile = _load_pattern(pattern_name, mode=mode)
    except FileNotFoundError as e:
        out.error = str(e)
        return out

    gaps = _compare_profiles(your_profile, pattern_profile, mode=mode)
    if not gaps:
        out.error = "Разрывов с паттерном нет — генерировать нечего"
        return out

    qwen = qwen or QwenClient()
    if not your_text or len(your_text) < 100:
        out.error = "Текст слишком короткий для генерации"
        return out

    text = your_text[:4000]

    allowed = tuple(LANDING_PROMPTS.keys()) if mode == "landing" else ARTICLE_GEN_FACTORS

    for gap in gaps:
        if gap.factor not in allowed:
            continue
        frag = _generate_for_gap(gap, text, qwen, mode=mode)
        if frag:
            frag.gap_before = f"у тебя = {gap.yours}, в паттерне = {gap.theirs}"
            out.fragments.append(frag)

    return out


# ------------------------------------------------------------
# 8. CLI-ЗАПУСК
# ------------------------------------------------------------
if __name__ == "__main__":
    import sys

    if len(sys.argv) < 3:
        print("Использование: python -m core.generator <твой_URL> <URL_конкурента> [article|landing]")
        sys.exit(1)

    mode = sys.argv[3] if len(sys.argv) > 3 else "article"
    res = DeconstructionResult(your_url=sys.argv[1], competitor_url=sys.argv[2])
    from core.deconstructor import deconstruct

    res = deconstruct(sys.argv[1], sys.argv[2], mode=mode)
    if res.error:
        print("ОШИБКА:", res.error)
        sys.exit(1)

    gen = generate(res, mode=mode)
    if gen.error:
        print("ОШИБКА ГЕНЕРАЦИИ:", gen.error)
        sys.exit(1)

    for frag in gen.fragments:
        print(f"=== {frag.title} ===")
        print(f"[{frag.gap_before}]")
        print(frag.content)
        print()