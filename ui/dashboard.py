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

    col1, col2 = st.columns(2)

    with col1:
        with st.container(border=True):
            st.markdown("### 📰 Статья vs Статья")
            st.caption("H1, H2, H3, FAQ, таблицы, Schema, facts_density")
            if st.button("Выбрать", key="pick_article", use_container_width=True):
                st.session_state["scenario"] = "article_vs_article"
                st.rerun()

    with col2:
        with st.container(border=True):
            st.markdown("### 🏠 Лендинг vs Лендинг")
            st.caption("CTA, hero, соцдоказательства, видео, картинки, блоки, meta")
            if st.button("Выбрать", key="pick_landing", use_container_width=True):
                st.session_state["scenario"] = "landing_vs_landing"
                st.rerun()

    st.divider()
    st.caption("Сценарии «Статья vs Паттерн», «Лендинг vs Паттерн», «Текст vs Конкурент», «Файл vs Конкурент» — в разработке.")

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