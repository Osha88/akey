# ui/components/gaps_view.py
# ============================================================
# AKey — общий компонент: карточки с градиентом + экспорт в expander
# (JSON сырой, JSON человеческий, HTML-отчёт, CSV)
# ============================================================

import io
import csv
import json
import streamlit as st


def _priority_badge(p: int) -> str:
    colors = {1: "#e94560", 2: "#f4a261", 3: "#2a9d8f"}
    labels = {1: "Критично", 2: "Средне", 3: "Низко"}
    color = colors.get(p, "#888")
    return (
        f'<span style="background:{color};color:#fff;padding:2px 8px;'
        f'border-radius:4px;font-size:12px;font-weight:600;">'
        f'{p} · {labels.get(p, "")}</span>'
    )


# ------------------------------------------------------------
# Экспорты
# ------------------------------------------------------------
def _gaps_to_json(gaps: list, mode: str) -> str:
    data = {
        "mode": mode,
        "total": len(gaps),
        "gaps": [
            {
                "priority": g.priority,
                "factor": g.factor,
                "yours": g.yours,
                "theirs": g.theirs,
                "advice": g.advice,
            }
            for g in gaps
        ],
    }
    return json.dumps(data, ensure_ascii=False, indent=2)


def _gaps_to_human_json(gaps: list, mode: str) -> str:
    data = {
        "mode": mode,
        "total": len(gaps),
        "gaps": [
            {
                "priority": g.priority,
                "factor": g.factor,
                "title": FACTOR_HUMAN.get(g.factor, {}).get("title", g.factor),
                "yours": g.yours,
                "theirs": g.theirs,
                "why": FACTOR_HUMAN.get(g.factor, {}).get("why", g.advice),
                "how": FACTOR_HUMAN.get(g.factor, {}).get("how", []),
                "check": FACTOR_HUMAN.get(g.factor, {}).get("check", ""),
            }
            for g in gaps
        ],
    }
    return json.dumps(data, ensure_ascii=False, indent=2)


def _gaps_to_html(gaps: list, mode: str) -> str:
    rows = ""
    for g in gaps:
        human = FACTOR_HUMAN.get(g.factor, {})
        title = human.get("title", g.factor)
        why = human.get("why", g.advice)
        how = "<br>".join(human.get("how", []))
        rows += f"""
        <tr>
            <td>{g.priority}</td>
            <td><b>{title}</b></td>
            <td>{g.yours}</td>
            <td>{g.theirs}</td>
            <td>{why}<br><br><b>Что делать:</b><br>{how}</td>
        </tr>
        """
    return f"""<!DOCTYPE html>
<html><head><meta charset="utf-8"><title>Отчет AKey</title>
<style>
body {{ font-family: Arial, sans-serif; margin: 40px; background: #f9f9f9; }}
h1 {{ color: #333; }}
table {{ border-collapse: collapse; width: 100%; background: #fff; }}
th, td {{ border: 1px solid #ddd; padding: 12px; text-align: left; }}
th {{ background: #e94560; color: #fff; }}
tr:nth-child(even) {{ background: #f2f2f2; }}
</style></head>
<body>
<h1>Отчет AKey (режим: {mode})</h1>
<p>Всего разрывов: {len(gaps)}</p>
<table>
<tr><th>Приоритет</th><th>Фактор</th><th>У тебя</th><th>У конкурента</th><th>Совет</th></tr>
{rows}
</table>
</body></html>"""


def _gaps_to_csv(gaps: list, mode: str) -> bytes:
    buf = io.StringIO()
    writer = csv.writer(buf, delimiter=";")
    writer.writerow(["Приоритет", "Фактор", "У тебя", "У конкурента", "Совет"])
    for g in gaps:
        writer.writerow([g.priority, g.factor, g.yours, g.theirs, g.advice])
    return ("\ufeff" + buf.getvalue()).encode("utf-8")


