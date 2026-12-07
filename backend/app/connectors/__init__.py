"""Pluggable social media connectors.

Add a platform by subclassing Connector and registering it in REGISTRY.
Only official / terms-compliant APIs are used. Instagram and TikTok have no
open search API, so they are declared as unavailable slots.
"""
from __future__ import annotations

import random
from dataclasses import dataclass
from datetime import datetime, timezone

import httpx

from ..config import AppSettings


@dataclass
class RawPost:
    source: str
    external_id: str
    author: str
    text: str
    url: str
    created_at: str
    keyword: str


class Connector:
    name = ""
    label = ""
    note = ""

    def configured(self, s: AppSettings) -> bool:
        return True

    async def fetch(self, keyword: str, s: AppSettings, limit: int) -> list[RawPost]:
        raise NotImplementedError


def _iso_from_epoch(ts: float) -> str:
    return datetime.fromtimestamp(ts, tz=timezone.utc).isoformat()


# -------------------------------------------------------------------- dummy
_TEMPLATES = {
    "positive": [
        "Suka banget sama {k}, mantap dan responsif! #{k}",
        "{k} makin bagus, semoga terus membaik 👍",
        "Great experience with {k}, really happy with the update",
    ],
    "negative": [
        "Kecewa banget sama {k}, lemot dan sering error #{k}",
        "{k} mengecewakan, susah dipakai dan ribet. Kesal!",
        "Worst update ever, {k} is slow and broken",
        "Khawatir data saya nggak aman di {k}",
    ],
    "neutral": [
        "Baru coba {k} hari ini, belum bisa komentar banyak",
        "Ada yang tahu cara pakai {k}? #{k}",
        "{k} release notes are out",
    ],
}


class DummyConnector(Connector):
    name = "dummy"
    label = "Dummy (simulasi)"
    note = "Data acak untuk demo/testing. Tidak butuh kredensial."

    async def fetch(self, keyword, s, limit):
        # occasionally simulate a negative spike so crisis detection can be demoed
        spike = random.random() < 0.25
        weights = [0.1, 0.8, 0.1] if spike else [0.4, 0.3, 0.3]
        out = []
        for _ in range(min(limit, 12)):
            kind = random.choices(["positive", "negative", "neutral"], weights)[0]
            text = random.choice(_TEMPLATES[kind]).format(k=keyword)
            out.append(
                RawPost(
                    "dummy", f"d-{random.getrandbits(48):x}", f"user{random.randint(100, 999)}",
                    text, "", datetime.now(timezone.utc).isoformat(), keyword,
                )
            )
        return out


# ------------------------------------------------------------------- reddit
class RedditConnector(Connector):
    name = "reddit"
    label = "Reddit"
    note = "Buat 'script' app di reddit.com/prefs/apps (client id + secret)."

    def configured(self, s):
        return bool(s.reddit_client_id and s.reddit_client_secret)

    async def fetch(self, keyword, s, limit):
        ua = {"User-Agent": "ongojisin/0.1 (sentiment monitor)"}
        async with httpx.AsyncClient(timeout=30, headers=ua) as c:
            tok = await c.post(
                "https://www.reddit.com/api/v1/access_token",
                auth=(s.reddit_client_id, s.reddit_client_secret),
                data={"grant_type": "client_credentials"},
            )
            tok.raise_for_status()
            headers = {"Authorization": f"bearer {tok.json()['access_token']}"}
            r = await c.get(
                "https://oauth.reddit.com/search",
                params={"q": keyword, "sort": "new", "limit": min(limit, 100), "type": "link"},
                headers=headers,
            )
            r.raise_for_status()
        out = []
        for child in r.json()["data"]["children"]:
            d = child["data"]
            text = f"{d.get('title', '')}. {d.get('selftext', '')}".strip()[:1000]
            out.append(
                RawPost("reddit", d["id"], d.get("author", ""), text,
                        "https://reddit.com" + d.get("permalink", ""), _iso_from_epoch(d["created_utc"]), keyword)
            )
        return out


