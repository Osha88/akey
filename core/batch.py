# core/batch.py
# ============================================================
# AKey — пакетная обработка списка URL (article | landing)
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
import argparse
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
    mode: str = "article"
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
    mode: str = "article"


# ------------------------------------------------------------
# 3. ОБРАБОТКА ОДНОГО URL
# ------------------------------------------------------------
def process_one(
    url: str,
    competitor_url: str,
    qwen: QwenClient,
    mode: str = "article",
) -> BatchItem:
    """Прогоняет один URL: деконструктор → генератор. Возвращает BatchItem."""
    item = BatchItem(url=url, competitor_url=competitor_url, mode=mode)

    dec = deconstruct(url, competitor_url, mode=mode)
    if dec.error:
        item.error = dec.error
        return item

    item.gaps_count = len(dec.gaps)
    item.gap_factors = ",".join(g.factor for g in dec.gaps)

    # Факты «до» — из профиля (для лендинга тоже полезно)
    if dec.your_profile:
        item.facts_before = f"{dec.your_profile.facts_density:.3f}"

    if not dec.gaps:
        return item

    gen = generate(dec, mode=mode, qwen=qwen)
    if gen.error:
        item.error = gen.error
        return item

    # Раскладываем фрагменты по полям (для статьи и лендинга — разные факторы)
    for frag in gen.fragments:
        if frag.factor == "facts_density":
            item.facts_after_hint = frag.content[:500]
        elif frag.factor == "h2_structure":
            item.h2_suggestions = frag.content[:500]
        elif frag.factor == "question_headings":
            item.questions = frag.content[:500]
        elif mode == "landing":
            # Для лендинга складываем всё в facts_after_hint (одно поле для Qwen-вывода)
            if not item.facts_after_hint:
                item.facts_after_hint = f"[{frag.factor}] {frag.content[:500]}"
            else:
                item.facts_after_hint += f"\n\n[{frag.factor}] {frag.content[:500]}"

    return item


# ------------------------------------------------------------
# 4. ПАКЕТНАЯ ОБРАБОТКА СПИСКА
# ------------------------------------------------------------
def batch_process(
    pairs: list[tuple[str, str]],
    mode: str = "article",
    qwen: Optional[QwenClient] = None,
) -> BatchResult:
    """
    pairs — список (твой_URL, URL_конкурента).
    mode — "article" | "landing".
    Для каждого — деконструктор + генератор.
    """
    qwen = qwen or QwenClient()
    result = BatchResult(total=len(pairs), mode=mode)

    for i, (url, comp_url) in enumerate(pairs, 1):
        print(f"[{i}/{len(pairs)}] ({mode}) {url} vs {comp_url}")
        item = process_one(url, comp_url, qwen, mode=mode)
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
            "Режим", "URL", "Конкурент", "Разрывов", "Факторы",
            "facts_before", "Факты (Qwen)", "H2 (Qwen)", "Вопросы (Qwen)", "Ошибка",
        ])
        for item in result.items:
            writer.writerow([
                item.mode,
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
    parser = argparse.ArgumentParser(description="AKey batch: article | landing")
    parser.add_argument(
        "--mode", choices=["article", "landing"], default="article",
        help="Тип обрабатываемых страниц (по умолчанию article)",
    )
    parser.add_argument(
        "--out", default="data/batch_result.csv",
        help="Путь к CSV-результату",
    )
    args = parser.parse_args()

    # Список пар: (твой_URL, URL_конкурента). Пока 5 — для теста.
    PAIRS = [
        ("http://localhost/news/single.php?id=30&lang=ru", "https://www.cnews.ru/news/top/2026-09-01_vlasti_hoteli_oshtrafovat"),
        ("http://localhost/news/single.php?id=30&lang=ru", "https://rb.ru/news/ii-brauzer-arc-prekratit-rabotu-v-dekabre-2026-goda-razrabotchiki-pereklyuchilis-na-bolee-bezopasnyj-analog/"),
        # Добавь свои 3 пары ниже:
        # ("http://localhost/news/single.php?id=31&lang=ru", "https://..."),
        # ("http://localhost/news/single.php?id=32&lang=ru", "https://..."),
        # ("http://localhost/news/single.php?id=33&lang=ru", "https://..."),
    ]

    print(f"Пакетная обработка: {len(PAIRS)} пар, режим = {args.mode}\n")
    res = batch_process(PAIRS, mode=args.mode)
    csv_path = save_csv(res, args.out)

    print(f"\nГотово. Ошибок: {res.errors} из {res.total}")
    print(f"Результат: {csv_path}")
    print("Открой CSV в Excel — там все фрагменты для вставки.")