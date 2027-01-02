"""Daily monitor of Indian media for women's rights and gender issues. Free, stdlib only."""
import csv, json, re, html, datetime as dt, urllib.request, urllib.parse
from email.utils import parsedate_to_datetime
import xml.etree.ElementTree as ET
from pathlib import Path
from html.parser import HTMLParser
KEEP_DAYS = 30
SEARCH_TERMS = ["women's rights", "gender issues", "gender equality", "violence against women", "feminism", "dowry",
                "domestic violence", "workplace harassment", "mat"""Daily monitor of Indian media for women's rights and gender issues. Free, stdlib only."""
import csv, json, re, html, datetime as dt, urllib.request, urllib.parse
from email.utils import parsedate_to_datetime
import xml.etree.ElementTree as ET
from pathlib import Path
from html.parser import HTMLParser
KEEP_DAYS = 30
SEARCH_TERMS = ["women's rights", "gender issues", "gender equality", "violence against women", "feminism", "dowry",
                "domestic violence", "workplace harassment", "maternal health", "women's safety",
                "maternity leave", "women's quota"]
WORK_TERMS = ["women employment", "women workforce", "sexual harassment at work", "women commuters",
              "women travel safety", "menstrual leave", "gender pay gap", "salary parity"]
WORK_GROUP = "Economic Independence & Workplace"
WORK = re.compile(r"wom[ae]n'?s? (employment|workforce|workers|employees|entrepreneurs|jobs|commuters|travell?ers|(travel )?safety)|"
                  r"female (labou?r|workforce|employment)|(workplace|at work).{0,30}harass|harass.{0,30}(workplace|at work)|"
                  r"\b(?-i:PoSH|POSH)\b|(menstrual|period) leave|(gender )?pay (gap|parity)|salary parity|equal pay|safety of women", re.I)
DATA = Path("docs/data.json")
HISTORY = Path("docs/history.csv")  # permanent log, never pruned
UA = {"User-Agent": "Mozilla/5.0 (compatible; WomenMonitor/1.0)"}

TOPIC = re.compile(r"women'?s? rights|rights of women|gender|feminis|women'?s reservation|violence against women|"
                   r"domestic violence|sexual harassment|sexual assault|dowry|marital rape|women empowerment|"
                   r"patriarchy|misogyn|equal pay|workplace harassment|maternal health|women'?s safety|safety of women|"
                   r"maternity leave|women'?s quota|dowry death|"
                   r"women'?s? (employment|workforce|commuters|travel safety)|female (labou?r|workforce)|"
                   r"(menstrual|period) leave|pay (gap|parity)|salary parity", re.I)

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

LANGS = r"(Malayalam|Tamil|Telugu|Hindi|Kannada|Bangla|Bengali|Marathi|Gujarati)"

def junk(i):
    """Tidies the headline; True for tag pages and non-English editions."""
    i["title"] = re.sub(r"\s+-\s+(News18|India Today)$", "", i["title"])
    t = i["title"]
    return bool(re.search(rf"-\s+(India Today|News18)\s+{LANGS}$", t)) or len(t.split()) < 4

SPECIALIST = {"Feminism in India", "Women's Web"}  # everything they publish is on topic

def relevant(i):
    if junk(i):
        return False
    if i["outlet"] in SPECIALIST:
        return True
    gist = i["gist"]
    if gist.startswith("Reported by "):  # placeholder, not article text
        gist = ""
    return bool(TOPIC.search(f"{i['title']} {gist}".replace("\u2019", "'")))  # handle curly apostrophes
  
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
        searches = [f"site:{domain} when:7d"] if name in SPECIALIST else [
            f'site:{domain} ({" OR ".join(chr(34)+t+chr(34) for t in terms)}) when:7d'
            for terms in (SEARCH_TERMS, WORK_TERMS)]
        urls = ([(feed, False)] if feed else []) + [
            ("https://news.google.com/rss/search?q=" + urllib.parse.quote(q) + "&hl=en-IN&gl=IN&ceid=IN:en", True)
            for q in searches]
        for url, g in urls:
            try:
                got += fetch(url, name, gnews=g)
            except Exception as ex:
                print(f"  {name} ({'search' if g else 'feed'}) failed: {ex}")
        found = len(got)
        got = [i for i in got if relevant(i) and recent(i)]
        print(f"  {name}: {len(got)} kept of {found} found")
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
    for i in store:
        words = f"{i['title']} {i.get('summary') or i.get('gist', '')}".replace("\u2019", "'")
        i["topic"] = WORK_GROUP if WORK.search(words) else ""
    DATA.write_text(json.dumps(store, ensure_ascii=False))
    page = Path("template.html").read_text().replace("__DATA__", json.dumps(store, ensure_ascii=False).replace("</", "<\\/"))
    page = page.replace("__UPDATED__", dt.datetime.now(dt.timezone(dt.timedelta(hours=5, minutes=30))).strftime("%d %b %Y, %H:%M IST"))
    Path("docs/index.html").write_text(page)
    print(f"History: +{append_history(previous + new_items)} rows in {HISTORY}")

if __name__ == "__main__":
    main()ernal health", "women's safety",
                "maternity leave", "women's quota"]
DATA = Path("docs/data.json")
HISTORY = Path("docs/history.csv")  # permanent log, never pruned
UA = {"User-Agent": "Mozilla/5.0 (compatible; WomenMonitor/1.0)"}

TOPIC = re.compile(r"women'?s? rights|rights of women|gender|feminis|women'?s reservation|violence against women|"
                   r"domestic violence|sexual harassment|sexual assault|dowry|marital rape|women empowerment|"
                   r"patriarchy|misogyn|equal pay|workplace harassment|maternal health|women'?s safety|safety of women|"
                   r"maternity leave|women'?s quota|dowry death", re.I)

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

LANGS = r"(Malayalam|Tamil|Telugu|Hindi|Kannada|Bangla|Bengali|Marathi|Gujarati)"

def junk(i):
    """Tidies the headline; True for tag pages and non-English editions."""
    i["title"] = re.sub(r"\s+-\s+(News18|India Today)$", "", i["title"])
    t = i["title"]
    return bool(re.search(rf"-\s+(India Today|News18)\s+{LANGS}$", t)) or len(t.split()) < 4

SPECIALIST = {"Feminism in India", "Women's Web"}  # everything they publish is on topic

def relevant(i):
    if junk(i):
        return False
    if i["outlet"] in SPECIALIST:
        return True
    gist = i["gist"]
    if gist.startswith("Reported by "):  # placeholder, not article text
        gist = ""
    return bool(TOPIC.search(f"{i['title']} {gist}".replace("\u2019", "'")))  # handle curly apostrophes
  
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
                f'site:{domain} when:7d' if name in SPECIALIST else
                f'site:{domain} ({" OR ".join(chr(34)+t+chr(34) for t in SEARCH_TERMS)}) when:7d')
            + "&hl=en-IN&gl=IN&ceid=IN:en", True)]:
            try:
                got += fetch(url, name, gnews=g)
            except Exception as ex:
                print(f"  {name} ({'search' if g else 'feed'}) failed: {ex}")
        found = len(got)
        got = [i for i in got if relevant(i) and recent(i)]
        print(f"  {name}: {len(got)} kept of {found} found")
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

if __name__ == "__main__":
    main()
