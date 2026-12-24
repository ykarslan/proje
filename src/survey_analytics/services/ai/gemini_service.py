"""
Ad Soyad : Yusuf Kağan Arslan
Numara   : 20253004018
Açıklama : Deterministik anket analiz sonuçlarını Gemini API kullanarak özetler ve doğal dilde soruları yanıtlar.
"""

import json
import os
from typing import Any

from google import genai

from survey_analytics.core.config import settings
from survey_analytics.core.schemas import DatasetAnalysisSummary


def _build_safe_ai_payload(summary: DatasetAnalysisSummary) -> dict[str, Any]:
    """Ham tanımlayıcıları dışarıda bırakarak yalnızca hesaplanmış özetleri ve anonim örnekleri hazırlar."""
    questions_payload = []
    for q in summary.questions:
        item: dict[str, Any] = {
            "soru": q.question_text,
            "tip": q.question_type.value,
            "toplam_katilimci": q.total_respondents,
            "gecerli_yanit": q.valid_respondents,
            "bos_yanit": q.missing_count,
        }
        # Soru tipine göre mevcut özet alanlarını güvenli yük içine ekle
        if q.options:
            item["secenekler"] = [
                {
                    "secenek": o.option,
                    "adet": o.count,
                    "gecerli_yuzde": round(o.percentage_valid, 2),
                    "sira": o.rank,
                }
                for o in q.options[:25]
            ]
        if q.numeric_summary:
            item["sayisal_ozet"] = q.numeric_summary.model_dump(exclude_none=True)
        if q.word_frequencies:
            item["kelime_sikligi"] = [
                {"kelime": w.option, "adet": w.count} for w in q.word_frequencies[:10]
            ]
        if q.text_samples:
            item["ornek_acik_uclu_yanitlar"] = q.text_samples[:12]
        if q.date_counts:
            item["tarih_dagilimi"] = [
                {"tarih": d.option, "adet": d.count} for d in q.date_counts[:30]
            ]
        questions_payload.append(item)

    return {
        "veri_seti": summary.dataset_name,
        "toplam_katilimci": summary.total_rows,
        "soru_sayisi": summary.question_count,
        "genel_doluluk_yuzdesi": round(summary.overall_completion_rate, 2),
        "veri_kalitesi_uyarilari": summary.data_quality_warnings,
        "sorular": questions_payload,
    }


def ask_gemini_about_survey(
    summary: DatasetAnalysisSummary,
    user_question: str | None = None,
    mode: str = "summary",
    api_key: str | None = None,
    model_name: str | None = None,
) -> dict[str, str]:
    """Doğrudan veritabanı erişimi vermeden deterministik anket özetlerini Gemini ile yorumlar."""
    # Çalışma zamanı anahtarı, ortam değişkeni ve ayar dosyası sırasıyla çözülür
    resolved_key = (api_key or os.getenv("GEMINI_API_KEY") or settings.gemini_api_key).strip()
    if not resolved_key:
        raise RuntimeError("GEMINI_API_KEY tanımlı değil. Lütfen .env veya yan menüden anahtarınızı girin.")

    resolved_model = (
        model_name or os.getenv("GEMINI_MODEL") or settings.gemini_model
    ).strip() or "gemini-3.5-flash-lite"
    safe_payload = _build_safe_ai_payload(summary)

    # Seçilen analiz moduna göre görev istemini belirle
    if mode == "themes":
        task_prompt = (
            "Verideki açık uçlu yanıtları ve kelime sıklıklarını incele. "
            "Ana temaları, olumlu/olumsuz eğilimleri ve anonim örnek alıntıları Türkçe maddeler halinde özetle. "
            "Eğer açık uçlu yanıt yoksa bunu açıkça belirt."
        )
    elif user_question:
        task_prompt = f"Kullanıcının sorusu: {user_question}"
    else:
        task_prompt = (
            "Bu anket sonuçları için Türkçe olarak:\n"
            "1. Kısa Yönetici Özeti\n"
            "2. En Önemli 5 Bulgu (kesin sayı ve yüzdelerle)\n"
            "3. Öne Çıkan / Dikkat Çeken Dağılımlar ve Veri Kalitesi Notları\n"
            "4. Aksiyon Önerileri\n"
            "başlıkları altında net bir rapor hazırla."
        )

    # Modelin sayı uydurmasını önleyen sistem talimatı
    system_instruction = (
        "Sen uzman bir anket veri analistisin. Yalnızca sana verilen JSON içindeki kesin "
        "hesaplanmış sayılara, sıralamalara ve yüzdelere dayanarak yanıt ver. "
        "Asla sayı uydurma veya veri dışına çıkma. Çoklu seçim sorularında yüzdelerin katılımcı bazlı "
        "olduğunu ve toplamının %100'ü aşabileceğini göz önünde bulundur. "
        "Korelasyonu nedensellik gibi sunma. Yetersiz örneklem veya sorunun cevabı JSON'da yoksa bunu dürüstçe söyle."
    )

    # Gemini istemcisini başlatıp yanıt üret
    client = genai.Client(api_key=resolved_key)
    response = client.models.generate_content(
        model=resolved_model,
        contents=[
            system_instruction,
            task_prompt,
            f"Deterministik Analiz Verisi (JSON):\n{json.dumps(safe_payload, ensure_ascii=False)}",
        ],
    )

    return {
        "model": resolved_model,
        "answer": response.text or "Yanıt üretilemedi.",
    }
