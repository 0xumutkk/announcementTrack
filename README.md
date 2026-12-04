# ESTÜ UİB duyuru takibi

Saatte bir [UİB duyurular](https://uib.eskisehir.edu.tr/tr/Duyuru) sayfasını tarar ve **gelen her yeni duyuruyu** (tarih, etiket, başlık, özet ve link ile) Telegram'dan gönderir.
Telegram'da bota `/kontrol` yazarsan bir sonraki çalışmada tarama sonucunu, yeni duyuru yoksa "✅ Takip çalışıyor" mesajını yollar.

## Kurulum
1. Telegram'da **@BotFather** → `/newbot` → bot token'ını al.
2. Botuna bir mesaj at, sonra `https://api.telegram.org/bot<TOKEN>/getUpdates` adresini aç ve `"chat":{"id": ...}` değerini al.
3. Repo → Settings → Secrets and variables → Actions → iki secret ekle:
   - `TELEGRAM_TOKEN`
   - `TELEGRAM_CHAT_ID`
4. Actions sekmesi → "ESTU UIB duyuru takibi" → **Run workflow**. "✅ Takip çalışıyor" mesajı gelirse kurulum tamam.
