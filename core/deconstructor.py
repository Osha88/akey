# core/deconstructor.py
# ============================================================
# AKey — деконструктор: сравнение профилей двух страниц
# Блоки:
#   1. Модели данных (Gap, DeconstructionResult)
#   2. Сравнение профилей (article | landing)
#   3. Главная точка входа deconstruct()
#   4. Сравнение с паттерном (JSON)
#   5. CLI-запуск
# ============================================================

# ------------------------------------------------------------
# 1. МОДЕЛИ ДАННЫХ
# ------------------------------------------------------------
import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional

from core.models import CitationProfile
from parsers.html_parser import build_profile


@dataclass
class Gap:
    """Один разрыв между твоим сайтом и конкурентом."""
    factor: str
    yours: str
    theirs: str
    priority: int
    advice: str


@dataclass
class DeconstructionResult:
    your_url: str
    competitor_url: str
    your_profile: Optional[CitationProfile] = None
    competitor_profile: Optional[CitationProfile] = None
    gaps: list[Gap] = field(default_factory=list)
    error: Optional[str] = None


# ------------------------------------------------------------
# 2. СРАВНЕНИЕ ПРОФИЛЕЙ
# ------------------------------------------------------------
def _compare_article_profiles(your: CitationProfile, comp: CitationProfile) -> list[Gap]:
    """Сравнение профилей для статей (как было)."""
    gaps: list[Gap] = []

    if comp.direct_answer_present and not your.direct_answer_present:
        gaps.append(Gap(
            factor="direct_answer",
            yours=f"нет (длина: {your.direct_answer_length} слов)",
            theirs=f"есть ({comp.direct_answer_length} слов)",
            priority=1,
            advice="Добавь прямой ответ в первые 1–3 абзаца после H1 (10–80 слов).",
        ))

    if comp.faq_present and not your.faq_present:
        gaps.append(Gap(
            factor="faq",
            yours="нет",
            theirs=f"есть ({comp.faq_count} вопросов)",
            priority=1,
            advice=f"Добавь FAQ-блок ({comp.faq_count} вопросов) с ответами в 2–3 предложения.",
        ))

    if comp.has_faq_schema and not your.has_faq_schema:
        gaps.append(Gap(
            factor="faq_schema",
            yours="нет",
            theirs="есть (FAQPage)",
            priority=2,
            advice="Добавь JSON-LD разметку FAQPage для FAQ-блока.",
        ))

    if comp.has_howto_schema and not your.has_howto_schema:
        gaps.append(Gap(
            factor="howto_schema",
            yours="нет",
            theirs="есть (HowTo)",
            priority=3,
            advice="Если на странице есть инструкция — добавь HowTo-разметку.",
        ))

    if "NewsArticle" in comp.schema_types and "NewsArticle" not in your.schema_types:
        gaps.append(Gap(
            factor="newsarticle_schema",
            yours=", ".join(your.schema_types) or "нет",
            theirs=", ".join(comp.schema_types),
            priority=2,
            advice="Добавь JSON-LD разметку NewsArticle (headline, datePublished, author) — Алиса лучше понимает новости.",
        ))

    if comp.h2_count > your.h2_count + 2:
        gaps.append(Gap(
            factor="h2_structure",
            yours=str(your.h2_count),
            theirs=str(comp.h2_count),
            priority=2,
            advice=f"Разбей контент на больше H2 (у конкурента {comp.h2_count}, у тебя {your.h2_count}).",
        ))

    if comp.h3_count > your.h3_count + 5:
        gaps.append(Gap(
            factor="h3_structure",
            yours=str(your.h3_count),
            theirs=str(comp.h3_count),
            priority=2,
            advice=f"Разбей блоки на подразделы H3 (у конкурента {comp.h3_count}, у тебя {your.h3_count}).",
        ))

    if comp.question_headings > your.question_headings + 1:
        gaps.append(Gap(
            factor="question_headings",
            yours=str(your.question_headings),
            theirs=str(comp.question_headings),
            priority=2,
            advice="Переформулируй часть H2/H3 в вопросы («Что такое…», «Как…»).",
        ))

    if comp.tables_with_numbers and not your.tables_with_numbers:
        gaps.append(Gap(
            factor="tables",
            yours=f"таблиц: {your.tables_count}",
            theirs=f"таблиц: {comp.tables_count} (с цифрами)",
            priority=2,
            advice="Добавь таблицу с цифрами/ценами/характеристиками — Алиса их выхватывает.",
        ))

    if comp.facts_density > your.facts_density + 0.10:
        gaps.append(Gap(
            factor="facts_density",
            yours=f"{your.facts_density:.2f}",
            theirs=f"{comp.facts_density:.2f}",
            priority=2,
            advice="Добавь конкретные цифры/факты в текст (доля предложений с цифрами выше у конкурента).",
        ))

    gaps.sort(key=lambda g: g.priority)
    return gaps


