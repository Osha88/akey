# ui/dashboard.py
# ============================================================
# AKey — дашборд анализа цитируемости в Алисе
# Блоки:
#   1. Импорты и sys.path
#   2. Константы и настройки
#   3. Утилиты
#   4. Заголовок
#   5. Блок ввода: URL / файл / текст + тип + паттерн + конкуренты
#   6. Блок «Проверить разрывы» (один конкурент)
#   6.2. Блок «Сравнить со всеми»
#   7. Блок «Сгенерировать фрагменты» (под конкурента)
#   8. Блок «Перепроверка до/после»
# ============================================================

# ------------------------------------------------------------
# 1. ИМПОРТЫ И SYS.PATH
# ------------------------------------------------------------
import sys
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import streamlit as st

from core.deconstructor import deconstruct
from core.generator import generate


# ------------------------------------------------------------
# 2. КОНСТАНТЫ И НАСТРОЙКИ
# ------------------------------------------------------------
HISTORY_DIR = Path("data/history")
HISTORY_DIR.mkdir(parents=True, exist_ok=True)


# ------------------------------------------------------------
# 3. УТИЛИТЫ
# ------------------------------------------------------------
def _safe_filename(url: str, tag: str) -> str:
    safe = re.sub(r"[^a-zA-Z0-9._-]", "_", url)[:80]
    return f"{safe}_{tag}.json"


def _save_profile(url: str, profile: dict, tag: str = "before") -> None:
    path = HISTORY_DIR / _safe_filename(url, tag)
    path.write_text(json.dumps(profile, ensure_ascii=False, indent=2), encoding="utf-8")


def _load_profile(url: str, tag: str = "before") -> dict | None:
    path = HISTORY_DIR / _safe_filename(url, tag)
    if path.exists():
        return json.loads(path.read_text(encoding="utf-8"))
    return None


# ------------------------------------------------------------
# 4. ЗАГОЛОВОК
# ------------------------------------------------------------
st.set_page_config(page_title="AKey — присутствие в нейроответах", layout="wide")
st.title("AKey — анализ цитируемости в Алисе")
st.caption("Замок → деконструктор → генератор → перепроверка")


# ------------------------------------------------------------
# 5. БЛОК ВВОДА: URL / ФАЙЛ / ТЕКСТ + ТИП + ПАТТЕРН + КОНКУРЕНТЫ
# ------------------------------------------------------------
col1, col2 = st.columns([5, 1])
with col1:
    your_url = st.text_input("Ваш материал (URL)", value="", key="your_url_input")
with col2:
    st.write("")
    st.write("")
    if st.button("Очистить", key="clear_your_url"):
        st.session_state["your_url_input"] = ""
        st.rerun()

uploaded_file = st.file_uploader(
    "Или загрузи файл со своего ПК (DOCX, PDF)",
    type=["docx", "pdf"],
    key="file_uploader",
)

if uploaded_file is not None:
    st.info(f"Загружен файл: {uploaded_file.name} ({uploaded_file.size} байт)")

your_text = st.text_area(
    "Или вставь текст вручную",
    value="",
    height=200,
    key="your_text_input",
)

st.markdown("**Или сравни с паттерном:**")

col_type, col_pattern = st.columns(2)
with col_type:
    material_type = st.selectbox(
        "Тип материала",
        ["Новость", "Статья", "Обзор", "Инструкция", "Аналитика", "Лендинг"],
        key="material_type",
    )

PATTERNS_BY_TYPE = {
    "Новость": ["Коммерсант", "CNews", "RB.ru"],
    "Статья": ["Гарден", "sdelano.media"],
    "Обзор": ["sdelano.media", "antiplagiat.ru"],
    "Инструкция": ["Habr", "Stack Overflow"],
    "Аналитика": ["РБК", "Ведомости"],
    "Лендинг": ["Tilda", "Webflow", "Custom"],
}

