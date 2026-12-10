# ui/scenarios/file_vs_competitor.py
# ============================================================
# AKey — сценарий: Файл (DOCX/PDF) vs Конкурент (URL)
# ============================================================

import streamlit as st

from parsers.html_parser import build_profile
from parsers.file_parser import build_profile_from_file
from core.deconstructor import _compare_profiles
from ui.components.gaps_view import render_gaps
from ui.components.check_button import render_check_button


def render() -> None:
    st.header("📎 Файл vs Конкурент")
    st.caption("Загрузи DOCX/PDF → сравни с конкурентом (URL).")

    material_type = st.selectbox(
        "Тип материала",
        ["Статья", "Лендинг"],
        key="f_vs_c_type",
    )
    mode = "landing" if material_type == "Лендинг" else "article"

    st.subheader("📄 Твой файл")
    uploaded_file = st.file_uploader(
        "Загрузи DOCX или PDF",
        type=["docx", "pdf"],
        key="f_vs_c_file",
    )

    st.subheader("🎯 Конкурент")
    col1, col2 = st.columns([4, 1])
    with col1:
        comp_url = st.text_input("URL конкурента", key="f_vs_c_comp_url")
    with col2:
        st.write("")
        st.write("")
        render_check_button(comp_url, mode=mode, key="f_vs_c_check_comp")

    if st.button("🔍 Проверить разрывы", type="primary", key="f_vs_c_run"):
        if uploaded_file is None:
            st.warning("Загрузи файл.")
            return
        if not comp_url.strip():
            st.warning("Вставь URL конкурента.")
            return

        with st.status("Строим профили...", expanded=True) as status:
            st.write(f"📄 Профиль файла {uploaded_file.name}...")
            your_profile = build_profile_from_file(uploaded_file)
            if your_profile.error:
                status.update(label=f"Ошибка: {your_profile.error}", state="error")
                st.error(f"Твой файл: {your_profile.error}")
                return

            st.write("🎯 Профиль конкурента...")
            comp_profile = build_profile(comp_url, mode=mode)
            if comp_profile.error:
                status.update(label=f"Ошибка: {comp_profile.error}", state="error")
                st.error(f"Конкурент: {comp_profile.error}")
                return

            st.write("📊 Сравниваем...")
            gaps = _compare_profiles(your_profile, comp_profile, mode=mode)
            status.update(label=f"Готово: {len(gaps)} разрывов", state="complete")

        st.session_state["f_vs_c_gaps"] = gaps
        st.session_state["f_vs_c_mode"] = mode

    if "f_vs_c_gaps" in st.session_state:
        render_gaps(st.session_state["f_vs_c_gaps"], mode=st.session_state.get("f_vs_c_mode", "article"))