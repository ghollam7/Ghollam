# RealTalk Madrid

A static fan-led football media website for the YouTube channel [@real15-madrid](https://www.youtube.com/@real15-madrid).

## Site files

- `index.html`, `style.css`, `script.js` — responsive website
- `assets/realtalk-madrid-hero.png` — hero artwork
- `data/youtube-feed.json` — public video-feed snapshot
- `.github/workflows/update-youtube-feed.yml` — scheduled feed refresh
- `tools/update_youtube_feed.py` — server-side YouTube Data API v3 fetcher

## YouTube feed setup

The workflow reads the channel's public uploads through YouTube Data API v3. It stores the API key in the GitHub Actions secret `YOUTUBE_API_KEY`; no key is shipped to the browser. Set this repository secret in **Settings → Secrets and variables → Actions**. Then run **Actions → Refresh YouTube feed → Run workflow**. Successful updates commit only the public JSON feed. Scheduled updates run every six hours.

The latest videos use the channel uploads playlist. To populate the separate Shorts gallery without misclassifying regular videos, create a public playlist containing the channel's Shorts and add its playlist ID as the repository variable `YOUTUBE_SHORTS_PLAYLIST_ID`.

## GitHub Pages

Enable GitHub Pages for the `main` branch and its root folder. The workflow defaults to the repository root; set the Actions variable `YOUTUBE_SITE_DIR` to `docs` or `outputs` only if the site is served from one of those folders.

If YouTube is temporarily unavailable, the updater keeps the last successful feed, and the website can use its browser cache.
