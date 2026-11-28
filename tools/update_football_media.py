"""Refresh verified Real Madrid match data and publisher-linked news for GitHub Pages."""
from __future__ import annotations

import html
import json
import os
import re
import tempfile
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta, timezone
from email.utils import parsedate_to_datetime
from html.parser import HTMLParser
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode, urlparse
from urllib.request import Request, urlopen

from deepl_translate import translate_texts, translate_texts_with_status

OUTPUT = Path(os.environ.get("MEDIA_FEED_OUTPUT", "data/football-media.json"))
FOOTBALL_TOKEN = os.environ.get("FOOTBALL_DATA_API_KEY", "").strip()
DEEPL_AUTH_KEY = os.environ.get("DEEPL_AUTH_KEY", "").strip()
FOOTBALL_API = "https://api.football-data.org/v4"
NEWS_FEEDS = (("MARCA", "https://e00-marca.uecdn.es/rss/futbol/real-madrid.xml"),)
REAL_MADRID_ID = 86
USER_AGENT = "RealTalkMadridFeed/1.0 (+GitHub Actions static feed updater)"


def fetch(url: str, headers: dict[str, str] | None = None) -> bytes:
    request_headers = {"User-Agent": USER_AGENT, "Accept": "application/json, application/rss+xml, application/xml, text/xml"}
    request_headers.update(headers or {})
    with urlopen(Request(url, headers=request_headers), timeout=25) as response:
        return response.read()


def translate_titles(titles: list[str]) -> list[str]:
    return translate_texts(titles, DEEPL_AUTH_KEY)


def safe_http_error(error: HTTPError) -> str:
    """Return provider diagnostics while ensuring credentials cannot enter logs."""
    try:
        body = error.read().decode("utf-8", errors="replace").strip()
    except (OSError, AttributeError):
        body = ""
    if body:
        try:
            payload = json.loads(body)
            body = str(payload.get("message") or payload.get("error") or body) if isinstance(payload, dict) else body
        except json.JSONDecodeError:
            pass
    if FOOTBALL_TOKEN:
        body = body.replace(FOOTBALL_TOKEN, "[REDACTED]")
    body = re.sub(r"[\r\n\t\x00-\x1f]+", " ", body).strip()
    return f"HTTP {error.code}" + (f": {body[:400]}" if body else " (empty response body)")


def previous_data() -> dict:
    try:
        value = json.loads(OUTPUT.read_text(encoding="utf-8-sig"))
        return value if isinstance(value, dict) else {}
    except (OSError, json.JSONDecodeError):
        return {}


def write_atomically(data: dict) -> None:
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    fd, name = tempfile.mkstemp(prefix="football-media-", suffix=".tmp", dir=OUTPUT.parent)
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as stream:
            json.dump(data, stream, ensure_ascii=False, indent=2)
            stream.write("\n")
        os.replace(name, OUTPUT)
    finally:
        try:
            os.unlink(name)
        except FileNotFoundError:
            pass


def normalized_team(team: dict) -> dict:
    return {
        "id": team.get("id"),
        "name": team.get("name") or team.get("shortName") or "",
        "shortName": team.get("shortName") or team.get("tla") or team.get("name") or "",
        "crest": team.get("crest") if (team.get("crest") or "").startswith("https://") else "",
    }


def usable_next(snapshot: dict, now: datetime) -> bool:
    item = snapshot.get("next") if isinstance(snapshot, dict) else None
    if not isinstance(item, dict) or not item.get("utcDate"):
        return False
    try:
        kickoff = datetime.fromisoformat(item["utcDate"].replace("Z", "+00:00"))
    except (TypeError, ValueError):
        return False
    if kickoff.tzinfo is None:
        kickoff = kickoff.replace(tzinfo=timezone.utc)
    status = item.get("status")
    if status in {"LIVE", "IN_PLAY", "PAUSED", "EXTRA_TIME", "PENALTIES"}:
        return now - timedelta(hours=6) <= kickoff <= now + timedelta(hours=1)
    return status in {"SCHEDULED", "TIMED"} and kickoff >= now


