"""scripts/rename_texts.py: only the name changes, and a wrong read-back stops the run. No network."""
import copy
import importlib.util
import json
from pathlib import Path

import pytest

_spec = importlib.util.spec_from_file_location(
    "rename_texts", Path(__file__).resolve().parent.parent / "scripts" / "rename_texts.py")
rt = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(rt)


@pytest.fixture(autouse=True)
def _not_in_actions(monkeypatch):
    """The suite itself runs in Actions; the tests that mean it switch it on."""
    monkeypatch.delenv("GITHUB_ACTIONS", raising=False)


SITE = "https://dev-shivam-05.github.io/AI-PULSE/tools/a.pdf"


def _rename_video(vid, desc="Subscribe to AI Pulse.", tags=("ai news", "ai pulse"), **status):
    return {"kind": "youtube#video", "id": vid,
            "snippet": {"title": f"Title {vid}", "description": desc, "tags": list(tags),
                        "categoryId": "28", "defaultLanguage": "en", "defaultAudioLanguage": "en",
                        "thumbnails": {"high": {}}},
            "localizations": {"en": {"title": f"Title {vid}", "description": desc}},
            "status": {"privacyStatus": "public", "license": "youtube", **status}}


class _RenameHttpError(Exception):
    def __init__(self, status):
        self.resp = type("R", (), {"status": status})()


class _RenameClient:
    """A channel in memory. `spoil(item)` damages what an update stores."""

    def __init__(self, videos, playlists=(), spoil=None, error=None):
        self.store = {v["id"]: copy.deepcopy(v) for v in [*videos, *playlists]}
        self.videos, self.playlists = list(videos), list(playlists)
        self.units, self.sent, self.spoil, self.error = 0, [], spoil, error

    def everything(self):
        return ({"snippet": {"title": "ToolDojo"}}, copy.deepcopy(self.playlists),
                copy.deepcopy(self.videos))

    def read(self, kind, item_id):
        self.units += 1
        return copy.deepcopy(self.store[item_id])

    def update(self, kind, body, parts):
        self.units += 50
        if self.error:
            raise _RenameHttpError(self.error)
        self.sent.append((kind, body, parts))
        it = self.store[body["id"]]
        it["snippet"] = {"thumbnails": it["snippet"].get("thumbnails"), **body["snippet"]}
        if "en" in (it.get("localizations") or {}):
            it["localizations"]["en"] = {k: body["snippet"][k] for k in ("title", "description")}
        if self.spoil:
            self.spoil(it)


def _rename_run(client, tmp_path, *args):
    out = tmp_path / "r.json"
    code = rt.main(["--out", str(out), *args], client=client)
    return code, json.loads(out.read_text(encoding="utf-8"))


@pytest.mark.parametrize("old,new", [
    ("Subscribe to AI Pulse", "Subscribe to Tool Dojo"),
    ("Welcome to AI Pulse's AI Roundup!", "Welcome to Tool Dojo's AI Roundup!"),
    ("AI PULSE | #AIPulse @aipulse", "TOOL DOJO | #ToolDojo @tooldojo"),
    (f"Sheet: {SITE}\nBy AI Pulse", f"Sheet: {SITE}\nBy Tool Dojo"),
    ("dev-shivam-05.github.io/AI-PULSE/", "dev-shivam-05.github.io/AI-PULSE/"),
    ("The AI pulse of the market", "The AI pulse of the market"),
    ("an ai pulse check", "an ai pulse check"),
    ("AI Pulses are not a name", "AI Pulses are not a name"),
    ("", ""),
])
def test_only_the_name_changes(old, new):
    assert rt.new_text(old) == new


def test_tags_swap_in_place_without_a_duplicate_or_an_overflow():
    assert rt.new_tags(["a", "ai pulse", "AI Pulse", "b"]) == ["a", "tool dojo", "b"]
    assert rt.new_tags(["tool dojo", "ai pulse"]) == ["tool dojo"]
    full = ["x" * 96 for _ in range(5)] + ["ai pulse"]
    full[0] = "x" * (96 + 500 - rt.tags_len(full))
    assert rt.tags_len(full) == 500 and rt.new_tags(full) == full


def test_a_dry_run_sends_nothing(tmp_path):
    c = _RenameClient([_rename_video("v1")])
    code, r = _rename_run(c, tmp_path)
    assert code == 0 and not c.sent and r["to_change"] == 1


def test_apply_sends_the_whole_snippet_and_no_status(tmp_path):
    c = _RenameClient([_rename_video("v1", privacyStatus="private", publishAt="2027-01-02T16:45:00Z"),
                       _rename_video("v2", desc=SITE, tags=["x"])])
    code, r = _rename_run(c, tmp_path, "--apply")
    (kind, body, parts), = c.sent                      # v2 holds only an address: untouched
    assert (code, kind, parts) == (0, "video", "snippet")
    assert set(body) == {"id", "snippet"} and set(body["snippet"]) == set(rt.KEEP)
    assert body["snippet"]["tags"] == ["ai news", "tool dojo"]
    assert r["changed"] == 1 and r["items"][0]["before"]["snippet"]["tags"][1] == "ai pulse"
    assert rt.main(["--out", str(tmp_path / "x"), "--apply"],
                   client=_RenameClient(list(c.store.values()))) == 0   # a second run finds nothing


