# -*- coding: utf-8 -*-
"""EPORNER search provider for Cineo (TMDB-title based search).

This provider searches EPORNER API v2 using the title supplied by Cineo.
The API returns video-page/embed URLs, not guaranteed direct MP4/HLS streams.
Playback therefore depends on whether the Cineo player can handle the returned
embed URL; this must be tested on the target device.
"""
import requests

from providers.base_provider import BaseProvider, make_source

API_URL = "https://www.eporner.com/api/v2/video/search/"


class Provider(BaseProvider):
    NAME = "EPORNER"

    def search(self, tmdb_id, imdb_id, title, original_title, year, media_type,
               season=None, episode=None):
        # Prefer the localized title, then try the original title if no results.
        queries = []
        for candidate in (title, original_title):
            candidate = (candidate or "").strip()
            if candidate and candidate.lower() not in [q.lower() for q in queries]:
                queries.append(candidate)

        if not queries:
            return []

        for query in queries[:2]:
            try:
                response = requests.get(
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
                    headers={"User-Agent": "Cineo-EPORNER-Provider/1.0"},
                    timeout=8,
                )
                response.raise_for_status()
                payload = response.json()
            except Exception:
                continue

            videos = payload.get("videos", []) if isinstance(payload, dict) else []
            results = []
            for video in videos:
                if not isinstance(video, dict):
                    continue

                video_title = (video.get("title") or "").strip()
                embed_url = (video.get("embed_url") or video.get("embed") or "").strip()
                page_url = (video.get("url") or "").strip()
                video_url = embed_url or page_url
                if not video_title or not video_url:
                    continue

                # Cineo's source contract expects a URL. EPORNER's public search
                # API supplies an embed/page URL, not a confirmed direct stream.
                results.append(make_source(
                    title=video_title,
                    url=video_url,
                    quality="",
                    language="",
                    host="eporner.com",
                    provider="eporner",
                    headers={"Referer": "https://www.eporner.com/"},
                ))

            if results:
                return results

        return []
