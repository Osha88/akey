# core/batch.py
# ============================================================
# AKey — пакетная обработка списка URL
# Блоки:
#   1. Импорты
#   2. Модели данных
#   3. Обработка одного URL
#   4. Пакетная обработка списка
#   5. Сохранение в CSV
#   6. CLI-запуск
# ============================================================

# ------------------------------------------------------------
# 1. ИМПОРТЫ
# ------------------------------------------------------------
import csv
import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional

from core.deconstructor import deconstruct
from core.generator import generate
from llm.qwen_client import QwenClient


# ------------------------------------------------------------
# 2. МОДЕЛИ ДАННЫХ
# ------------------------------------------------------------
@dataclass
class BatchItem:
    """Результат обработки одного URL."""
    url: str
    competitor_url: str
    gaps_count: int = 0
    gap_factors: str = ""          # через запятую: facts_density,h2_structure
    facts_before: str = ""
    facts_after_hint: str = ""     # что сгенерировал Qwen
    h2_suggestions: str = ""
    questions: str = ""
    error: Optional[str] = None


@dataclass
class BatchResult:
    items: list[BatchItem] = field(default_factory=list)
    total: int = 0
    errors: int = 0


# ------------------------------------------------------------
# 3. ОБРАБОТКА ОДНОГО URL
# ------------------------------------------------------------
def process_one(url: str, competitor_url: str, qwen: QwenClient) -> BatchItem:
    """Прогоняет один URL: деконструктор → генератор. Возвращает BatchItem."""
    item = BatchItem(url=url, competitor_url=competitor_url)

    dec = deconstruct(url, competitor_url)
    if dec.error:
        item.error = dec.error
        return item

    item.gaps_count = len(dec.gaps)
    item.gap_factors = ",".join(g.factor for g in dec.gaps)

    # Факты «до» — из профиля
    if dec.your_profile:
        item.facts_before = f"{dec.your_profile.facts_density:.3f}"

    if not dec.gaps:
        return item

    gen = generate(dec, qwen=qwen)
    if gen.error:
        item.error = gen.error
        return item

    for frag in gen.fragments:
        if frag.factor == "facts_density":
            item.facts_after_hint = frag.content[:500]
        elif frag.factor == "h2_structure":
            item.h2_suggestions = frag.content[:500]
        elif frag.factor == "question_headings":
            item.questions = frag.content[:500]

    return item


# ------------------------------------------------------------
# 4. ПАКЕТНАЯ ОБРАБОТКА СПИСКА
# ------------------------------------------------------------
def batch_process(
    pairs: list[tuple[str, str]],
    qwen: Optional[QwenClient] = None,
) -> BatchResult:
    """
    pairs — список (твой_URL, URL_конкурента).
    Для каждого — деконструктор + генератор.
    """
    qwen = qwen or QwenClient()
    result = BatchResult(total=len(pairs))

    for i, (url, comp_url) in enumerate(pairs, 1):
        print(f"[{i}/{len(pairs)}] {url} vs {comp_url}")
        item = process_one(url, comp_url, qwen)
        if item.error:
            result.errors += 1
            print(f"  ОШИБКА: {item.error}")
        else:
            print(f"  Разрывов: {item.gaps_count} ({item.gap_factors})")
        result.items.append(item)

    return result


# ------------------------------------------------------------
# 5. СОХРАНЕНИЕ В CSV
# ------------------------------------------------------------
def save_csv(result: BatchResult, path: str = "data/batch_result.csv") -> Path:
    """Сохраняет результат в CSV для просмотра в Excel."""
    out = Path(path)
    out.parent.mkdir(parents=True, exist_ok=True)

    with out.open("w", newline="", encoding="utf-8-sig") as f:
        writer = csv.writer(f, delimiter=";")
        writer.writerow([
            "URL", "Конкурент", "Разрывов", "Факторы",
            "facts_before", "Факты (Qwen)", "H2 (Qwen)", "Вопросы (Qwen)", "Ошибка",
        ])
        for item in result.items:
            writer.writerow([
                item.url,
                item.competitor_url,
                item.gaps_count,
                item.gap_factors,
                item.facts_before,
                item.facts_after_hint,
                item.h2_suggestions,
                item.questions,
                item.error or "",
            ])
    return out


# ------------------------------------------------------------
# 6. CLI-ЗАПУСК
# ------------------------------------------------------------
if __name__ == "__main__":
    # Список пар: (твой_URL, URL_конкурента). Пока 5 — для теста.
    PAIRS = [
        ("http://localhost/news/single.php?id=30&lang=ru", "https://www.cnews.ru/news/top/2026-09-01_vlasti_hoteli_oshtrafovat"),
        ("http://localhost/news/single.php?id=30&lang=ru", "https://rb.ru/news/ii-brauzer-arc-prekratit-rabotu-v-dekabre-2026-goda-razrabotchiki-pereklyuchilis-na-bolee-bezopasnyj-analog/"),
        # Добавь свои 3 пары ниже:
        # ("http://localhost/news/single.php?id=31&lang=ru", "https://..."),
        # ("http://localhost/news/single.php?id=32&lang=ru", "https://..."),
        # ("http://localhost/news/single.php?id=33&lang=ru", "https://..."),
    ]

    print(f"Пакетная обработка: {len(PAIRS)} пар\n")
    res = batch_process(PAIRS)
    csv_path = save_csv(res, "data/batch_result.csv")

    print(f"\nГотово. Ошибок: {res.errors} из {res.total}")
    print(f"Результат: {csv_path}")
    print("Открой CSV в Excel — там все фрагменты для вставки.")