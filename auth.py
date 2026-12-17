# auth.py
# ============================================================
# AKey — простая авторизация по email с кодом подтверждения
# ============================================================

import os
import json
import random
import smtplib
import ssl
from email.mime.text import MIMEText
from pathlib import Path
from datetime import datetime, timedelta

import streamlit as st
from dotenv import load_dotenv

load_dotenv()

USERS_FILE = Path("data/users.json")
CODES_FILE = Path("data/codes.json")
USERS_FILE.parent.mkdir(parents=True, exist_ok=True)

SMTP_EMAIL = os.getenv("SMTP_EMAIL", "")
SMTP_PASSWORD = os.getenv("SMTP_PASSWORD", "")
SMTP_HOST = os.getenv("SMTP_HOST", "smtp.yandex.ru")
SMTP_PORT = int(os.getenv("SMTP_PORT", "465"))


def _load_users() -> dict:
    if USERS_FILE.exists():
        return json.loads(USERS_FILE.read_text(encoding="utf-8"))
    return {}


def _save_users(users: dict) -> None:
    USERS_FILE.write_text(json.dumps(users, ensure_ascii=False, indent=2), encoding="utf-8")


def _load_codes() -> dict:
    if CODES_FILE.exists():
        return json.loads(CODES_FILE.read_text(encoding="utf-8"))
    return {}


def _save_codes(codes: dict) -> None:
    CODES_FILE.write_text(json.dumps(codes, ensure_ascii=False, indent=2), encoding="utf-8")


def _send_code(email: str, code: str) -> bool:
    """Отправляет код на почту через SMTP_SSL (Яндекс, порт 465)."""
    if not SMTP_EMAIL or not SMTP_PASSWORD:
        st.error("SMTP не настроен. Проверь .env (SMTP_EMAIL, SMTP_PASSWORD).")
        return False
    try:
        print(f"[SMTP] Подключаемся к {SMTP_HOST}:{SMTP_PORT}...")
        msg = MIMEText(
            f"Ваш код подтверждения для Золотого ключика: {code}\n\nКод действует 15 минут."
        )
        msg["Subject"] = "Золотой ключик — код подтверждения"
        msg["From"] = SMTP_EMAIL
        msg["To"] = email

        context = ssl.create_default_context()
        context.options |= ssl.OP_IGNORE_UNEXPECTED_EOF
        print(f"[SMTP] OP_IGNORE_UNEXPECTED_EOF: {bool(context.options & ssl.OP_IGNORE_UNEXPECTED_EOF)}")

        with smtplib.SMTP_SSL(SMTP_HOST, SMTP_PORT, timeout=30, context=context) as server:
            print("[SMTP] SSL подключено, логинимся...")
            server.login(SMTP_EMAIL, SMTP_PASSWORD)
            print("[SMTP] Логин ок, отправляем...")
            server.send_message(msg)
        print("[SMTP] Письмо отправлено!")
        return True
    except Exception as e:
        print(f"[SMTP] Ошибка: {e}")
        st.error(f"Ошибка отправки письма: {e}")
        return False


def is_authenticated() -> bool:
    return st.session_state.get("authenticated", False)


def render_login() -> None:
    """Форма входа по email + пароль."""
    st.subheader("Вход")
    email = st.text_input("Email", key="login_email")
    password = st.text_input("Пароль", type="password", key="login_password")

    if st.button("Войти", key="login_btn"):
        users = _load_users()
        user = users.get(email)
        if not user:
            st.error("Пользователь не найден.")
            return
        if not user.get("confirmed"):
            st.error("Email не подтверждён. Зарегистрируйтесь заново.")
            return
        if user.get("password") != password:
            st.error("Неверный пароль.")
            return

        st.session_state["authenticated"] = True
        st.session_state["user"] = {"email": email}
        st.success("Вход выполнен!")
        st.rerun()


def render_register() -> None:
    """Форма регистрации: email → код на почту → подтверждение → пароль."""
    st.subheader("Регистрация")

    if "reg_step" not in st.session_state:
        st.session_state["reg_step"] = "email"

    # Шаг 1: email
    if st.session_state["reg_step"] == "email":
        email = st.text_input("Email", key="reg_email")
        if st.button("Отправить код", key="reg_send_code"):
            if not email or "@" not in email:
                st.error("Введи корректный email.")
                return
            users = _load_users()
            if email in users and users[email].get("confirmed"):
                st.error("Этот email уже зарегистрирован. Войдите.")
                return

            code = str(random.randint(100000, 999999))
            codes = _load_codes()
            codes[email] = {
                "code": code,
                "expires": (datetime.now() + timedelta(minutes=15)).isoformat(),
            }
            _save_codes(codes)

            if _send_code(email, code):
                # Сохраняем email под ДРУГИМ ключом, чтобы не конфликтовать с виджетом
                st.session_state["reg_email_value"] = email
                st.session_state["reg_step"] = "code"
                st.success("Код отправлен на почту.")
                st.rerun()

    # Шаг 2: ввод кода
    elif st.session_state["reg_step"] == "code":
        email = st.session_state.get("reg_email_value", "")
        st.info(f"Код отправлен на {email}")
        code_input = st.text_input("Введи код из письма", key="reg_code_input")

        col1, col2 = st.columns(2)
        with col1:
            if st.button("Подтвердить", key="reg_confirm"):
                codes = _load_codes()
                entry = codes.get(email)
                if not entry:
                    st.error("Код не найден. Запроси новый.")
                    return
                if datetime.fromisoformat(entry["expires"]) < datetime.now():
                    st.error("Код истёк. Запроси новый.")
                    return
                if entry["code"] != code_input.strip():
                    st.error("Неверный код.")
                    return

                st.session_state["reg_step"] = "password"
                st.rerun()
        with col2:
            if st.button("Назад", key="reg_back"):
                st.session_state["reg_step"] = "email"
                st.rerun()

    # Шаг 3: пароль
    elif st.session_state["reg_step"] == "password":
        email = st.session_state.get("reg_email_value", "")
        st.info(f"Email подтверждён: {email}")
        password = st.text_input("Придумай пароль", type="password", key="reg_password")
        password2 = st.text_input("Повтори пароль", type="password", key="reg_password2")

        if st.button("Завершить регистрацию", key="reg_finish"):
            if len(password) < 6:
                st.error("Пароль должен быть не короче 6 символов.")
                return
            if password != password2:
                st.error("Пароли не совпадают.")
                return

            users = _load_users()
            users[email] = {
                "email": email,
                "password": password,
                "confirmed": True,
                "registered_at": datetime.now().isoformat(),
                "role": "admin" if not users else "user",
            }
            _save_users(users)

            codes = _load_codes()
            codes.pop(email, None)
            _save_codes(codes)

            st.session_state["authenticated"] = True
            st.session_state["user"] = {"email": email}
            st.session_state["reg_step"] = "email"
            st.success("Регистрация завершена!")
            st.rerun()


def render_logout() -> None:
    st.session_state["authenticated"] = False
    st.session_state["user"] = {}