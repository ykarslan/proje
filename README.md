# Survey Analytics Platform (100% Python)

CSV ve Excel anket dosyalarından veri okuyup temizleyen, oy/adet ve yüzdeleri hesaplayan, sıralı sonuç tabloları ve etkileşimli dashboard grafikleri üreten; **Sentetik Anket Üreteci**, **Supabase** kalıcılığı ve **Gemini AI** analisti içeren %100 Python web uygulaması.

## Teknoloji Yığını

- **Frontend / Web UI:** Streamlit + Plotly (çubuk, yatay çubuk, donut, alan, histogram, ısı haritası)
- **Analiz & Veri Motoru:** Python, pandas, openpyxl, Pydantic
- **Veritabanı & Dosya Saklama:** Supabase (PostgreSQL + Storage)
- **Yapay Zeka:** Google Gemini API (`google-genai`)
- **Opsiyonel REST API:** FastAPI (`src/survey_analytics/api/main.py`)

## Dizin Yapısı

```text
.
├── app.py                        # Streamlit ana web uygulaması
├── requirements.txt              # Python bağımlılıkları
├── Dockerfile                    # Hugging Face Spaces / Render / Docker deploy
├── docker-compose.yml
├── .env.example
├── src/survey_analytics/
│   ├── core/                     # Ayarlar ve Pydantic şemaları
│   ├── services/
│   │   ├── importers/            # CSV/XLSX okuma, encoding & ayraç tespiti
│   │   ├── generator/            # Sentetik anket veri üreteci
│   │   ├── analysis/             # Deterministik oy/yüzde/sıralama/filtre motoru
│   │   ├── charts/               # Plotly grafik üreticileri
│   │   ├── ai/                   # Gemini özet, soru-cevap ve tema analizi
│   │   ├── storage/              # Supabase repository
│   │   └── exports/              # CSV ve çok sayfalı Excel rapor dışa aktarma
│   └── api/                      # İsteğe bağlı FastAPI servisi
├── supabase/migrations/          # PostgreSQL şema migration dosyaları
├── examples/                     # Örnek anket CSV dosyaları
├── docs/                         # Ürün ve API dokümantasyonu
└── tests/                        # Pytest birim testleri
```

## Yerel Kurulum

### 1. Sanal Ortam ve Bağımlılıklar (Python 3.11+)
```bash
python -m venv .venv
# Windows PowerShell:
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

### 2. Ortam Değişkenleri
`.env.example` dosyasını `.env` olarak kopyalayıp `SUPABASE_URL`, `SUPABASE_SERVICE_ROLE_KEY` ve `GEMINI_API_KEY` değerlerini girin (Supabase girilmeden de yerel bellek ve sentetik üreteçle doğrudan çalışır).

### 3. Uygulamayı Başlatma
```bash
streamlit run app.py
```

### 4. Testleri Çalıştırma
```bash
pytest
```

## Ücretsiz Deploy Seçenekleri

1. **Streamlit Community Cloud (Önerilen - Ücretsiz):** GitHub'a pushlayıp `app.py` dosyasını seçerek ücretsiz yayınlayabilirsiniz. Secrets bölümüne `.env` değişkenlerini eklemeniz yeterlidir.
2. **Hugging Face Spaces (Ücretsiz 16 GB RAM):** SDK olarak **Streamlit** veya **Docker** seçip depoyu bağlayabilirsiniz.
3. **Render / Koyeb (Ücretsiz Docker Tier):** `Dockerfile` üzerinden doğrudan deploy edilebilir.