def _compare_landing_profiles(your: CitationProfile, comp: CitationProfile) -> list[Gap]:
    """Сравнение профилей для лендингов."""
    gaps: list[Gap] = []

    if comp.landing_cta_count > your.landing_cta_count:
        gaps.append(Gap(
            factor="landing_cta_count",
            yours=str(your.landing_cta_count),
            theirs=str(comp.landing_cta_count),
            priority=1,
            advice=f"Добавь CTA-кнопки (у конкурента {comp.landing_cta_count}, у тебя {your.landing_cta_count}).",
        ))

    if comp.landing_hero_has_benefit and not your.landing_hero_has_benefit:
        gaps.append(Gap(
            factor="landing_hero_has_benefit",
            yours="нет", theirs="есть",
            priority=1,
            advice="В первый экран добавь конкретную выгоду: цифру, срок, скидку или гарантию.",
        ))

    if comp.landing_hero_has_subheadline and not your.landing_hero_has_subheadline:
        gaps.append(Gap(
            factor="landing_hero_has_subheadline",
            yours="нет", theirs="есть",
            priority=2,
            advice="Добавь подзаголовок под H1: одно предложение, раскрывающее оффер.",
        ))

    if comp.landing_social_proof_count > your.landing_social_proof_count:
        gaps.append(Gap(
            factor="landing_social_proof_count",
            yours=str(your.landing_social_proof_count),
            theirs=str(comp.landing_social_proof_count),
            priority=2,
            advice="Добавь блок соцдоказательств: отзывы, кейсы, логотипы клиентов.",
        ))

    if comp.landing_video_present and not your.landing_video_present:
        gaps.append(Gap(
            factor="landing_video_present",
            yours="нет", theirs="есть",
            priority=2,
            advice="Добавь видео (YouTube/VK/Vimeo) — оно повышает доверие и время на странице.",
        ))

    if comp.landing_meta_desc_length > your.landing_meta_desc_length + 20:
        gaps.append(Gap(
            factor="landing_meta_desc_length",
            yours=str(your.landing_meta_desc_length),
            theirs=str(comp.landing_meta_desc_length),
            priority=2,
            advice="Расширь meta description до 140–160 символов, добавь выгоду и призыв.",
        ))

    if comp.landing_blocks_count > your.landing_blocks_count + 1:
        gaps.append(Gap(
            factor="landing_blocks_count",
            yours=str(your.landing_blocks_count),
            theirs=str(comp.landing_blocks_count),
            priority=3,
            advice=f"Разбей страницу на больше смысловых блоков (у конкурента {comp.landing_blocks_count}).",
        ))

    if comp.landing_images_with_alt > your.landing_images_with_alt + 1:
        gaps.append(Gap(
            factor="landing_images_with_alt",
            yours=str(your.landing_images_with_alt),
            theirs=str(comp.landing_images_with_alt),
            priority=3,
            advice="Добавь alt-тексты к картинкам — это и SEO, и доступность.",
        ))

    gaps.sort(key=lambda g: g.priority)
    return gaps


def _compare_profiles(
    your: CitationProfile,
    comp: CitationProfile,
    mode: str = "article",
) -> list[Gap]:
    """Сравнение профилей: article (как было) или landing."""
    if mode == "landing":
        return _compare_landing_profiles(your, comp)
    return _compare_article_profiles(your, comp)


# ------------------------------------------------------------
# 3. ГЛАВНАЯ ТОЧКА ВХОДА
# ------------------------------------------------------------
def deconstruct(your_url: str, competitor_url: str, mode: str = "article") -> DeconstructionResult:
    result = DeconstructionResult(your_url=your_url, competitor_url=competitor_url)

    your_profile = build_profile(your_url, mode=mode)
    comp_profile = build_profile(competitor_url, mode=mode)

    result.your_profile = your_profile
    result.competitor_profile = comp_profile

    if your_profile.error:
        result.error = f"Твой сайт: {your_profile.error}"
        return result
    if comp_profile.error:
        result.error = f"Конкурент: {comp_profile.error}"
        return result

    result.gaps = _compare_profiles(your_profile, comp_profile, mode=mode)
    return result


# ------------------------------------------------------------
# 4. СРАВНЕНИЕ С ПАТТЕРНОМ (JSON)
# ------------------------------------------------------------
PATTERNS_DIR = Path(__file__).resolve().parent.parent / "parsers"


def _load_pattern(pattern_name: str, mode: str = "article") -> CitationProfile:
    """Загружает паттерн из JSON и превращает в CitationProfile."""
    path = PATTERNS_DIR / f"pattern_{pattern_name}.json"
    if not path.exists():
        raise FileNotFoundError(f"Паттерн не найден: {path}")
    data = json.loads(path.read_text(encoding="utf-8"))
    # убираем mode из JSON, если он там есть, чтобы не конфликтовал
    payload = {k: v for k, v in data.items() if k != "mode"}
    return CitationProfile(mode=mode, **payload)


def compare_with_pattern(your_url: str, pattern_name: str, mode: str = "article") -> DeconstructionResult:
    """Сравнивает твой профиль с паттерном (JSON)."""
    result = DeconstructionResult(
        your_url=your_url,
        competitor_url=f"pattern://{pattern_name}",
    )

    your_profile = build_profile(your_url, mode=mode)
    result.your_profile = your_profile

    if your_profile.error:
        result.error = f"Твой сайт: {your_profile.error}"
        return result

    try:
        pattern_profile = _load_pattern(pattern_name, mode=mode)
    except FileNotFoundError as e:
        result.error = str(e)
        return result

    result.competitor_profile = pattern_profile
    result.gaps = _compare_profiles(your_profile, pattern_profile, mode=mode)
    return result


# ------------------------------------------------------------
# 5. CLI-ЗАПУСК
# ------------------------------------------------------------
if __name__ == "__main__":
    import sys

    if len(sys.argv) < 3:
        print("Использование: python -m core.deconstructor <твой_URL> <URL_конкурента> [article|landing]")
        sys.exit(1)

    mode = sys.argv[3] if len(sys.argv) > 3 else "article"
    res = deconstruct(sys.argv[1], sys.argv[2], mode=mode)
    if res.error:
        print("ОШИБКА:", res.error)
        sys.exit(1)

    print(f"Твой сайт: {res.your_url}")
    print(f"Конкурент: {res.competitor_url}")
    print(f"Режим: {mode}")
    print(f"Разрывов найдено: {len(res.gaps)}\n")
    for g in res.gaps:
        print(f"[{g.priority}] {g.factor}: у тебя = {g.yours}, у конкурента = {g.theirs}")
        print(f"    → {g.advice}\n")