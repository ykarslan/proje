import pandas as pd

from survey_analytics.core.schemas import ColumnMappingItem, QuestionType
from survey_analytics.services.analysis.engine import (
    analyze_dataset,
    analyze_multiple_choice,
    analyze_numeric,
    analyze_open_text,
    analyze_single_choice,
    apply_dataframe_filters,
    build_crosstab,
)


def test_single_choice_counts_ties_and_missing():
    values = ["Python", "Python", "JS", "JS", "Go", None, "  "]
    res = analyze_single_choice("q1", "Favorite language", values)

    assert res.total_respondents == 7
    assert res.valid_respondents == 5
    assert res.missing_count == 2

    by_opt = {o.option: o for o in res.options}
    assert by_opt["JS"].count == 2
    assert by_opt["JS"].rank == 1
    assert by_opt["Python"].count == 2
    assert by_opt["Python"].rank == 1
    assert by_opt["Go"].count == 1
    assert by_opt["Go"].rank == 3
    assert abs(by_opt["Python"].percentage_valid - 40.0) < 1e-6


def test_multiple_choice_exceeds_100_percent_and_deduplicates():
    values = ["Excel, Python", "Excel, PowerBI, Excel", None, "Python"]
    res = analyze_multiple_choice("q2", "Tools", values, delimiter=",")

    assert res.total_respondents == 4
    assert res.valid_respondents == 3
    assert res.missing_count == 1

    by_opt = {o.option: o for o in res.options}
    assert by_opt["Excel"].count == 2
    assert by_opt["Python"].count == 2
    assert by_opt["PowerBI"].count == 1
    assert sum(o.percentage_valid for o in res.options) > 100.0


def test_likert_numeric_summary_and_turkish_decimal():
    values = ["5", "4,0", "5", "2", None]
    res = analyze_numeric("q3", "Memnuniyet", values, question_type=QuestionType.LIKERT)

    assert res.valid_respondents == 4
    assert res.missing_count == 1
    assert res.numeric_summary is not None
    assert res.numeric_summary.mean == 4.0
    assert res.numeric_summary.top2_pct == 75.0
    assert res.numeric_summary.bottom2_pct == 25.0


def test_open_text_and_filters_and_crosstab():
    df = pd.DataFrame(
        {
            "sehir": ["İstanbul", "Ankara", "İstanbul", "İzmir"],
            "dil": ["Python", "Python", "Go", "Python"],
            "yorum": ["Python çok hızlı", "Arayüz sade", "Go hızlı çalışıyor", None],
        }
    )

    filtered = apply_dataframe_filters(df, {"sehir": ["İstanbul"]}, combine_mode="AND")
    assert len(filtered) == 2

    ct = build_crosstab(df, "sehir", "dil")
    assert int(ct.loc["İstanbul", "Python"]) == 1

    text_res = analyze_open_text("q4", "Yorum", df["yorum"].tolist())
    assert text_res.valid_respondents == 3
    assert any(w.option == "hızlı" and w.count == 2 for w in text_res.word_frequencies)

    mappings = [
        ColumnMappingItem(column_key="c1", original_header="sehir", question_text="Şehir", question_type=QuestionType.DEMOGRAPHIC, position=0),
        ColumnMappingItem(column_key="c2", original_header="dil", question_text="Dil", question_type=QuestionType.SINGLE_CHOICE, position=1),
    ]
    summary = analyze_dataset(filtered, mappings, dataset_name="Test")
    assert summary.total_rows == 2
    assert summary.question_count == 2
