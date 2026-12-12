from enum import Enum
from typing import Any

from pydantic import BaseModel, Field


class QuestionType(str, Enum):
    SINGLE_CHOICE = "single_choice"
    MULTIPLE_CHOICE = "multiple_choice"
    LIKERT = "likert"
    NUMERIC = "numeric"
    OPEN_TEXT = "open_text"
    DATE = "date"
    DEMOGRAPHIC = "demographic"
    IGNORED = "ignored"


class ColumnMappingItem(BaseModel):
    column_key: str
    original_header: str
    question_text: str
    question_type: QuestionType
    multi_delimiter: str = ","
    position: int = 0


class ColumnSuggestion(BaseModel):
    column_key: str
    original_header: str
    suggested_type: QuestionType
    non_null_count: int
    null_count: int
    unique_count: int
    sample_values: list[str] = Field(default_factory=list)


class InspectResponse(BaseModel):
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
    option: str
    count: int
    percentage_valid: float
    percentage_total: float
    rank: int


class NumericSummary(BaseModel):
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
    dataset_name: str
    total_rows: int
    question_count: int
    overall_completion_rate: float
    data_quality_warnings: list[str] = Field(default_factory=list)
    questions: list[QuestionAnalysisResult] = Field(default_factory=list)
