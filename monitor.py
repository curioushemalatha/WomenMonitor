"""Daily monitor of Indian media for women's rights and gender issues. Free, stdlib only."""
import json, re, html, datetime as dt, urllib.request, urllib.parse
import xml.etree.ElementTree as ET
from pathlib import Path

KEEP_DAYS = 30
SEARCH_TERMS = ["women's rights", "gender issues", "gender equality", "violence against women", "feminism", "dowry"]
DATA = Path("docs/data.json")
UA = {"User-Agent": "Mozilla/5.0 (compatible; WomenMonitor/1.0)"}

TOPIC = re.compile(r"women'?s? rights|rights of women|gender|feminis|women'?s reservation|violence against women|"
                   r"domestic violence|sexual harassment|sexual assault|dowry|marital rape|women empowerment|"
                   r"patriarchy|misogyn|equal pay", re.I)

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
    "The Print": ("https://theprint.in/feed/", "theprint.in"),
    "The Wire": ("https://thewire.in/feed", "thewire.in"),
    "Scroll": ("https://feeds.feedburner.com/ScrollinArticles.rss", "scroll.in"),
    "Firstpost": ("https://www.firstpost.com/rss/india.xml", "firstpost.com"),
    "The News Minute": ("https://www.thenewsminute.com/rss.xml", "thenewsminute.com"),
    "The Quint": ("https://www.thequint.com/rss", "thequint.com"),
    "Feminism in India": ("https://feminisminindia.com/feed/", "feminisminindia.com"),
    "Women's Web": ("https://www.womensweb.in/feed/", "womensweb.in"),
}

def get(url):
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=15) as r:
        return r.read()

def clean(t, n=240):
    t = re.sub(r"<[^>]+>", " ", html.unescape(t or ""))
    t = re.sub(r"\s+", " ", t).strip()
    return t if len(t) <= n else t[:n].rsplit(" ", 1)[0] + "…"

def relevant(i):
    return bool(TOPIC.search(f"{i['title']} {i['gist']}"))

def fetch(url, outlet, gnews=False):
    out = []
    for e in ET.fromstring(get(url)).iter("item"):
        title, link, desc = e.findtext("title") or "", e.findtext("link"), e.findtext("description") or ""
        if gnews:  # Google News repeats the headline; strip the trailing " - Publisher"
            title = re.sub(r"\s+-\s+[^-]+$", "", title)
            gist = f"Reported by {outlet}."
        else:
            gist = clean(desc)
        out.append(dict(source="Indian media", outlet=outlet, title=clean(title, 160), url=link,
                        gist=gist, published=e.findtext("pubDate") or ""))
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
        got = [i for i in got if relevant(i)]
        print(f"  {name}: {len(got)}")
        out += got
    return out

def main():
    today = dt.date.today().isoformat()
    store = json.loads(DATA.read_text()) if DATA.exists() else []
    store = [i for i in store if i.get("outlet") and relevant(i)]  # purge old non-Indian-media / off-topic items
    seen_url = {i["url"] for i in store}
    seen_title = {re.sub(r"\W+", "", i["title"].lower()) for i in store}
    added = 0
    for i in indian_media():
        key = re.sub(r"\W+", "", i["title"].lower())
        if i["url"] and i["url"] not in seen_url and key not in seen_title:
            i["first_seen"] = today
            store.append(i); seen_url.add(i["url"]); seen_title.add(key); added += 1
    print(f"Added {added} new items")
    cutoff = (dt.date.today() - dt.timedelta(days=KEEP_DAYS)).isoformat()
    store = sorted([i for i in store if i["first_seen"] >= cutoff], key=lambda i: i["first_seen"], reverse=True)
    DATA.write_text(json.dumps(store, ensure_ascii=False))
    page = Path("template.html").read_text().replace("__DATA__", json.dumps(store, ensure_ascii=False).replace("</", "<\\/"))
    page = page.replace("__UPDATED__", dt.datetime.now().strftime("%d %b %Y, %H:%M"))
    Path("docs/index.html").write_text(page)

if __name__ == "__main__":
    main()
