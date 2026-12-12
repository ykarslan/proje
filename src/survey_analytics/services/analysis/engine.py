import re
from collections import Counter
from statistics import mean, median, stdev
from typing import Iterable

import pandas as pd

from survey_analytics.core.schemas import (
    ColumnMappingItem,
    DatasetAnalysisSummary,
    NumericSummary,
    OptionStat,
    QuestionAnalysisResult,
    QuestionType,
)

TURKISH_STOPWORDS = {
    "ve", "ile", "bir", "bu", "da", "de", "için", "çok", "daha", "en", "ama",
    "fakat", "gibi", "olan", "olarak", "mi", "mı", "mu", "mü", "ben", "biz",
    "o", "şu", "var", "yok", "her", "kadar", "biraz", "oldu", "olabilir",
}


def _rank_counts(sorted_items: list[tuple[str, int]]) -> list[tuple[str, int, int]]:
    """Assign competition rank (1, 1, 3) for tied counts."""
    ranked: list[tuple[str, int, int]] = []
    prev_count: int | None = None
    current_rank = 0
    for idx, (label, count) in enumerate(sorted_items, start=1):
        if count != prev_count:
            current_rank = idx
            prev_count = count
        ranked.append((label, count, current_rank))
    return ranked


def _build_option_stats(
    sorted_items: list[tuple[str, int]],
    valid_respondents: int,
    total_respondents: int,
) -> list[OptionStat]:
    options: list[OptionStat] = []
    for label, count, rank in _rank_counts(sorted_items):
        pct_valid = (count / valid_respondents * 100.0) if valid_respondents > 0 else 0.0
        pct_total = (count / total_respondents * 100.0) if total_respondents > 0 else 0.0
        options.append(
            OptionStat(
                option=label,
                count=count,
                percentage_valid=pct_valid,
                percentage_total=pct_total,
                rank=rank,
            )
        )
    return options


def analyze_single_choice(
    column_key: str,
    question_text: str,
    values: Iterable[object],
    question_type: QuestionType = QuestionType.SINGLE_CHOICE,
) -> QuestionAnalysisResult:
    """Compute counts, percentages, and competition rank for single-choice or demographic answers."""
    raw_list = list(values)
    total_respondents = len(raw_list)
    cleaned = [
        str(v).strip()
        for v in raw_list
        if v is not None and not pd.isna(v) and str(v).strip() != ""
    ]
    valid_respondents = len(cleaned)
    missing_count = total_respondents - valid_respondents

    counts = Counter(cleaned)
    sorted_items = sorted(counts.items(), key=lambda x: (-x[1], x[0]))
    options = _build_option_stats(sorted_items, valid_respondents, total_respondents)

    return QuestionAnalysisResult(
        column_key=column_key,
        question_text=question_text,
        question_type=question_type,
        total_respondents=total_respondents,
        valid_respondents=valid_respondents,
        missing_count=missing_count,
        options=options,
        recommended_chart="donut" if len(options) <= 5 else "bar",
    )


def analyze_multiple_choice(
    column_key: str,
    question_text: str,
    values: Iterable[object],
    delimiter: str = ",",
) -> QuestionAnalysisResult:
    """Compute participant-based counts and percentages for multi-choice answers."""
    raw_list = list(values)
    total_respondents = len(raw_list)
    valid_respondents = 0
    option_counter: Counter[str] = Counter()

    for raw in raw_list:
        if raw is None or pd.isna(raw) or str(raw).strip() == "":
            continue
        selected = {part.strip() for part in str(raw).split(delimiter) if part.strip()}
        if not selected:
            continue
        valid_respondents += 1
        for item in selected:
            option_counter[item] += 1

    missing_count = total_respondents - valid_respondents
    sorted_items = sorted(option_counter.items(), key=lambda x: (-x[1], x[0]))
    options = _build_option_stats(sorted_items, valid_respondents, total_respondents)

    return QuestionAnalysisResult(
        column_key=column_key,
        question_text=question_text,
        question_type=QuestionType.MULTIPLE_CHOICE,
        total_respondents=total_respondents,
        valid_respondents=valid_respondents,
        missing_count=missing_count,
        options=options,
        recommended_chart="horizontal_bar",
    )


