# API Şartnamesi (v1)

Temel yol (Base path): `/api/v1`

| Method | Endpoint | Açıklama |
| --- | --- | --- |
| GET | `/health` | Servis sağlık kontrolü |
| POST | `/projects` | Yeni proje oluştur |
| GET | `/projects` | Kullanıcının projelerini listele |
| POST | `/datasets/upload` | Dosya yükle (CSV/XLSX) |
| POST | `/datasets/{id}/inspect` | Dosyayı incele, kolon ve tip öner |
| PUT | `/datasets/{id}/mapping` | Kolon eşleştirmesini kaydet |
| POST | `/datasets/{id}/import` | Veriyi temizle ve normalize olarak içe aktar |
| GET | `/datasets/{id}/preview` | İlk N satır önizlemesi |
| GET | `/datasets/{id}/analysis` | Tüm sorular için deterministik analiz özeti |
| GET | `/datasets/{id}/questions/{qid}` | Tek soru detayı |
| POST | `/datasets/{id}/filters` | Filtrelenmiş analiz hesapla |
| GET | `/datasets/{id}/responses` | Sayfalı ham yanıt listesi |
| POST | `/datasets/{id}/ai/ask` | Gemini ile hesaplanmış veriye dayalı soru-cevap |
| POST | `/datasets/{id}/reports` | Rapor çıktısı oluştur |
