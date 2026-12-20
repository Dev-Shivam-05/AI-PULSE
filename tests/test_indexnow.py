import importlib.util
from pathlib import Path

_spec = importlib.util.spec_from_file_location(
    "indexnow", Path(__file__).resolve().parent.parent / "scripts" / "indexnow.py")
ix = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(ix)

KEY = "0123456789abcdef0123456789abcdef"
BASE = "https://example.github.io/AI-PULSE/"


def test_find_key_needs_matching_body(tmp_path):
    (tmp_path / f"{KEY}.txt").write_text("wrong")
    assert ix.find_key(tmp_path) == ""
    (tmp_path / f"{KEY}.txt").write_text(KEY + "\n")
    assert ix.find_key(tmp_path) == KEY


def test_payload_host_location_and_filter():
    urls = [BASE, BASE + "tools/a.html", "https://other.test/x"]
    p = ix.build_payload(KEY, urls)
    assert p["host"] == "example.github.io"
    assert p["keyLocation"] == BASE + KEY + ".txt"
    assert p["urlList"] == urls[:2]


def test_payload_none_without_key_or_urls():
    assert ix.build_payload("", [BASE]) is None
    assert ix.build_payload(KEY, []) is None


def test_sitemap_urls():
    assert ix.sitemap_urls("<urlset><url><loc>a</loc></url><url><loc>b</loc></url></urlset>") == ["a", "b"]