def analyze_numeric(
    column_key: str,
    question_text: str,
    values: Iterable[object],
    question_type: QuestionType = QuestionType.NUMERIC,
) -> QuestionAnalysisResult:
    """Compute descriptive stats for numeric or Likert questions."""
    raw_list = list(values)
    total_respondents = len(raw_list)
    numbers: list[float] = []

    for val in raw_list:
        if val is None or pd.isna(val) or str(val).strip() == "":
            continue
        try:
            numbers.append(float(str(val).replace(",", ".").strip()))
        except ValueError:
            continue

    valid_respondents = len(numbers)
    missing_count = total_respondents - valid_respondents

    q1 = float(pd.Series(numbers).quantile(0.25)) if numbers else None
    q3 = float(pd.Series(numbers).quantile(0.75)) if numbers else None

    top2_pct: float | None = None
    bottom2_pct: float | None = None
    options: list[OptionStat] = []

    if question_type == QuestionType.LIKERT and numbers:
        max_scale = 5 if max(numbers) <= 5 else max(numbers)
        top2_pct = sum(1 for n in numbers if n >= max_scale - 1) / valid_respondents * 100.0
        bottom2_pct = sum(1 for n in numbers if n <= 2) / valid_respondents * 100.0

        counts = Counter(str(int(n)) if n.is_integer() else str(n) for n in numbers)
        sorted_items = sorted(counts.items(), key=lambda x: float(x[0]))
        for idx, (label, count) in enumerate(sorted_items, start=1):
            options.append(
                OptionStat(
                    option=label,
                    count=count,
                    percentage_valid=count / valid_respondents * 100.0,
                    percentage_total=count / total_respondents * 100.0,
                    rank=idx,
                )
            )

    summary = NumericSummary(
        count=valid_respondents,
        missing_count=missing_count,
        mean=mean(numbers) if numbers else None,
        median=median(numbers) if numbers else None,
        min_value=min(numbers) if numbers else None,
        max_value=max(numbers) if numbers else None,
        std_dev=stdev(numbers) if len(numbers) > 1 else (0.0 if len(numbers) == 1 else None),
        q1=q1,
        q3=q3,
        top2_pct=top2_pct,
        bottom2_pct=bottom2_pct,
    )

    return QuestionAnalysisResult(
        column_key=column_key,
        question_text=question_text,
        question_type=question_type,
        total_respondents=total_respondents,
        valid_respondents=valid_respondents,
        missing_count=missing_count,
        options=options,
        numeric_summary=summary,
        numeric_values=numbers,
        recommended_chart="bar" if question_type == QuestionType.LIKERT else "histogram",
    )


def analyze_open_text(
    column_key: str,
    question_text: str,
    values: Iterable[object],
    top_words: int = 12,
) -> QuestionAnalysisResult:
    """Compute response rate, sample quotes, and keyword frequency for open text."""
    raw_list = list(values)
    total_respondents = len(raw_list)
    texts = [
        str(v).strip()
        for v in raw_list
        if v is not None and not pd.isna(v) and str(v).strip() != ""
    ]
    valid_respondents = len(texts)
    missing_count = total_respondents - valid_respondents

    word_counter: Counter[str] = Counter()
    for text in texts:
        tokens = re.findall(r"[a-zA-ZçğıöşüÇĞİÖŞÜ0-9]+", text.lower())
        for tok in tokens:
            if len(tok) >= 3 and tok not in TURKISH_STOPWORDS:
                word_counter[tok] += 1

    sorted_words = sorted(word_counter.items(), key=lambda x: (-x[1], x[0]))[:top_words]
    word_freqs = _build_option_stats(sorted_words, valid_respondents, total_respondents)

    return QuestionAnalysisResult(
        column_key=column_key,
        question_text=question_text,
        question_type=QuestionType.OPEN_TEXT,
        total_respondents=total_respondents,
        valid_respondents=valid_respondents,
        missing_count=missing_count,
        text_samples=texts[:25],
        word_frequencies=word_freqs,
        recommended_chart="horizontal_bar",
    )


def analyze_date(
    column_key: str,
    question_text: str,
    values: Iterable[object],
) -> QuestionAnalysisResult:
    """Compute daily submission counts for date columns."""
    raw_list = list(values)
    total_respondents = len(raw_list)
    parsed_dates = pd.to_datetime(pd.Series(raw_list), errors="coerce").dropna()
    valid_respondents = int(len(parsed_dates))
    missing_count = total_respondents - valid_respondents

    day_strings = parsed_dates.dt.strftime("%Y-%m-%d").tolist()
    counts = Counter(day_strings)
    sorted_days = sorted(counts.items(), key=lambda x: x[0])

    date_stats = [
        OptionStat(
            option=day,
            count=cnt,
            percentage_valid=(cnt / valid_respondents * 100.0) if valid_respondents > 0 else 0.0,
            percentage_total=(cnt / total_respondents * 100.0) if total_respondents > 0 else 0.0,
            rank=idx,
        )
        for idx, (day, cnt) in enumerate(sorted_days, start=1)
    ]

    return QuestionAnalysisResult(
        column_key=column_key,
        question_text=question_text,
        question_type=QuestionType.DATE,
        total_respondents=total_respondents,
        valid_respondents=valid_respondents,
        missing_count=missing_count,
        date_counts=date_stats,
        recommended_chart="area",
    )


