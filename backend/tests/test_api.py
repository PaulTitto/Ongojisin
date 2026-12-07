import os
import tempfile

os.environ["DATA_DIR"] = tempfile.mkdtemp()
os.environ["ANALYZER_PROVIDER"] = "mock"
os.environ["ENABLED_SOURCES"] = "dummy"

from fastapi.testclient import TestClient  # noqa: E402

from app.analyzer import _mock_one  # noqa: E402
from app.main import app  # noqa: E402


def test_mock_analyzer_nuance():
    neg = _mock_one("Kecewa banget, aplikasinya lemot dan error #bug")
    assert neg.sentiment == "negative"
    assert "kecewa" in neg.emotions and "frustrasi" in neg.emotions
    assert neg.topics == ["bug"]
    assert _mock_one("Mantap, suka banget").sentiment == "positive"
    assert _mock_one("Baru coba hari ini").sentiment == "neutral"


def test_full_flow():
    with TestClient(app) as c:
        assert c.get("/api/health").json()["status"] == "ok"

        r = c.post("/api/collect", json={})
        assert r.status_code == 200 and r.json()["added"] > 0

        posts = c.get("/api/posts").json()
        assert posts and {"sentiment", "emotions", "provider"} <= posts[0].keys()

        st = c.get("/api/stats?hours=1").json()
        assert st["total"] == len(posts) or st["total"] >= 1
        assert st["timeline"]

        alert = c.get("/api/alerts").json()
        assert alert["level"] in {"normal", "warning", "critical"}

        rep = c.post("/api/report?hours=1")
        assert rep.status_code == 200 and rep.json()["generated_by"] == "template"

        src = {s["name"]: s for s in c.get("/api/sources").json()}
        assert src["dummy"]["configured"] and not src["reddit"]["configured"]


def test_settings_mask_and_persist():
    with TestClient(app) as c:
        c.put("/api/settings", json={"youtube_api_key": "SECRET123", "keywords": ["a", "b"]})
        got = c.get("/api/settings").json()
        assert got["youtube_api_key"] == "********" and got["keywords"] == ["a", "b"]
        # sending the mask back must not overwrite the real secret
        c.put("/api/settings", json=got)
        from app.config import get_settings

        assert get_settings().youtube_api_key == "SECRET123"


def test_unconfigured_source_reports_error():
    with TestClient(app) as c:
        r = c.post("/api/collect", json={"sources": ["reddit"]}).json()
        assert r["added"] == 0 and "reddit" in r["errors"]
