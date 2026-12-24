"""
Ad Soyad : Yusuf Kağan Arslan
Numara   : 20253004018
Açıklama : Survey Analytics Platform için çok sekmeli Streamlit web arayüzünü ve kullanıcı akışlarını yönetir.
"""

import os
import sys
from pathlib import Path

import pandas as pd
import streamlit as st

# `streamlit run app.py` doğrudan çalıştırıldığında src/ klasörünü import yoluna ekle
ROOT_DIR = Path(__file__).resolve().parent
SRC_DIR = ROOT_DIR / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

# Settings yüklenmeden önce Streamlit Cloud Secrets (st.secrets) değerlerini os.environ'a aktar
try:
    for _secret_key in (
        "SUPABASE_URL",
        "SUPABASE_KEY",
        "SUPABASE_SERVICE_ROLE_KEY",
        "SUPABASE_STORAGE_BUCKET",
        "GEMINI_API_KEY",
        "GEMINI_MODEL",
    ):
        if _secret_key in st.secrets and not os.environ.get(_secret_key):
            os.environ[_secret_key] = str(st.secrets[_secret_key])
except Exception:
    pass

from survey_analytics.core.config import settings
from survey_analytics.core.schemas import ColumnMappingItem, QuestionType
from survey_analytics.services.ai.gemini_service import ask_gemini_about_survey
from survey_analytics.services.analysis.engine import (
    analyze_dataset,
    apply_dataframe_filters,
    build_crosstab,
)
from survey_analytics.services.charts.plotly_charts import (
    build_crosstab_heatmap,
    build_histogram_chart,
    build_option_chart,
)
from survey_analytics.services.exports.report_exporter import (
    export_excel_report_bytes,
    export_results_csv_bytes,
    summary_to_flat_table,
)
from survey_analytics.services.generator.survey_generator import (
    SURVEY_TEMPLATES,
    dataframe_to_csv_bytes,
    dataframe_to_xlsx_bytes,
    generate_synthetic_survey,
)
from survey_analytics.services.importers.file_reader import inspect_survey_file
from survey_analytics.services.storage.supabase_repo import SupabaseRepository

st.set_page_config(
    page_title="Survey Analytics Platform",
    page_icon="📊",
    layout="wide",
)


def _init_state() -> None:
    """Streamlit oturum durumundaki (session_state) varsayılan anahtarları başlatır."""
    defaults = {
        "raw_df": None,
        "dataset_name": None,
        "source_filename": None,
        "file_type": "csv",
        "raw_bytes": b"",
        "inspect_meta": None,
        "mappings": [],
        "ai_history": [],
        "ai_summary": None,
    }
    for key, val in defaults.items():
        if key not in st.session_state:
            st.session_state[key] = val


def _load_dataframe_into_session(
    df: pd.DataFrame,
    dataset_name: str,
    source_filename: str,
    file_type: str,
    raw_bytes: bytes,
    inspect_meta=None,
    mappings: list[ColumnMappingItem] | None = None,
) -> None:
    """Yüklenen veya üretilen anket DataFrame'ini ve kolon eşleştirmelerini oturum durumuna yazar."""
    st.session_state.raw_df = df
    st.session_state.dataset_name = dataset_name
    st.session_state.source_filename = source_filename
    st.session_state.file_type = file_type
    st.session_state.raw_bytes = raw_bytes
    st.session_state.inspect_meta = inspect_meta
    st.session_state.ai_history = []
    st.session_state.ai_summary = None

    if mappings is not None:
        st.session_state.mappings = mappings
    elif inspect_meta is not None:
        st.session_state.mappings = [
            ColumnMappingItem(
                column_key=c.column_key,
                original_header=c.original_header,
                question_text=c.original_header,
                question_type=c.suggested_type,
                multi_delimiter=",",
                position=idx,
            )
            for idx, c in enumerate(inspect_meta.columns)
        ]


_init_state()

st.title("📊 Survey Analytics Platform")
st.caption("CSV/Excel anket analizi • Sentetik veri üreteci • Etkileşimli grafikler • Supabase • Gemini AI")

