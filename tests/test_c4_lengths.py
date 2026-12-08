"""growth C4, action 5 (`shorts_length`): a cut Short runs 20-50 s (25-40 preferred) and stops
on a full sentence. Without the key the cut is the fixed 35 s one, command for command."""
import pytest

from factverse import shorts as sh

RULE = (20.0, 25.0, 40.0, 50.0)
ON = '{"min": 20, "max": 50, "prefer": [25, 40]}'


def _len_script(scenes):
    return {"format": "evergreen", "title": "t", "scenes": [{"narration": n} for n in scenes]}


def _len_words(script, per_word=1.0, gap=0.5):
    """One word per second, no punctuation (as the aligner returns them), `gap` after a sentence."""
    out, t = [], 0.0
    for scene in script["scenes"]:
        for w in scene["narration"].split():
            out.append((t, t + per_word, w.strip(".,!?\"'")))
            t += per_word + (gap if w[-1] in ".!?" else 0.0)
    return out


def _len_sentence(i, n=8):
    return " ".join(f"s{i}w{k}" for k in range(n - 1)) + f" s{i}end."


# 12 sentences of 8 words: sentence k ends at 8.5 * k - 0.5 s; each scene is 2 sentences (17 s)
SCRIPT = _len_script([f"{_len_sentence(i)} {_len_sentence(i + 1).capitalize()}" for i in range(0, 12, 2)])
WORDS = _len_words(SCRIPT)
STARTS = [17.0 * i for i in range(6)]


def test_len_rule_reads_the_config_shape_and_rejects_the_rest(monkeypatch):
    monkeypatch.delenv("SHORTS_LENGTH", raising=False)
    monkeypatch.setattr(sh.fv, "CONFIG", {})
    assert sh.length_rule() is None
    monkeypatch.setattr(sh.fv, "CONFIG", {"shorts_length": {"min": 20, "max": 50, "prefer": [25, 40]}})
    assert sh.length_rule() == RULE
    for bad in ("off", "0", '{"min": 50, "max": 20, "prefer": [25, 40]}', '{"min": 20}'):
        monkeypatch.setenv("SHORTS_LENGTH", bad)
        assert sh.length_rule() is None


def test_len_sentence_ends_are_the_script_sentences_not_abbreviations():
    script = _len_script(["The U.S. Navy built it. Dr. Lee agreed, e.g. in 1936! Why? Nobody knows."])
    words = _len_words(script)
    last = {w: e for _, e, w in words}
    assert sh.sentence_ends(script, words) == [last["it"], last["1936"], last["Why"], last["knows"]]


def test_len_a_sentence_whose_last_word_was_not_heard_is_left_out():
    words = [(s, e, "zzz extra" if w == "s0end" else w) for s, e, w in WORDS]
    words = words[:7] + [(words[7][0], words[7][1] - 0.5, "three"), (words[7][1] - 0.5, words[7][1], "four")] + words[8:]
    assert sh.sentence_ends(SCRIPT, words)[0] == pytest.approx(16.5)


def test_len_cut_prefers_the_middle_of_25_to_40_and_ends_after_the_last_word():
    ends = sh.sentence_ends(SCRIPT, WORDS)
    length = sh.cut_length(0.0, WORDS, ends, 102.0, RULE)
    assert length == pytest.approx(33.5 + sh.END_TAIL_S)          # not 25.0, not 42.0
    assert not [w for w in WORDS if 33.5 <= w[0] < length]        # no word of the next sentence


def test_len_cut_counts_published_seconds_and_gives_up_outside_the_window():
    ends = [49.5]
    assert sh.cut_length(0.0, [(49.0, 49.5, "a")], ends, 90.0, RULE, speed=1.0) == pytest.approx(49.8)
    assert sh.cut_length(0.0, [(49.0, 49.5, "a")], ends, 90.0, RULE, speed=0.98) is None   # 50.8 s
    assert sh.cut_length(40.0, [(49.0, 49.5, "a")], ends, 90.0, RULE) is None              # 9.8 s


def test_len_next_word_without_a_pause_is_never_included():
    words = [(29.0, 30.0, "end"), (30.0, 30.4, "next")]
    assert 30.0 - 0.01 < sh.cut_length(0.0, words, [30.0], 90.0, RULE) < 30.0


def test_len_a_scene_near_the_end_starts_earlier_without_overlapping():
    ends = sh.sentence_ends(SCRIPT, WORDS)
    start, length = sh.sentence_window(6, STARTS[5], STARTS, WORDS, ends, 102.0, RULE, 1.0, [])
    assert start in STARTS[:5] and length >= 20
    assert sh.sentence_window(6, STARTS[5], STARTS, WORDS, ends, 102.0, RULE, 1.0, [(0.0, 102.0)]) is None


def _len_run(monkeypatch, tmp_path, scene_num=3):
    """The ffmpeg cut command of the first Short, with ffmpeg stubbed out."""
    cmds = []
    for name in ("TEMP", "SHORTS", "LOGS"):
        monkeypatch.setattr(sh.fv, name, tmp_path)
    monkeypatch.setenv("STORYBOARD_SHORTS", "0")
    monkeypatch.setenv("SHORTS_NAME_SUBJECT", "0")
    monkeypatch.setattr(sh.eng, "dur", lambda p: 102.0)
    monkeypatch.setattr(sh.eng, "find_best_moments",
                        lambda s: [{"scene_num": scene_num, "hook_text": "a hook"}])
    monkeypatch.setattr(sh, "_ensure_font", lambda: tmp_path)
    monkeypatch.setattr(sh.subprocess, "run", lambda cmd, **k: cmds.append([str(c) for c in cmd])
                        or type("R", (), {"returncode": 1, "stderr": ""})())
    sh.make_shorts("content.mp4", SCRIPT, WORDS, scene_starts=STARTS, max_count=1)
    return cmds[0]


def _len_arg(cmd, flag):
    return float(cmd[cmd.index(flag) + 1])


def test_len_command_is_the_old_one_when_the_switch_is_off(monkeypatch, tmp_path):
    monkeypatch.setenv("SHORTS_LENGTH", "off")
    cmd = _len_run(monkeypatch, tmp_path)
    assert cmd[cmd.index("-ss") + 1] == "34.0" and cmd[cmd.index("-t") + 1] == "35"
    assert "enable='gt(t,30)'" in " ".join(cmd)


def test_len_command_changes_only_the_length_when_on(monkeypatch, tmp_path):
    monkeypatch.setenv("SHORTS_LENGTH", "off")
    off = _len_run(monkeypatch, tmp_path)
    monkeypatch.setenv("SHORTS_LENGTH", ON)
    on = _len_run(monkeypatch, tmp_path)
    assert _len_arg(on, "-ss") == _len_arg(off, "-ss") == 34.0
    length = _len_arg(on, "-t")
    assert 34.0 + length == pytest.approx(67.5 + sh.END_TAIL_S)   # a sentence end, 33.8 s long
    old_t, new_t = off[off.index("-t") + 1], on[on.index("-t") + 1]
    same = " ".join(on).replace(f"-t {new_t}", f"-t {old_t}").replace(f"gt(t,{length - 5})", "gt(t,30)")
    assert same == " ".join(off)
