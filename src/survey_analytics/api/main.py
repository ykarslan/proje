from fastapi import FastAPI, File, Form, HTTPException, UploadFile

from survey_analytics.core.config import settings
from survey_analytics.core.schemas import (
    ColumnMappingItem,
    DatasetAnalysisSummary,
    InspectResponse,
)
from survey_analytics.services.analysis.engine import analyze_dataset
from survey_analytics.services.importers.file_reader import inspect_survey_file

app = FastAPI(
    title="Survey Analytics Python API",
    version="0.1.0",
    description="Optional REST API exposing deterministic survey inspection and analysis.",
)


@app.get("/api/v1/health")
def health_check() -> dict[str, str]:
    return {"status": "ok", "service": "survey-analytics-python"}


@app.post("/api/v1/datasets/inspect", response_model=InspectResponse)
async def inspect_file(
    file: UploadFile = File(...),
    sheet_name: str | None = Form(default=None),
    header_row: int = Form(default=0),
) -> InspectResponse:
    if not file.filename:
        raise HTTPException(status_code=400, detail="Filename is required.")
    raw_bytes = await file.read()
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
    if not file.filename:
        raise HTTPException(status_code=400, detail="Filename is required.")
    raw_bytes = await file.read()
    try:
        df, meta = inspect_survey_file(raw_bytes, file.filename)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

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