# ------------------------------------------------------------------ youtube
class YouTubeConnector(Connector):
    name = "youtube"
    label = "YouTube (komentar)"
    note = "Butuh YouTube Data API v3 key dari Google Cloud Console."

    def configured(self, s):
        return bool(s.youtube_api_key)

    async def fetch(self, keyword, s, limit):
        base = "https://www.googleapis.com/youtube/v3"
        out: list[RawPost] = []
        async with httpx.AsyncClient(timeout=30) as c:
            vids = await c.get(f"{base}/search", params={
                "part": "snippet", "q": keyword, "type": "video", "order": "date",
                "maxResults": 3, "key": s.youtube_api_key})
            vids.raise_for_status()
            for v in vids.json().get("items", []):
                vid = v["id"]["videoId"]
                cm = await c.get(f"{base}/commentThreads", params={
                    "part": "snippet", "videoId": vid, "maxResults": min(limit, 50),
                    "order": "time", "textFormat": "plainText", "key": s.youtube_api_key})
                if cm.status_code != 200:  # comments disabled etc.
                    continue
                for it in cm.json().get("items", []):
                    sn = it["snippet"]["topLevelComment"]["snippet"]
                    out.append(RawPost("youtube", it["id"], sn.get("authorDisplayName", ""),
                                       sn["textDisplay"][:1000], f"https://youtube.com/watch?v={vid}",
                                       sn["publishedAt"], keyword))
        return out[:limit]


# ------------------------------------------------------------------ bluesky
class BlueskyConnector(Connector):
    name = "bluesky"
    label = "Bluesky"
    note = "Pakai handle + App Password (Settings > Privacy and security di Bluesky)."

    def configured(self, s):
        return bool(s.bluesky_handle and s.bluesky_app_password)

    async def fetch(self, keyword, s, limit):
        async with httpx.AsyncClient(timeout=30) as c:
            ses = await c.post("https://bsky.social/xrpc/com.atproto.server.createSession",
                               json={"identifier": s.bluesky_handle, "password": s.bluesky_app_password})
            ses.raise_for_status()
            jwt = ses.json()["accessJwt"]
            r = await c.get("https://bsky.social/xrpc/app.bsky.feed.searchPosts",
                            params={"q": keyword, "sort": "latest", "limit": min(limit, 100)},
                            headers={"Authorization": f"Bearer {jwt}"})
            r.raise_for_status()
        out = []
        for p in r.json().get("posts", []):
            rkey = p["uri"].rsplit("/", 1)[-1]
            handle = p["author"]["handle"]
            out.append(RawPost("bluesky", p["uri"], handle, p["record"].get("text", "")[:1000],
                               f"https://bsky.app/profile/{handle}/post/{rkey}",
                               p["record"].get("createdAt", datetime.now(timezone.utc).isoformat()), keyword))
        return out


# ----------------------------------------------------------------------- X
class XConnector(Connector):
    name = "x"
    label = "X / Twitter"
    note = "Butuh X API v2 Bearer Token (akses berbayar)."

    def configured(self, s):
        return bool(s.x_bearer_token)

    async def fetch(self, keyword, s, limit):
        async with httpx.AsyncClient(timeout=30) as c:
            r = await c.get("https://api.twitter.com/2/tweets/search/recent",
                            params={"query": f"{keyword} -is:retweet", "max_results": max(10, min(limit, 100)),
                                    "tweet.fields": "created_at,author_id"},
                            headers={"Authorization": f"Bearer {s.x_bearer_token}"})
            r.raise_for_status()
        return [RawPost("x", t["id"], t.get("author_id", ""), t["text"][:1000],
                        f"https://x.com/i/status/{t['id']}", t.get("created_at", ""), keyword)
                for t in r.json().get("data", [])]


# ------------------------------------------------- unavailable platform slots
class UnavailableConnector(Connector):
    def __init__(self, name, label, note):
        self.name, self.label, self.note = name, label, note

    def configured(self, s):
        return False

    async def fetch(self, keyword, s, limit):
        raise RuntimeError(f"{self.label}: {self.note}")


REGISTRY: dict[str, Connector] = {
    c.name: c
    for c in [
        DummyConnector(), RedditConnector(), YouTubeConnector(), BlueskyConnector(), XConnector(),
        UnavailableConnector("instagram", "Instagram", "Tidak ada API pencarian publik; butuh Meta Graph API + akun bisnis."),
        UnavailableConnector("tiktok", "TikTok", "Butuh akses TikTok Research API (khusus akademisi/disetujui)."),
    ]
}
