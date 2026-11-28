"""Translate short editorial headlines using DeepL API Free or MyMemory.

This module deliberately never sends requests to DeepL's paid API endpoint.
"""

from __future__ import annotations

import html
import json
import os
import re
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

DEEPL_FREE_ENDPOINT = "https://api-free.deepl.com/v2/translate"
MYMEMORY_ENDPOINT = "https://api.mymemory.translated.net/get"
USER_AGENT = "RealTalkMadridFeed/1.0"


def _clean_translation(value: object, source: str) -> str:
    if not isinstance(value, str):
        return ""
    result = re.sub(r"\s+", " ", html.unescape(value)).strip()
    if not result or result.casefold() == source.strip().casefold():
        return ""
    return result


def _deepl_translate(texts: list[str], auth_key: str) -> list[str] | None:
    # DeepL API Free keys end in :fx. Never fall through to api.deepl.com.
    if not auth_key.strip().endswith(":fx"):
        return None
    body = urlencode([("text", text) for text in texts] + [("target_lang", "EN")]).encode()
    request = Request(
        DEEPL_FREE_ENDPOINT,
        data=body,
        headers={"Authorization": f"DeepL-Auth-Key {auth_key.strip()}", "Content-Type": "application/x-www-form-urlencoded", "User-Agent": USER_AGENT},
        method="POST",
    )
    try:
        with urlopen(request, timeout=20) as response:
            payload = json.loads(response.read().decode("utf-8"))
        translations = payload.get("translations", [])
        results = [_clean_translation(item.get("text"), source) for item, source in zip(translations, texts)]
        return results if len(results) == len(texts) and all(results) else None
    except HTTPError as error:
        print(f"DeepL API Free unavailable (HTTP {error.code}); trying free translation fallback.")
    except (URLError, TimeoutError, OSError, ValueError, json.JSONDecodeError) as error:
        print(f"DeepL API Free unavailable ({type(error).__name__}); trying free translation fallback.")
    return None


def _mymemory_translate(text: str) -> str:
    if len(text.encode("utf-8")) > 500:
        return ""
    query = urlencode({"q": text, "langpair": "es|en", "mt": "1"})
    request = Request(f"{MYMEMORY_ENDPOINT}?{query}", headers={"User-Agent": USER_AGENT})
    try:
        with urlopen(request, timeout=20) as response:
            payload = json.loads(response.read().decode("utf-8"))
        if payload.get("responseStatus") != 200:
            return ""
        return _clean_translation(payload.get("responseData", {}).get("translatedText"), text)
    except HTTPError as error:
        print(f"MyMemory translation unavailable (HTTP {error.code}).")
    except (URLError, TimeoutError, OSError, ValueError, json.JSONDecodeError) as error:
        print(f"MyMemory translation unavailable ({type(error).__name__}).")
    return ""


def translate_texts_with_status(texts: list[str], auth_key: str = "") -> tuple[list[str], bool]:
    if not texts:
        return [], True
    key = (auth_key or os.environ.get("DEEPL_AUTH_KEY", "")).strip()
    deep_l_results = _deepl_translate(texts, key) if key else None
    if deep_l_results is not None:
        return deep_l_results, True

    results = []
    for source in texts:
        translated = _mymemory_translate(source)
        results.append(translated or source)
    return results, all(result != source for result, source in zip(results, texts))


def translate_texts(texts: list[str], auth_key: str = "") -> list[str]:
    return translate_texts_with_status(texts, auth_key)[0]
