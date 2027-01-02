# Women's Rights & Gender Issues: India Daily Monitor

An automated monitor of English-language Indian media coverage on women's rights and gender issues.

**Live dashboard:** https://curioushemalatha.github.io/WomenMonitor/

## Why
Coverage of these issues is spread across many outlets. This tool collects it in one searchable page, with posts from organisations working in the field.

## How it works
```mermaid
flowchart LR
  A[GitHub Actions<br>daily schedule] --> B[monitor.py]
  B --> C[RSS feeds and<br>Google News RSS]
  C --> D[Junk and keyword filters]
  D --> E[Remove duplicates]
  E --> F[data.json and history.csv]
  E --> G[Dashboard on GitHub Pages]
```

1. A scheduled workflow runs daily at 01:30 UTC (07:00 IST). It can also be started manually.
2. The script searches Google News for the past 7 days across 17 news outlets and 12 organisations, and reads direct RSS feeds where configured.
3. Tag pages, non-English edition pages and headlines under 4 words are removed.
4. A keyword pattern keeps relevant stories. All items from Feminism in India, Women's Web and the organisations are kept, apart from junk and old posts.
5. Stories with a URL or headline already stored are skipped.
6. The dashboard groups similar headlines and lists the other outlets under "Also in".

News stories published within the last 30 days are kept on the dashboard. Organisation posts are kept for 180 days. `history.csv` is a permanent log.

## Topic filter
- **Women's Rights & Gender Issues:** all stories.
- **Workplace Issues:** employment, workplace harassment and POSH, menstrual leave, pay gap and salary parity, and women's travel and safety.

## Organisations
Labelled "Org:" on the dashboard: National Commission for Women, CWDS, Jagori, Centre for Social Research, UN Women India, GMMP, SEWA, ISST, Azad Foundation, Mann Deshi Foundation, Red Dot Foundation and Breakthrough.

Not all return posts: some sites block automated requests, have no feed at the address tried, or have only older posts. Review planned for April 2027.

## Tech
Python 3.12 (plus `googlenewsdecoder` and `selectolax`), GitHub Actions, GitHub Pages, HTML.

## Reliability
If one feed or search fails, the error is logged and the run continues with the others.

## Run locally
```bash
pip install googlenewsdecoder==0.2.1 selectolax==0.4.13
python monitor.py
```

## Limitations
- Relevance is decided by keywords, so some stories may be missed or wrongly included.
- Google News can return older articles, so "first collected" is not the same as "published".
- Grouping compares headline words, so some repeats appear separately and some different stories may be grouped.
- Summaries are limited. Google News items only name the publisher.
- Some publishers block automated page requests, so their stories may show only a headline.

## Next steps
- Improve story grouping
- Add topic tags, possibly using AI classification
