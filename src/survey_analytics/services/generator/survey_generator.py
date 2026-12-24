"""
Ad Soyad : Yusuf Kağan Arslan
Numara   : 20253004018
Açıklama : Test ve demo amaçlı gerçekçi Türkçe sentetik anket veri setleri üretir ve CSV/Excel formatına çevirir.
"""

import io
import random
from datetime import datetime, timedelta

import pandas as pd

# Kullanıcının seçebileceği hazır sentetik anket şablonları
SURVEY_TEMPLATES = {
    "teknoloji_anketi": "Geliştirici & Teknoloji Tercihleri Anketi",
    "musteri_memnuniyeti": "Ürün & Müşteri Memnuniyeti Anketi",
    "etkinlik_geri_bildirim": "Etkinlik & Eğitim Geri Bildirim Anketi",
}


def generate_synthetic_survey(
    template_key: str = "teknoloji_anketi",
    row_count: int = 120,
    missing_rate: float = 0.06,
    multi_delimiter: str = ",",
    seed: int | None = 42,
) -> pd.DataFrame:
    """Farklı soru tiplerini içeren gerçekçi Türkçe sentetik anket DataFrame'i üretir."""
    rng = random.Random(seed)
    base_date = datetime(2026, 10, 1)

    # Ortak demografik dağılım havuzları ve ağırlıkları
    cities = ["İstanbul", "Ankara", "İzmir", "Bursa", "Antalya", "Eskişehir"]
    city_weights = [0.36, 0.22, 0.16, 0.10, 0.09, 0.07]
    age_groups = ["18-24", "25-34", "35-44", "45+"]
    age_weights = [0.24, 0.44, 0.22, 0.10]

    rows: list[dict[str, object]] = []
    for i in range(1, row_count + 1):
        submitted_at = (base_date + timedelta(days=rng.randint(0, 45), hours=rng.randint(8, 22))).strftime(
            "%Y-%m-%d"
        )
        city = rng.choices(cities, weights=city_weights, k=1)[0]
        age_group = rng.choices(age_groups, weights=age_weights, k=1)[0]

        # Seçilen şablona göre katılımcı yanıt satırını üret
        if template_key == "musteri_memnuniyeti":
            channel = rng.choices(["Mobil Uygulama", "Web Sitesi", "Mağaza", "Çağrı Merkezi"], weights=[0.42, 0.34, 0.15, 0.09], k=1)[0]
            likert = rng.choices([1, 2, 3, 4, 5], weights=[0.05, 0.08, 0.17, 0.38, 0.32], k=1)[0]
            nps = rng.choices(list(range(0, 11)), weights=[1, 1, 2, 3, 4, 6, 8, 12, 22, 21, 20], k=1)[0]
            reasons_pool = ["Hızlı teslimat", "Fiyat avantajı", "Kullanım kolaylığı", "Müşteri desteği", "Ürün kalitesi"]
            reasons = multi_delimiter.join(rng.sample(reasons_pool, k=rng.randint(1, 3)))
            comments = [
                "Sipariş süreci beklediğimden çok daha hızlıydı.",
                "Müşteri hizmetleri sorumu aynı gün çözdü.",
                "Mobil arayüzde ödeme adımı biraz daha sadeleştirilebilir.",
                "Genel deneyimden memnunum, fiyatlar rekabetçi.",
                "Kargo takip bildirimleri zamanında geldi, teşekkürler.",
                "Bazen arama filtresi yavaş çalışıyor.",
            ]
            row = {
                "katilimci_id": f"M{i:04d}",
                "tarih": submitted_at,
                "sehir": city,
                "yas_grubu": age_group,
                "kullanim_kanali": channel,
                "genel_memnuniyet": likert,
                "tavsiye_skoru": nps,
                "begendigi_ozellikler": reasons,
                "yorum": rng.choice(comments),
            }
        elif template_key == "etkinlik_geri_bildirim":
            track = rng.choices(["Yapay Zeka", "Veri Bilimi", "Web Geliştirme", "Bulut & DevOps"], weights=[0.38, 0.27, 0.20, 0.15], k=1)[0]
            likert = rng.choices([1, 2, 3, 4, 5], weights=[0.03, 0.06, 0.15, 0.40, 0.36], k=1)[0]
            duration_min = rng.randint(30, 180)
            topics_pool = ["Canlı demo", "Soru-cevap", "Vaka analizi", "Networking", "Atölye çalışması"]
            topics = multi_delimiter.join(rng.sample(topics_pool, k=rng.randint(1, 3)))
            comments = [
                "Canlı demo bölümü çok öğreticiydi.",
                "Soru-cevap için ayrılan süre biraz daha uzun olabilirdi.",
                "Konuşmacıların örnekleri gerçek projelerden seçilmişti.",
                "Sunum dosyalarının paylaşılması harika oldu.",
                "Ses kalitesi salonun arka kısmında düşüktü.",
            ]
            row = {
                "katilimci_id": f"E{i:04d}",
                "tarih": submitted_at,
                "sehir": city,
                "yas_grubu": age_group,
                "katildigi_oturum": track,
                "etkinlik_puani": likert,
                "katilim_suresi_dk": duration_min,
                "faydali_bolumler": topics,
                "yorum": rng.choice(comments),
            }
        else:
            lang = rng.choices(["Python", "TypeScript", "Java", "Go", "C#"], weights=[0.44, 0.24, 0.13, 0.10, 0.09], k=1)[0]
            likert = rng.choices([1, 2, 3, 4, 5], weights=[0.04, 0.07, 0.18, 0.39, 0.32], k=1)[0]
            exp_years = rng.randint(1, 14)
            tools_pool = ["FastAPI", "Streamlit", "Supabase", "Docker", "PostgreSQL", "Pandas", "Gemini API"]
            tools = multi_delimiter.join(rng.sample(tools_pool, k=rng.randint(1, 4)))
            comments = [
                "Python ekosistemi veri analizi ve AI tarafında çok hızlı.",
                "Dokümantasyon ve örnek veri setleri süreci kolaylaştırıyor.",
                "Büyük Excel dosyalarında performans iyileştirmesi bekliyorum.",
                "Supabase ile hızlı prototip çıkarmak çok pratik.",
                "Grafiklerde dışa aktarma seçenekleri artırılabilir.",
                "Otomatik özet ve doğal dilde soru-cevap özelliği çok faydalı.",
            ]
            row = {
                "katilimci_id": f"R{i:04d}",
                "tarih": submitted_at,
                "sehir": city,
                "yas_grubu": age_group,
                "favori_dil": lang,
                "memnuniyet_puani": likert,
                "deneyim_yili": exp_years,
                "kullanilan_araclar": tools,
                "acik_uc_yorum": rng.choice(comments),
            }

        # ID ve tarih dışındaki alanlara kontrollü oranda eksik (boş) değer enjekte et
        for key in list(row.keys()):
            if key in ("katilimci_id", "tarih"):
                continue
            if rng.random() < missing_rate:
                row[key] = None

        rows.append(row)

    return pd.DataFrame(rows)


def dataframe_to_csv_bytes(df: pd.DataFrame) -> bytes:
    """DataFrame içeriğini Türkçe karakter uyumlu UTF-8 BOM CSV baytlarına dönüştürür."""
    return df.to_csv(index=False).encode("utf-8-sig")


def dataframe_to_xlsx_bytes(df: pd.DataFrame, sheet_name: str = "AnketVerisi") -> bytes:
    """DataFrame içeriğini tek sayfalık Excel (.xlsx) bayt dizisine dönüştürür."""
    buffer = io.BytesIO()
    with pd.ExcelWriter(buffer, engine="openpyxl") as writer:
        df.to_excel(writer, index=False, sheet_name=sheet_name)
    return buffer.getvalue()
