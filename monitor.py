"""Daily monitor of Indian media for women's rights and gender issues. Free, stdlib only."""
import csv, json, re, html, os, ssl, smtplib, datetime as dt, urllib.request, urllib.parse
from email.message import EmailMessage
from email.utils import parsedate_to_datetime
import xml.etree.ElementTree as ET
from pathlib import Path
from html.parser import HTMLParser
KEEP_DAYS = 30
SEARCH_TERMS = ["women's rights", "gender issues", "gender equality", "violence against women", "feminism", "dowry",
                "domestic violence", "workplace harassment", "maternal health", "women's safety"]
DATA = Path("docs/data.json")
HISTORY = Path("docs/history.csv")  # permanent log, never pruned
UA = {"User-Agent": "Mozilla/5.0 (compatible; WomenMonitor/1.0)"}

TOPIC = re.compile(r"women'?s? rights|rights of women|gender|feminis|women'?s reservation|violence against women|"
                   r"domestic violence|sexual harassment|sexual assault|dowry|marital rape|women empowerment|"
                   r"patriarchy|misogyn|equal pay|workplace harassment|maternal health|women'?s safety|safety of women", re.I)

# outlet: (direct RSS feed or None, website domain)
OUTLETS = {
    "The Hindu": ("https://www.thehindu.com/news/national/feeder/default.rss", "thehindu.com"),
    "Times of India": ("https://timesofindia.indiatimes.com/rssfeeds/-2128936835.cms", "timesofindia.indiatimes.com"),
    "Indian Express": ("https://indianexpress.com/section/india/feed/", "indianexpress.com"),
    "Hindustan Times": ("https://www.hindustantimes.com/feeds/rss/india-news/rssfeed.xml", "hindustantimes.com"),
    "NDTV": ("https://feeds.feedburner.com/ndtvnews-india-news", "ndtv.com"),
    "India Today": (None, "indiatoday.in"),
    "News18": (None, "news18.com"),
    "Deccan Herald": (None, "deccanherald.com"),
    "The Telegraph": (None, "telegraphindia.com"),
    "Mint": (None, "livemint.com"),
        "The Print": (None, "theprint.in"),
    "The Wire": (None, "thewire.in"),
    "Firstpost": (None, "firstpost.com"),
    "The News Minute": (None, "thenewsminute.com"),
    "The Quint": (None, "thequint.com"),
    "Feminism in India": (None, "feminisminindia.com"),
        "Women's Web": (None, "womensweb.in"),
}

def get(url):
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=15) as r:
        return r.read()

def clean(t, n=240):
    t = re.sub(r"<[^>]+>", " ", html.unescape(t or ""))
    t = re.sub(r"\s+", " ", t).strip()
    return t if len(t) <= n else t[:n].rsplit(" ", 1)[0] + "…"

def relevant(i):
    gist = i["gist"]
    if gist.startswith("Reported by "):  # placeholder, not article text
        gist = ""
    return bool(TOPIC.search(f"{i['title']} {gist}"))
  
def recent(i):
    """True only if the story was PUBLISHED within the last KEEP_DAYS days."""
    raw = (i.get("published") or "").strip()
    try:
        try:
            when = parsedate_to_datetime(raw)      # RSS style: Sat, 19 Dec 2026 ...
        except (TypeError, ValueError):
            when = dt.datetime.fromisoformat(raw.replace("Z", "+00:00"))
    except ValueError:
        return False                               # no readable date: leave it out
    return when.date() >= dt.date.today() - dt.timedelta(days=KEEP_DAYS)

def fetch(url, outlet, gnews=False):
    out = []
    for e in ET.fromstring(get(url)).iter("item"):
        title, link, desc = e.findtext("title") or "", e.findtext("link"), e.findtext("description") or ""
        if gnews:  # Google News repeats the headline; strip the trailing " - Publisher"
            title = re.sub(r"\s+-\s+[^-]+$", "", title)
            gist = f"Reported by {outlet}."
        else:
            gist = clean(desc)
        item = dict(source="Indian media", outlet=outlet, title=clean(title, 160), url=link,
                    gist=gist, published=e.findtext("pubDate") or "")
        pic = e.find("{http://search.yahoo.com/mrss/}content")
        if pic is None:
            pic = e.find("enclosure")
        if pic is not None and pic.get("url"):
            item["image"] = pic.get("url")
        out.append(item)
    return out

def indian_media():
    out = []
    for name, (feed, domain) in OUTLETS.items():
        got = []
        for url, g in ([(feed, False)] if feed else []) + [(
            "https://news.google.com/rss/search?q=" + urllib.parse.quote(
                f'site:{domain} ({" OR ".join(chr(34)+t+chr(34) for t in SEARCH_TERMS)}) when:2d')
            + "&hl=en-IN&gl=IN&ceid=IN:en", True)]:
            try:
                got += fetch(url, name, gnews=g)
            except Exception as ex:
                print(f"  {name} ({'search' if g else 'feed'}) failed: {ex}")
        got = [i for i in got if relevant(i) and recent(i)]
        print(f"  {name}: {len(got)}")
        out += got
    return out
class Meta(HTMLParser):
    """Collects a page's <meta> tags."""
    def __init__(self):
        super().__init__()
        self.tags = {}

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        key = a.get("property") or a.get("name")
        if tag == "meta" and key and a.get("content"):
            self.tags.setdefault(key, a["content"])