with col_pattern:
    pattern_name = st.selectbox(
        "Паттерн",
        PATTERNS_BY_TYPE.get(material_type, []),
        key="pattern_name",
    )

PATTERN_KEYS = {
    "Коммерсант": "kommersant",
    "CNews": "cnews",
    "RB.ru": "rb",
    "Гарден": "garden",
    "sdelano.media": "sdelano",
    "antiplagiat.ru": "antiplagiat",
    "Habr": "habr",
    "Stack Overflow": "stackoverflow",
    "РБК": "rbc",
    "Ведомости": "vedomosti",
    # лендинги
    "Tilda": "tilda_landing",
    "Webflow": "webflow_landing",
    "Custom": "custom_landing",
}

# Режим: один раз вычисляем из типа материала
mode = "landing" if material_type == "Лендинг" else "article"

# Кнопка «Проверить соответствие паттерну»
if st.button("Проверить соответствие паттерну", key="check_pattern"):
    from core.deconstructor import _load_pattern, _compare_profiles, DeconstructionResult
    from parsers.html_parser import build_profile
    from parsers.text_parser import build_profile_from_text
    from parsers.file_parser import build_profile_from_file

    pattern_key = PATTERN_KEYS.get(pattern_name, pattern_name.lower().replace(" ", "_"))

    if uploaded_file is not None:
        with st.spinner(f"Читаем файл {uploaded_file.name}..."):
            your_profile = build_profile_from_file(uploaded_file)
    elif your_text.strip():
        your_profile = build_profile_from_text(your_text)
    elif your_url.strip():
        your_profile = build_profile(your_url, mode=mode)
    else:
        st.warning("Вставь URL, текст или загрузи файл.")
        st.stop()

    if your_profile.error:
        st.error(f"Твой материал: {your_profile.error}")
        st.stop()

    try:
        pattern_profile = _load_pattern(pattern_key, mode=mode)
    except FileNotFoundError as e:
        st.error(str(e))
        st.stop()

    res = DeconstructionResult(
        your_url=your_profile.url,
        competitor_url=f"pattern://{pattern_key}",
        your_profile=your_profile,
        competitor_profile=pattern_profile,
    )
    res.gaps = _compare_profiles(your_profile, pattern_profile, mode=mode)

    st.session_state["pattern_res"] = {
        "gaps": [
            {"factor": g.factor, "yours": g.yours, "theirs": g.theirs, "priority": g.priority, "advice": g.advice}
            for g in res.gaps
        ],
        "pattern_key": pattern_key,
        "pattern_name": pattern_name,
        "mode": mode,
        "your_profile": your_profile.to_dict(),
    }

# Вывод таблицы (снаружи кнопки)
if st.session_state.get("pattern_res"):
    res_data = st.session_state["pattern_res"]
    st.success(f"Guideline с паттерном «{res_data['pattern_name']}»: {len(res_data['gaps'])}")
    if res_data["gaps"]:
        rows = [
            {
                "Приоритет": g["priority"],
                "Фактор": g["factor"],
                "У тебя": g["yours"],
                "В паттерне": g["theirs"],
                "Совет": g["advice"],
            }
            for g in res_data["gaps"]
        ]
        st.dataframe(rows, use_container_width=True)

# Кнопка генерации (снаружи первой кнопки)
if st.session_state.get("pattern_res"):
    if st.button("Сгенерировать правки под паттерн", key="gen_pattern"):
        from core.generator import generate_for_pattern
        from core.models import CitationProfile
        import docx

        res_data = st.session_state["pattern_res"]
        pattern_key = res_data["pattern_key"]
        res_mode = res_data.get("mode", "article")

        your_profile = CitationProfile(**res_data["your_profile"])

        if uploaded_file is not None:
            your_text_for_gen = "\n".join(p.text for p in docx.Document(uploaded_file).paragraphs)
        elif your_text.strip():
            your_text_for_gen = your_text
        else:
            st.warning("Нужен файл или текст.")
            st.stop()

        with st.spinner("Генерируем правки через Qwen..."):
            gen = generate_for_pattern(your_profile, pattern_key, your_text_for_gen, mode=res_mode)

        if gen.error:
            st.session_state["pattern_gen_error"] = gen.error
            st.session_state["pattern_gen_fragments"] = []
        else:
            st.session_state["pattern_gen_error"] = None
            st.session_state["pattern_gen_fragments"] = [
                {"title": f.title, "gap": f.gap_before, "content": f.content, "factor": f.factor}
                for f in gen.fragments
            ]