def apply_dataframe_filters(
    df: pd.DataFrame,
    categorical_filters: dict[str, list[str]],
    combine_mode: str = "AND",
    date_column: str | None = None,
    date_range: tuple[str, str] | None = None,
) -> pd.DataFrame:
    """Filter survey rows by categorical values (AND/OR) and optional date range."""
    filtered = df.copy()

    active_masks: list[pd.Series] = []
    for col_name, selected_values in categorical_filters.items():
        if not selected_values or col_name not in filtered.columns:
            continue
        series_str = filtered[col_name].fillna("").astype(str).str.strip()
        active_masks.append(series_str.isin(selected_values))

    if active_masks:
        combined_mask = active_masks[0]
        for mask in active_masks[1:]:
            combined_mask = (combined_mask & mask) if combine_mode == "AND" else (combined_mask | mask)
        filtered = filtered[combined_mask]

    if date_column and date_range and date_column in filtered.columns:
        start_dt = pd.to_datetime(date_range[0], errors="coerce")
        end_dt = pd.to_datetime(date_range[1], errors="coerce")
        col_dt = pd.to_datetime(filtered[date_column], errors="coerce")
        if pd.notna(start_dt) and pd.notna(end_dt):
            filtered = filtered[(col_dt >= start_dt) & (col_dt <= end_dt)]

    return filtered.reset_index(drop=True)


def build_crosstab(df: pd.DataFrame, row_col: str, col_col: str) -> pd.DataFrame:
    """Build a deterministic cross-tabulation count table between two columns."""
    if row_col not in df.columns or col_col not in df.columns or df.empty:
        return pd.DataFrame()
    left = df[row_col].fillna("(Boş)").astype(str).str.strip().replace("", "(Boş)")
    right = df[col_col].fillna("(Boş)").astype(str).str.strip().replace("", "(Boş)")
    return pd.crosstab(left, right)


def analyze_dataset(
    df: pd.DataFrame,
    mappings: list[ColumnMappingItem],
    dataset_name: str = "Anket Veri Seti",
) -> DatasetAnalysisSummary:
    """Run deterministic analysis across all mapped survey columns."""
    questions: list[QuestionAnalysisResult] = []
    warnings: list[str] = []

    if df.empty:
        warnings.append("Seçilen filtreler sonrasında analiz edilecek satır kalmadı.")

    total_cells = 0
    valid_cells = 0

    for item in sorted(mappings, key=lambda m: m.position):
        if item.question_type == QuestionType.IGNORED:
            continue
        if item.original_header not in df.columns:
            continue

        values = df[item.original_header].tolist()
        if item.question_type in (QuestionType.SINGLE_CHOICE, QuestionType.DEMOGRAPHIC):
            q_res = analyze_single_choice(
                item.column_key, item.question_text, values, question_type=item.question_type
            )
        elif item.question_type == QuestionType.MULTIPLE_CHOICE:
            q_res = analyze_multiple_choice(
                item.column_key, item.question_text, values, delimiter=item.multi_delimiter
            )
        elif item.question_type in (QuestionType.LIKERT, QuestionType.NUMERIC):
            q_res = analyze_numeric(
                item.column_key, item.question_text, values, question_type=item.question_type
            )
        elif item.question_type == QuestionType.OPEN_TEXT:
            q_res = analyze_open_text(item.column_key, item.question_text, values)
        elif item.question_type == QuestionType.DATE:
            q_res = analyze_date(item.column_key, item.question_text, values)
        else:
            continue

        if q_res.total_respondents > 0 and q_res.valid_respondents == 0:
            warnings.append(f"'{q_res.question_text}' sorusunda geçerli yanıt bulunamadı.")
        elif q_res.total_respondents > 0 and (q_res.missing_count / q_res.total_respondents) > 0.3:
            miss_pct = q_res.missing_count / q_res.total_respondents * 100.0
            warnings.append(f"'{q_res.question_text}' sorusunda eksik yanıt oranı yüksek (%{miss_pct:.1f}).")

        total_cells += q_res.total_respondents
        valid_cells += q_res.valid_respondents
        questions.append(q_res)

    completion_rate = (valid_cells / total_cells * 100.0) if total_cells > 0 else 0.0

    return DatasetAnalysisSummary(
        dataset_name=dataset_name,
        total_rows=int(len(df)),
        question_count=len(questions),
        overall_completion_rate=completion_rate,
        data_quality_warnings=warnings,
        questions=questions,
    )
