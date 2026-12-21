# -*- coding: utf-8 -*-
"""EPORNER provider for Cineo.

Cineo calls this provider for a title selected from its TMDb catalogue.
This provider searches EPORNER using that title; it does not add a standalone
EPORNER catalogue or a new search screen to Cineo.
"""

import re
import requests

from providers.base_provider import BaseProvider, make_source


API_URL = "https://www.eporner.com/api/v2/video/search/"
SITE_URL = "https://www.eporner.com/"
TIMEOUT = 7


def _clean(value):
    if not value:
        return ""
    value = str(value).strip()
    value = re.sub(r"\s+", " ", value)
    return value


def _video_list(payload):
    """Accept the documented API shape and common wrapper variants."""
    if isinstance(payload, list):
        return payload
    if not isinstance(payload, dict):
        return []

    for key in ("videos", "data", "results"):
        value = payload.get(key)
        if isinstance(value, list):
            return value
        if isinstance(value, dict):
            nested = value.get("videos") or value.get("results")
            if isinstance(nested, list):
                return nested
    return []


class Provider(BaseProvider):
    NAME = "EPORNER"

    def search(self, tmdb_id, imdb_id, title, original_title, year,
               media_type, season=None, episode=None):
        # Cineo's provider contract supplies a TMDb title. Search both localized
        # and original titles, but avoid duplicate requests.
        queries = []
        for candidate in (title, original_title):
            candidate = _clean(candidate)
            if candidate and candidate.lower() not in [q.lower() for q in queries]:
                queries.append(candidate)

        if not queries:
            return []

        session = requests.Session()
        session.headers.update({
            "User-Agent": "Mozilla/5.0 (Linux; Android 10) AppleWebKit/537.36 "
                          "(KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
            "Accept": "application/json,text/plain,*/*",
            "Referer": SITE_URL,
        })

        sources = []
        seen = set()

        for query in queries:
            try:
                response = session.get(
                    API_URL,
                    params={
                        "query": query,
                        "per_page": 20,
                        "page": 1,
                        "thumbsize": "big",
                        "order": "most-popular",
                        "gay": 0,
                        "lq": 1,
                        "format": "json",
                    },
                    timeout=TIMEOUT,
                )
                response.raise_for_status()
                payload = response.json()
            except Exception:
                continue

            for video in _video_list(payload):
                if not isinstance(video, dict):
                    continue

                video_title = _clean(video.get("title"))
                video_id = _clean(video.get("id"))
                page_url = _clean(video.get("url") or video.get("link"))
                embed_url = _clean(
                    video.get("embed_url") or video.get("embed") or video.get("video")
                )

                # The API documents embed_url and the page URL. Neither is
                # assumed to be a direct MP4/HLS stream.
                source_url = embed_url or page_url
                if not source_url or source_url in seen:
                    continue
                if not source_url.startswith("https://"):
                    continue

                seen.add(source_url)
                duration = _clean(video.get("length"))
                if not duration and video.get("length_sec") is not None:
                    try:
                        seconds = int(video.get("length_sec"))
                        duration = "%d:%02d" % (seconds // 60, seconds % 60)
                    except Exception:
                        duration = ""

                label = video_title or ("EPORNER video " + video_id if video_id else "EPORNER")
                if duration:
                    label += " [" + duration + "]"

                try:
                    sources.append(make_source(
                        title=label,
                        url=source_url,
                        quality="",
                        language="",
                        host="eporner.com",
                        provider="eporner",
                        headers={"Referer": SITE_URL},
                    ))
                except Exception:
                    # A malformed individual result should not break the
                    # remaining results.
                    continue

            if sources:
                break

        return sources
