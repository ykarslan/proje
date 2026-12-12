from survey_analytics.services.generator.survey_generator import (
    dataframe_to_xlsx_bytes,
    generate_synthetic_survey,
)
from survey_analytics.services.importers.file_reader import inspect_survey_file


def test_generate_synthetic_survey_and_roundtrip_xlsx():
    df = generate_synthetic_survey(
        template_key="teknoloji_anketi",
        row_count=40,
        missing_rate=0.05,
        multi_delimiter=";",
        seed=123,
    )
    assert len(df) == 40
    assert "favori_dil" in df.columns

    xlsx_bytes = dataframe_to_xlsx_bytes(df)
    loaded_df, meta = inspect_survey_file(xlsx_bytes, "generated.xlsx")
    assert meta.file_type == "xlsx"
    assert len(loaded_df) == 40
