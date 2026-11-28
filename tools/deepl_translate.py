"""Small server-side DeepL adapter shared by the static feed updaters."""
from __future__ import annotations

import json
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen


def translate_texts_with_status(texts: list[str], auth_key: str) -> tuple[list[str], bool]:
    """Translate a batch to English and report whether DeepL returned a full response."""
    originals = list(texts)
    key = auth_key.strip()
    if not key or not texts:
        return originals, False

    endpoint = "https://api-free.deepl.com/v2/translate" if key.endswith(":fx") else "https://api.deepl.com/v2/translate"
    body = urlencode([*(('text', text) for text in texts), ("target_lang", "EN")]).encode("utf-8")
    request = Request(endpoint, data=body, headers={
        "Authorization": f"DeepL-Auth-Key {key}",
        "Content-Type": "application/x-www-form-urlencoded",
        "Accept": "application/json",
        "User-Agent": "RealTalkMadridFeed/1.0",
    }, method="POST")
    try:
        with urlopen(request, timeout=25) as response:
            payload = json.loads(response.read().decode("utf-8"))
        if not isinstance(payload, dict) or not isinstance(payload.get("translations"), list):
            raise ValueError("invalid translation response")
        entries = payload["translations"]
        if any(not isinstance(item, dict) or not isinstance(item.get("text"), str) for item in entries):
            raise ValueError("invalid translation response")
        translated = [item["text"].strip() for item in entries]
        if len(translated) != len(texts) or any(not value for value in translated):
            raise ValueError("translation response incomplete")
        return translated, True
    except (HTTPError, URLError, TimeoutError, OSError, TypeError, AttributeError, ValueError, json.JSONDecodeError) as error:
        detail = f"HTTP {error.code}" if isinstance(error, HTTPError) else type(error).__name__
        print(f"English translation unavailable ({detail}); source text retained in feed.")
        return originals, False


def translate_texts(texts: list[str], auth_key: str) -> list[str]:
    """Translate a batch to English; return each original if the service is unavailable."""
    translated, _ = translate_texts_with_status(texts, auth_key)
    return translated
