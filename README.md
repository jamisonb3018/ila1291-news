# ila1291-news

Auto-updating news feed (ILA Union + PhilaPort) for ilalocal1291.org.

- `news.json` holds the 6 newest stories from both feeds.
- `.github/workflows/update-news.yml` refreshes it every 6 hours and only commits when the stories change. Run it by hand from the Actions tab ("Update news feed" → Run workflow).
- The site reads it from `https://raw.githubusercontent.com/jamisonb3018/ila1291-news/main/news.json` with a code block.

If this job is ever moved to n8n, disable this workflow first so the two don't both write the file.