# =============================================================================
# Yan Menü: API/Supabase Anahtarları (isteğe bağlı geçersiz kılma) ve Dinamik Filtreler
# =============================================================================
with st.sidebar:
    st.header("⚙️ Bağlantılar & Ayarlar")
    with st.expander("API & Supabase Anahtarları (.env yoksa)", expanded=False):
        runtime_gemini_key = st.text_input(
            "Gemini API Key",
            value="",
            type="password",
            help="Boş bırakılırsa .env içindeki GEMINI_API_KEY kullanılır.",
        )
        runtime_gemini_model = st.text_input(
            "Gemini Model",
            value=os.getenv("GEMINI_MODEL") or settings.gemini_model,
        )
        runtime_sb_url = st.text_input("Supabase URL", value="")
        runtime_sb_key = st.text_input("Supabase Key (Secret / Publishable)", value="", type="password")

    st.divider()
    st.header("🔍 Dashboard Filtreleri")

    raw_df: pd.DataFrame | None = st.session_state.raw_df
    mappings: list[ColumnMappingItem] = st.session_state.mappings
    filtered_df = raw_df

    if raw_df is not None and not raw_df.empty and mappings:
        combine_mode = st.radio("Filtre Birleştirme", options=["AND", "OR"], horizontal=True)
        categorical_filters: dict[str, list[str]] = {}

        filterable_cols = [
            m
            for m in mappings
            if m.question_type in (QuestionType.DEMOGRAPHIC, QuestionType.SINGLE_CHOICE, QuestionType.LIKERT)
            and m.original_header in raw_df.columns
        ]

        for m in filterable_cols[:6]:
            unique_vals = sorted(
                {
                    str(v).strip()
                    for v in raw_df[m.original_header].dropna().tolist()
                    if str(v).strip() != ""
                }
            )
            if 1 < len(unique_vals) <= 30:
                chosen = st.multiselect(m.question_text, options=unique_vals, key=f"flt_{m.column_key}")
                if chosen:
                    categorical_filters[m.original_header] = chosen

        date_cols = [m.original_header for m in mappings if m.question_type == QuestionType.DATE and m.original_header in raw_df.columns]
        selected_date_col = date_cols[0] if date_cols else None
        date_range_tuple = None
        if selected_date_col:
            parsed_dates = pd.to_datetime(raw_df[selected_date_col], errors="coerce").dropna()
            if not parsed_dates.empty:
                min_d, max_d = parsed_dates.min().date(), parsed_dates.max().date()
                picked = st.date_input("Tarih Aralığı", value=(min_d, max_d), min_value=min_d, max_value=max_d)
                if isinstance(picked, tuple) and len(picked) == 2:
                    date_range_tuple = (str(picked[0]), str(picked[1]))

        filtered_df = apply_dataframe_filters(
            raw_df,
            categorical_filters=categorical_filters,
            combine_mode=combine_mode,
            date_column=selected_date_col,
            date_range=date_range_tuple,
        )
        st.info(f"Filtre sonucu: **{len(filtered_df)}** / {len(raw_df)} katılımcı")
    else:
        st.caption("Filtrelemek için önce bir veri seti yükleyin veya üretin.")


# =============================================================================
# Ana Uygulama Sekmeleri
# =============================================================================
tab_upload, tab_mapping, tab_dashboard, tab_raw, tab_ai, tab_supabase = st.tabs(
    [
        "1️⃣ Yükle & Üret",
        "2️⃣ Kolon Eşleştirme",
        "3️⃣ Dashboard & Grafikler",
        "4️⃣ Ham Cevaplar",
        "5️⃣ Gemini AI Analist",
        "6️⃣ Supabase Projeler",
    ]
)

