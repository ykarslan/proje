"""
Ad Soyad : Yusuf Kağan Arslan
Numara   : 20253004018
Açıklama : CSV, TSV ve Excel anket dosyalarını okuyup kodlama/ayraç tespiti yapar ve kolon soru tiplerini önerir.
"""

import csv
import io
from typing import Any

import pandas as pd

from survey_analytics.core.schemas import ColumnSuggestion, InspectResponse, QuestionType

# CSV dosyalarında otomatik denenecek ayraç ve karakter kodlaması listeleri
SUPPORTED_DELIMITERS = [",", ";", "\t", "|"]
CANDIDATE_ENCODINGS = ["utf-8-sig", "utf-8", "cp1254", "latin-1"]


def detect_csv_encoding_and_delimiter(raw_bytes: bytes) -> tuple[str, str]:
    """Türkçe karakter setlerini de destekleyerek CSV dosyasının kodlamasını ve ayracını tespit eder."""
    chosen_encoding = "utf-8"
    decoded_sample = ""

    # İlk 8 KB örneği aday karakter kodlamalarıyla çözmeyi dene
    for enc in CANDIDATE_ENCODINGS:
        try:
            decoded_sample = raw_bytes[:8192].decode(enc)
            chosen_encoding = enc
            break
        except UnicodeDecodeError:
            continue

    if not decoded_sample:
        decoded_sample = raw_bytes[:8192].decode("latin-1", errors="replace")
        chosen_encoding = "latin-1"

    # Önce csv.Sniffer ile, başarısız olursa frekans sayımıyla ayraç belirle
    try:
        dialect = csv.Sniffer().sniff(decoded_sample, delimiters="".join(SUPPORTED_DELIMITERS))
        return chosen_encoding, dialect.delimiter
    except csv.Error:
        counts = {d: decoded_sample.count(d) for d in SUPPORTED_DELIMITERS}
        best_delimiter = max(counts, key=lambda k: counts[k])
        return chosen_encoding, best_delimiter if counts[best_delimiter] > 0 else ","


def _suggest_question_type(series: pd.Series, header: str) -> QuestionType:
    """Kolon başlığı ve hücre değerlerine bakarak sezgisel olarak soru tipini önerir."""
    lower_header = header.lower()
    # Başlık anahtar kelimelerine göre kimlik, tarih ve demografik kolonları tanı
    if any(token in lower_header for token in ("id", "katilimci", "katılımcı", "respondent")):
        return QuestionType.IGNORED
    if any(token in lower_header for token in ("tarih", "date", "submitted", "timestamp")):
        return QuestionType.DATE
    if any(token in lower_header for token in ("sehir", "şehir", "city", "yas", "yaş", "age", "cinsiyet", "gender")):
        return QuestionType.DEMOGRAPHIC

    non_null = series.dropna().astype(str).str.strip()
    non_null = non_null[non_null != ""]
    if non_null.empty:
        return QuestionType.OPEN_TEXT

    # Türkçe ondalık virgülünü destekleyerek sayısal dönüşüm dene
    numeric_candidate = non_null.str.replace(",", ".", regex=False)
    numeric_series = pd.to_numeric(numeric_candidate, errors="coerce")
    if numeric_series.notna().all():
        unique_nums = sorted(numeric_series.unique().tolist())
        if len(unique_nums) <= 7 and all(1 <= v <= 10 and float(v).is_integer() for v in unique_nums):
            return QuestionType.LIKERT
        return QuestionType.NUMERIC

    # Değerler ayraçla ayrılmış çoklu seçim yapısına benziyorsa MULTIPLE_CHOICE öner
    if non_null.str.contains(r";|,|\|", regex=True).mean() > 0.25 and non_null.nunique() > 3:
        return QuestionType.MULTIPLE_CHOICE

    if non_null.nunique() <= max(15, int(len(non_null) * 0.4)):
        return QuestionType.SINGLE_CHOICE

    return QuestionType.OPEN_TEXT


def inspect_survey_file(
    raw_bytes: bytes,
    filename: str,
    sheet_name: str | None = None,
    header_row: int = 0,
    preview_limit: int = 10,
) -> tuple[pd.DataFrame, InspectResponse]:
    """CSV veya Excel baytlarını temizlenmiş DataFrame'e okur ve inceleme meta verilerini döndürür."""
    lower_name = filename.lower()
    sheet_names: list[str] = []
    detected_delimiter: str | None = None
    detected_encoding: str | None = None

    # Dosya uzantısına göre CSV/TSV veya Excel okuyucusunu çalıştır
    if lower_name.endswith(".csv") or lower_name.endswith(".tsv"):
        file_type = "tsv" if lower_name.endswith(".tsv") else "csv"
        detected_encoding, detected_delimiter = detect_csv_encoding_and_delimiter(raw_bytes)
        if file_type == "tsv":
            detected_delimiter = "\t"
        df = pd.read_csv(
            io.BytesIO(raw_bytes),
            encoding=detected_encoding,
            sep=detected_delimiter,
            header=header_row,
            dtype=object,
        )
    elif lower_name.endswith((".xlsx", ".xls")):
        file_type = "xlsx" if lower_name.endswith(".xlsx") else "xls"
        excel = pd.ExcelFile(io.BytesIO(raw_bytes))
        sheet_names = [str(s) for s in excel.sheet_names]
        target_sheet = sheet_name if sheet_name in sheet_names else sheet_names[0]
        sheet_name = target_sheet
        df = pd.read_excel(excel, sheet_name=target_sheet, header=header_row, dtype=object)
    else:
        raise ValueError(f"Desteklenmeyen dosya formatı: {filename}")

    # Tamamen boş satırları temizle
    df = df.dropna(how="all").reset_index(drop=True)
    # Okunabilir adları koruyarak kolon başlıklarındaki kenar boşluklarını temizle
    df.columns = [str(col).strip() for col in df.columns]

    # Her kolon için doluluk, benzersiz değer sayısı ve tip önerisi bilgilerini üret
    columns: list[ColumnSuggestion] = []
    for idx, col in enumerate(df.columns):
        series = df[col]
        non_null = series.dropna().astype(str).str.strip()
        non_null = non_null[non_null != ""]
        sample_vals = non_null.head(3).tolist()

        columns.append(
            ColumnSuggestion(
                column_key=f"col_{idx}",
                original_header=col,
                suggested_type=_suggest_question_type(series, col),
                non_null_count=int(len(non_null)),
                null_count=int(len(df) - len(non_null)),
                unique_count=int(non_null.nunique()),
                sample_values=sample_vals,
            )
        )

    preview_df = df.head(preview_limit).fillna("")
    preview_rows: list[dict[str, Any]] = preview_df.to_dict(orient="records")

    inspect_meta = InspectResponse(
        filename=filename,
        file_type=file_type,
        sheet_names=sheet_names,
        selected_sheet=sheet_name,
        header_row=header_row,
        detected_delimiter=detected_delimiter,
        detected_encoding=detected_encoding,
        row_count=int(len(df)),
        column_count=int(len(df.columns)),
        columns=columns,
        preview_rows=preview_rows,
    )
    return df, inspect_meta
