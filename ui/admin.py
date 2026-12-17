# ui/admin.py
# ============================================================
# AKey — простая админка: список пользователей + статистика
# ============================================================

import json
from pathlib import Path

import streamlit as st

USERS_FILE = Path("data/users.json")
CODES_FILE = Path("data/codes.json")


def _load_users() -> dict:
    if USERS_FILE.exists():
        return json.loads(USERS_FILE.read_text(encoding="utf-8"))
    return {}


def _load_codes() -> dict:
    if CODES_FILE.exists():
        return json.loads(CODES_FILE.read_text(encoding="utf-8"))
    return {}


def render_admin() -> None:
    """Простая админка: список пользователей и статистика."""
    st.header("🛠 Админка")

    users = _load_users()
    codes = _load_codes()

    # ----- Статистика -----
    total_users = len(users)
    confirmed = sum(1 for u in users.values() if u.get("confirmed"))
    admins = sum(1 for u in users.values() if u.get("role") == "admin")
    pending = len(codes)

    col1, col2, col3, col4 = st.columns(4)
    with col1:
        st.metric("Всего пользователей", total_users)
    with col2:
        st.metric("Подтверждённых", confirmed)
    with col3:
        st.metric("Админов", admins)
    with col4:
        st.metric("Ожидают код", pending)

    st.divider()

    # ----- Список пользователей -----
    st.subheader("Пользователи")

    if not users:
        st.info("Пока нет зарегистрированных пользователей.")
        return

    rows = []
    for email, u in users.items():
        rows.append({
            "Email": email,
            "Роль": u.get("role", "user"),
            "Подтверждён": "✅" if u.get("confirmed") else "❌",
            "Дата регистрации": u.get("registered_at", "")[:19],
        })

    st.dataframe(rows, use_container_width=True)

    # ----- Ожидающие подтверждения -----
    if codes:
        st.subheader("Ожидают подтверждения")
        pending_rows = []
        for email, entry in codes.items():
            pending_rows.append({
                "Email": email,
                "Код": entry.get("code", ""),
                "Истекает": entry.get("expires", "")[:19],
            })
        st.dataframe(pending_rows, use_container_width=True)