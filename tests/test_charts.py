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
    q_single = analyze_single_choice("q1", "Dil", ["Python", "Python", "Go"])
    for chart_type in ("bar", "horizontal_bar", "donut", "area"):
        fig = build_option_chart(q_single, chart_type=chart_type, metric="count")
        assert len(fig.data) > 0

    q_num = analyze_numeric("q2", "Puan", [1, 2, 3, 4, 5])
    fig_hist = build_histogram_chart(q_num)
    assert len(fig_hist.data) > 0

    df = pd.DataFrame({"sehir": ["İstanbul", "Ankara", "İstanbul"], "dil": ["Python", "Go", "Python"]})
    ct = build_crosstab(df, "sehir", "dil")
    fig_hm = build_crosstab_heatmap(ct, "sehir", "dil")
    assert len(fig_hm.data) > 0