# ------------------------------------------------------------
# Человеческие описания факторов
# ------------------------------------------------------------
FACTOR_HUMAN = {
    # ----- ЛЕНДИНГ -----
    "landing_cta_count": {
        "title": "CTA-кнопки (призыв к действию)",
        "why": "У конкурента больше кнопок «Купить», «Заказать», «Узнать». Это помогает посетителю быстрее понять, что делать.",
        "how": [
            "Открой index.html (или шаблон лендинга).",
            "Добавь CTA-кнопку в ключевые блоки: hero, после отзывов, в футере.",
            "Пример: <button class='btn btn--primary'>Купить книгу</button>",
        ],
        "check": "python -m parsers.html_parser \"URL\" landing → landing_cta_count",
    },
    "landing_hero_has_benefit": {
        "title": "Выгода в первом экране",
        "why": "В первом экране должна быть конкретика: цифра, срок, скидка или гарантия. Это удерживает посетителя.",
        "how": [
            "Открой hero-блок (первый экран).",
            "Добавь конкретную выгоду: «9 изданий», «Скидка 20%», «Доставка за 2 дня».",
            "Пример: <p class='hero__subtitle'>9 изданий Габриель Оши — выберите свою книгу.</p>",
        ],
        "check": "python -m parsers.html_parser \"URL\" landing → landing_hero_has_benefit",
    },
    "landing_hero_has_subheadline": {
        "title": "Подзаголовок под H1",
        "why": "Подзаголовок раскрывает оффер (что именно предлагаешь) за 5 секунд.",
        "how": [
            "Найди H1 в hero.",
            "Добавь сразу под ним <p> с одним предложением: что и для кого.",
            "Пример: <p>9 книг: 3 о ИИ, 6 художественных. Для читателей и детей.</p>",
        ],
        "check": "python -m parsers.html_parser \"URL\" landing → landing_hero_has_subheadline",
    },
    "landing_social_proof_count": {
        "title": "Соцдоказательства (отзывы, кейсы, цифры)",
        "why": "Отзывы, кейсы, логотипы, цифры повышают доверие. У конкурента их больше — есть что показать.",
        "how": [
            "Добавь блок «Что говорят читатели» с 3–5 отзывами.",
            "Или блок «Книги в цифрах» (9 изданий, 3 о ИИ, 6 художественных).",
            "Пример: <blockquote>«Отличная книга!» <cite>— Иван П.</cite></blockquote>",
        ],
        "check": "python -m parsers.html_parser \"URL\" landing → landing_social_proof_count",
    },
    "landing_video_present": {
        "title": "Видео на странице",
        "why": "Видео повышает доверие и время на странице. У конкурента есть — у тебя нет.",
        "how": [
            "Добавь видео (YouTube/VK/Vimeo) в hero или после отзывов.",
            "Пример: <iframe src='https://www.youtube.com/embed/...'></iframe>",
        ],
        "check": "python -m parsers.html_parser \"URL\" landing → landing_video_present",
    },
    "landing_meta_desc_length": {
        "title": "Meta description (140–160 символов)",
        "why": "Meta description — это описание в поиске. 140–160 символов — оптимально.",
        "how": [
            "Открой <head> в index.html.",
            "Найди <meta name='description' content='...'>.",
            "Замени на 140–160 символов с выгодой и призывом.",
            "Пример: <meta name='description' content='Книги Габриель Оши об ИИ и будущем: 9 изданий — выберите свою книгу.'>",
        ],
        "check": "python -m parsers.html_parser \"URL\" landing → landing_meta_desc_length",
    },
    "landing_blocks_count": {
        "title": "Количество смысловых блоков",
        "why": "У конкурента больше блоков (секций) на странице — есть что показать: «Как купить», «FAQ», «Отзывы».",
        "how": [
            "Добавь 1–2 блока: «Как купить», «FAQ», «Отзывы».",
            "Пример: <section class='faq'><h2>FAQ</h2>...</section>",
        ],
        "check": "python -m parsers.html_parser \"URL\" landing → landing_blocks_count",
    },
    "landing_images_with_alt": {
        "title": "Alt-тексты у картинок",
        "why": "Алиса лучше понимает картинки с alt → выше шанс цитирования. У конкурента больше картинок с alt.",
        "how": [
            "Открой index.html.",
            "Найди <img> без alt (или с пустым alt='').",
            "Добавь: alt='Обложка книги «...» — Габриель Оши'.",
            "Пример: <img src='cover.jpg' alt='Обложка книги «Беседы с ИИ. Том 1»'>",
        ],
        "check": "python -m parsers.html_parser \"URL\" landing → landing_images_with_alt",
    },
    # ----- СТАТЬЯ -----
    "direct_answer": {
        "title": "Прямой ответ после H1",
        "why": "Алиса ищет прямой ответ в первых 1–3 абзацах (10–80 слов). У конкурента он есть — у тебя нет.",
        "how": [
            "Открой статью.",
            "После H1 добавь 1–3 абзаца с прямым ответом на вопрос заголовка.",
            "Пример: <p>Краткий ответ: ...</p>",
        ],
        "check": "python -m parsers.html_parser \"URL\" article → direct_answer_present",
    },
    "faq": {
        "title": "FAQ-блок",
        "why": "FAQ помогает Алисе отвечать на вопросы. У конкурента есть — у тебя нет.",
        "how": [
            "Добавь блок «Частые вопросы» с 3–5 вопросами и ответами.",
            "Пример: <h2>FAQ</h2><h3>Вопрос?</h3><p>Ответ.</p>",
        ],
        "check": "python -m parsers.html_parser \"URL\" article → faq_present",
    },
    "faq_schema": {
        "title": "Schema FAQPage",
        "why": "JSON-LD разметка FAQPage помогает Алисе понять FAQ-блок.",
        "how": [
            "Добавь JSON-LD в <head>.",
            "Пример: <script type='application/ld+json'>{'@context':'https://schema.org','@type':'FAQPage',...}</script>",
        ],
        "check": "python -m parsers.html_parser \"URL\" article → has_faq_schema",
    },
    "howto_schema": {
        "title": "Schema HowTo",
        "why": "JSON-LD разметка HowTo помогает Алисе понять инструкцию.",
        "how": [
            "Если на странице есть инструкция — добавь HowTo-разметку.",
            "Пример: <script type='application/ld+json'>{'@type':'HowTo',...}</script>",
        ],
        "check": "python -m parsers.html_parser \"URL\" article → has_howto_schema",
    },
    "newsarticle_schema": {
        "title": "Schema NewsArticle",
        "why": "Алиса лучше понимает новости с NewsArticle-разметкой.",
        "how": [
            "Добавь JSON-LD NewsArticle (headline, datePublished, author).",
        ],
        "check": "python -m parsers.html_parser \"URL\" article → schema_types",
    },
    "h2_structure": {
        "title": "Больше H2-подзаголовков",
        "why": "У конкурента больше H2 — текст лучше структурирован, Алиса легче читает.",
        "how": [
            "Разбей текст на блоки с H2-подзаголовками (2–5 слов).",
            "Пример: H2: Как это работает",
        ],
        "check": "python -m parsers.html_parser \"URL\" article → h2_count",
    },
    "h3_structure": {
        "title": "Больше H3-подзаголовков",
        "why": "H3 дробят блоки на подразделы — Алиса лучше понимает структуру.",
        "how": [
            "Разбей блоки на подразделы H3 (2–5 слов).",
            "Пример: H3: Шаг 1. Выберите книгу",
        ],
        "check": "python -m parsers.html_parser \"URL\" article → h3_count",
    },
    "question_headings": {
        "title": "Заголовки-вопросы",
        "why": "Алиса любит вопросы («Что такое…», «Как…») — выше шанс цитирования.",
        "how": [
            "Переформулируй часть H2/H3 в вопросы.",
            "Пример: H2: Что такое нейросеть?",
        ],
        "check": "python -m parsers.html_parser \"URL\" article → question_headings",
    },
    "tables": {
        "title": "Таблица с цифрами",
        "why": "Таблицы с цифрами Алиса выхватывает лучше, чем текст.",
        "how": [
            "Добавь таблицу с ценами, характеристиками или сравнением.",
            "Пример: <table><tr><td>Том 1</td><td>198 ₽</td></tr></table>",
        ],
        "check": "python -m parsers.html_parser \"URL\" article → tables_with_numbers",
    },
    "facts_density": {
        "title": "Плотность фактов",
        "why": "У конкурента больше цифр и фактов в тексте — Алиса их цитирует.",
        "how": [
            "Добавь 3–5 конкретных цифр: даты, суммы, проценты, версии.",
            "Пример: «В 2025 году вышло 3 книги общим тиражом 10 000 экземпляров».",
        ],
        "check": "python -m parsers.html_parser \"URL\" article → facts_density",
    },
}


