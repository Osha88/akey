# AKey — STATUS (на 30.10.2026)

## Что работает (проверено на реальных данных)

### Парсинг
- **HTML** (`parsers/html_parser.py`): H1/H2/H3, FAQ, таблицы, Schema (JSON-LD), `facts_density`, `direct_answer`.
- **DOCX** (`parsers/file_parser.py`): стили Word (`Heading 1/2/3`, `Заголовок 1/2/3`), таблицы (`doc.tables`).
- **PDF** (`parsers/file_parser.py`): текстовый слой (`page.get_text()`), таблицы (`page.find_tables()`).
- **Текст** (`parsers/text_parser.py`): HTML-теги, Markdown (`#`/`##`/`###`), Word-метки (`[Heading N]`, `[Заголовок N]`), таблицы (`[TABLE]`).

### Деконструктор (`core/deconstructor.py`)
- 10 факторов: `direct_answer`, `faq`, `faq_schema`, `howto_schema`, `newsarticle_schema`, `h2_structure`, `h3_structure`, `question_headings`, `tables`, `facts_density`.
- Приоритеты (1 = критично, 2 = средне, 3 = низко).
- Сравнение **с конкурентом** (`deconstruct`) и **с паттерном** (`compare_with_pattern`).

### Паттерны (`data/patterns/` или `parsers/`)
- `pattern_kommersant.json` — эталон «Новость — Коммерсант»:
  - `h2_count: 5`, `h3_count: 17`, `question_headings: 2`;
  - `direct_answer_present: true`, `direct_answer_length: 74`;
  - `tables_count: 1`, `tables_with_numbers: true`;
  - `facts_density: 0.55`;
  - `schema_types: [NewsArticle, WebPage, BreadcrumbList]`.

### Генератор (`core/generator.py`)
- `generate()` — под **конкурента** (H2, H3, факты).
- `generate_for_pattern()` — под **паттерн** (H2, H3, факты).
- Qwen через Yandex AI Studio (`qwen3.6-35b-a3b`), `reasoning_effort: "none"`.

### Дашборд (`ui/dashboard.py`)
- Ввод: URL / файл (DOCX, PDF) / текст.
- Тип материала + паттерн (выпадающие списки).
- «Проверить соответствие паттерну» → таблица Guideline.
- «Сгенерировать правки под паттерн» → H2, H3, факты (через `st.session_state`).
- Старая схема: конкуренты (URL), «Проверить разрывы», «Сравнить со всеми», «Сгенерировать фрагменты», «Перепроверка до/после».

## Проверено на реальных данных (vsc1.docx)

| Разрыв | Было | Стало | Статус |
|---|---|---|---|
| `direct_answer` | 0 слов | ≈70 слов | ✅ закрыт |
| `question_headings` | 0 | 2 | ✅ закрыт |
| `h3_structure` | 0 | 2 | 🟡 сократился |
| `h2_structure` | 2 | 2 | 🟡 без изменений |
| `facts_density` | 0.04 | 0.08 | 🟡 вырос |
| `newsarticle_schema` | нет | есть (в паттерне) | ⚪ игнорируем (DOCX) |

**Генератор** выдал **3 фрагмента**: H2 (4), H3 (4), факты (3). **Работает.**

## Что в продакшн (потом)

- **OCR** для сканов PDF (Yandex Vision OCR, модель `table`).
- **`radar.py`** — ежедневная проверка цитат через Search API.
- **Универсальный** парсер (для любых CMS).
- **FastAPI** (API для интеграций).
- **Лендинг** `/akey/`.

## Стек

- Python 3.13, Streamlit 1.60, `httpx`, `BeautifulSoup` + `lxml`, `python-docx`, `pymupdf`.
- Qwen через Yandex AI Studio (OpenAI-совместимый endpoint).
- JSON-паттерны (`data/patterns/`).
- `.env`: `YANDEX_API_KEY`, `YANDEX_FOLDER_ID`.

## Контакты / ссылки

- AKey: `http://localhost/news/single.php?id=30&lang=ru` (тест).
- Паттерн: `pattern_kommersant.json`.
- Генератор: `core/generator.py` → `generate_for_pattern()`.

## Лендинг-модуль (готов, 05.12.2026)

### Что работает
- `core/models.py` — поля лендинга (`landing_cta_count`, `landing_hero_has_benefit`, `landing_social_proof_count`, `landing_video_present`, `landing_images_with_alt`, `landing_meta_desc_length`, `landing_blocks_count`) + `mode`.
- `parsers/html_parser.py` — `extract_landing_profile()`, `build_profile(url, mode="landing")`, `BENEFIT_RE` (изданий/книг/автор), `_find_social_proof` (приоритет: blockquote > класс > слова).
- `core/deconstructor.py` — `LANDING_FACTORS`, `_compare_landing_profiles()`, `mode` в `deconstruct`, `compare_with_pattern`, `_load_pattern`.
- `core/generator.py` — `LANDING_PROMPTS` (8 промптов), `generate(..., mode)`, `generate_for_pattern(..., mode)`.
- `ui/dashboard.py` — «Лендинг» в списке типов, `mode` прокинут везде.

### Проверено на реальных данных
- `gabr_osha` (локально): `hero: True`, `social: 4`, `meta: 154`, `alt: 6`.
- Деконструктор с Лабиринтом: **2 разрыва** (meta 154 vs 306, alt 6 vs 178) — **ложные** (автор vs магазин), игнорируем.

### Что осталось
- `core/batch.py` — `--mode landing` (не применён).
- `parsers/pattern_tilda_landing.json` — эталон (не создан).
- `tests/test_landing.py` — smoke-тесты (не созданы).
- `ui/dashboard.py` — проверить в UI (не запускался после правок).

## Playwright (готов, 06.12.2026)

- `fetch_html_playwright()` — работает.
- Спарсились: Велсора (Next.js), ТК-Строй (Tilda), Tilda.cc (Tilda).
- Не спарсились: Литрес, Студия-М (`js_render_required` — `<h1>` внутри `<template>` или антибот).
- Fallback в `build_profile`: если httpx не смог → Playwright.

## Разрывы с конкурентами (все ложные)

- Лабиринт: 2 (meta 154 vs 306, alt 6 vs 174).
- Читай-город: 5 (cta, social, meta, blocks, alt).
- Велсора: 1 (alt 6 vs 13).
- ТК-Строй: 1 (meta 154 vs 239).

**Вывод:** все разрывы — ложные (магазин/конструктор vs автор). Сайт `gabr_osha` в порядке.