"""Sentiment + nuanced-emotion analysis with swappable providers.

mock            offline lexicon, for local dev / demos
foundry         LLM deployed in Azure AI Foundry (structured JSON output)
azure_language  Azure AI Language sentiment analysis (3-class, no emotions)

Any provider failure falls back to the mock analyzer so the pipeline keeps
running; the `provider` field on each result tells you what really answered.
"""
from __future__ import annotations

import asyncio
import json
import logging
import re
from typing import Literal

import httpx
from pydantic import BaseModel

from .config import AppSettings

log = logging.getLogger("ongojisin.analyzer")

EMOTIONS = ["senang", "optimis", "netral", "cemas", "frustrasi", "kecewa", "marah"]
Sentiment = Literal["positive", "negative", "neutral"]


class Analysis(BaseModel):
    sentiment: Sentiment
    score: float  # -1 (very negative) .. +1 (very positive)
    emotions: list[str] = []
    topics: list[str] = []
    provider: str = "mock"


# --------------------------------------------------------------------- mock
_LEXICON = {
    "senang": ["bagus", "mantap", "keren", "suka", "puas", "recommended", "love", "great", "good", "happy", "senang"],
    "optimis": ["semoga", "berharap", "optimis", "membaik", "maju", "hopefully", "improve", "promising"],
    "kecewa": ["kecewa", "mengecewakan", "disappointed", "buruk", "jelek", "bad", "worst", "zonk"],
    "frustrasi": ["lemot", "error", "rusak", "lambat", "susah", "ribet", "bug", "slow", "broken", "gagal", "frustrating"],
    "marah": ["marah", "kesal", "sampah", "penipu", "tipu", "angry", "hate", "scam", "benci"],
    "cemas": ["khawatir", "takut", "cemas", "bahaya", "worried", "afraid", "risk"],
}
_POSITIVE = {"senang", "optimis"}
_NEGATIVE = {"kecewa", "frustrasi", "marah", "cemas"}


def _mock_one(text: str, provider: str = "mock") -> Analysis:
    low = text.lower()
    hits: dict[str, int] = {}
    for emotion, words in _LEXICON.items():
        n = sum(1 for w in words if w in low)
        if n:
            hits[emotion] = n
    pos = sum(v for k, v in hits.items() if k in _POSITIVE)
    neg = sum(v for k, v in hits.items() if k in _NEGATIVE)
    total = pos + neg
    score = 0.0 if total == 0 else (pos - neg) / total
    sentiment: Sentiment = "positive" if score > 0.15 else "negative" if score < -0.15 else "neutral"
    emotions = [k for k, _ in sorted(hits.items(), key=lambda kv: -kv[1])][:3] or ["netral"]
    topics = list(dict.fromkeys(re.findall(r"#(\w+)", text)))[:3]
    return Analysis(sentiment=sentiment, score=round(score, 3), emotions=emotions, topics=topics, provider=provider)


# ------------------------------------------------------------------ foundry
_cred = None


async def _foundry_headers(s: AppSettings) -> dict:
    if s.foundry_api_key:
        return {"api-key": s.foundry_api_key}
    # Entra ID / managed identity (needs the `Cognitive Services OpenAI User` role)
    global _cred
    from azure.identity import DefaultAzureCredential

    if _cred is None:
        _cred = DefaultAzureCredential()
    token = await asyncio.to_thread(lambda: _cred.get_token("https://cognitiveservices.azure.com/.default").token)
    return {"Authorization": f"Bearer {token}"}


_SCHEMA = {
    "type": "json_schema",
    "json_schema": {
        "name": "sentiment_batch",
        "strict": True,
        "schema": {
            "type": "object",
            "additionalProperties": False,
            "required": ["results"],
            "properties": {
                "results": {
                    "type": "array",
                    "items": {
                        "type": "object",
                        "additionalProperties": False,
                        "required": ["index", "sentiment", "score", "emotions", "topics"],
                        "properties": {
                            "index": {"type": "integer"},
                            "sentiment": {"type": "string", "enum": ["positive", "negative", "neutral"]},
                            "score": {"type": "number"},
                            "emotions": {"type": "array", "items": {"type": "string", "enum": EMOTIONS}},
                            "topics": {"type": "array", "items": {"type": "string"}},
                        },
                    },
                }
            },
        },
    },
}