# -----------------------------------------------------------------------------
# Sekme 1: Dosya Yükleme, Örnek Veri Setleri ve Sentetik Anket Üreteci
# -----------------------------------------------------------------------------
with tab_upload:
    col_left, col_right = st.columns(2, gap="large")

    with col_left:
        st.subheader("📁 Dosya Yükle (CSV / XLSX)")
        uploaded = st.file_uploader("Anket dosyanızı seçin", type=["csv", "xlsx", "xls", "tsv"])
        header_row_idx = st.number_input("Başlık Satırı İndeksi (0 = ilk satır)", min_value=0, max_value=20, value=0)

        if uploaded is not None:
            file_bytes = uploaded.getvalue()
            sheet_choice = None
            if uploaded.name.lower().endswith((".xlsx", ".xls")):
                _, pre_meta = inspect_survey_file(file_bytes, uploaded.name, header_row=int(header_row_idx))
                if len(pre_meta.sheet_names) > 1:
                    sheet_choice = st.selectbox("Excel Sayfası (Sheet)", options=pre_meta.sheet_names)

            if st.button("Dosyayı İncele ve Yükle", type="primary"):
                df_loaded, meta = inspect_survey_file(
                    file_bytes,
                    uploaded.name,
                    sheet_name=sheet_choice,
                    header_row=int(header_row_idx),
                )
                _load_dataframe_into_session(
                    df=df_loaded,
                    dataset_name=Path(uploaded.name).stem,
                    source_filename=uploaded.name,
                    file_type=meta.file_type,
                    raw_bytes=file_bytes,
                    inspect_meta=meta,
                )
                st.success(
                    f"'{uploaded.name}' yüklendi! ({meta.row_count} satır, {meta.column_count} kolon). "
                    "Kolon Eşleştirme veya Dashboard sekmesine geçebilirsiniz."
                )

        st.divider()
        st.subheader("📄 Örnek Dosyalarla Hızlı Dene")
        example_files = sorted((ROOT_DIR / "examples").glob("*.csv"))
        if example_files:
            selected_example = st.selectbox("Örnek Veri Seti", options=example_files, format_func=lambda p: p.name)
            if st.button("Örneği Yükle"):
                ex_bytes = selected_example.read_bytes()
                df_ex, meta_ex = inspect_survey_file(ex_bytes, selected_example.name)
                _load_dataframe_into_session(
                    df=df_ex,
                    dataset_name=selected_example.stem,
                    source_filename=selected_example.name,
                    file_type="csv",
                    raw_bytes=ex_bytes,
                    inspect_meta=meta_ex,
                )
                st.success(f"Örnek '{selected_example.name}' yüklendi ({meta_ex.row_count} katılımcı)!")

    with col_right:
        st.subheader("🧪 Sentetik Anket Veri Üreteci (Generator)")
        st.caption("Gerçek dosyanız yoksa test için gerçekçi Türkçe anket verisi üretin.")

        gen_template = st.selectbox(
            "Anket Şablonu",
            options=list(SURVEY_TEMPLATES.keys()),
            format_func=lambda k: SURVEY_TEMPLATES[k],
        )
        gen_rows = st.slider("Katılımcı (Satır) Sayısı", min_value=20, max_value=1000, value=150, step=10)
        gen_missing = st.slider("Eksik (Boş) Cevap Oranı (%)", min_value=0, max_value=30, value=6) / 100.0
        gen_delim = st.selectbox("Çoklu Seçim Ayracı", options=[",", ";", "|"], index=0)
        gen_seed = st.number_input("Rastgelelik Tohumu (Seed)", min_value=1, max_value=9999, value=42)

        if st.button("Veri Üret ve Analize Al", type="primary"):
            gen_df = generate_synthetic_survey(
                template_key=gen_template,
                row_count=int(gen_rows),
                missing_rate=float(gen_missing),
                multi_delimiter=gen_delim,
                seed=int(gen_seed),
            )
            gen_csv = dataframe_to_csv_bytes(gen_df)
            filename = f"{gen_template}_{gen_rows}.csv"
            _, gen_meta = inspect_survey_file(gen_csv, filename)
            auto_mappings = [
                ColumnMappingItem(
                    column_key=c.column_key,
                    original_header=c.original_header,
                    question_text=c.original_header,
                    question_type=c.suggested_type,
                    multi_delimiter=gen_delim,
                    position=idx,
                )
                for idx, c in enumerate(gen_meta.columns)
            ]
            _load_dataframe_into_session(
                df=gen_df,
                dataset_name=SURVEY_TEMPLATES[gen_template],
                source_filename=filename,
                file_type="generated",
                raw_bytes=gen_csv,
                inspect_meta=gen_meta,
                mappings=auto_mappings,
            )
            st.success(f"{gen_rows} katılımcılı sentetik anket üretildi ve analiz hazır!")

        if st.session_state.raw_df is not None:
            dl_c1, dl_c2 = st.columns(2)
            with dl_c1:
                st.download_button(
                    "Üretilen/Aktif Veriyi CSV İndir",
                    data=dataframe_to_csv_bytes(st.session_state.raw_df),
                    file_name=f"{st.session_state.source_filename or 'anket'}.csv",
                    mime="text/csv",
                )
            with dl_c2:
                st.download_button(
                    "Üretilen/Aktif Veriyi Excel (.xlsx) İndir",
                    data=dataframe_to_xlsx_bytes(st.session_state.raw_df),
                    file_name=f"{Path(st.session_state.source_filename or 'anket').stem}.xlsx",
                    mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                )

