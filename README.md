# Women's Rights & Gender Issues: India Daily Monitor

An automated monitor of English-language Indian media coverage on women's rights and gender issues.

**Live dashboard:** https://curioushemalatha.github.io/WomenMonitor/

## Why
Coverage of these issues is spread across many outlets. This tool collects it in one searchable page.

## How it works
```mermaid
flowchart LR
  A[GitHub Actions<br>daily schedule] --> B[monitor.py]
  B --> C[RSS feeds and<br>Google News RSS]
  C --> D[Keyword filter]
  D --> E[Remove duplicates]
  E --> F[data.json and history.csv]
  E --> G[Dashboard on GitHub Pages]
```

1. A scheduled workflow runs daily at 01:30 UTC (07:00 IST). It can also be started manually.
2. The script checks 18 outlets using Google News searches, plus direct RSS feeds where configured.
3. A keyword pattern keeps relevant stories.
4. Stories with a URL or headline already stored are skipped.


## Tech
Python 3.12 (plus `googlenewsdecoder` and `selectolax`), GitHub Actions, GitHub Pages, HTML.

## Reliability
If one feed or search fails, the error is logged and the run continues with the others.

## Optional email digest
The script can send new stories by Gmail. It needs `EMAIL_USER` and `EMAIL_APP_PASSWORD` (and optionally `EMAIL_TO`) passed to the workflow step from repository secrets.

## Run locally
```bash
pip install googlenewsdecoder==0.2.1 selectolax==0.4.13
python monitor.py
```

## Limitations
- Relevance is decided by keywords, so some stories may be missed or wrongly included.
- Google News can return older articles, so "first collected" is not the same as "published".
- Similar stories from different outlets with different headlines appear separately.
- Summaries are limited. Google News items only name the publisher.
- Some publishers block automated page requests, so their stories may show only a headline.
## Next steps
- Group similar stories
- Add topic tags, possibly using AI classification
Only stories published within the last 30 days are kept.
