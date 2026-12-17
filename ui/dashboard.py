# ui/dashboard.py
# ============================================================
# AKey — дашборд: выбор сценария + гейт по авторизации + админка
# ============================================================

import sys
import base64
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import streamlit as st

# ------------------------------------------------------------
# Фон из bg/bg_1.jpg (base64) + overlay 0.6 + blur 2px
# ------------------------------------------------------------
def _get_bg_css() -> str:
    bg_path = ROOT / "bg" / "bg_1.jpg"
    if not bg_path.exists():
        return ""
    data = base64.b64encode(bg_path.read_bytes()).decode()
    return f"""
    <style>
    .stApp {{ position: relative; }}
    .stApp::before {{
        content: "";
        position: fixed; top: 0; left: 0; width: 100%; height: 100%;
        background-image: url("data:image/jpeg;base64,{data}");
        background-size: cover; background-position: center;
        filter: blur(2px); z-index: 0; pointer-events: none;
    }}
    .stApp::after {{
        content: "";
        position: fixed; top: 0; left: 0; width: 100%; height: 100%;
        background: rgba(0, 0, 0, 0.6); z-index: 1; pointer-events: none;
    }}
    .stApp > * {{ position: relative; z-index: 2; }}
    .stApp > header {{ background: transparent; z-index: 3; }}
    </style>
    """

st.markdown(_get_bg_css(), unsafe_allow_html=True)

st.set_page_config(page_title="Золотой ключик — аудит текста под нейросети", layout="wide")
st.title("Золотой ключик — аудит текста под нейросети: сделаем так, чтобы они вас увидели")
st.caption("Выбери сценарий → вставь URL → получи список задач")

# ------------------------------------------------------------
# Авторизация
# ------------------------------------------------------------
try:
    from auth import is_authenticated, render_login, render_register, render_logout, _load_users
    AUTH_AVAILABLE = True
except ImportError:
    AUTH_AVAILABLE = False

try:
    from ui.admin import render_admin
    ADMIN_AVAILABLE = True
except ImportError:
    ADMIN_AVAILABLE = False

def _gate() -> bool:
    if not AUTH_AVAILABLE:
        return True
    return is_authenticated()

def _is_admin() -> bool:
    if not AUTH_AVAILABLE or not is_authenticated():
        return False
    user = st.session_state.get("user", {})
    users = _load_users()
    return users.get(user.get("email", ""), {}).get("role") == "admin"