def get_matches(previous: dict, now: datetime) -> tuple[dict, list[dict], str]:
    if not FOOTBALL_TOKEN:
        old_match = previous.get("match") or {}
        if usable_next(old_match, now):
            return old_match, previous.get("results", []), "stale"
        return ({"next": None, "message": "Match data is not configured yet. Confirmed fixtures will appear when the feed is available."}, previous.get("results", []), "unconfigured")
    query = urlencode({"dateFrom": (now - timedelta(days=90)).date().isoformat(), "dateTo": (now + timedelta(days=180)).date().isoformat(), "limit": 100})
    try:
        payload = json.loads(fetch(f"{FOOTBALL_API}/teams/{REAL_MADRID_ID}/matches?{query}", {"X-Auth-Token": FOOTBALL_TOKEN, "Accept": "application/json"}).decode("utf-8"))
        matches = [item for item in payload.get("matches", []) if isinstance(item, dict)]
        madrid_matches = [item for item in matches if (item.get("homeTeam") or {}).get("id") == REAL_MADRID_ID or (item.get("awayTeam") or {}).get("id") == REAL_MADRID_ID]
        if not madrid_matches:
            return ({"next": None, "message": "The provider returned no confirmed Real Madrid fixtures. Check the official fixture list."}, [], "empty")
        madrid_matches.sort(key=lambda item: item.get("utcDate") or "")
        future = []
        for item in madrid_matches:
            if not item.get("utcDate"):
                continue
            candidate = {"next": {"utcDate": item["utcDate"], "status": item.get("status")}}
            if usable_next(candidate, now):
                future.append(item)
        future.sort(key=lambda item: item["utcDate"])
        next_match = None
        if future:
            item = future[0]
            next_match = {
                "id": item.get("id"), "utcDate": item.get("utcDate"), "status": item.get("status"),
                "competition": (item.get("competition") or {}).get("name") or "",
                "venue": item.get("venue") or "",
                "home": normalized_team(item.get("homeTeam") or {}),
                "away": normalized_team(item.get("awayTeam") or {}),
            }
        recent = []
        for item in reversed(madrid_matches):
            score = item.get("score") or {}
            full_time = score.get("fullTime") or {}
            if item.get("status") != "FINISHED" or full_time.get("home") is None or full_time.get("away") is None:
                continue
            recent.append({
                "id": item.get("id"), "utcDate": item.get("utcDate"),
                "competition": (item.get("competition") or {}).get("name") or "",
                "home": normalized_team(item.get("homeTeam") or {}),
                "away": normalized_team(item.get("awayTeam") or {}),
                "score": {"home": full_time["home"], "away": full_time["away"]},
                "status": "FINISHED",
            })
            if len(recent) == 3:
                break
        return ({"next": next_match, "message": ""}, recent, "ok")
    except (HTTPError, URLError, TimeoutError, ValueError, json.JSONDecodeError, KeyError) as error:
        detail = safe_http_error(error) if isinstance(error, HTTPError) else type(error).__name__
        print(f"Match feed unavailable ({detail}); preserving last successful match snapshot.")
        old_match = previous.get("match") or {}
        if usable_next(old_match, now):
            return old_match, previous.get("results", []), "stale"
        return ({"next": None, "message": "Verified match data is temporarily unavailable. Check the official fixture list."}, previous.get("results", []), "unavailable")


def local_name(tag: str) -> str:
    return tag.rsplit("}", 1)[-1].lower()


def child_text(node: ET.Element, name: str) -> str:
    for child in node.iter():
        if child is not node and local_name(child.tag) == name.lower() and child.text:
            return child.text.strip()
    return ""


def trusted_image_url(value: str) -> str:
    candidate = html.unescape((value or "").strip())
    if candidate.startswith("//"):
        candidate = "https:" + candidate
    parsed = urlparse(candidate)
    host = (parsed.hostname or "").lower()
    trusted = (
        host == "marca.com" or host.endswith(".marca.com")
        or host == "uecdn.es" or host.endswith(".uecdn.es")
        or host == "uecdn.com" or host.endswith(".uecdn.com")
        or host == "estaticos-marca.com" or host.endswith(".estaticos-marca.com")
        or host == "phantom-marca.unidadeditorial.es"
    )
    return candidate if parsed.scheme == "https" and trusted else ""


def rss_article_image(node: ET.Element) -> str:
    for child in node.iter():
        if local_name(child.tag) in {"content", "thumbnail", "enclosure"}:
            candidate = trusted_image_url(child.attrib.get("url", ""))
            if candidate:
                return candidate
    description = html.unescape(child_text(node, "description"))
    match = re.search(r"<img[^>]+src=[\"'](https://[^\"']+)[\"']", description, re.I)
    if match:
        return trusted_image_url(match.group(1))
    return ""


