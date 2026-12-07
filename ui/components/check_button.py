# ui/components/check_button.py
import streamlit as st
from parsers.html_parser import build_profile


def render_check_button(url: str, mode: str, key: str) -> None:
    """Кнопка 🔍 Проверить, спарсится ли URL."""
    if st.button("🔍", key=key, help="Проверить, спарсится ли"):
        if not url.strip():
            st.warning("Вставь URL.")
            return
        with st.spinner("Проверяем..."):
            p = build_profile(url.strip(), mode=mode)
        if p.error:
            st.error(f"❌ {p.error}")
        else:
            h1 = (p.h1[:40] + "...") if p.h1 else "—"
            st.success(f"✅ OK (h1: {h1})")