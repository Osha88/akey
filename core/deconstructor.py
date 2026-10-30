# core/deconstructor.py
# ============================================================
# AKey — деконструктор: сравнение профилей двух страниц
# Блоки:
#   1. Модели данных (Gap, DeconstructionResult)
#   2. Сравнение профилей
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
def _compare_profiles(your: CitationProfile, comp: CitationProfile) -> list[Gap]:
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


# ------------------------------------------------------------
# 3. ГЛАВНАЯ ТОЧКА ВХОДА
# ------------------------------------------------------------
def deconstruct(your_url: str, competitor_url: str) -> DeconstructionResult:
    result = DeconstructionResult(your_url=your_url, competitor_url=competitor_url)

    your_profile = build_profile(your_url)
    comp_profile = build_profile(competitor_url)

    result.your_profile = your_profile
    result.competitor_profile = comp_profile

    if your_profile.error:
        result.error = f"Твой сайт: {your_profile.error}"
        return result
    if comp_profile.error:
        result.error = f"Конкурент: {comp_profile.error}"
        return result

    result.gaps = _compare_profiles(your_profile, comp_profile)
    return result


# ------------------------------------------------------------
# 4. СРАВНЕНИЕ С ПАТТЕРНОМ (JSON)
# ------------------------------------------------------------
PATTERNS_DIR = Path(__file__).resolve().parent.parent / "parsers"


def _load_pattern(pattern_name: str) -> CitationProfile:
    """Загружает паттерн из JSON и превращает в CitationProfile."""
    path = PATTERNS_DIR / f"pattern_{pattern_name}.json"
    if not path.exists():
        raise FileNotFoundError(f"Паттерн не найден: {path}")
    data = json.loads(path.read_text(encoding="utf-8"))
    return CitationProfile(
        url=data.get("url", f"pattern://{pattern_name}"),
        h1=data.get("h1", ""),
        h2_count=data.get("h2_count", 0),
        h3_count=data.get("h3_count", 0),
        question_headings=data.get("question_headings", 0),
        direct_answer_present=data.get("direct_answer_present", False),
        direct_answer_length=data.get("direct_answer_length", 0),
        faq_present=data.get("faq_present", False),
        faq_count=data.get("faq_count", 0),
        tables_count=data.get("tables_count", 0),
        tables_with_numbers=data.get("tables_with_numbers", False),
        schema_types=data.get("schema_types", []),
        has_faq_schema=data.get("has_faq_schema", False),
        has_howto_schema=data.get("has_howto_schema", False),
        facts_density=data.get("facts_density", 0.0),
    )


def compare_with_pattern(your_url: str, pattern_name: str) -> DeconstructionResult:
    """Сравнивает твой профиль с паттерном (JSON)."""
    result = DeconstructionResult(
        your_url=your_url,
        competitor_url=f"pattern://{pattern_name}",
    )

    your_profile = build_profile(your_url)
    result.your_profile = your_profile

    if your_profile.error:
        result.error = f"Твой сайт: {your_profile.error}"
        return result

    try:
        pattern_profile = _load_pattern(pattern_name)
    except FileNotFoundError as e:
        result.error = str(e)
        return result

    result.competitor_profile = pattern_profile
    result.gaps = _compare_profiles(your_profile, pattern_profile)
    return result


# ------------------------------------------------------------
# 5. CLI-ЗАПУСК
# ------------------------------------------------------------
if __name__ == "__main__":
    import sys

    if len(sys.argv) < 3:
        print("Использование: python -m core.deconstructor <твой_URL> <URL_конкурента>")
        sys.exit(1)

    res = deconstruct(sys.argv[1], sys.argv[2])
    if res.error:
        print("ОШИБКА:", res.error)
        sys.exit(1)

    print(f"Твой сайт: {res.your_url}")
    print(f"Конкурент: {res.competitor_url}")
    print(f"Разрывов найдено: {len(res.gaps)}\n")
    for g in res.gaps:
        print(f"[{g.priority}] {g.factor}: у тебя = {g.yours}, у конкурента = {g.theirs}")
        print(f"    → {g.advice}\n")