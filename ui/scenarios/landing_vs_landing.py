# ui/scenarios/landing_vs_landing.py
import streamlit as st

from parsers.html_parser import build_profile
from core.deconstructor import _compare_profiles
from ui.components.gaps_view import render_gaps
from ui.components.check_button import render_check_button


def render() -> None:
    st.header("🏠 Лендинг vs Лендинг")
    st.caption("Сравнивает CTA, hero, соцдоказательства, видео, картинки, блоки, meta.")

    force_playwright = st.checkbox(
        "Форсировать Playwright (для JS-сайтов)",
        value=False,
        key="l_vs_l_playwright",
    )

    col1, col2 = st.columns([4, 1])
    with col1:
        your_url = st.text_input("Твой URL (лендинг)", key="l_vs_l_your_url")
    with col2:
        st.write("")
        st.write("")
        render_check_button(your_url, mode="landing", key="l_vs_l_check_your")

    col1, col2 = st.columns([4, 1])
    with col1:
        comp_url = st.text_input("Конкурент (URL)", key="l_vs_l_comp_url")
    with col2:
        st.write("")
        st.write("")
        render_check_button(comp_url, mode="landing", key="l_vs_l_check_comp")

    if st.button("🔍 Проверить разрывы", type="primary", key="l_vs_l_run"):
        if not your_url.strip():
            st.warning("Вставь свой URL.")
            return
        if not comp_url.strip():
            st.warning("Вставь URL конкурента.")
            return

        with st.status("Строим профили...", expanded=True) as status:
            st.write("📄 Профиль твоего лендинга...")
            your_profile = build_profile(your_url, mode="landing")
            if your_profile.error:
                status.update(label=f"Ошибка: {your_profile.error}", state="error")
                st.error(f"Твой лендинг: {your_profile.error}")
                return

            st.write("🎯 Профиль конкурента...")
            comp_profile = build_profile(comp_url, mode="landing")
            if comp_profile.error:
                status.update(label=f"Ошибка: {comp_profile.error}", state="error")
                st.error(f"Конкурент: {comp_profile.error}")
                return

            st.write("📊 Сравниваем...")
            gaps = _compare_profiles(your_profile, comp_profile, mode="landing")
            status.update(label=f"Готово: {len(gaps)} разрывов", state="complete")

        st.session_state["l_vs_l_gaps"] = gaps

    if "l_vs_l_gaps" in st.session_state:
        render_gaps(st.session_state["l_vs_l_gaps"], mode="landing")