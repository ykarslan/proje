"""
Ad Soyad : Yusuf Kağan Arslan
Numara   : 20253004018
Açıklama : Deterministik analiz motorunun sayım, yüzde, sıralama, Likert, açık uçlu, filtre ve çapraz tablo işlevlerini test eder.
"""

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
    """Tek seçimli soruda oy sayımı, eşitlik sıralaması (1, 1, 3), geçerli yüzde ve boş yanıt hesabını doğrular."""
    values = ["Python", "Python", "JS", "JS", "Go", None, "  "]
    res = analyze_single_choice("q1", "Favorite language", values)

    assert res.total_respondents == 7
    assert res.valid_respondents == 5
    assert res.missing_count == 2

    # JS ve Python 2'şer oyla 1. sırayı paylaşmalı, Go ise 3. sırada olmalı
    by_opt = {o.option: o for o in res.options}
    assert by_opt["JS"].count == 2
    assert by_opt["JS"].rank == 1
    assert by_opt["Python"].count == 2
    assert by_opt["Python"].rank == 1
    assert by_opt["Go"].count == 1
    assert by_opt["Go"].rank == 3
    assert abs(by_opt["Python"].percentage_valid - 40.0) < 1e-6


def test_multiple_choice_exceeds_100_percent_and_deduplicates():
    """Çoklu seçimde aynı katılımcıdaki tekrarların tekilleştirilmesini ve yüzdelerin %100'ü aşabilmesini doğrular."""
    values = ["Excel, Python", "Excel, PowerBI, Excel", None, "Python"]
    res = analyze_multiple_choice("q2", "Tools", values, delimiter=",")

    assert res.total_respondents == 4
    assert res.valid_respondents == 3
    assert res.missing_count == 1

    # Katılımcı bazlı yüzdelerin toplamı birden fazla seçim yapıldığı için %100'ü aşmalıdır
    by_opt = {o.option: o for o in res.options}
    assert by_opt["Excel"].count == 2
    assert by_opt["Python"].count == 2
    assert by_opt["PowerBI"].count == 1
    assert sum(o.percentage_valid for o in res.options) > 100.0


def test_likert_numeric_summary_and_turkish_decimal():
    """Likert sorusunda Türkçe ondalık virgülünün ayrıştırılmasını, ortalama ve Top-2/Bottom-2 oranlarını doğrular."""
    values = ["5", "4,0", "5", "2", None]
    res = analyze_numeric("q3", "Memnuniyet", values, question_type=QuestionType.LIKERT)

    assert res.valid_respondents == 4
    assert res.missing_count == 1
    assert res.numeric_summary is not None
    assert res.numeric_summary.mean == 4.0
    assert res.numeric_summary.top2_pct == 75.0
    assert res.numeric_summary.bottom2_pct == 25.0


def test_open_text_and_filters_and_crosstab():
    """DataFrame filtreleme, çapraz tablo, açık uçlu kelime sıklığı ve toplu veri seti analizini doğrular."""
    df = pd.DataFrame(
        {
            "sehir": ["İstanbul", "Ankara", "İstanbul", "İzmir"],
            "dil": ["Python", "Python", "Go", "Python"],
            "yorum": ["Python çok hızlı", "Arayüz sade", "Go hızlı çalışıyor", None],
        }
    )

    # Kategorik filtrelemenin yalnızca İstanbul satırlarını döndürdüğünü kontrol et
    filtered = apply_dataframe_filters(df, {"sehir": ["İstanbul"]}, combine_mode="AND")
    assert len(filtered) == 2

    # Şehir × Dil çapraz tablosunda beklenen kesişim sayısını doğrula
    ct = build_crosstab(df, "sehir", "dil")
    assert int(ct.loc["İstanbul", "Python"]) == 1

    # Açık uçlu metinlerde stopword hariç kelime sıklığını doğrula
    text_res = analyze_open_text("q4", "Yorum", df["yorum"].tolist())
    assert text_res.valid_respondents == 3
    assert any(w.option == "hızlı" and w.count == 2 for w in text_res.word_frequencies)

    # Filtrelenmiş veri seti üzerinde toplu analiz özetini doğrula
    mappings = [
        ColumnMappingItem(column_key="c1", original_header="sehir", question_text="Şehir", question_type=QuestionType.DEMOGRAPHIC, position=0),
        ColumnMappingItem(column_key="c2", original_header="dil", question_text="Dil", question_type=QuestionType.SINGLE_CHOICE, position=1),
    ]
    summary = analyze_dataset(filtered, mappings, dataset_name="Test")
    assert summary.total_rows == 2
    assert summary.question_count == 2
