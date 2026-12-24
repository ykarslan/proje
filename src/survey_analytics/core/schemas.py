"""
Ad Soyad : Yusuf Kağan Arslan
Numara   : 20253004018
Açıklama : Anket verisi, kolon eşleştirme ve deterministik analiz çıktıları için Pydantic veri modellerini tanımlar.
"""

from enum import Enum
from typing import Any

from pydantic import BaseModel, Field


class QuestionType(str, Enum):
    """Desteklenen anket soru ve kolon tiplerini tanımlar."""

    SINGLE_CHOICE = "single_choice"
    MULTIPLE_CHOICE = "multiple_choice"
    LIKERT = "likert"
    NUMERIC = "numeric"
    OPEN_TEXT = "open_text"
    DATE = "date"
    DEMOGRAPHIC = "demographic"
    IGNORED = "ignored"


class ColumnMappingItem(BaseModel):
    """Bir dosyanın ham kolonunun anket sorusuna eşleştirilmiş tanımı."""

    column_key: str
    original_header: str
    question_text: str
    question_type: QuestionType
    multi_delimiter: str = ","
    position: int = 0


class ColumnSuggestion(BaseModel):
    """Dosya incelemesi sırasında bir kolon için üretilen otomatik tip önerisi ve özet bilgiler."""

    column_key: str
    original_header: str
    suggested_type: QuestionType
    non_null_count: int
    null_count: int
    unique_count: int
    sample_values: list[str] = Field(default_factory=list)


class InspectResponse(BaseModel):
    """Yüklenen anket dosyasının yapısal inceleme ve önizleme sonucunu tutar."""

    filename: str
    file_type: str
    sheet_names: list[str] = Field(default_factory=list)
    selected_sheet: str | None = None
    header_row: int = 0
    detected_delimiter: str | None = None
    detected_encoding: str | None = None
    row_count: int
    column_count: int
    columns: list[ColumnSuggestion]
    preview_rows: list[dict[str, Any]]


class OptionStat(BaseModel):
    """Tek bir seçenek için oy sayısı, geçerli/toplam yüzde ve sıralama bilgisini tutar."""

    option: str
    count: int
    percentage_valid: float
    percentage_total: float
    rank: int


class NumericSummary(BaseModel):
    """Sayısal veya Likert tipi sorular için temel tanımlayıcı istatistikleri tutar."""

    count: int
    missing_count: int
    mean: float | None = None
    median: float | None = None
    min_value: float | None = None
    max_value: float | None = None
    std_dev: float | None = None
    q1: float | None = None
    q3: float | None = None
    top2_pct: float | None = None
    bottom2_pct: float | None = None


class QuestionAnalysisResult(BaseModel):
    """Tek bir anket sorusunun tüm deterministik analiz çıktısını tutar."""

    column_key: str
    question_text: str
    question_type: QuestionType
    total_respondents: int
    valid_respondents: int
    missing_count: int
    options: list[OptionStat] = Field(default_factory=list)
    numeric_summary: NumericSummary | None = None
    numeric_values: list[float] = Field(default_factory=list)
    text_samples: list[str] = Field(default_factory=list)
    word_frequencies: list[OptionStat] = Field(default_factory=list)
    date_counts: list[OptionStat] = Field(default_factory=list)
    recommended_chart: str = "bar"


class DatasetAnalysisSummary(BaseModel):
    """Tüm veri seti için genel KPI'ları, veri kalitesi uyarılarını ve soru analizlerini tutar."""

    dataset_name: str
    total_rows: int
    question_count: int
    overall_completion_rate: float
    data_quality_warnings: list[str] = Field(default_factory=list)
    questions: list[QuestionAnalysisResult] = Field(default_factory=list)