class ArticleImageMetadata(HTMLParser):
    """Read only publisher-provided image metadata from an individual MARCA article."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.images: list[str] = []
        self._json_ld = False
        self._json_ld_text: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        attributes = {key.lower(): value or "" for key, value in attrs}
        if tag.lower() == "meta":
            name = (attributes.get("property") or attributes.get("name") or "").lower()
            if name in {"og:image", "og:image:secure_url", "twitter:image", "twitter:image:src"}:
                self.images.append(attributes.get("content", ""))
        elif tag.lower() == "link" and "image_src" in attributes.get("rel", "").lower():
            self.images.append(attributes.get("href", ""))
        elif tag.lower() == "script" and "ld+json" in attributes.get("type", "").lower():
            self._json_ld = True
            self._json_ld_text = []

    def handle_endtag(self, tag: str) -> None:
        if tag.lower() == "script" and self._json_ld:
            try:
                payload = json.loads("".join(self._json_ld_text))
                self.images.extend(jsonld_images(payload))
            except (json.JSONDecodeError, TypeError):
                pass
            self._json_ld = False
            self._json_ld_text = []

    def handle_data(self, data: str) -> None:
        if self._json_ld:
            self._json_ld_text.append(data)


def jsonld_images(value: object) -> list[str]:
    images: list[str] = []
    if isinstance(value, dict):
        image = value.get("image")
        if isinstance(image, str):
            images.append(image)
        elif isinstance(image, dict) and isinstance(image.get("url"), str):
            images.append(image["url"])
        elif isinstance(image, list):
            for item in image:
                if isinstance(item, str):
                    images.append(item)
                elif isinstance(item, dict) and isinstance(item.get("url"), str):
                    images.append(item["url"])
        for item in value.values():
            if isinstance(item, (dict, list)):
                images.extend(jsonld_images(item))
    elif isinstance(value, list):
        for item in value:
            images.extend(jsonld_images(item))
    return images


def article_page_image(url: str) -> str:
    """Resolve the article's own Open Graph/Twitter/NewsArticle image metadata."""
    try:
        request = Request(url, headers={
            "User-Agent": USER_AGENT,
            "Accept": "text/html,application/xhtml+xml",
        })
        with urlopen(request, timeout=18) as response:
            charset = response.headers.get_content_charset() or "utf-8"
            document = response.read(1_500_000).decode(charset, errors="replace")
        metadata = ArticleImageMetadata()
        metadata.feed(document)
        for candidate in metadata.images:
            image = trusted_image_url(candidate)
            if image:
                return image
    except (HTTPError, URLError, TimeoutError, OSError, ValueError):
        pass
    return ""


def image_url_loads(url: str) -> bool:
    """Confirm a trusted article image URL responds with image bytes before publishing it."""
    if not trusted_image_url(url):
        return False
    try:
        request = Request(url, headers={
            "User-Agent": USER_AGENT,
            "Accept": "image/avif,image/webp,image/apng,image/svg+xml,image/*,*/*;q=0.8",
            "Range": "bytes=0-31",
        })
        with urlopen(request, timeout=12) as response:
            if not trusted_image_url(response.geturl()):
                return False
            content_type = response.headers.get_content_type().lower()
            prefix = response.read(32)
        if content_type.startswith("image/"):
            return bool(prefix)
        return prefix.startswith((b"\xff\xd8\xff", b"\x89PNG\r\n\x1a\n", b"GIF87a", b"GIF89a", b"RIFF"))
    except (HTTPError, URLError, TimeoutError, OSError, ValueError):
        return False


