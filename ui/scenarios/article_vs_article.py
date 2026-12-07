# ui/scenarios/article_vs_article.py
import streamlit as st

from parsers.html_parser import build_profile
from core.deconstructor import DeconstructionResult, _compare_profiles
from ui.components.gaps_view import render_gaps
from ui.components.check_button import render_check_button


def render() -> None:
    st.header("📰 Статья vs Статья")
    st.caption("Сравнивает H1, H2, H3, FAQ, таблицы, Schema, facts_density, question_headings.")

    col1, col2 = st.columns([4, 1])
    with col1:
        your_url = st.text_input("Твой URL (статья)", key="a_vs_a_your_url")
    with col2:
        st.write("")
        st.write("")
        render_check_button(your_url, mode="article", key="a_vs_a_check_your")

    col1, col2 = st.columns([4, 1])
    with col1:
        comp_url = st.text_input("Конкурент (URL)", key="a_vs_a_comp_url")
    with col2:
        st.write("")
        st.write("")
        render_check_button(comp_url, mode="article", key="a_vs_a_check_comp")

    if st.button("🔍 Проверить разрывы", type="primary", key="a_vs_a_run"):
        if not your_url.strip():
            st.warning("Вставь свой URL.")
            return
        if not comp_url.strip():
            st.warning("Вставь URL конкурента.")
            return

        with st.status("Строим профили...", expanded=True) as status:
            st.write("📄 Профиль твоего материала...")
            your_profile = build_profile(your_url, mode="article")
            if your_profile.error:
                status.update(label=f"Ошибка: {your_profile.error}", state="error")
                st.error(f"Твой материал: {your_profile.error}")
                return

            st.write("🎯 Профиль конкурента...")
            comp_profile = build_profile(comp_url, mode="article")
            if comp_profile.error:
                status.update(label=f"Ошибка: {comp_profile.error}", state="error")
                st.error(f"Конкурент: {comp_profile.error}")
                return

            st.write("📊 Сравниваем...")
            gaps = _compare_profiles(your_profile, comp_profile, mode="article")
            status.update(label=f"Готово: {len(gaps)} разрывов", state="complete")

        st.session_state["a_vs_a_gaps"] = gaps

    if "a_vs_a_gaps" in st.session_state:
        render_gaps(st.session_state["a_vs_a_gaps"], mode="article")