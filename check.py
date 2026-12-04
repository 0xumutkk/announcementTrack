"""ESTÜ UİB duyuru sayfasına gelen HER yeni duyuruyu Telegram'a yollar.
Saatte bir çalışır. Telegram'dan /kontrol yazılırsa tarama sonucunu ("çalışıyor" mesajı dahil) bildirir."""
import html, json, os, re, urllib.request
from datetime import date
from html.parser import HTMLParser

BASE = "https://uib.eskisehir.edu.tr"
PAGES = [f"{BASE}/tr/Duyuru?page={p}&type=all" for p in (1, 2)]
STATE_FILE = "state.json"
SINCE = date(2026, 11, 21)  # bundan eski duyurular yok sayılır (bot 20 Kasım'da durmuştu)

TOKEN = os.environ.get("TELEGRAM_TOKEN")
CHAT_ID = os.environ.get("TELEGRAM_CHAT_ID")


class AnnouncementParser(HTMLParser):
    """<a class="estu-announcement-item"> bloklarından tarih, etiket, başlık ve özet çıkarır."""

    def __init__(self):
        super().__init__()
        self.items, self._cur, self._field, self._in_body = [], None, None, False

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        cls = a.get("class") or ""
        if tag == "a" and "/Duyuru/Detay/" in (a.get("href") or ""):
            self._cur = {"href": a["href"], "date": "", "badge": "", "title": "", "excerpt": "", "text": ""}
        elif self._cur is None:
            return
        elif tag == "time":
            self._cur["date"] = a.get("datetime") or ""
        elif tag == "span" and "estu-announcement-badge" in cls:
            self._field = "badge"
        elif tag == "span" and "estu-announcement-excerpt" in cls:
            self._field = "excerpt"
        elif tag == "strong" and self._in_body and not self._cur["title"]:
            # <time> içindeki <strong> gün numarasıdır; başlık </time> sonrasındaki <strong>
            self._field = "title"

    def handle_data(self, data):
        if self._cur is None:
            return
        self._cur["text"] += " " + data
        if self._field:
            self._cur[self._field] += data

    def handle_endtag(self, tag):
        if self._cur is None:
            return
        if tag == "time":
            self._in_body = True
        elif tag in ("span", "strong"):
            self._field = None
        elif tag == "a":
            c = {k: re.sub(r"\s+", " ", html.unescape(v)).strip() for k, v in self._cur.items()}
            if not c["title"]:  # yapı değişirse yedek: tüm metin
                c["title"] = c["text"]
            if len(c["title"]) > 5:
                self.items.append(c)
            self._cur, self._field, self._in_body = None, None, False


def http(url, data=None):
    headers = {"User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 Chrome/124 Safari/537.36",
               "Accept-Language": "tr-TR,tr;q=0.9"}
    if data is not None:
        headers["Content-Type"] = "application/json"
        data = json.dumps(data).encode()
    req = urllib.request.Request(url, data=data, headers=headers)
    with urllib.request.urlopen(req, timeout=40) as r:
        return r.read().decode("utf-8", "replace")


def telegram(msg):
    if not TOKEN or not CHAT_ID:
        print("Telegram bilgileri yok, mesaj:\n" + msg + "\n")
        return
    http(f"https://api.telegram.org/bot{TOKEN}/sendMessage",
         {"chat_id": CHAT_ID, "text": msg, "disable_web_page_preview": True})


def kontrol_istendi_mi(state):
    """Telegram'da yeni /kontrol komutu var mı bakar; okunan mesajları işaretler."""
    if not TOKEN:
        return False
    try:
        r = json.loads(http(f"https://api.telegram.org/bot{TOKEN}/getUpdates?offset={state.get('offset', 0)}&timeout=0"))
    except Exception as e:
        print("getUpdates hatası:", e)
        return False
    istendi = False
    for u in r.get("result", []):
        state["offset"] = u["update_id"] + 1
        msg = u.get("message") or {}
        if str(msg.get("chat", {}).get("id")) == str(CHAT_ID) and (msg.get("text") or "").strip().lower().startswith("/kontrol"):
            istendi = True
    return istendi


def format_msg(it):
    link = it["href"] if it["href"].startswith("http") else BASE + it["href"]
    tarih = ""
    try:
        tarih = date.fromisoformat(it["date"]).strftime("%d.%m.%Y")
    except ValueError:
        pass
    ust = " · ".join(x for x in (tarih, it["badge"]) if x)
    parts = ["📢 Yeni ESTÜ UİB duyurusu", ust, "", it["title"][:400]]
    if it["excerpt"]:
        parts += ["", it["excerpt"][:500]]
    parts += ["", link]
    return "\n".join(p for i, p in enumerate(parts) if p or i > 1)


def tara(state, heartbeat):
    seen = set(state.get("seen", []))
    items = {}
    try:
        for url in PAGES:
            p = AnnouncementParser()
            p.feed(http(url))
            for it in p.items:
                items.setdefault(it["href"], it)
    except Exception as e:
        telegram(f"⚠️ ESTÜ UİB sayfasına ulaşılamadı: {e}")
        return
    if not items:
        telegram("⚠️ ESTÜ UİB sayfası açıldı ama duyuru bulunamadı (site yapısı değişmiş olabilir).")
        return

    yeni = []
    for href, it in items.items():
        if href in seen:
            continue
        try:
            if date.fromisoformat(it["date"]) < SINCE:
                seen.add(href)  # eski duyuru: sessizce görüldü say
                continue
        except ValueError:
            pass
        yeni.append(it)

    gonderilen = 0
    for it in sorted(yeni, key=lambda x: x["date"]):  # eskiden yeniye
        try:
            telegram(format_msg(it))
        except Exception as e:
            print("Telegram gönderim hatası:", e)
            continue  # görülmedi say, sonraki çalışmada tekrar dener
        seen.add(it["href"])
        gonderilen += 1

    if heartbeat and not yeni:
        telegram(f"✅ Takip çalışıyor: {len(items)} duyuru tarandı, yeni duyuru yok.")
    print(f"{len(items)} duyuru tarandı, {gonderilen} bildirim gönderildi.")
    state["seen"] = sorted(seen)


def main():
    state = json.load(open(STATE_FILE)) if os.path.exists(STATE_FILE) else {}
    state.pop("last_daily", None)  # eski sürümden kalan alan
    manuel = os.environ.get("HEARTBEAT") == "1"
    komut = kontrol_istendi_mi(state)
    tara(state, heartbeat=manuel or komut)
    json.dump(state, open(STATE_FILE, "w"), ensure_ascii=False, indent=1)


if __name__ == "__main__":
    main()