def enrich(items, limit=60):
    todo = [i for i in items if "image" not in i and i.get("tries", 0) < 3][:limit]
    for i in todo:
        i["tries"] = i.get("tries", 0) + 1
        try:
            url = i["url"]
            if "news.google.com" in url:
                from googlenewsdecoder import gnewsdecoder
                url = gnewsdecoder(url)["decoded_url"]
            page = Meta()
            page.feed(get(url).decode("utf-8", "ignore"))
            img = page.tags.get("og:image")
            i["summary"] = clean(page.tags.get("og:description") or page.tags.get("description"))
            i["image"] = urllib.parse.urljoin(url, img) if img else ""
        except Exception as ex:
            print(f"  no preview for {i['outlet']}: {ex}")
def append_history(items):
    cols = ["date_collected", "outlet", "title", "gist", "url", "published"]
    known = set()
    if HISTORY.exists():
        with HISTORY.open(encoding="utf-8-sig", newline="") as f:
            known = {r["url"] for r in csv.DictReader(f)}
    fresh = [i for i in items if i["url"] not in known]
    if not fresh:
        return 0
    new_file = not HISTORY.exists()
    with HISTORY.open("a", encoding="utf-8-sig" if new_file else "utf-8", newline="") as f:
        w = csv.writer(f)
        if new_file:
            w.writerow(cols)
        for i in sorted(fresh, key=lambda i: i["first_seen"]):
            w.writerow([i["first_seen"], i["outlet"], i["title"], i["gist"], i["url"], i["published"]])
    return len(fresh)

def send_digest(items):
    user, pw = os.environ.get("EMAIL_USER"), os.environ.get("EMAIL_APP_PASSWORD")
    if not (user and pw):
        print("Email not configured; skipping digest"); return
    if not items:
        print("No new items; no email sent"); return
    to = os.environ.get("EMAIL_TO") or user
    repo = os.environ.get("GITHUB_REPOSITORY", "")
    link = f"https://{repo.split('/')[0]}.github.io/{repo.split('/')[1]}/" if "/" in repo else ""
    groups = {}
    for i in items:
        groups.setdefault(i["outlet"], []).append(i)
    esc = html.escape
    body, text = [], []
    for outlet, rows in sorted(groups.items()):
        body.append(f"<h3 style='margin:18px 0 6px'>{esc(outlet)}</h3>")
        text.append(f"\n{outlet}")
        for i in rows:
            body.append(f"<p style='margin:0 0 10px'><a href='{esc(i['url'])}'>{esc(i['title'])}</a><br>"
                        f"<span style='color:#666'>{esc(i['gist'])}</span></p>")
            text.append(f"- {i['title']}\n  {i['url']}\n  {i['gist']}")
    if link:
        body.append(f"<p><a href='{link}'>Open the full dashboard</a></p>"); text.append(f"\nDashboard: {link}")
    today = dt.datetime.now(dt.timezone(dt.timedelta(hours=5, minutes=30))).strftime("%d %b %Y, %H:%M IST")
    msg = EmailMessage()
    msg["Subject"] = f"Women's rights and gender issues in India: {len(items)} new stories ({today})"
    msg["From"], msg["To"] = user, to
    msg.set_content("\n".join(text))
    msg.add_alternative("<div style='font-family:Georgia,serif;max-width:640px'>" + "".join(body) + "</div>", subtype="html")
    with smtplib.SMTP_SSL("smtp.gmail.com", 465, context=ssl.create_default_context(), timeout=30) as srv:
        srv.login(user, pw)
        srv.send_message(msg)
    print(f"Digest emailed to {to}")

def main():
    today = dt.date.today().isoformat()
    store = json.loads(DATA.read_text()) if DATA.exists() else []
    store = [i for i in store if i.get("outlet") and relevant(i) and recent(i)]  # purge old non-Indian-media / off-topic items
    seen_url = {i["url"] for i in store}
    seen_title = {re.sub(r"\W+", "", i["title"].lower()) for i in store}
    previous = list(store)
    added, new_items = 0, []
    for i in indian_media():
        key = re.sub(r"\W+", "", i["title"].lower())
        if i["url"] and i["url"] not in seen_url and key not in seen_title:
            i["first_seen"] = today
            store.append(i); seen_url.add(i["url"]); seen_title.add(key); added += 1; new_items.append(i)
    print(f"Added {added} new items")
    cutoff = (dt.date.today() - dt.timedelta(days=KEEP_DAYS)).isoformat()
    store = sorted([i for i in store if i["first_seen"] >= cutoff], key=lambda i: i["first_seen"], reverse=True)
    enrich(store)
    DATA.write_text(json.dumps(store, ensure_ascii=False))
    page = Path("template.html").read_text().replace("__DATA__", json.dumps(store, ensure_ascii=False).replace("</", "<\\/"))
       page = page.replace("__UPDATED__", dt.datetime.now(dt.timezone(dt.timedelta(hours=5, minutes=30))).strftime("%d %b %Y, %H:%M IST"))
    Path("docs/index.html").write_text(page)
    print(f"History: +{append_history(previous + new_items)} rows in {HISTORY}")
    try:
        send_digest(new_items)
    except Exception as ex:
        print(f"Email failed: {ex}")

if __name__ == "__main__":
    main()
