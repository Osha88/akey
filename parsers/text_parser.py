# parsers/text_parser.py
import re
from core.models import CitationProfile


def _extract_headings(text: str) -> tuple[int, int, int]:
    """Считает H1, H2, H3 из текста (HTML, Markdown, Word-стили)."""
    h1 = len(re.findall(r"<h1[^>]*>", text, re.IGNORECASE))
    h2 = len(re.findall(r"<h2[^>]*>", text, re.IGNORECASE))
    h3 = len(re.findall(r"<h3[^>]*>", text, re.IGNORECASE))

    h1 += len(re.findall(r"^#\s", text, re.MULTILINE))
    h2 += len(re.findall(r"^##\s", text, re.MULTILINE))
    h3 += len(re.findall(r"^###\s", text, re.MULTILINE))

    # Английские стили Word
    h1 += len(re.findall(r"\[Heading 1\]", text))
    h2 += len(re.findall(r"\[Heading 2\]", text))
    h3 += len(re.findall(r"\[Heading 3\]", text))

    # Русские стили Word
    h1 += len(re.findall(r"\[Заголовок 1\]", text))
    h2 += len(re.findall(r"\[Заголовок 2\]", text))
    h3 += len(re.findall(r"\[Заголовок 3\]", text))

    return h1, h2, h3


def _extract_question_headings(text: str) -> int:
    """Считает заголовки в форме вопроса."""
    count = 0
    q_starts = ("что", "как", "почему", "зачем", "когда", "где", "какой", "какая", "какие", "сколько")

    # HTML
    for m in re.finditer(r"<h[23][^>]*>(.*?)</h[23]>", text, re.IGNORECASE | re.DOTALL):
        heading = re.sub(r"<[^>]+>", "", m.group(1)).strip().lower()
        if heading.endswith("?") or heading.startswith(q_starts):
            count += 1

    # Markdown
    for m in re.finditer(r"^#{2,3}\s+(.+)$", text, re.MULTILINE):
        heading = m.group(1).strip().lower()
        if heading.endswith("?") or heading.startswith(q_starts):
            count += 1

    # Английские стили Word
    for m in re.finditer(r"\[Heading [23]\]\s+(.+)", text):
        heading = m.group(1).strip().lower()
        if heading.endswith("?") or heading.startswith(q_starts):
            count += 1

    # Русские стили Word
    for m in re.finditer(r"\[Заголовок [23]\]\s+(.+)", text):
        heading = m.group(1).strip().lower()
        if heading.endswith("?") or heading.startswith(q_starts):
            count += 1

    return count


def _extract_direct_answer(text: str) -> tuple[bool, int]:
    """Ищет первый абзац после H1. Возвращает (present, length)."""
    # Находим H1 (Word-стиль или Markdown)
    h1_match = re.search(r"\[(?:Heading|Заголовок) 1\]", text)
    if not h1_match:
        h1_match = re.search(r"^#\s", text, re.MULTILINE)
    if not h1_match:
        return False, 0

    # Берём текст после H1
    after_h1 = text[h1_match.end():]

    # Отрезаем до следующего заголовка
    next_heading = re.search(r"\[(?:Heading|Заголовок) [123]\]", after_h1)
    if next_heading:
        after_h1 = after_h1[:next_heading.start()]

    # Разбиваем на абзацы
    paragraphs = [p.strip() for p in re.split(r"\n\s*\n", after_h1) if p.strip()]
    if not paragraphs:
        # Если нет пустых строк — берём первую строку
        lines = [l.strip() for l in after_h1.split("\n") if l.strip()]
        if not lines:
            return False, 0
        paragraphs = [lines[0]]

    first_para = paragraphs[0]
    words = first_para.split()
    length = len(words)
    return (10 <= length <= 80), length


def build_profile_from_text(text: str) -> CitationProfile:
    """Строит CitationProfile из текста (HTML, Markdown, DOCX-текст)."""
    h1_count, h2_count, h3_count = _extract_headings(text)

    h1 = ""
    m = re.search(r"<h1[^>]*>(.*?)</h1>", text, re.IGNORECASE | re.DOTALL)
    if m:
        h1 = re.sub(r"<[^>]+>", "", m.group(1)).strip()
    else:
        m = re.search(r"^#\s+(.+)$", text, re.MULTILINE)
        if m:
            h1 = m.group(1).strip()

    question_headings = _extract_question_headings(text)

    # Прямой ответ
    direct_answer_present, direct_answer_length = _extract_direct_answer(text)

    # Таблицы
    tables_count = text.count("[TABLE]")
    tables_with_numbers = bool(re.search(r"\[TABLE\][\s\S]*?\d", text))

    # facts_density
    plain = re.sub(r"<[^>]+>", " ", text)
    plain = re.sub(r"\[Heading \d\]", " ", plain)
    plain = re.sub(r"\[Заголовок \d\]", " ", plain)
    plain = re.sub(r"\[TABLE\]", " ", plain)
    sentences = [s.strip() for s in re.split(r"[.!?]+", plain) if len(s.strip()) > 15]
    if sentences:
        with_facts = sum(1 for s in sentences if re.search(r"\d", s))
        facts_density = with_facts / len(sentences)
    else:
        facts_density = 0.0

    return CitationProfile(
        url="text://manual",
        h1=h1,
        h2_count=h2_count,
        h3_count=h3_count,
        question_headings=question_headings,
        direct_answer_present=direct_answer_present,
        direct_answer_length=direct_answer_length,
        tables_count=tables_count,
        tables_with_numbers=tables_with_numbers,
        facts_density=facts_density,
    )