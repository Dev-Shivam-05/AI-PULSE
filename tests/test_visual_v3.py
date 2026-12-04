"""v3-CL.3 visual engine prototype: pure parts (no ffmpeg, no TTS, no network)."""
import pytest

from factverse.visual_v3 import camera as cam
from factverse.visual_v3 import kinetic as kin
from factverse.visual_v3 import sound as snd
from factverse.visual_v3 import timeline as tl
from factverse.visual_v3 import proto


def test_push_and_pull_stay_inside_the_spec_zoom_band():
    for kind in ("push", "pull", "pan_left", "pan_right"):
        for t in (0, 0.25, 0.5, 1):
            z, dx = cam.camera_at(kind, t)
            assert cam.ZOOM_A - 1e-9 <= z <= cam.ZOOM_B + 1e-9
            assert abs(dx) <= cam.PAN_FRAC / 2 + 1e-9
    assert cam.camera_at("push", 0)[0] == pytest.approx(1.03)
    assert cam.camera_at("push", 1)[0] == pytest.approx(1.09)
    assert cam.camera_at("pull", 0)[0] == pytest.approx(1.09)


def test_smoothstep_eases_and_clamps():
    assert cam.smoothstep(-1) == 0 and cam.smoothstep(2) == 1
    assert cam.smoothstep(0.1) < 0.1 and cam.smoothstep(0.5) == pytest.approx(0.5)


def test_frame_never_samples_outside_the_plate():
    from PIL import Image
    plate = Image.new("RGB", (cam.W, cam.H), (200, 0, 0))
    for kind in ("push", "pan_left", "pan_right"):
        for crop in proto.CROPS:
            f = cam.frame_of(plate, kind, 1.0, w=192, h=108, crop=crop)
            px = f.getpixel((0, 0)), f.getpixel((191, 107))
            assert all(p[0] > 150 for p in px), (kind, crop, px)   # no black border


def test_timeline_reveals_every_2_to_3_s():
    times = tl.reveal_times(3, 12)
    gaps = [b - a for a, b in zip(times, times[1:])]
    assert all(2.0 <= g <= 3.0 for g in gaps)
    assert tl.reveal_times(0, 12) == []
    assert times[-1] < 12


def test_timeline_camera_tracks_but_keeps_every_event_in_frame():
    times, xs = [1, 3, 5], [0, 560, 1120]
    assert tl.camera_x(0.5, times, xs) == 0
    assert tl.camera_x(4.5, times, xs) == 280          # midpoint of first and newest
    assert tl.camera_x(9, times, xs) == 560
    for n in range(2, 6):                               # all events fit in 78 % of the width
        assert tl.gap_for(n) * (n - 1) <= cam.W * 0.78 + 1e-9


def test_long_illustration_shot_is_split_with_a_new_crop_and_move():
    shots = proto.shot_plan([{"shots": [{"visual_type": "illustration", "image_ref": "A",
                                         "seconds": 9, "camera": "push", "key_text": "K"}]}], [14.0])
    assert [s["dur"] for s in shots] == [7.0, 7.0]
    assert shots[0]["crop"] != shots[1]["crop"] and shots[1]["camera"] == "pan_right"
    assert shots[1]["key_text"] is None


def test_wrap_fit_measures_every_line():
    from PIL import Image, ImageDraw
    path = kin.first_font(kin.SERIF_CANDIDATES)
    size, lines = kin.wrap_fit("Caesar's fire; extent of damage disputed", path, 40, 30, 480, 2)
    d = ImageDraw.Draw(Image.new("L", (8, 8)))
    assert 30 <= size <= 40 and 1 <= len(lines) <= 2
    assert all(d.textlength(l, font=kin.font(path, size)) <= 480 for l in lines)


def test_key_schedule_drops_lines_closer_than_the_gap():
    shots = [{"dur": 5, "key_text": "one"}, {"dur": 5, "key_text": "two"},
             {"dur": 25, "key_text": None}, {"dur": 5, "key_text": "three"}]
    assert [t for _, t in kin.key_schedule(shots, 20)] == ["one", "three"]
    assert kin.key_alpha(-0.1) == 0 and kin.key_alpha(1.5) == 1 and kin.key_alpha(99) == 0


def test_cue_kind_maps_notes_and_leaves_ambience_to_the_bed():
    assert snd.cue_kind("Papyrus rustle") == "rustle"
    assert snd.cue_kind("Three soft ticks") == "tick"
    assert snd.cue_kind("Low ambient swell") == "swell"
    assert snd.cue_kind("Distant harbour ambience") is None
    assert snd.cue_kind(None) is None


def test_mix_never_lets_amix_halve_the_voice():
    a = snd.mix_args("v.wav", "b.wav", "f.wav", "m.wav")
    fc = a[a.index("-filter_complex") + 1]
    assert "normalize=0" in fc
    assert "loudnorm=I=-16.0" in fc and "loudnorm=I=-30.0" in fc and "loudnorm=I=-14.0:TP=-1.5" in fc


def test_place_puts_cues_at_their_second():
    import numpy as np
    out = snd.place([(1.0, "tick")], 2.0)
    assert len(out) == 2 * snd.SR
    assert np.abs(out[: snd.SR - 10]).max() == 0 and np.abs(out[snd.SR: snd.SR + 2000]).max() > 0


def test_shot_plan_splits_scene_time_and_rotates_crops():
    scenes = [{"shots": [{"visual_type": "illustration", "image_ref": "A", "seconds": 6},
                         {"visual_type": "illustration", "image_ref": "A", "seconds": 3}]},
              {"shots": [{"visual_type": "event_timeline", "seconds": 12}]}]
    shots = proto.shot_plan(scenes, [9.0, 12.0])
    assert [s["dur"] for s in shots] == [6.0, 3.0, 12.0]
    assert shots[0]["crop"] != shots[1]["crop"]
    r = proto.frame_ranges(shots)
    assert r[0][0] == 0 and r[-1][1] == 21 * cam.FPS
    assert all(a[1] == b[0] for a, b in zip(r, r[1:]))


def test_encode_args_swap_to_nvenc_only_when_asked():
    assert "h264_nvenc" in proto.encode_args("o.mp4", "nvenc")
    assert "libx264" in proto.encode_args("o.mp4", "")


def test_srt_has_one_cue_per_scene():
    s = proto.srt([{"narration": "One."}, {"narration": "Two."}], [2.0, 3.5])
    assert s.count("-->") == 2 and "00:00:02,000 --> 00:00:05,150" in s


def test_master_second_pass_uses_the_measurement_and_a_limiter():
    err = 'x\n{\n "input_i" : "-15.10",\n "input_tp" : "-1.30",\n "input_lra" : "2.50",\n' \
          ' "input_thresh" : "-25.4",\n "target_offset" : "0.4"\n}\n'
    m = snd.parse_loudnorm(err)
    assert m["input_i"] == "-15.10"
    a = snd.master_pass2_args("a.wav", "b.wav", m)
    f = a[a.index("-af") + 1]
    assert "linear=true" in f and "measured_I=-15.10" in f and "alimiter" in f
    assert snd.parse_loudnorm("no json") is None