def parse_news(previous: dict) -> tuple[list[dict], str]:
    collected: list[dict] = []
    errors = 0
    for source, feed_url in NEWS_FEEDS:
        try:
            root = ET.fromstring(fetch(feed_url))
            entries = [node for node in root.iter() if local_name(node.tag) in {"item", "entry"}]
            for item in entries:
                title = child_text(item, "title")
                link = ""
                for child in item:
                    if local_name(child.tag) == "link":
                        link = child.attrib.get("href") or (child.text or "").strip()
                        if link:
                            break
                if not link:
                    link = child_text(item, "link")
                parsed = urlparse(link)
                if not title or parsed.scheme != "https" or not ((parsed.hostname or "") == "marca.com" or (parsed.hostname or "").endswith(".marca.com")):
                    continue
                published_raw = child_text(item, "pubdate") or child_text(item, "published") or child_text(item, "updated")
                try:
                    published = parsedate_to_datetime(published_raw) if "," in published_raw else datetime.fromisoformat(published_raw.replace("Z", "+00:00"))
                    if published.tzinfo is None:
                        published = published.replace(tzinfo=timezone.utc)
                except (TypeError, ValueError, OverflowError):
                    continue
                collected.append({"title": re.sub(r"\s+", " ", html.unescape(title)), "url": link, "publishedAt": published.astimezone(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z"), "source": source, "image": rss_article_image(item)})
        except (HTTPError, URLError, TimeoutError, ET.ParseError, ValueError) as error:
            errors += 1
            print(f"News feed {source} unavailable ({type(error).__name__}).")
    if collected:
        unique = {article["url"]: article for article in collected}
        articles = sorted(unique.values(), key=lambda article: article["publishedAt"], reverse=True)[:9]
        previous_by_url = {
            item.get("url"): item for item in previous.get("news", [])
            if isinstance(item, dict) and item.get("url")
        }
        pending = []
        now = datetime.now(timezone.utc)
        for article in articles:
            previous_article = previous_by_url.get(article["url"], {})
            article["titleEn"] = previous_article.get("titleEn", "") if previous_article.get("title") == article["title"] else ""
            article["translationAttemptedAt"] = previous_article.get("translationAttemptedAt") if previous_article.get("title") == article["title"] else None
            try:
                attempted_at = datetime.fromisoformat(article["translationAttemptedAt"].replace("Z", "+00:00")) if article["translationAttemptedAt"] else None
                retry_due = attempted_at is None or now - attempted_at >= timedelta(hours=24)
            except (TypeError, ValueError):
                retry_due = True
            if not article["titleEn"] and retry_due:
                pending.append(article)
            rss_image = trusted_image_url(article.get("image", ""))
            previous_image = trusted_image_url(previous_article.get("image", ""))
            checked_at = previous_article.get("imageCheckedAt")
            try:
                recently_checked = bool(checked_at) and now - datetime.fromisoformat(checked_at.replace("Z", "+00:00")) < timedelta(hours=24)
            except (TypeError, ValueError):
                recently_checked = False
            checked_now = False
            image = ""
            image_source = ""
            if rss_image:
                if rss_image == previous_image or image_url_loads(rss_image):
                    image, image_source = rss_image, "rss"
                else:
                    checked_now = True
            elif previous_image:
                image = previous_image
                image_source = previous_article.get("imageSource") or "article"
            if not image and (not recently_checked or checked_now):
                checked_now = True
                page_image = article_page_image(article["url"])
                if page_image and image_url_loads(page_image):
                    image, image_source = page_image, "article"
            article["image"] = image
            article["imageSource"] = image_source
            article["imageCheckedAt"] = now.isoformat(timespec="seconds").replace("+00:00", "Z") if checked_now else previous_article.get("imageCheckedAt")
        translations, _translation_ok = translate_texts_with_status(
            [article["title"] for article in pending], DEEPL_AUTH_KEY
        )
        for article, translated in zip(pending, translations):
            # Keep the original title and expose only a distinct English translation.
            article["translationAttemptedAt"] = now.isoformat(timespec="seconds").replace("+00:00", "Z")
            article["titleEn"] = translated if translated and translated.casefold() != article["title"].casefold() else ""
        return articles, "ok"
    old = previous.get("news") if isinstance(previous.get("news"), list) else []
    if old:
        return old, "stale"
    return [], "unavailable" if errors else "empty"


def main() -> None:
    previous = previous_data()
    now = datetime.now(timezone.utc)
    match, results, match_status = get_matches(previous, now)
    news, news_status = parse_news(previous)
    data = {"match": match, "results": results, "matchStatus": match_status, "news": news, "newsStatus": news_status}
    stamp = now.isoformat(timespec="seconds").replace("+00:00", "Z")
    data["matchUpdatedAt"] = stamp if match_status in {"ok", "empty"} else previous.get("matchUpdatedAt")
    data["newsUpdatedAt"] = stamp if news_status in {"ok", "empty"} else previous.get("newsUpdatedAt")
    unchanged = all(previous.get(key) == value for key, value in data.items())
    data["updatedAt"] = previous.get("updatedAt") if unchanged and previous.get("updatedAt") else stamp
    write_atomically(data)
    print(f"Editorial feed updated: match={match_status}, results={len(results)}, news={len(news)} ({news_status}).")


if __name__ == "__main__":
    main()