# -----------------------------------------------------------------------------
# Sekme 2: Kolon Eşleştirme ve İlk Satır Önizlemesi
# -----------------------------------------------------------------------------
with tab_mapping:
    if raw_df is None:
        st.info("Önce 'Yükle & Üret' sekmesinden bir dosya yükleyin veya sentetik veri üretin.")
    else:
        st.subheader("🧩 Kolon Eşleştirme ve Soru Tipi Onayı")
        st.caption("Sistemin tahmin ettiği soru tiplerini buradan düzeltebilirsiniz.")

        type_options = [qt.value for qt in QuestionType]
        updated_mappings: list[ColumnMappingItem] = []

        for idx, m in enumerate(mappings):
            c1, c2, c3, c4 = st.columns([2.2, 2.5, 1.8, 1.0])
            with c1:
                st.text_input("Ham Kolon", value=m.original_header, disabled=True, key=f"hdr_{idx}")
            with c2:
                q_text = st.text_input("Görünen Soru Başlığı", value=m.question_text, key=f"qtxt_{idx}")
            with c3:
                q_type_val = st.selectbox(
                    "Soru Tipi",
                    options=type_options,
                    index=type_options.index(m.question_type.value),
                    key=f"qtype_{idx}",
                )
            with c4:
                delim_val = st.text_input("Ayraç", value=m.multi_delimiter, key=f"delim_{idx}")

            updated_mappings.append(
                ColumnMappingItem(
                    column_key=m.column_key,
                    original_header=m.original_header,
                    question_text=q_text.strip() or m.original_header,
                    question_type=QuestionType(q_type_val),
                    multi_delimiter=delim_val or ",",
                    position=idx,
                )
            )

        if st.button("Eşleştirmeyi Kaydet & Uygula", type="primary"):
            st.session_state.mappings = updated_mappings
            st.success("Kolon eşleştirmeleri güncellendi! Dashboard'u kontrol edebilirsiniz.")

        st.divider()
        st.subheader("👀 İlk 10 Satır Önizleme")
        st.dataframe(raw_df.head(10), use_container_width=True)

