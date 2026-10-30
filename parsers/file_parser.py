# parsers/file_parser.py
import docx
import fitz  # pymupdf

from core.models import CitationProfile
from parsers.text_parser import build_profile_from_text


def build_profile_from_file(uploaded_file) -> CitationProfile:
    """Извлекает текст из DOCX/PDF (включая таблицы) и строит профиль."""
    if uploaded_file.name.endswith(".docx"):
        doc = docx.Document(uploaded_file)
        parts = []

        # Параграфы (с пометкой стилей заголовков)
        for p in doc.paragraphs:
            style = p.style.name if p.style else ""
            if style.startswith("Heading"):
                parts.append(f"[{style}] {p.text}")
            else:
                parts.append(p.text)

        # Таблицы (помечаем [TABLE], чтобы text_parser их посчитал)
        for table in doc.tables:
            parts.append("[TABLE]")
            for row in table.rows:
                cells = [cell.text.strip() for cell in row.cells]
                parts.append(" | ".join(cells))

        text = "\n".join(parts)

    elif uploaded_file.name.endswith(".pdf"):
        pdf = fitz.open(stream=uploaded_file.read(), filetype="pdf")
        parts = []
        for page in pdf:
            parts.append(page.get_text())
            # Таблицы в PDF — через find_tables (если поддерживается)
            try:
                for table in page.find_tables():
                    parts.append("[TABLE]")
                    for row in table.extract():
                        parts.append(" | ".join(str(c) if c else "" for c in row))
            except Exception:
                pass
        text = "\n".join(parts)

    else:
        raise ValueError("Неподдерживаемый формат")

    return build_profile_from_text(text)