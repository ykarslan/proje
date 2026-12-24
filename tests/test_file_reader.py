"""
Ad Soyad : Yusuf Kağan Arslan
Numara   : 20253004018
Açıklama : CSV/Excel dosya okuyucusunun ayraç/kodlama tespiti ile otomatik kolon tipi öneri motorunu test eder.
"""

from survey_analytics.core.schemas import QuestionType
from survey_analytics.services.importers.file_reader import inspect_survey_file


def test_inspect_semicolon_turkish_csv():
    """Noktalı virgül ayraçlı ve UTF-8 BOM kodlamalı Türkçe CSV dosyasının doğru okunduğunu doğrular."""
    csv_content = "katilimci_id;sehir;tercih;puan\n1;İstanbul;Python;5\n2;Ankara;Go;4\n".encode("utf-8-sig")
    df, meta = inspect_survey_file(csv_content, "anket.csv")

    assert meta.detected_delimiter == ";"
    assert meta.row_count == 2
    assert meta.column_count == 4
    assert len(df) == 2

    # Kolon başlıkları ve değerlerine göre otomatik soru tipi önerilerini doğrula
    by_header = {c.original_header: c for c in meta.columns}
    assert by_header["katilimci_id"].suggested_type == QuestionType.IGNORED
    assert by_header["sehir"].suggested_type == QuestionType.DEMOGRAPHIC
    assert by_header["puan"].suggested_type == QuestionType.LIKERT
