# -*- coding: utf-8 -*-
"""
EPORNER provider for Cineo.

Uses EPORNER's public video search endpoint to find matching titles, then
resolves the selected public video page to an openly served MP4/HLS URL.
No login, paywall bypass, proxy, or DRM circumvention is implemented.
"""

import re
from urllib.parse import urlparse

import requests

from providers.base_provider import BaseProvider, make_source


API_SEARCH = "https://www.eporner.com/api/v2/video/search/"
SITE = "https://www.eporner.com"
TIMEOUT = 8
PROVIDER_ID = "eporner"


def _base36(number):
    alphabet = "0123456789abcdefghijklmnopqrstuvwxyz"
    if number == 0:
        return "0"
    out = ""
    while number:
        number, remainder = divmod(number, 36)
        out = alphabet[remainder] + out
    return out


def _api_hash(raw_hash):
    # EPORNER's player API expects each 8-hex-character block encoded base36.
    if not re.fullmatch(r"[0-9a-fA-F]{32}", raw_hash or ""):
        raise ValueError("Nieprawidłowy identyfikator strony wideo.")
    return "".join(
        _base36(int(raw_hash[i:i + 8], 16))
        for i in range(0, 32, 8)
    )


def _video_id(page_url):
    parsed = urlparse(page_url)
    if parsed.scheme != "https" or parsed.hostname not in (
        "www.eporner.com", "eporner.com"
    ):
        raise ValueError("Nieobsługiwany adres wideo.")
    match = re.search(
        r"/(?:hd-porn/|embed/)([A-Za-z0-9]+)|/video-([A-Za-z0-9]+)",
        parsed.path
    )
    if not match:
        raise ValueError("Nie udało się odczytać ID filmu.")
    return match.group(1) or match.group(2)


class Provider(BaseProvider):
    NAME = "EPORNER"

    def search(self, tmdb_id, imdb_id, title, original_title, year,
               media_type, season=None, episode=None):
        # EPORNER is a video catalogue, not a TV-series episode provider.
        if media_type == "tv" and season is not None:
            return []

        query = (title or original_title or "").strip()
        if not query:
            return []

        try:
            response = requests.get(
                API_SEARCH,
                params={
                    "query": query,
                    "per_page": 8,
                    "page": 1,
                    "thumbsize": "big",
                    "order": "top-weekly",
                    "gay": 1,
                    "lq": 0,
                    "format": "json",
                },
                headers={"User-Agent": "Cineo-EPORNER-provider/1.0"},
                timeout=TIMEOUT,
            )
            response.raise_for_status()
            payload = response.json()
        except Exception:
            return []

        videos = payload.get("videos", [])
        results = []

        for video in videos[:5]:
            page_url = video.get("url") or video.get("link")
            if not isinstance(page_url, str) or not page_url.startswith(
                "https://www.eporner.com/"
            ):
                continue

            video_title = (video.get("title") or "EPORNER").strip()
            duration = video.get("length") or ""
            label = video_title
            if duration:
                label += " (" + str(duration) + ")"

            results.append(make_source(
                title=label,
                url=page_url,
                quality="Auto",
                language="Original",
                host="eporner.com",
                provider=PROVIDER_ID,
                headers={"Referer": SITE + "/"},
                needs_resolve=True,
                resolve_data={"page_url": page_url},
            ))

        return results

    def resolve(self, source):
        data = source.get("resolve_data") or {}
        page_url = data.get("page_url") or source.get("url")
        video_id = _video_id(page_url)

        headers = {
            "User-Agent": "Mozilla/5.0 (Linux; Android 13) AppleWebKit/537.36 "
                          "(KHTML, like Gecko) Chrome/120.0 Mobile Safari/537.36",
            "Referer": page_url,
        }

        page = requests.get(page_url, headers=headers, timeout=TIMEOUT)
        page.raise_for_status()

        hash_match = re.search(
            r"""hash\s*[:=]\s*["']([0-9a-fA-F]{32})""",
            page.text
        )
        if not hash_match:
            raise ValueError(
                "EPORNER nie udostępnił danych odtwarzania dla tego filmu."
            )

        xhr = requests.get(
            SITE + "/xhr/video/" + video_id,
            params={
                "hash": _api_hash(hash_match.group(1)),
                "device": "generic",
                "domain": "www.eporner.com",
                "fallback": "false",
            },
            headers={
                **headers,
                "X-Requested-With": "XMLHttpRequest",
                "Accept": "application/json",
            },
            timeout=TIMEOUT,
        )
        xhr.raise_for_status()
        video_data = xhr.json()

        if video_data.get("available") is False:
            raise ValueError(video_data.get("message") or "Film jest niedostępny.")

        sources = video_data.get("sources") or {}
        candidates = []

        # Prefer HLS where supplied; otherwise use the highest MP4 quality.
        for kind in ("hls", "mp4"):
            group = sources.get(kind) or {}
            if not isinstance(group, dict):
                continue
            for quality, item in group.items():
                if not isinstance(item, dict):
                    continue
                stream_url = item.get("src")
                if isinstance(stream_url, str) and stream_url.startswith("https://"):
                    candidates.append((kind, quality, stream_url))

        if not candidates:
            raise ValueError("Nie znaleziono publicznego strumienia MP4/HLS.")

        # Prefer HLS; for MP4 choose the largest numeric resolution label.
        hls = [item for item in candidates if item[0] == "hls"]
        if hls:
            chosen = hls[0]
        else:
            def resolution(item):
                match = re.search(r"(\d+)", str(item[1]))
                return int(match.group(1)) if match else 0
            chosen = sorted(candidates, key=resolution, reverse=True)[0]

        kind, quality, stream_url = chosen
        quality_match = re.search(r"(\d{3,4})p", str(quality), re.I)
        quality_label = quality_match.group(0) if quality_match else "Auto"

        resolved = dict(source)
        resolved.update({
            "url": stream_url,
            "quality": quality_label,
            "host": "eporner.com",
            "provider": PROVIDER_ID,
            "headers": {"Referer": page_url, "User-Agent": headers["User-Agent"]},
            "needs_resolve": False,
            "resolve_data": {},
        })
        return resolved
