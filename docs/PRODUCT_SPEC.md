# Product Specification — Survey Analytics Platform

Bu doküman projenin ürün ve teknik yol haritasını özetler.

## 1. İçe Aktarma Yaklaşımı
1. **Standart Şablon:** Uygulamanın sunduğu şablon CSV/XLSX.
2. **Esnek İçe Aktarma:** Kullanıcının kendi dosyasındaki kolonları otomatik tahmin etme + insan onaylı kolon eşleştirme (Participant ID, Tarih, Demografik, Soru, Göz Ardı Et) ve soru tipi seçimi.

## 2. Desteklenen Soru Tipleri
- **Tek seçim (`single_choice`)**: Seçenek sayısı, geçerli yanıt yüzdesi, eşitlik destekli sıralama, boş/yanıtsız sayısı.
- **Çoklu seçim (`multiple_choice`)**: Katılımcı bazlı yüzde (%100'ü aşabilir) ve toplam seçim payı.
- **Likert (`likert`)**: Ortalama, medyan, mod, Top-2 / Bottom-2 box, olumlu/nötr/olumsuz gruplama.
- **Sayısal (`numeric`)**: Adet, ortalama, medyan, min, max, standart sapma, çeyrekler, histogram.
- **Açık uçlu (`open_text`)**: Arama, kelime/ifade sıklığı, opsiyonel Gemini tema/duygu analizi.
- **Tarih (`date`)**: Gün/hafta/ay trendi.

## 3. MVP (Faz 1) Tamamlanma Ölçütü
Kullanıcı daha önce görülmemiş fakat desteklenen kolon yapısındaki bir CSV/XLSX dosyasını yükleyip kolonlarını eşleştirebilmeli, normalize veriyi Supabase'e kaydedebilmeli ve KPI + Bar + Donut + Sıralı Tablo içeren doğru analiz dashboard'unu alabilmelidir.

## 4. AI Güvenilirlik İlkesi
Gemini API hiçbir zaman ham dosyadan sayı/yüzde uydurmaz. Tüm sayım ve oranlar deterministik Python analiz motoru tarafından hesaplanır; Gemini yalnızca hesaplanmış agregasyonları ve anonimleştirilmiş örnekleri yorumlar.
