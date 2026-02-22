# 🚀 Startup Radar

Her sabah Product Hunt ve Y Combinator'dan yeni startupları otomatik araştırır, Google Gemini AI ile analiz eder ve Gmail üzerinden raporunu gönderir.

**💰 Tamamen ücretsiz!** Hiçbir ücretli servis kullanmaz.

## Kurulum (10 dakika)

### 1. Repoyu Oluştur
GitHub'da yeni bir repo aç ve bu dosyaları yükle.

> ⚠️ `radar.yml` dosyasını reponun `.github/workflows/radar.yml` yoluna koymalısın!

### 2. API Tokenlarını Al

**Google Gemini API Key (Ücretsiz):**
- https://aistudio.google.com/apikey adresine git
- "Create API Key" butonuna tıkla
- Oluşan key'i kopyala

**Product Hunt Token:**
- https://www.producthunt.com/v2/oauth/applications adresine git
- Yeni uygulama oluştur
- "Developer Token" kısmından tokenını al

### 3. Gmail App Password Oluştur

Gmail'den mail göndermek için App Password gerekiyor:

1. https://myaccount.google.com/security adresine git
2. "2 Adımlı Doğrulama"yı aç (zaten açıksa atla)
3. https://myaccount.google.com/apppasswords adresine git
4. Uygulama adı olarak "Startup Radar" yaz
5. Oluşan 16 haneli şifreyi kopyala

### 4. GitHub Secrets Ekle
GitHub repo sayfanda: Settings → Secrets and variables → Actions → New repository secret

Şu 5 secret'ı ekle:

| Secret Adı | Değer |
|---|---|
| GEMINI_API_KEY | Google AI Studio'dan aldığın key |
| PRODUCTHUNT_TOKEN | Product Hunt'tan aldığın token |
| MAIL_ADDRESS | Gmail adresin (ornek@gmail.com) |
| MAIL_PASSWORD | Gmail App Password (16 haneli) |
| TO_ADDRESS | Raporun geleceği mail adresi (Outlook vb.) |

### 5. Test Et
GitHub repo sayfanda: Actions → Günlük Startup Radar → Run workflow

Her şey doğruysa 2-3 dakika içinde mail adresine rapor gelir.

### 6. Otomatik Çalışma
Sistem her gün sabah 09:00'da (Türkiye saati) otomatik çalışır.

## Maliyet

| Servis | Maliyet |
|---|---|
| Google Gemini API | Ücretsiz (15 istek/dk, 1M token/gün) |
| Product Hunt API | Ücretsiz |
| YC API | Ücretsiz |
| GitHub Actions | Ücretsiz (public repo) |
| Gmail SMTP | Ücretsiz |
| **TOPLAM** | **$0/ay** |

## Sorun Çıkarsa
Actions sekmesinden ilgili workflow'a tıkla ve log'lara bak.
