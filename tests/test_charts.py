"""
Ad Soyad : Yusuf Kağan Arslan
Numara   : 20253004018
Açıklama : Plotly grafik üreticilerinin (çubuk, yatay çubuk, donut, alan, histogram ve ısı haritası) doğru figür ürettiğini test eder.
"""

import pandas as pd

from survey_analytics.services.analysis.engine import (
    analyze_numeric,
    analyze_single_choice,
    build_crosstab,
)
from survey_analytics.services.charts.plotly_charts import (
    build_crosstab_heatmap,
    build_histogram_chart,
    build_option_chart,
)


def test_all_plotly_chart_builders():
    """Tüm Plotly grafik üreticilerinin hatasız ve veri içeren figür döndürdüğünü doğrular."""
    # Seçenek grafikleri (dikey çubuk, yatay çubuk, donut, alan)
    q_single = analyze_single_choice("q1", "Dil", ["Python", "Python", "Go"])
    for chart_type in ("bar", "horizontal_bar", "donut", "area"):
        fig = build_option_chart(q_single, chart_type=chart_type, metric="count")
        assert len(fig.data) > 0

    # Sayısal dağılım histogramı
    q_num = analyze_numeric("q2", "Puan", [1, 2, 3, 4, 5])
    fig_hist = build_histogram_chart(q_num)
    assert len(fig_hist.data) > 0

    # Çapraz tablo ısı haritası (heatmap)
    df = pd.DataFrame({"sehir": ["İstanbul", "Ankara", "İstanbul"], "dil": ["Python", "Go", "Python"]})
    ct = build_crosstab(df, "sehir", "dil")
    fig_hm = build_crosstab_heatmap(ct, "sehir", "dil")
    assert len(fig_hm.data) > 0