_SYSTEM = (
    "Kamu adalah analis sentimen media sosial untuk teks berbahasa Indonesia, Inggris, atau campuran "
    "(termasuk slang). Untuk setiap teks beri: sentiment (positive/negative/neutral), score (-1..1), "
    f"emotions (0-3 dari: {', '.join(EMOTIONS)}), dan topics (maks 3 kata kunci pendek). "
    "Perhatikan sarkasme. Balas hanya JSON sesuai skema; index = urutan teks input mulai dari 0."
)


async def _foundry(texts: list[str], s: AppSettings) -> list[Analysis]:
    if not s.foundry_endpoint:
        raise ValueError("Foundry endpoint belum diisi")
    url = f"{s.foundry_endpoint.rstrip('/')}/openai/v1/chat/completions"
    numbered = "\n".join(f"[{i}] {t[:600]}" for i, t in enumerate(texts))
    body = {
        "model": s.foundry_deployment,
        "messages": [{"role": "system", "content": _SYSTEM}, {"role": "user", "content": numbered}],
        "response_format": _SCHEMA,
    }
    async with httpx.AsyncClient(timeout=60) as client:
        r = await client.post(url, json=body, headers=await _foundry_headers(s))
        r.raise_for_status()
    content = r.json()["choices"][0]["message"]["content"]
    by_index = {item["index"]: item for item in json.loads(content)["results"]}
    out = []
    for i, text in enumerate(texts):
        item = by_index.get(i)
        if not item:
            out.append(_mock_one(text, "mock(fallback)"))
            continue
        out.append(
            Analysis(
                sentiment=item["sentiment"],
                score=max(-1.0, min(1.0, float(item["score"]))),
                emotions=item["emotions"] or ["netral"],
                topics=item["topics"],
                provider=f"foundry:{s.foundry_deployment}",
            )
        )
    return out


async def foundry_chat(system: str, user: str, s: AppSettings) -> str:
    """Free-text completion, used for summaries / recommendations."""
    url = f"{s.foundry_endpoint.rstrip('/')}/openai/v1/chat/completions"
    body = {
        "model": s.foundry_deployment,
        "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}],
    }
    async with httpx.AsyncClient(timeout=90) as client:
        r = await client.post(url, json=body, headers=await _foundry_headers(s))
        r.raise_for_status()
    return r.json()["choices"][0]["message"]["content"]


# ----------------------------------------------------------- azure language
async def _language(texts: list[str], s: AppSettings) -> list[Analysis]:
    if not (s.language_endpoint and s.language_key):
        raise ValueError("Azure AI Language endpoint/key belum diisi")
    url = f"{s.language_endpoint.rstrip('/')}/language/:analyze-text?api-version=2023-04-01"
    docs = [{"id": str(i), "language": "id", "text": t[:5000]} for i, t in enumerate(texts)]
    body = {"kind": "SentimentAnalysis", "parameters": {"modelVersion": "latest"}, "analysisInput": {"documents": docs}}
    async with httpx.AsyncClient(timeout=60) as client:
        r = await client.post(url, json=body, headers={"Ocp-Apim-Subscription-Key": s.language_key})
        r.raise_for_status()
    results = {int(d["id"]): d for d in r.json()["results"]["documents"]}
    out = []
    for i, text in enumerate(texts):
        d = results.get(i)
        if not d:
            out.append(_mock_one(text, "mock(fallback)"))
            continue
        c = d["confidenceScores"]
        sentiment = "neutral" if d["sentiment"] == "mixed" else d["sentiment"]
        out.append(
            Analysis(
                sentiment=sentiment,
                score=round(c["positive"] - c["negative"], 3),
                emotions=[],
                topics=[],
                provider="azure_language",
            )
        )
    return out


# -------------------------------------------------------------------- entry
async def analyze_batch(texts: list[str], s: AppSettings) -> list[Analysis]:
    if not texts:
        return []
    results: list[Analysis] = []
    for start in range(0, len(texts), 20):
        chunk = texts[start : start + 20]
        try:
            if s.analyzer_provider == "foundry":
                results += await _foundry(chunk, s)
            elif s.analyzer_provider == "azure_language":
                results += await _language(chunk, s)
            else:
                results += [_mock_one(t) for t in chunk]
        except Exception as exc:  # noqa: BLE001 - keep pipeline alive
            log.warning("analyzer %s failed (%s); falling back to mock", s.analyzer_provider, exc)
            results += [_mock_one(t, "mock(fallback)") for t in chunk]
    return results