# Вывод фрагментов (снаружи)
if st.session_state.get("pattern_gen_error"):
    st.error(st.session_state["pattern_gen_error"])

if st.session_state.get("pattern_gen_fragments"):
    st.subheader("Правки под паттерн")
    for frag in st.session_state["pattern_gen_fragments"]:
        st.subheader(frag["title"])
        st.caption(f"Разрыв: {frag['gap']}")
        st.text_area(
            "Фрагмент",
            frag["content"],
            height=150,
            key=f"pattern_frag_{frag['factor']}",
        )

st.divider()

# --- СТАРАЯ СХЕМА: конкуренты ---
st.markdown("**Конкуренты (сравнение с конкретным URL):**")

if "competitors" not in st.session_state:
    st.session_state.competitors = []

if st.button("➕ Добавить конкурента", key="add_competitor"):
    st.session_state.competitors.append("")
    st.rerun()

for i, comp in enumerate(st.session_state.competitors):
    col_a, col_b = st.columns([5, 1])
    with col_a:
        st.session_state.competitors[i] = st.text_input(
            f"Конкурент {i+1}",
            value=comp,
            key=f"comp_{i}",
            label_visibility="collapsed",
        )
    with col_b:
        if st.button("✖", key=f"del_{i}"):
            st.session_state.competitors.pop(i)
            st.rerun()

comp_url = st.session_state.competitors[0] if st.session_state.competitors else ""


# ------------------------------------------------------------
# 6. БЛОК «ПРОВЕРИТЬ РАЗРЫВЫ» (ОДИН КОНКУРЕНТ)
# ------------------------------------------------------------
if st.button("Проверить разрывы", type="primary"):
    use_text = bool(your_text.strip())

    if not use_text and not your_url.strip():
        st.warning("Вставь URL или текст своего материала.")
    elif not comp_url.strip():
        st.warning("Нет URL конкурента (добавь хотя бы одного).")
    else:
        with st.spinner("Строим профили и сравниваем..."):
            if use_text:
                from parsers.text_parser import build_profile_from_text
                from parsers.html_parser import build_profile
                from core.deconstructor import DeconstructionResult, _compare_profiles

                your_profile = build_profile_from_text(your_text)
                comp_profile = build_profile(comp_url, mode=mode)

                if your_profile.error:
                    st.error(f"Твой текст: {your_profile.error}")
                    st.stop()
                if comp_profile.error:
                    st.error(f"Конкурент: {comp_profile.error}")
                    st.stop()

                res = DeconstructionResult(
                    your_url="text://manual",
                    competitor_url=comp_url,
                    your_profile=your_profile,
                    competitor_profile=comp_profile,
                )
                res.gaps = _compare_profiles(your_profile, comp_profile, mode=mode)
            else:
                res = deconstruct(your_url, comp_url, mode=mode)

        if res.error:
            st.error(res.error)
        else:
            st.success(f"Разрывов найдено: {len(res.gaps)}")

            if res.your_profile:
                _save_profile(res.your_url, res.your_profile.to_dict(), tag="before")

            if res.gaps:
                rows = [
                    {
                        "Приоритет": g.priority,
                        "Фактор": g.factor,
                        "У тебя": g.yours,
                        "У конкурента": g.theirs,
                        "Совет": g.advice,
                    }
                    for g in res.gaps
                ]
                st.dataframe(rows, use_container_width=True)
            else:
                st.info("Разрывов нет — профили совпали.")