# -----------------------------------------------------------------------------
# Sekme 3: Analiz Dashboard'u, Grafikler ve Rapor Dışa Aktarma
# -----------------------------------------------------------------------------
with tab_dashboard:
    if filtered_df is None or not mappings:
        st.info("Analiz görmek için önce bir anket yükleyin veya üretin.")
    else:
        summary = analyze_dataset(
            filtered_df,
            st.session_state.mappings,
            dataset_name=st.session_state.dataset_name or "Anket",
        )

        # Üst KPI özet kartları
        k1, k2, k3, k4 = st.columns(4)
        k1.metric("Toplam Katılımcı (Filtreli)", summary.total_rows)
        k2.metric("Analiz Edilen Soru", summary.question_count)
        k3.metric("Genel Doluluk Oranı", f"%{summary.overall_completion_rate:.1f}")
        k4.metric("Veri Kalitesi Uyarısı", len(summary.data_quality_warnings))

        for warn in summary.data_quality_warnings:
            st.warning(warn)

        # CSV ve Excel dışa aktarma butonları
        exp_c1, exp_c2 = st.columns([1, 1])
        with exp_c1:
            st.download_button(
                "📥 Sıralı Sonuç Tablosunu İndir (CSV)",
                data=export_results_csv_bytes(summary),
                file_name="anket_sonuc_tablosu.csv",
                mime="text/csv",
            )
        with exp_c2:
            st.download_button(
                "📥 Tam Raporu İndir (Excel .xlsx)",
                data=export_excel_report_bytes(summary, filtered_df),
                file_name="anket_tam_rapor.xlsx",
                mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            )

        st.divider()

        # Her soru için etkileşimli grafik ve sonuç tablosu kartları
        for q in summary.questions:
            with st.container(border=True):
                head_l, head_r = st.columns([3, 2])
                with head_l:
                    st.markdown(f"#### {q.question_text}")
                    st.caption(
                        f"Tip: `{q.question_type.value}` • Geçerli: **{q.valid_respondents}** / "
                        f"Toplam: **{q.total_respondents}** • Boş: **{q.missing_count}**"
                    )
                with head_r:
                    if q.options:
                        ctrl1, ctrl2 = st.columns(2)
                        with ctrl1:
                            chart_options = ["bar", "horizontal_bar", "donut", "area"]
                            default_idx = chart_options.index(q.recommended_chart) if q.recommended_chart in chart_options else 0
                            chosen_chart = st.selectbox(
                                "Grafik Türü",
                                options=chart_options,
                                index=default_idx,
                                key=f"chart_{q.column_key}",
                            )
                        with ctrl2:
                            chosen_metric = st.radio(
                                "Metrik",
                                options=["count", "percentage"],
                                format_func=lambda v: "Adet" if v == "count" else "Yüzde (%)",
                                horizontal=True,
                                key=f"metric_{q.column_key}",
                            )

                if q.question_type == QuestionType.MULTIPLE_CHOICE:
                    st.info("Çoklu seçim sorusu: Katılımcılar birden fazla seçenek seçebildiği için yüzdelerin toplamı %100'ü aşabilir.")

                if q.numeric_summary:
                    ns = q.numeric_summary
                    m1, m2, m3, m4, m5 = st.columns(5)
                    m1.metric("Ortalama", f"{ns.mean:.2f}" if ns.mean is not None else "-")
                    m2.metric("Medyan", f"{ns.median:.2f}" if ns.median is not None else "-")
                    m3.metric("Min / Max", f"{ns.min_value} / {ns.max_value}" if ns.min_value is not None else "-")
                    m4.metric("Std Sapma", f"{ns.std_dev:.2f}" if ns.std_dev is not None else "-")
                    m5.metric("Top-2 Box", f"%{ns.top2_pct:.1f}" if ns.top2_pct is not None else "-")

                if q.options:
                    c_chart, c_table = st.columns([1.3, 1.0])
                    with c_chart:
                        fig = build_option_chart(q, chart_type=chosen_chart, metric=chosen_metric)
                        st.plotly_chart(fig, use_container_width=True)
                    with c_table:
                        tbl = pd.DataFrame(
                            [
                                {
                                    "Sıra": f"#{o.rank}",
                                    "Seçenek": o.option,
                                    "Oy": o.count,
                                    "Geçerli %": round(o.percentage_valid, 1),
                                    "Toplam %": round(o.percentage_total, 1),
                                }
                                for o in q.options
                            ]
                        )
                        st.dataframe(tbl, use_container_width=True, hide_index=True)

                elif q.question_type == QuestionType.NUMERIC:
                    st.plotly_chart(build_histogram_chart(q), use_container_width=True)

                elif q.question_type == QuestionType.DATE and q.date_counts:
                    fig_date = build_option_chart(q, chart_type="area", metric="count", stats_override=q.date_counts)
                    st.plotly_chart(fig_date, use_container_width=True)

                elif q.question_type == QuestionType.OPEN_TEXT:
                    t1, t2 = st.columns(2)
                    with t1:
                        st.markdown("**Sık Geçen Kelimeler**")
                        if q.word_frequencies:
                            fig_w = build_option_chart(
                                q, chart_type="horizontal_bar", metric="count", stats_override=q.word_frequencies
                            )
                            st.plotly_chart(fig_w, use_container_width=True)
                    with t2:
                        st.markdown("**Örnek Yanıtlar**")
                        for txt in q.text_samples[:8]:
                            st.markdown(f"- *{txt}*")

        # İki kategorik kolon arasında çapraz kırılım ısı haritası (Heatmap)
        cat_headers = [
            m.original_header
            for m in st.session_state.mappings
            if m.question_type in (QuestionType.SINGLE_CHOICE, QuestionType.DEMOGRAPHIC, QuestionType.LIKERT)
            and m.original_header in filtered_df.columns
        ]
        if len(cat_headers) >= 2:
            st.divider()
            st.subheader("🔥 Çapraz Kırılım (Heatmap)")
            hc1, hc2 = st.columns(2)
            with hc1:
                row_col = st.selectbox("Satır Değişkeni", options=cat_headers, index=0)
            with hc2:
                col_col = st.selectbox("Kolon Değişkeni", options=cat_headers, index=1)
            if row_col != col_col:
                ct = build_crosstab(filtered_df, row_col, col_col)
                st.plotly_chart(build_crosstab_heatmap(ct, row_col, col_col), use_container_width=True)

        with st.expander("📋 Tüm Soruların Birleşik Sıralı Sonuç Tablosu"):
            st.dataframe(summary_to_flat_table(summary), use_container_width=True, hide_index=True)

