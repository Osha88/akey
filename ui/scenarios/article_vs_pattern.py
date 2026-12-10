# ui/scenarios/article_vs_pattern.py
# ============================================================
# AKey — сценарий: Статья (URL) vs Паттерн (JSON)
# ============================================================

import streamlit as st

from parsers.html_parser import build_profile
from core.deconstructor import _load_pattern, _compare_profiles
from ui.components.gaps_view import render_gaps
from ui.components.check_button import render_check_button

PATTERNS = {
    "Коммерсант": "kommersant",
    "CNews": "cnews",
    "RB.ru": "rb",
    "РБК": "rbc",
    "Ведомости": "vedomosti",
}


def render() -> None:
    st.header("📰 Статья vs Паттерн")
    st.caption("Сравни свою статью (URL) с эталоном (JSON).")

    col1, col2 = st.columns([4, 1])
    with col1:
        your_url = st.text_input("Твой URL (статья)", key="a_vs_p_your_url")
    with col2:
        st.write("")
        st.write("")
        render_check_button(your_url, mode="article", key="a_vs_p_check_your")

    pattern_name = st.selectbox("Паттерн (эталон)", list(PATTERNS.keys()), key="a_vs_p_pattern")
    pattern_key = PATTERNS[pattern_name]

    if st.button("🔍 Сравнить с паттерном", type="primary", key="a_vs_p_run"):
        if not your_url.strip():
            st.warning("Вставь свой URL.")
            return

        with st.status("Строим профиль и сравниваем...", expanded=True) as status:
            st.write("📄 Профиль твоей статьи...")
            your_profile = build_profile(your_url, mode="article")
            if your_profile.error:
                status.update(label=f"Ошибка: {your_profile.error}", state="error")
                st.error(f"Твой материал: {your_profile.error}")
                return

            st.write(f"🎯 Загружаем паттерн «{pattern_name}»...")
            try:
                pattern_profile = _load_pattern(pattern_key, mode="article")
            except FileNotFoundError as e:
                status.update(label="Паттерн не найден", state="error")
                st.error(str(e))
                return

            st.write("📊 Сравниваем...")
            gaps = _compare_profiles(your_profile, pattern_profile, mode="article")
            status.update(label=f"Готово: {len(gaps)} разрывов", state="complete")

        st.session_state["a_vs_p_gaps"] = gaps

    if "a_vs_p_gaps" in st.session_state:
        render_gaps(st.session_state["a_vs_p_gaps"], mode="article")