"""
Ad Soyad : Yusuf Kağan Arslan
Numara   : 20253004018
Açıklama : Proje, normalize anket verisi, ham dosya ve AI raporlarının Supabase üzerinde saklanmasını ve okunmasını yönetir.
"""

import os
import uuid
from typing import Any

import pandas as pd
from supabase import Client, create_client

from survey_analytics.core.config import settings
from survey_analytics.core.schemas import ColumnMappingItem, DatasetAnalysisSummary, QuestionType


class SupabaseRepository:
    """Supabase PostgreSQL ve Storage üzerinde proje, veri seti ve AI rapor işlemlerini yürütür."""

    def __init__(self, url: str | None = None, key: str | None = None, bucket: str | None = None) -> None:
        """Verilen parametreler, ortam değişkenleri veya ayar dosyasından Supabase istemcisini başlatır."""
        resolved_url = (url or os.getenv("SUPABASE_URL") or settings.supabase_url).strip()
        resolved_key = (
            key
            or os.getenv("SUPABASE_SERVICE_ROLE_KEY")
            or os.getenv("SUPABASE_KEY")
            or settings.resolved_supabase_key
        ).strip()
        if not resolved_url or not resolved_key:
            raise RuntimeError("SUPABASE_URL ve SUPABASE_SERVICE_ROLE_KEY (veya SUPABASE_KEY) tanımlı değil.")
        self.client: Client = create_client(resolved_url, resolved_key)
        self.bucket = (
            bucket or os.getenv("SUPABASE_STORAGE_BUCKET") or settings.supabase_storage_bucket
        ).strip() or "survey-files"

    def list_projects(self) -> list[dict[str, Any]]:
        """Kayıtlı projeleri oluşturulma tarihine göre yeniden eskiye listeler."""
        resp = self.client.table("projects").select("*").order("created_at", desc=True).execute()
        return list(resp.data or [])

    def create_project(self, name: str, description: str = "") -> dict[str, Any]:
        """Verilen ad ve açıklama ile yeni bir proje kaydı oluşturur."""
        resp = (
            self.client.table("projects")
            .insert({"name": name.strip(), "description": description.strip()})
            .execute()
        )
        return resp.data[0]

    def list_datasets(self, project_id: str | None = None) -> list[dict[str, Any]]:
        """Kayıtlı veri setlerini (isteğe bağlı olarak belirli bir projeye göre) listeler."""
        query = self.client.table("datasets").select("*").order("created_at", desc=True)
        if project_id:
            query = query.eq("project_id", project_id)
        resp = query.execute()
        return list(resp.data or [])

    def save_survey_dataset(
        self,
        project_id: str,
        dataset_name: str,
        source_filename: str,
        file_type: str,
        raw_bytes: bytes,
        df: pd.DataFrame,
        mappings: list[ColumnMappingItem],
        summary: DatasetAnalysisSummary,
    ) -> str:
        """Ham dosyayı Storage'a yükler; soru, katılımcı, cevap ve analiz özetini normalize tablolara kaydeder."""
        dataset_id = str(uuid.uuid4())
        storage_path = f"{project_id}/{dataset_id}/{source_filename}"

        # Orijinal dosyayı private Storage bucket'ına yüklemeyi dene
        try:
            self.client.storage.from_(self.bucket).upload(
                path=storage_path,
                file=raw_bytes,
                file_options={"upsert": "true"},
            )
        except Exception:
            # Storage bucket hazır olmasa bile veritabanı kaydının devam etmesini sağla
            storage_path = f"inline/{storage_path}"

        schema_json = {
            "columns": [m.model_dump(mode="json") for m in mappings],
        }

        # Ana veri seti kaydını datasets tablosuna ekle
        self.client.table("datasets").insert(
            {
                "id": dataset_id,
                "project_id": project_id,
                "name": dataset_name,
                "source_filename": source_filename,
                "file_path": storage_path,
                "file_type": file_type if file_type in ("csv", "xlsx", "xls", "tsv", "json", "generated") else "csv",
                "row_count": int(len(df)),
                "column_count": int(len(df.columns)),
                "import_status": "ready",
                "schema_json": schema_json,
            }
        ).execute()

        # Soru tanımlarını questions tablosu için hazırla ve ekle
        question_rows: list[dict[str, Any]] = []
        col_to_qid: dict[str, str] = {}
        col_to_mapping: dict[str, ColumnMappingItem] = {}

        for m in mappings:
            qid = str(uuid.uuid4())
            col_to_qid[m.original_header] = qid
            col_to_mapping[m.original_header] = m
            question_rows.append(
                {
                    "id": qid,
                    "dataset_id": dataset_id,
                    "column_key": m.column_key,
                    "question_text": m.question_text,
                    "question_type": m.question_type.value,
                    "position": m.position,
                    "settings_json": {"multi_delimiter": m.multi_delimiter},
                }
            )

        if question_rows:
            self.client.table("questions").insert(question_rows).execute()

        # Katılımcıları ve normalize edilmiş cevap satırlarını toplu ekleme için hazırla
        respondent_rows: list[dict[str, Any]] = []
        answer_rows: list[dict[str, Any]] = []

        for row_idx, (_, row) in enumerate(df.iterrows(), start=1):
            resp_id = str(uuid.uuid4())
            respondent_rows.append(
                {
                    "id": resp_id,
                    "dataset_id": dataset_id,
                    "source_row_number": row_idx,
                    "metadata": {},
                }
            )

            for header, qid in col_to_qid.items():
                mapping = col_to_mapping[header]
                if mapping.question_type == QuestionType.IGNORED:
                    continue
                raw_val = row.get(header)
                is_missing = raw_val is None or pd.isna(raw_val) or str(raw_val).strip() == ""
                if is_missing:
                    answer_rows.append(
                        {
                            "respondent_id": resp_id,
                            "question_id": qid,
                            "value_text": None,
                            "value_number": None,
                            "is_missing": True,
                        }
                    )
                    continue

                str_val = str(raw_val).strip()
                # Çoklu seçim yanıtlarında her seçilen seçeneği ayrı satır olarak ekle
                if mapping.question_type == QuestionType.MULTIPLE_CHOICE:
                    parts = [p.strip() for p in str_val.split(mapping.multi_delimiter) if p.strip()]
                    for part in dict.fromkeys(parts):
                        answer_rows.append(
                            {
                                "respondent_id": resp_id,
                                "question_id": qid,
                                "value_text": part,
                                "value_number": None,
                                "is_missing": False,
                            }
                        )
                elif mapping.question_type in (QuestionType.NUMERIC, QuestionType.LIKERT):
                    try:
                        num_val = float(str_val.replace(",", "."))
                    except ValueError:
                        num_val = None
                    answer_rows.append(
                        {
                            "respondent_id": resp_id,
                            "question_id": qid,
                            "value_text": str_val,
                            "value_number": num_val,
                            "is_missing": False,
                        }
                    )
                else:
                    answer_rows.append(
                        {
                            "respondent_id": resp_id,
                            "question_id": qid,
                            "value_text": str_val,
                            "value_number": None,
                            "is_missing": False,
                        }
                    )

        # Büyük veri setlerinde istek sınırına takılmamak için 500'lük parçalar halinde ekle
        chunk_size = 500
        for i in range(0, len(respondent_rows), chunk_size):
            self.client.table("respondents").insert(respondent_rows[i : i + chunk_size]).execute()
        for i in range(0, len(answer_rows), chunk_size):
            self.client.table("answers").insert(answer_rows[i : i + chunk_size]).execute()

        # İlk analiz özeti anlık görüntüsünü analysis_runs tablosuna kaydet
        self.client.table("analysis_runs").insert(
            {
                "dataset_id": dataset_id,
                "status": "completed",
                "analysis_version": "1.0.0",
                "filters_json": {},
                "result_json": summary.model_dump(mode="json"),
            }
        ).execute()

        return dataset_id

    def load_dataset_dataframe(self, dataset_id: str) -> tuple[pd.DataFrame, list[ColumnMappingItem], str]:
        """Normalize Supabase tablolarından geniş (wide) formatlı DataFrame ve kolon eşleştirmelerini yeniden oluşturur."""
        ds_resp = self.client.table("datasets").select("*").eq("id", dataset_id).single().execute()
        ds_row = ds_resp.data

        q_resp = (
            self.client.table("questions")
            .select("*")
            .eq("dataset_id", dataset_id)
            .order("position")
            .execute()
        )
        q_rows = list(q_resp.data or [])

        r_resp = (
            self.client.table("respondents")
            .select("id, source_row_number")
            .eq("dataset_id", dataset_id)
            .order("source_row_number")
            .execute()
        )
        r_rows = list(r_resp.data or [])

        q_ids = [q["id"] for q in q_rows]
        answers_data: list[dict[str, Any]] = []
        if q_ids:
            a_resp = self.client.table("answers").select("*").in_("question_id", q_ids).execute()
            answers_data = list(a_resp.data or [])

        # Soru kayıtlarından ColumnMappingItem listesini yeniden kur
        mappings: list[ColumnMappingItem] = []
        qid_to_col: dict[str, str] = {}
        qid_to_delim: dict[str, str] = {}
        for q in q_rows:
            delim = (q.get("settings_json") or {}).get("multi_delimiter", ",")
            qid_to_col[q["id"]] = q["question_text"]
            qid_to_delim[q["id"]] = delim
            mappings.append(
                ColumnMappingItem(
                    column_key=q["column_key"],
                    original_header=q["question_text"],
                    question_text=q["question_text"],
                    question_type=QuestionType(q["question_type"]),
                    multi_delimiter=delim,
                    position=q["position"],
                )
            )

        # Cevapları (respondent_id, question_id) çiftine göre grupla
        grouped: dict[tuple[str, str], list[str]] = {}
        for ans in answers_data:
            if ans.get("is_missing") or ans.get("value_text") is None:
                continue
            key = (ans["respondent_id"], ans["question_id"])
            grouped.setdefault(key, []).append(str(ans["value_text"]))

        # Her katılımcı için tüm soruları tek satırda birleştirerek geniş tabloyu oluştur
        wide_rows: list[dict[str, Any]] = []
        for r in r_rows:
            row_dict: dict[str, Any] = {}
            for q in q_rows:
                vals = grouped.get((r["id"], q["id"]), [])
                delim = qid_to_delim[q["id"]]
                row_dict[q["question_text"]] = delim.join(vals) if vals else None
            wide_rows.append(row_dict)

        df = pd.DataFrame(wide_rows)
        return df, mappings, ds_row["name"]

    def save_ai_report(self, dataset_id: str, model: str, report_text: str, prompt_version: str = "v1") -> None:
        """Gemini tarafından üretilen analiz raporunu ai_reports tablosuna kaydeder."""
        self.client.table("ai_reports").insert(
            {
                "dataset_id": dataset_id,
                "provider": "gemini",
                "model": model,
                "prompt_version": prompt_version,
                "report_json": {"markdown": report_text},
            }
        ).execute()
