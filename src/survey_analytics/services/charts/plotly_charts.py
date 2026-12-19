import pandas as pd
import plotly.express as px
import plotly.graph_objects as go

from survey_analytics.core.schemas import OptionStat, QuestionAnalysisResult


def build_option_chart(
    question: QuestionAnalysisResult,
    chart_type: str = "bar",
    metric: str = "count",
    stats_override: list[OptionStat] | None = None,
) -> go.Figure:
    """Create a Plotly figure (bar, horizontal_bar, donut, area) from deterministic stats."""
    stats = stats_override if stats_override is not None else question.options
    if not stats:
        fig = go.Figure()
        fig.update_layout(title="Gösterilecek veri yok")
        return fig

    labels = [s.option for s in stats]
    values = [s.count if metric == "count" else round(s.percentage_valid, 1) for s in stats]
    y_title = "Oy / Adet" if metric == "count" else "Geçerli Yüzde (%)"
    text_labels = [str(v) if metric == "count" else f"%{v:.1f}" for v in values]

    if chart_type == "donut":
        fig = px.pie(
            names=labels,
            values=values,
            hole=0.48,
            title=question.question_text,
        )
        fig.update_traces(textposition="inside", textinfo="percent+label")
    elif chart_type == "horizontal_bar":
        fig = go.Figure(
            go.Bar(
                x=values[::-1],
                y=labels[::-1],
                orientation="h",
                text=text_labels[::-1],
                textposition="auto",
                marker_color="#4f46e5",
            )
        )
        fig.update_layout(
            title=question.question_text,
            xaxis_title=y_title,
            yaxis_title="",
        )
    elif chart_type == "area":
        fig = go.Figure(
            go.Scatter(
                x=labels,
                y=values,
                mode="lines+markers",
                fill="tozeroy",
                line=dict(color="#4f46e5", width=2.5),
            )
        )
        fig.update_layout(
            title=question.question_text,
            xaxis_title="",
            yaxis_title=y_title,
        )
    else:
        fig = go.Figure(
            go.Bar(
                x=labels,
                y=values,
                text=text_labels,
                textposition="auto",
                marker_color="#4f46e5",
            )
        )
        fig.update_layout(
            title=question.question_text,
            xaxis_title="",
            yaxis_title=y_title,
        )

    fig.update_layout(
        margin=dict(l=20, r=20, t=50, b=20),
        template="plotly_white",
        height=360,
    )
    return fig


def build_histogram_chart(question: QuestionAnalysisResult) -> go.Figure:
    """Create a histogram for numeric questions."""
    if not question.numeric_values:
        fig = go.Figure()
        fig.update_layout(title="Sayısal veri yok")
        return fig

    fig = px.histogram(
        x=question.numeric_values,
        nbins=min(20, max(5, len(set(question.numeric_values)))),
        title=question.question_text,
        labels={"x": question.question_text, "y": "Katılımcı Sayısı"},
        color_discrete_sequence=["#4f46e5"],
    )
    fig.update_layout(
        margin=dict(l=20, r=20, t=50, b=20),
        template="plotly_white",
        height=360,
        yaxis_title="Katılımcı Sayısı",
    )
    return fig


def build_crosstab_heatmap(crosstab_df: pd.DataFrame, row_label: str, col_label: str) -> go.Figure:
    """Create an interactive heatmap from a cross-tabulation DataFrame."""
    if crosstab_df.empty:
        fig = go.Figure()
        fig.update_layout(title="Çapraz dağılım için veri yok")
        return fig

    fig = px.imshow(
        crosstab_df,
        text_auto=True,
        aspect="auto",
        color_continuous_scale="Blues",
        labels=dict(x=col_label, y=row_label, color="Kişi"),
        title=f"{row_label} × {col_label} Çapraz Dağılımı",
    )
    fig.update_layout(margin=dict(l=20, r=20, t=50, b=20), height=420)
    return fig
