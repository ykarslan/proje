"""
Ad Soyad : Yusuf Kağan Arslan
Numara   : 20253004018
Açıklama : Anket dosya inceleme ve hızlı analiz uç noktalarını sunan isteğe bağlı FastAPI servisini tanımlar.
"""

from fastapi import FastAPI, File, Form, HTTPException, UploadFile

from survey_analytics.core.config import settings
from survey_analytics.core.schemas import (
    ColumnMappingItem,
    DatasetAnalysisSummary,
    InspectResponse,
)
from survey_analytics.services.analysis.engine import analyze_dataset
from survey_analytics.services.importers.file_reader import inspect_survey_file

# FastAPI uygulama örneğini oluştur
app = FastAPI(
    title="Survey Analytics Python API",
    version="0.1.0",
    description="Optional REST API exposing deterministic survey inspection and analysis.",
)


@app.get("/api/v1/health")
def health_check() -> dict[str, str]:
    """API servisinin çalışır durumda olduğunu doğrulayan sağlık kontrolü uç noktası."""
    return {"status": "ok", "service": "survey-analytics-python"}


@app.post("/api/v1/datasets/inspect", response_model=InspectResponse)
async def inspect_file(
    file: UploadFile = File(...),
    sheet_name: str | None = Form(default=None),
    header_row: int = Form(default=0),
) -> InspectResponse:
    """Yüklenen CSV veya Excel dosyasını inceler, kolon tiplerini ve önizleme satırlarını döndürür."""
    if not file.filename:
        raise HTTPException(status_code=400, detail="Filename is required.")
    raw_bytes = await file.read()
    # Dosya boyutunun izin verilen üst sınırı aşıp aşmadığını kontrol et
    max_bytes = settings.max_upload_size_mb * 1024 * 1024
    if len(raw_bytes) > max_bytes:
        raise HTTPException(status_code=413, detail="File too large.")
    try:
        _, meta = inspect_survey_file(raw_bytes, file.filename, sheet_name=sheet_name, header_row=header_row)
        return meta
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.post("/api/v1/datasets/quick-analyze", response_model=DatasetAnalysisSummary)
async def quick_analyze(
    file: UploadFile = File(...),
    multi_delimiter: str = Form(default=","),
) -> DatasetAnalysisSummary:
    """Dosyayı otomatik algılanan kolon tipleriyle okuyup doğrudan deterministik analiz sonucunu döndürür."""
    if not file.filename:
        raise HTTPException(status_code=400, detail="Filename is required.")
    raw_bytes = await file.read()
    try:
        df, meta = inspect_survey_file(raw_bytes, file.filename)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    # Otomatik önerilen kolon tiplerinden varsayılan eşleştirme listesini üret
    mappings = [
        ColumnMappingItem(
            column_key=c.column_key,
            original_header=c.original_header,
            question_text=c.original_header,
            question_type=c.suggested_type,
            multi_delimiter=multi_delimiter,
            position=idx,
        )
        for idx, c in enumerate(meta.columns)
    ]
    return analyze_dataset(df, mappings, dataset_name=file.filename)