# -----------------------------------------------------------------------------
# Sekme 4: Ham Katılımcı Cevapları ve Arama
# -----------------------------------------------------------------------------
with tab_raw:
    if filtered_df is None:
        st.info("Veri yüklenmedi.")
    else:
        st.subheader("🗂️ Ham Katılımcı Cevapları")
        search_q = st.text_input("Tabloda Ara (tüm kolonlarda)")
        display_df = filtered_df
        if search_q.strip():
            mask = display_df.astype(str).apply(lambda col: col.str.contains(search_q.strip(), case=False, na=False)).any(axis=1)
            display_df = display_df[mask]
        st.caption(f"Gösterilen kayıt: {len(display_df)}")
        st.dataframe(display_df, use_container_width=True)
        st.download_button(
            "Filtrelenmiş Ham Veriyi İndir (CSV)",
            data=dataframe_to_csv_bytes(display_df),
            file_name="filtrelenmis_ham_cevaplar.csv",
            mime="text/csv",
        )

# -----------------------------------------------------------------------------
# Sekme 5: Gemini AI Analist (Özet, Tema Analizi ve Soru-Cevap)
# -----------------------------------------------------------------------------
with tab_ai:
    if filtered_df is None or not mappings:
        st.info("AI analizi için önce bir veri seti yükleyin veya üretin.")
    else:
        summary = analyze_dataset(
            filtered_df,
            st.session_state.mappings,
            dataset_name=st.session_state.dataset_name or "Anket",
        )
        st.subheader("🤖 Gemini AI Anket Analisti")
        st.caption("Gemini yalnızca Python motorunun hesapladığı kesin özetleri yorumlar; sayı uydurmaz.")

        ai_c1, ai_c2 = st.columns(2)
        with ai_c1:
            if st.button("✨ Yönetici Özeti & 5 Bulgu Üret", type="primary"):
                with st.spinner("Gemini deterministik sonuçları yorumluyor..."):
                    try:
                        res = ask_gemini_about_survey(
                            summary,
                            mode="summary",
                            api_key=runtime_gemini_key,
                            model_name=runtime_gemini_model,
                        )
                        st.session_state.ai_summary = res["answer"]
                    except Exception as exc:
                        st.error(str(exc))
        with ai_c2:
            if st.button("💬 Açık Uçlu Tema Analizi Yap"):
                with st.spinner("Açık uçlu yanıtlar analiz ediliyor..."):
                    try:
                        res = ask_gemini_about_survey(
                            summary,
                            mode="themes",
                            api_key=runtime_gemini_key,
                            model_name=runtime_gemini_model,
                        )
                        st.session_state.ai_summary = res["answer"]
                    except Exception as exc:
                        st.error(str(exc))

        if st.session_state.ai_summary:
            with st.container(border=True):
                st.markdown(st.session_state.ai_summary)

        st.divider()
        st.markdown("#### Doğal Dilde Soru-Cevap")
        for msg in st.session_state.ai_history:
            with st.chat_message(msg["role"]):
                st.markdown(msg["content"])

        user_prompt = st.chat_input("Örn: En çok seçilen seçenek hangisi? Veri kalitesi sorunu var mı?")
        if user_prompt:
            st.session_state.ai_history.append({"role": "user", "content": user_prompt})
            with st.chat_message("user"):
                st.markdown(user_prompt)

            with st.chat_message("assistant"):
                with st.spinner("Analiz ediliyor..."):
                    try:
                        ai_resp = ask_gemini_about_survey(
                            summary,
                            user_question=user_prompt,
                            mode="qa",
                            api_key=runtime_gemini_key,
                            model_name=runtime_gemini_model,
                        )
                        answer_text = ai_resp["answer"]
                    except Exception as exc:
                        answer_text = f"Hata: {exc}"
                    st.markdown(answer_text)
                    st.session_state.ai_history.append({"role": "assistant", "content": answer_text})

