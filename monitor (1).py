"""Daily India-focused monitor for 'gender issues' and 'women's rights'. Free sources, stdlib only."""
import json, re, html, datetime as dt, urllib.request, urllib.parse
import xml.etree.ElementTree as ET
from pathlib import Path

TERMS = ["gender issues", "women's rights"]
INDIA = re.compile(r"\b(india|indian|delhi|mumbai|bengaluru|bangalore|chennai|kolkata|hyderabad|pune|kerala|"
                   r"tamil nadu|uttar pradesh|bihar|punjab|gujarat|rajasthan|supreme court of india|modi|lok sabha)\b", re.I)
KEEP_DAYS = 30
DATA = Path("docs/data.json")
UA = {"User-Agent": "Mozilla/5.0 (compatible; WomenMonitor/1.0)"}

def get(url):
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=25) as r:
        return r.read()

def clean(t, n=240):
    t = re.sub(r"<[^>]+>", " ", html.unescape(t or ""))
    t = re.sub(r"\s+", " ", t).strip()
    return t if len(t) <= n else t[:n].rsplit(" ", 1)[0] + "…"

def item(source, term, title, link, gist, when=""):
    return dict(source=source, term=term, title=clean(title, 160), url=link, gist=clean(gist), published=when)

def rss(url, source, term, need_india=False, must=None, outlet=None):
    out = []
    root = ET.fromstring(get(url))
    for e in root.iter("item"):
        title, link = e.findtext("title"), e.findtext("link")
        desc = e.findtext("description") or ""
        blob = f"{title} {desc}"
        if need_india and not INDIA.search(blob):
            continue
        if must and not must.search(blob):
            continue
        src = e.findtext("source")
        gist = clean(desc) if source != "News" else (f"Reported by {src}." if src else "")
        if source == "News" and gist and title and clean(desc).lower().startswith(title[:30].lower()):
            gist = f"Reported by {src}." if src else ""
        label = f"{outlet}: {term}" if outlet else term
        out.append(item(source, label, title, link, gist, e.findtext("pubDate") or ""))
    return out

def news():
    out = []
    for t in TERMS:
        q = urllib.parse.quote(f'"{t}" India when:1d')
        out += rss(f"https://news.google.com/rss/search?q={q}&hl=en-IN&gl=IN&ceid=IN:en", "News", t)
    return out

def blogs():
    out = []
    for tag in ["womens-rights", "gender-equality", "gender"]:
        out += rss(f"https://medium.com/feed/tag/{tag}", "Blogs", tag.replace("-", " "), need_india=True)
    for q in TERMS:
        qq = urllib.parse.quote(f'"{q}" India blog when:1d')
        out += rss(f"https://news.google.com/rss/search?q={qq}&hl=en-IN&gl=IN&ceid=IN:en", "Blogs", q)
    return out

TOPIC = re.compile(r"women'?s? rights|rights of women|gender|feminis|women'?s reservation|violence against women|"
                   r"domestic violence|sexual harassment|sexual assault|dowry|marital rape|women empowerment|patriarchy|misogyn|"
                   r"equal pay|gender", re.I)
INDIAN_FEEDS = {
    "The Hindu": "https://www.thehindu.com/news/national/feeder/default.rss",
    "Times of India": "https://timesofindia.indiatimes.com/rssfeeds/-2128936835.cms",
    "Indian Express": "https://indianexpress.com/section/india/feed/",
    "Hindustan Times": "https://www.hindustantimes.com/feeds/rss/india-news/rssfeed.xml",
    "NDTV": "https://feeds.feedburner.com/ndtvnews-india-news",
    "The Print": "https://theprint.in/feed/",
    "The Wire": "https://thewire.in/feed",
    "Scroll": "https://feeds.feedburner.com/ScrollinArticles.rss",
    "Firstpost": "https://www.firstpost.com/rss/india.xml",
    "The News Minute": "https://www.thenewsminute.com/rss.xml",
    "Feminism in India": "https://feminisminindia.com/feed/",
    "Women's Web": "https://www.womensweb.in/feed/",
    "The Quint": "https://www.thequint.com/rss",
}

def indian_media():
    out = []
    for name, url in INDIAN_FEEDS.items():
        try:
            got = rss(url, "Indian media", "women's rights / gender", must=TOPIC, outlet=name)
            print(f"  {name}: {len(got)}")
            out += got
        except Exception as ex:
            print(f"  {name} failed: {ex}")
    return out

def reddit():
    out, subs = [], "india+IndiaSpeaks+indiaa+TwoXIndia+AskIndia+unitedstatesofindia"
    for t in TERMS:
        q = urllib.parse.quote(f'"{t}"')
        url = f"https://www.reddit.com/r/{subs}/search.rss?q={q}&restrict_sr=1&sort=new&t=day"
        root = ET.fromstring(get(url))
        ns = {"a": "http://www.w3.org/2005/Atom"}
        for e in root.findall("a:entry", ns):
            link = e.find("a:link", ns).get("href")
            out.append(item("Reddit", t, e.findtext("a:title", "", ns), link,
                            e.findtext("a:content", "", ns), e.findtext("a:updated", "", ns)))
    return out

def relevant(i):
    return bool(TOPIC.search(f"{i['title']} {i['gist']}"))

def main():
    today = dt.date.today().isoformat()
    store = json.loads(DATA.read_text()) if DATA.exists() else []
    store = [i for i in store if relevant(i)]  # purge older off-topic items
    seen = {i["url"] for i in store}
    for fn in (news, indian_media, blogs, reddit):
        try:
            new = [i for i in fn() if i["url"] and i["url"] not in seen and relevant(i)]
            for i in new:
                i["first_seen"] = today; seen.add(i["url"])
            store += new
            print(f"{fn.__name__}: +{len(new)}")
        except Exception as ex:
            print(f"{fn.__name__} failed: {ex}")
    cutoff = (dt.date.today() - dt.timedelta(days=KEEP_DAYS)).isoformat()
    store = sorted([i for i in store if i["first_seen"] >= cutoff], key=lambda i: i["first_seen"], reverse=True)
    DATA.write_text(json.dumps(store, ensure_ascii=False))
    page = Path("template.html").read_text().replace("__DATA__", json.dumps(store, ensure_ascii=False).replace("</", "<\\/"))
    page = page.replace("__UPDATED__", dt.datetime.now().strftime("%d %b %Y, %H:%M"))
    Path("docs/index.html").write_text(page)

if __name__ == "__main__":
    main()
