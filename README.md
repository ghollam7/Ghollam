# RealTalk Madrid

A static fan-led football media website for the YouTube channel [@real15-madrid](https://www.youtube.com/@real15-madrid).

## Site files

- `index.html`, `style.css`, `script.js` â€” responsive website
- `assets/realtalk-madrid-hero.png` â€” hero artwork
- `data/youtube-feed.json` â€” public video-feed snapshot
- `.github/workflows/update-youtube-feed.yml` â€” scheduled feed refresh
- `tools/update_youtube_feed.py` â€” server-side YouTube Data API v3 fetcher

## YouTube feed setup

The workflow reads the channel's public uploads through YouTube Data API v3. It stores the API key in the GitHub Actions secret `YOUTUBE_API_KEY`; no key is shipped to the browser. Set this repository secret in **Settings â†’ Secrets and variables â†’ Actions**. Then run **Actions â†’ Refresh YouTube feed â†’ Run workflow**. Successful updates commit only the public JSON feed. Scheduled updates run every six hours.

The latest videos use the channel uploads playlist. To populate the separate Shorts gallery without misclassifying regular videos, create a public playlist containing the channel's Shorts and add its playlist ID as the repository variable `YOUTUBE_SHORTS_PLAYLIST_ID`.

## GitHub Pages

Enable GitHub Pages for the `main` branch and its root folder. The workflow defaults to the repository root; set the Actions variable `YOUTUBE_SITE_DIR` to `docs` or `outputs` only if the site is served from one of those folders.

If YouTube is temporarily unavailable, the updater keeps the last successful feed, and the website can use its browser cache.


## Match and news feeds

`data/football-media.json` is refreshed by `.github/workflows/update-football-media.yml` every 15 minutes so verified match states can move through upcoming, live and full time. News is read from the Real Madrid RSS feed published by MARCA and each card links to its publisher article. No articles are authored by the workflow.

Match data comes from the football-data.org API for Real Madrid (team ID 86). Add a repository Actions secret named `FOOTBALL_DATA_API_KEY` for confirmed fixtures, kickoff times, venues, club crests, competition labels and completed results. The API token is only used in GitHub Actions and never shipped to the browser. Without it, the site displays an honest setup notice and the official Real Madrid fixtures link. If a provider is temporarily unavailable, the updater preserves its last valid snapshot. The page shows a live countdown before kickoff, the provider-confirmed LIVE state during the match, and verified full-time scores in recent results.

For server-side English news headlines, add a DeepL API key as the Actions secret `DEEPL_AUTH_KEY` (DeepL API Free or Pro). The updater sends up to nine RSS headlines in one request and stores translations as `titleEn`, while retaining the original `title`, publisher, date and article link. If this secret is absent or DeepL fails, the page displays the original headline. No translation or football API key is included in the public feed or browser code.

The official Real Madrid profiles linked on the site are Instagram, X, Facebook and TikTok.

