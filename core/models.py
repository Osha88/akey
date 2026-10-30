# core/models.py
from dataclasses import dataclass, field
from typing import Optional

@dataclass
class CitationProfile:
    """Профиль цитируемости страницы: что именно Алиса может выхватить."""
    url: str
    # Прямой ответ
    direct_answer_present: bool = False
    direct_answer_length: int = 0
    # Структура
    h1: str = ""
    h2_count: int = 0
    h3_count: int = 0
    question_headings: int = 0
    # FAQ
    faq_present: bool = False
    faq_count: int = 0
    # Таблицы
    tables_count: int = 0
    tables_with_numbers: bool = False
    # Schema
    schema_types: list[str] = field(default_factory=list)
    has_faq_schema: bool = False
    has_howto_schema: bool = False
    # Плотность фактов
    facts_density: float = 0.0
    # Служебное
    error: Optional[str] = None

    def to_dict(self) -> dict:
        return {
            "url": self.url,
            "direct_answer_present": self.direct_answer_present,
            "direct_answer_length": self.direct_answer_length,
            "h1": self.h1,
            "h2_count": self.h2_count,
            "h3_count": self.h3_count,
            "question_headings": self.question_headings,
            "faq_present": self.faq_present,
            "faq_count": self.faq_count,
            "tables_count": self.tables_count,
            "tables_with_numbers": self.tables_with_numbers,
            "schema_types": self.schema_types,
            "has_faq_schema": self.has_faq_schema,
            "has_howto_schema": self.has_howto_schema,
            "facts_density": round(self.facts_density, 3),
            "error": self.error,
        }