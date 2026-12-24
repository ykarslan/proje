"""
Ad Soyad : Yusuf Kağan Arslan
Numara   : 20253004018
Açıklama : Anket analiz özetlerini CSV ve çok sayfalı Excel (.xlsx) raporlarına dönüştürerek dışa aktarır.
"""

import io

import pandas as pd

from survey_analytics.core.schemas import DatasetAnalysisSummary


def summary_to_flat_table(summary: DatasetAnalysisSummary) -> pd.DataFrame:
    """Tüm sorulardaki seçenek istatistiklerini tek bir düz sıralı DataFrame tablosuna dönüştürür."""
    rows: list[dict[str, object]] = []
    for q in summary.questions:
        for opt in q.options:
            rows.append(
                {
                    "Soru": q.question_text,
                    "Soru Tipi": q.question_type.value,
                    "Sıra": opt.rank,
                    "Seçenek": opt.option,
                    "Oy / Adet": opt.count,
                    "Geçerli Yüzde (%)": round(opt.percentage_valid, 2),
                    "Toplam Yüzde (%)": round(opt.percentage_total, 2),
                    "Geçerli Yanıt": q.valid_respondents,
                    "Eksik Yanıt": q.missing_count,
                }
            )
    return pd.DataFrame(rows)


def export_results_csv_bytes(summary: DatasetAnalysisSummary) -> bytes:
    """Birleşik sıralı sonuç tablosunu UTF-8 BOM destekli CSV bayt dizisine çevirir."""
    df = summary_to_flat_table(summary)
    return df.to_csv(index=False).encode("utf-8-sig")


def export_excel_report_bytes(summary: DatasetAnalysisSummary, raw_df: pd.DataFrame) -> bytes:
    """Genel özet, sıralı sonuç tablosu, sayısal istatistikler ve ham veriyi içeren çok sayfalı Excel raporu üretir."""
    buffer = io.BytesIO()
    summary_df = summary_to_flat_table(summary)

    # Sayısal veya Likert soruları için özet istatistik satırlarını topla
    numeric_rows = []
    for q in summary.questions:
        if q.numeric_summary:
            ns = q.numeric_summary
            numeric_rows.append(
                {
                    "Soru": q.question_text,
                    "Tip": q.question_type.value,
                    "Geçerli Sayı": ns.count,
                    "Eksik": ns.missing_count,
                    "Ortalama": round(ns.mean, 3) if ns.mean is not None else None,
                    "Medyan": round(ns.median, 3) if ns.median is not None else None,
                    "Min": ns.min_value,
                    "Max": ns.max_value,
                    "Std Sapma": round(ns.std_dev, 3) if ns.std_dev is not None else None,
                    "Top-2 Box (%)": round(ns.top2_pct, 2) if ns.top2_pct is not None else None,
                }
            )
    numeric_df = pd.DataFrame(numeric_rows)

    # Üst düzey KPI bilgilerini ilk sayfa için hazırla
    kpi_df = pd.DataFrame(
        [
            {"Metrik": "Veri Seti", "Değer": summary.dataset_name},
            {"Metrik": "Toplam Katılımcı", "Değer": summary.total_rows},
            {"Metrik": "Analiz Edilen Soru", "Değer": summary.question_count},
            {"Metrik": "Genel Doluluk (%)", "Değer": round(summary.overall_completion_rate, 2)},
        ]
    )

    # Tüm sayfaları openpyxl motoru ile bellek içi Excel dosyasına yaz
    with pd.ExcelWriter(buffer, engine="openpyxl") as writer:
        kpi_df.to_excel(writer, index=False, sheet_name="Genel_Ozet")
        summary_df.to_excel(writer, index=False, sheet_name="Sonuc_Tablosu")
        if not numeric_df.empty:
            numeric_df.to_excel(writer, index=False, sheet_name="Sayisal_Istatistik")
        raw_df.to_excel(writer, index=False, sheet_name="Ham_Veri")

    return buffer.getvalue()
