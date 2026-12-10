# ui/scenarios/text_vs_competitor.py
# ============================================================
# AKey — сценарий: Текст vs Конкурент (URL) или Текст vs Текст
# ============================================================

import streamlit as st

from parsers.html_parser import build_profile
from parsers.text_parser import build_profile_from_text
from core.deconstructor import _compare_profiles
from ui.components.gaps_view import render_gaps
from ui.components.check_button import render_check_button


def render() -> None:
    st.header("📝 Текст vs Конкурент")
    st.caption("Вставь черновик → сравни с конкурентом (URL) или с другим текстом.")

    compare_mode = st.radio(
        "С чем сравниваем?",
        ["С URL конкурента", "С другим текстом"],
        key="t_vs_c_mode",
        horizontal=True,
    )

    material_type = st.selectbox(
        "Тип материала",
        ["Статья", "Лендинг"],
        key="t_vs_c_type",
    )
    mode = "landing" if material_type == "Лендинг" else "article"

    st.subheader("📄 Твой текст")
    your_text = st.text_area(
        "Вставь свой черновик",
        height=200,
        key="t_vs_c_your_text",
        placeholder="Вставь текст сюда...",
    )

    if compare_mode == "С URL конкурента":
        st.subheader("🎯 Конкурент")
        col1, col2 = st.columns([4, 1])
        with col1:
            comp_url = st.text_input("URL конкурента", key="t_vs_c_comp_url")
        with col2:
            st.write("")
            st.write("")
            render_check_button(comp_url, mode=mode, key="t_vs_c_check_comp")
        second_text = None
    else:
        st.subheader("🎯 Второй текст")
        second_text = st.text_area(
            "Вставь второй текст для сравнения",
            height=200,
            key="t_vs_c_second_text",
            placeholder="Вставь второй текст сюда...",
        )
        comp_url = None

    if st.button("🔍 Проверить разрывы", type="primary", key="t_vs_c_run"):
        if not your_text.strip():
            st.warning("Вставь свой текст.")
            return

        with st.status("Строим профили...", expanded=True) as status:
            st.write("📄 Профиль твоего текста...")
            your_profile = build_profile_from_text(your_text)
            if your_profile.error:
                status.update(label=f"Ошибка: {your_profile.error}", state="error")
                st.error(f"Твой текст: {your_profile.error}")
                return

            if compare_mode == "С URL конкурента":
                if not comp_url.strip():
                    status.update(label="Нет URL конкурента", state="error")
                    st.warning("Вставь URL конкурента.")
                    return
                st.write("🎯 Профиль конкурента...")
                comp_profile = build_profile(comp_url, mode=mode)
                if comp_profile.error:
                    status.update(label=f"Ошибка: {comp_profile.error}", state="error")
                    st.error(f"Конкурент: {comp_profile.error}")
                    return
            else:
                if not second_text.strip():
                    status.update(label="Нет второго текста", state="error")
                    st.warning("Вставь второй текст.")
                    return
                st.write("🎯 Профиль второго текста...")
                comp_profile = build_profile_from_text(second_text)
                if comp_profile.error:
                    status.update(label=f"Ошибка: {comp_profile.error}", state="error")
                    st.error(f"Второй текст: {comp_profile.error}")
                    return

            st.write("📊 Сравниваем...")
            gaps = _compare_profiles(your_profile, comp_profile, mode=mode)
            status.update(label=f"Готово: {len(gaps)} разрывов", state="complete")

        st.session_state["t_vs_c_gaps"] = gaps
        st.session_state["t_vs_c_result_mode"] = mode

    if "t_vs_c_gaps" in st.session_state:
     render_gaps(st.session_state["t_vs_c_gaps"], mode=st.session_state.get("t_vs_c_result_mode", "article"))