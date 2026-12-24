"""
Ad Soyad : Yusuf Kağan Arslan
Numara   : 20253004018
Açıklama : Sentetik anket veri üretecini ve üretilen verinin Excel (.xlsx) olarak yazılıp geri okunmasını test eder.
"""

from survey_analytics.services.generator.survey_generator import (
    dataframe_to_xlsx_bytes,
    generate_synthetic_survey,
)
from survey_analytics.services.importers.file_reader import inspect_survey_file


def test_generate_synthetic_survey_and_roundtrip_xlsx():
    """Sentetik anket üretimini, XLSX dışa aktarımını ve dosya okuyucuyla geri okunmasını doğrular."""
    df = generate_synthetic_survey(
        template_key="teknoloji_anketi",
        row_count=40,
        missing_rate=0.05,
        multi_delimiter=";",
        seed=123,
    )
    assert len(df) == 40
    assert "favori_dil" in df.columns

    # Üretilen DataFrame'i Excel baytlarına çevirip importer ile tekrar oku
    xlsx_bytes = dataframe_to_xlsx_bytes(df)
    loaded_df, meta = inspect_survey_file(xlsx_bytes, "generated.xlsx")
    assert meta.file_type == "xlsx"
    assert len(loaded_df) == 40
