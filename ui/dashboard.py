# ui/dashboard.py
# ============================================================
# AKey — дашборд: выбор сценария + переключение
# ============================================================

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import streamlit as st

st.set_page_config(page_title="AKey — анализ цитируемости", layout="wide")
st.title("AKey — анализ цитируемости в Алисе")
st.caption("Выбери сценарий → вставь URL → получи список задач")

# ------------------------------------------------------------
# Выбор сценария
# ------------------------------------------------------------
if "scenario" not in st.session_state:
    st.session_state["scenario"] = None

if st.session_state["scenario"] is None:
    st.subheader("Что сравниваем?")

    col1, col2, col3 = st.columns(3)

    with col1:
        with st.container(border=True):
            st.markdown("### 📰 Статья vs Статья")
            st.caption("URL vs URL (статьи): H1, H2, H3, FAQ, таблицы, Schema")
            if st.button("Выбрать", key="pick_article", use_container_width=True):
                st.session_state["scenario"] = "article_vs_article"
                st.rerun()

    with col2:
        with st.container(border=True):
            st.markdown("### 🏠 Лендинг vs Лендинг")
            st.caption("URL vs URL (лендинги): CTA, hero, соцдоказательства, видео")
            if st.button("Выбрать", key="pick_landing", use_container_width=True):
                st.session_state["scenario"] = "landing_vs_landing"
                st.rerun()

    with col3:
        with st.container(border=True):
            st.markdown("### 📝 Текст vs Конкурент")
            st.caption("Черновик vs URL или текст vs текст")
            if st.button("Выбрать", key="pick_text", use_container_width=True):
                st.session_state["scenario"] = "text_vs_competitor"
                st.rerun()

    st.divider()
    col4, col5, col6 = st.columns(3)

    with col4:
        with st.container(border=True):
            st.markdown("### 📎 Файл vs Конкурент")
            st.caption("DOCX/PDF vs URL")
            if st.button("Выбрать", key="pick_file", use_container_width=True):
                st.session_state["scenario"] = "file_vs_competitor"
                st.rerun()

    with col5:
        with st.container(border=True):
            st.markdown("### 📰 Статья vs Паттерн")
            st.caption("URL vs эталон (JSON): Коммерсант, CNews, РБК")
            if st.button("Выбрать", key="pick_article_pattern", use_container_width=True):
                st.session_state["scenario"] = "article_vs_pattern"
                st.rerun()

    with col6:
        with st.container(border=True):
            st.markdown("### 🏠 Лендинг vs Паттерн")
            st.caption("⚠️ В разработке (нет эталона)")
            st.button("Выбрать", key="pick_landing_pattern", disabled=True, use_container_width=True)

# ------------------------------------------------------------
# Работа в сценарии
# ------------------------------------------------------------
else:
    scenario = st.session_state["scenario"]

    if st.button("← Назад к выбору", key="back_to_choice"):
        st.session_state["scenario"] = None
        st.rerun()

    st.divider()

    if scenario == "article_vs_article":
        from ui.scenarios.article_vs_article import render
        render()
    elif scenario == "landing_vs_landing":
        from ui.scenarios.landing_vs_landing import render
        render()
    elif scenario == "text_vs_competitor":
        from ui.scenarios.text_vs_competitor import render
        render()
    elif scenario == "file_vs_competitor":
        from ui.scenarios.file_vs_competitor import render
        render()
    elif scenario == "article_vs_pattern":
        from ui.scenarios.article_vs_pattern import render
        render()