# ------------------------------------------------------------
# 6.2. БЛОК «СРАВНИТЬ СО ВСЕМИ»
# ------------------------------------------------------------
st.divider()
st.subheader("Сравнить со всеми конкурентами")
st.caption("Берёт всех конкурентов из списка выше и прогоняет каждого.")

if st.button("Сравнить со всеми", key="compare_all"):
    competitors = [c for c in st.session_state.competitors if c.strip()]
    if not your_url.strip():
        st.warning("Вставь URL своего сайта.")
    elif not competitors:
        st.warning("Нет URL конкурентов.")
    else:
        rows = []
        for comp in competitors:
            with st.spinner(f"Сравниваем с {comp[:60]}..."):
                res = deconstruct(your_url, comp, mode=mode)
            if res.error:
                rows.append({
                    "Конкурент": comp,
                    "Разрывов": "ОШИБКА",
                    "Факторы": res.error,
                })
            else:
                rows.append({
                    "Конкурент": comp,
                    "Разрывов": len(res.gaps),
                    "Факторы": ", ".join(g.factor for g in res.gaps) or "—",
                })
        st.dataframe(rows, use_container_width=True)


# ------------------------------------------------------------
# 7. БЛОК «СГЕНЕРИРОВАТЬ ФРАГМЕНТЫ» (ПОД КОНКУРЕНТА)
# ------------------------------------------------------------
st.divider()
st.subheader("Сгенерировать фрагменты (под конкурента)")

if st.button("Сгенерировать фрагменты", key="gen_fragments"):
    if not your_url.strip():
        st.warning("Вставь URL своего сайта.")
    elif not comp_url.strip():
        st.warning("Нет URL конкурента (добавь хотя бы одного).")
    else:
        with st.spinner("Генерируем через Qwen..."):
            dec = deconstruct(your_url, comp_url, mode=mode)

            if dec.error:
                st.error(dec.error)
            else:
                gen = generate(dec, mode=mode)
                if gen.error:
                    st.error(gen.error)
                else:
                    for frag in gen.fragments:
                        st.subheader(frag.title)
                        st.caption(f"Разрыв: {frag.gap_before}")
                        st.text_area(
                            "Фрагмент",
                            frag.content,
                            height=150,
                            key=f"frag_{frag.factor}",
                        )


# ------------------------------------------------------------
# 8. БЛОК «ПЕРЕПРОВЕРКА ДО/ПОСЛЕ»
# ------------------------------------------------------------
st.divider()
st.subheader("Перепроверка (до/после)")

if st.button("Перепроверить и сравнить", key="recheck"):
    if not your_url.strip():
        st.warning("Вставь URL своего сайта.")
    elif not comp_url.strip():
        st.warning("Нет URL конкурента (добавь хотя бы одного).")
    else:
        with st.spinner("Строим новый профиль..."):
            res = deconstruct(your_url, comp_url, mode=mode)

        if res.error:
            st.error(res.error)
        else:
            before = _load_profile(your_url, tag="before")
            after = res.your_profile.to_dict() if res.your_profile else None

            if before and after:
                if mode == "landing":
                    keys = (
                        "landing_cta_count",
                        "landing_hero_has_benefit",
                        "landing_hero_has_subheadline",
                        "landing_social_proof_count",
                        "landing_video_present",
                        "landing_meta_desc_length",
                        "landing_blocks_count",
                        "landing_images_with_alt",
                    )
                else:
                    keys = (
                        "h2_count",
                        "h3_count",
                        "question_headings",
                        "facts_density",
                        "faq_present",
                        "tables_count",
                    )
                compare = [
                    {"Показатель": k, "До": before.get(k), "После": after.get(k)}
                    for k in keys
                ]
                st.dataframe(compare, use_container_width=True)
            else:
                st.warning(
                    "Нет сохранённого профиля 'до'. "
                    "Сначала нажми «Проверить разрывы», потом правь сайт, потом — сюда."
                )