# ------------------------------------------------------------
# Функция отрисовки сценариев (ОБЪЯВЛЕНА ДО ВЫЗОВА)
# ------------------------------------------------------------
def _render_scenarios():
    if st.session_state.get("scenario") is None:
        st.subheader("Что сравниваем?")

        col1, col2, col3 = st.columns(3)

        with col1:
            with st.container(border=True):
                st.markdown("### 📰 Сравнить две статьи")
                st.caption(
                    "Сравни свою статью с конкурентом по ключевым факторам: H1–H3, FAQ, таблицы, "
                    "Schema.org и плотность фактов. Покажет, где ты отстаёшь (например, у конкурента "
                    "10 H2, а у тебя 1), и объяснит, что добавить. Подходит для SEO-специалистов и "
                    "владельцев сайтов, которые хотят, чтобы Алиса цитировала их текст."
                )
                if st.button("Выбрать", key="pick_article", use_container_width=True):
                    st.session_state["scenario"] = "article_vs_article"
                    st.rerun()

        with col2:
            with st.container(border=True):
                st.markdown("### 🏠 Сравнить два лендинга")
                st.caption(
                    "Сравни свой лендинг с конкурентом по CTA, hero-блоку, соцдоказательствам, видео, "
                    "картинкам и meta-тегам. Покажет, где ты проигрываешь (например, у конкурента 5 CTA, "
                    "а у тебя 1), и объяснит, что добавить. Подходит для владельцев сайтов и агентств."
                )
                if st.button("Выбрать", key="pick_landing", use_container_width=True):
                    st.session_state["scenario"] = "landing_vs_landing"
                    st.rerun()

        with col3:
            with st.container(border=True):
                st.markdown("### 📝 Проверить черновик")
                st.caption(
                    "Сравни свой черновик (текст) с конкурентом по URL или с другим текстом. Покажет "
                    "разрывы по H2, фактам, FAQ и плотности цифр, даже если ты ещё не опубликовал статью. "
                    "Подходит для любых форматов. Подходит для блогеров и копирайтеров, которые хотят "
                    "проверить текст до публикации. Быстро и точно."
                )
                if st.button("Выбрать", key="pick_text", use_container_width=True):
                    st.session_state["scenario"] = "text_vs_competitor"
                    st.rerun()

        st.divider()
        col4, col5, col6 = st.columns(3)

        with col4:
            with st.container(border=True):
                st.markdown("### 📎 Проверить файл")
                st.caption(
                    "Сравни свой файл (DOCX или PDF) с конкурентом по URL. Покажет разрывы по структуре, "
                    "фактам и FAQ, даже если исходник не в HTML. Работает с любыми документами. Подходит "
                    "для тех, кто пишет в Word или получает файлы от клиентов."
                )
                if st.button("Выбрать", key="pick_file", use_container_width=True):
                    st.session_state["scenario"] = "file_vs_competitor"
                    st.rerun()

        with col5:
            with st.container(border=True):
                st.markdown("### 📰 Сравнить с эталоном (статья)")
                st.caption(
                    "Сравни свою статью с эталоном (JSON-паттерном, например «Коммерсант»). Покажет, где "
                    "ты отстаёшь от «идеала» по H2, FAQ, Schema и фактам. Подходит для SEO-специалистов, "
                    "которые хотят стабильный ориентир, а не конкретного конкурента."
                )
                if st.button("Выбрать", key="pick_article_pattern", use_container_width=True):
                    st.session_state["scenario"] = "article_vs_pattern"
                    st.rerun()

        with col6:
            with st.container(border=True):
                st.markdown("### 🏠 Лендинг vs эталон")
                st.caption(
                    "Сравни свой лендинг с эталоном (JSON-паттерном). Покажем разрывы по CTA, hero, "
                    "соцдоказательствам и meta. ⚠️ В разработке (нет эталона)."
                )
                st.button("Выбрать", key="pick_landing_pattern", disabled=True, use_container_width=True)

    else:
        scenario = st.session_state["scenario"]

        if st.button("← Назад к выбору", key="back_to_choice"):
            st.session_state["scenario"] = None
            st.rerun()

        st.divider()

        if not _gate():
            st.warning("🔒 Чтобы запустить сравнение, войдите или зарегистрируйтесь (форма выше).")
            st.stop()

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

# ------------------------------------------------------------
# Форма входа/регистрации в шапке (если не авторизован) — УЗКАЯ
# ------------------------------------------------------------
if AUTH_AVAILABLE and not is_authenticated():
    col_left, col_mid, col_right = st.columns([1, 2, 1])
    with col_mid:
        with st.expander("🔐 Войти или зарегистрироваться", expanded=True):
            tab_login, tab_register = st.tabs(["Войти", "Зарегистрироваться"])
            with tab_login:
                render_login()
            with tab_register:
                render_register()
else:
    if AUTH_AVAILABLE and is_authenticated():
        user = st.session_state.get("user", {})
        col_top1, col_top2 = st.columns([4, 1])
        with col_top1:
            st.markdown(f"👤 **{user.get('email', '')}**")
        with col_top2:
            if st.button("Выйти", key="logout_btn"):
                render_logout()
                st.rerun()

# ------------------------------------------------------------
# Обработка ?from=landing
# ------------------------------------------------------------
if "from_landing" not in st.session_state:
    params = st.query_params
    if params.get("from") == "landing":
        st.session_state["from_landing"] = True
        st.session_state["scenario"] = "article_vs_article"
    else:
        st.session_state["from_landing"] = False

if "scenario" not in st.session_state:
    st.session_state["scenario"] = None

# ------------------------------------------------------------
# Вкладки: Проверка / Админка (если админ)
# ------------------------------------------------------------
if _is_admin() and ADMIN_AVAILABLE:
    tab_main, tab_admin = st.tabs(["Проверка", "Админка"])
    with tab_main:
        _render_scenarios()
    with tab_admin:
        render_admin()
    st.stop()
else:
    _render_scenarios()