# -----------------------------------------------------------------------------
# Sekme 6: Supabase Proje ve Veri Seti Kalıcılığı
# -----------------------------------------------------------------------------
with tab_supabase:
    st.subheader("🗄️ Supabase Proje & Veri Seti Yönetimi")
    try:
        repo = SupabaseRepository(url=runtime_sb_url, key=runtime_sb_key)
        projects = repo.list_projects()
        saved_datasets = repo.list_datasets()
        sb_ready = True
    except Exception as exc:
        sb_ready = False
        projects = []
        saved_datasets = []
        st.warning(
            "Supabase bağlantısı kurulamadı veya yetki hatası alındı. "
            "Streamlit Cloud Secrets / `.env` içindeki `SUPABASE_URL` ve `SUPABASE_SERVICE_ROLE_KEY` "
            "değerlerini kontrol edin."
        )
        st.caption(f"Hata detayı: {exc}")

    if sb_ready:
        p_col1, p_col2 = st.columns(2)
        with p_col1:
            st.markdown("**Yeni Proje Oluştur**")
            new_proj_name = st.text_input("Proje Adı", placeholder="Örn: 2026 Müşteri Memnuniyeti")
            new_proj_desc = st.text_input("Açıklama (Opsiyonel)")
            if st.button("Proje Oluştur") and new_proj_name.strip():
                try:
                    created = repo.create_project(new_proj_name, new_proj_desc)
                    st.success(f"Proje oluşturuldu: {created['name']}")
                    st.rerun()
                except Exception as exc:
                    st.error(f"Proje oluşturulamadı: {exc}")

        with p_col2:
            st.markdown("**Aktif Veri Setini Supabase'e Kaydet**")
            if not projects:
                st.warning("Önce soldan bir proje oluşturun.")
            elif raw_df is None:
                st.warning("Kaydedilecek aktif veri seti yok.")
            else:
                chosen_proj = st.selectbox(
                    "Hedef Proje",
                    options=projects,
                    format_func=lambda p: p["name"],
                )
                if st.button("Normalize Ederek Supabase'e Kaydet", type="primary"):
                    with st.spinner("Storage + PostgreSQL tablolarına yazılıyor..."):
                        try:
                            summary = analyze_dataset(
                                raw_df,
                                st.session_state.mappings,
                                dataset_name=st.session_state.dataset_name or "Anket",
                            )
                            ds_id = repo.save_survey_dataset(
                                project_id=chosen_proj["id"],
                                dataset_name=st.session_state.dataset_name or "Anket",
                                source_filename=st.session_state.source_filename or "anket.csv",
                                file_type=st.session_state.file_type,
                                raw_bytes=st.session_state.raw_bytes,
                                df=raw_df,
                                mappings=st.session_state.mappings,
                                summary=summary,
                            )
                            if st.session_state.ai_summary:
                                repo.save_ai_report(
                                    ds_id,
                                    model=runtime_gemini_model or settings.gemini_model,
                                    report_text=st.session_state.ai_summary,
                                )
                            st.success(f"Veri seti Supabase'e kaydedildi! (ID: {ds_id})")
                        except Exception as exc:
                            st.error(f"Veri seti kaydedilemedi: {exc}")

        st.divider()
        st.markdown("**Kayıtlı Veri Setlerini Yükle**")
        if not saved_datasets:
            st.caption("Henüz Supabase'de kayıtlı veri seti yok.")
        else:
            ds_choice = st.selectbox(
                "Veri Seti Seçin",
                options=saved_datasets,
                format_func=lambda d: f"{d['name']} ({d['row_count']} satır • {d['source_filename']})",
            )
            if st.button("Seçili Veri Setini Dashboard'a Yükle"):
                with st.spinner("Supabase'den veri çekiliyor..."):
                    try:
                        loaded_df, loaded_mappings, loaded_name = repo.load_dataset_dataframe(ds_choice["id"])
                        _load_dataframe_into_session(
                            df=loaded_df,
                            dataset_name=loaded_name,
                            source_filename=ds_choice["source_filename"],
                            file_type=ds_choice["file_type"],
                            raw_bytes=dataframe_to_csv_bytes(loaded_df),
                            mappings=loaded_mappings,
                        )
                        st.success(f"'{loaded_name}' başarıyla yüklendi!")
                    except Exception as exc:
                        st.error(f"Veri seti yüklenemedi: {exc}")