def test_the_trial_is_a_video_then_the_visible_texts(tmp_path):
    pl = {"kind": "youtube#playlist", "id": "PL", "status": {"privacyStatus": "public"},
          "snippet": {"title": "News", "description": "News — AI Pulse"}}
    todo = rt.plan([pl], [_rename_video("tag", desc="x"), _rename_video("shown")])
    assert [t[1]["id"] for t in todo] == ["shown", "PL", "tag"]


def test_a_wrong_read_back_stops_before_the_second_item(tmp_path):
    def spoil(it):
        it["status"]["privacyStatus"] = "private"
    c = _RenameClient([_rename_video("v1"), _rename_video("v2")], spoil=spoil)
    todo = rt.plan([], c.videos)
    res = {"items": [], "changed": 0}
    assert rt.apply(c, todo, res, 4900, sleep=lambda s: None) is False
    assert len(c.sent) == 1 and res["items"][0]["differs"] == ["status.privacyStatus"]


@pytest.mark.parametrize("status", [401, 403, 429])
def test_a_refusal_ends_the_run(status):
    c = _RenameClient([_rename_video("v1"), _rename_video("v2")], error=status)
    res = {"items": [], "changed": 0}
    assert rt.apply(c, rt.plan([], c.videos), res, 4900, sleep=lambda s: None) is False
    assert len(res["items"]) == 1


def test_the_unit_limit_leaves_the_rest_for_the_next_run(tmp_path):
    c = _RenameClient([_rename_video(f"v{i}") for i in range(6)])
    code, r = _rename_run(c, tmp_path, "--apply", "--max-units", "160")
    assert code == 0 and c.units <= 160 and 0 < r["changed"] < 6


def test_a_text_edited_meanwhile_is_not_overwritten():
    c = _RenameClient([_rename_video("v1")])
    todo = rt.plan([], copy.deepcopy(c.videos))
    c.store["v1"]["snippet"]["description"] = "edited by hand, AI Pulse"
    res = {"items": [], "changed": 0}
    rt.apply(c, todo, res, 4900, sleep=lambda s: None)
    assert not c.sent and res["items"][0]["state"].startswith("SKIPPED")


def test_a_translation_is_sent_only_when_it_changes():
    v = _rename_video("v1")
    v["localizations"]["hi"] = {"title": "t", "description": "AI Pulse"}
    body, parts = rt.body_for(v, rt.new_item(v))
    assert parts == "snippet,localizations" and body["localizations"]["hi"]["description"] == "Tool Dojo"
    v["localizations"]["hi"]["description"] = SITE
    assert rt.body_for(v, rt.new_item(v))[1] == "snippet"


@pytest.mark.parametrize("args,error", [((), None), (("--apply",), None), (("--apply",), 403)])
def test_in_actions_an_item_that_is_not_public_is_only_counted(monkeypatch, tmp_path, capsys,
                                                               args, error):
    monkeypatch.setenv("GITHUB_ACTIONS", "true")
    hidden = [_rename_video("SECRETv1", desc="SECRET text AI Pulse, an ai pulse check",
                            privacyStatus="unlisted"),
              _rename_video("SECRETv2", desc=f"SECRET {SITE}", privacyStatus="private")]
    pl = {"kind": "youtube#playlist", "id": "SECRETpl", "status": {"privacyStatus": "private"},
          "snippet": {"title": "SECRET list", "description": "AI Pulse"}}
    c = _RenameClient([*hidden, _rename_video("shown")], [pl], error=error)
    code, r = _rename_run(c, tmp_path, *args)
    out = capsys.readouterr().out
    assert "SECRET" not in out and "SECRET" not in json.dumps(r)
    assert "3 items that are not public" in out and "shown" in out
    assert code == (1 if error else 0)
    assert len(c.sent) == (4 if args and not error else 0)      # they are still changed
    assert r["items_not_public"] == (1 if error else 3)
    monkeypatch.delenv("GITHUB_ACTIONS")                        # the full plan is for this PC only
    _, full = _rename_run(_RenameClient(hidden), tmp_path)
    assert [i["id"] for i in full["items"]] == ["SECRETv1", "SECRETv2"]


def test_a_video_without_audio_language_is_skipped_and_counted(tmp_path, capsys):
    bare = _rename_video("bare")
    del bare["snippet"]["defaultAudioLanguage"]
    c = _RenameClient([bare, _rename_video("v2")])
    code, r = _rename_run(c, tmp_path, "--apply")
    assert code == 0 and [b["id"] for _, b, _ in c.sent] == ["v2"]
    assert r["skipped_no_audio_language"] == 1
    assert "skipped: 1 videos without defaultAudioLanguage" in capsys.readouterr().out


def test_a_failed_listing_prints_no_ids(tmp_path, capsys):
    def boom():
        raise RuntimeError("HttpError when requesting https://x/videos?id=SECRETv1")
    c = _RenameClient([])
    c.everything = boom
    assert rt.main(["--out", str(tmp_path / "r.json")], client=c) == 1
    assert "SECRET" not in capsys.readouterr().out