def render_gaps(gaps: list, mode: str = "article") -> None:
    """Карточки с градиентом + экспорт в expander (JSON, HTML, CSV)."""
    if not gaps:
        st.success("Разрывов нет — профили совпали.")
        return

    st.subheader(f"📋 Задачи (режим: {mode}, всего: {len(gaps)})")

    # ----- Экспорты в expander -----
    with st.expander("⬇️ Скачать отчёт", expanded=False):
        col1, col2 = st.columns(2)
        with col1:
            st.download_button(
                "JSON (сырой)",
                data=_gaps_to_json(gaps, mode).encode("utf-8"),
                file_name=f"gaps_{mode}.json",
                mime="application/json",
                use_container_width=True,
            )
            st.download_button(
                "JSON (человеческий)",
                data=_gaps_to_human_json(gaps, mode).encode("utf-8"),
                file_name=f"gaps_{mode}_human.json",
                mime="application/json",
                use_container_width=True,
            )
        with col2:
            st.download_button(
                "HTML-отчёт (для клиента)",
                data=_gaps_to_html(gaps, mode).encode("utf-8"),
                file_name=f"otchet_{mode}.html",
                mime="text/html",
                use_container_width=True,
            )
            st.download_button(
                "CSV (для Excel)",
                data=_gaps_to_csv(gaps, mode),
                file_name=f"gaps_{mode}.csv",
                mime="text/csv",
                use_container_width=True,
            )

    st.divider()

    # ----- Карточки с градиентом (чёрный → серый) -----
    for g in gaps:
        human = FACTOR_HUMAN.get(g.factor, {})
        title = human.get("title", g.factor)
        why = human.get("why", g.advice)
        how = human.get("how", [])
        check = human.get("check", "")

        # HTML-карточка с градиентом
        card_html = f"""
        <div style="
            background: linear-gradient(135deg, #1c1c28 0%, #2a2a3a 100%);
            border-radius: 12px;
            padding: 20px;
            margin-bottom: 16px;
            border: 1px solid #333;
            box-shadow: 0 4px 12px rgba(0,0,0,0.3);
        ">
            <div style="margin-bottom: 10px;">
                {_priority_badge(g.priority)} &nbsp; <b style="color:#fff;">{title}</b>
            </div>
            <div style="display: flex; gap: 24px; margin-bottom: 12px;">
                <div><span style="color:#9a9aae;">У тебя:</span> <b style="color:#fff;">{g.yours}</b></div>
                <div><span style="color:#9a9aae;">У конкурента:</span> <b style="color:#fff;">{g.theirs}</b></div>
            </div>
            <div style="color:#ccc; margin-bottom: 8px;"><b>Почему:</b> {why}</div>
            <div style="color:#ccc;">
                <b>Что делать:</b>
                <ul style="margin: 6px 0 0 18px;">
                    {''.join(f'<li>{step}</li>' for step in how)}
                </ul>
            </div>
            {f'<div style="color:#9a9aae; margin-top:8px;"><b>Как проверить:</b> <code>{check}</code></div>' if check else ''}
        </div>
        """
        st.markdown(card_html, unsafe_allow_html=True)