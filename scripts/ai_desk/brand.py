"""Channel logos and banners (spec v3-CL.3, debate R2 Q6).

ChatGPT paints the ART only (one image per call, through the desk's make_image); every letter is
drawn here by code and MEASURED, so names are never misspelled by an image model.

    py -3 scripts/ai_desk/brand.py art  cl-history          # 2 images: mark + banner art
    py -3 scripts/ai_desk/brand.py compose cl-history       # logo_800.png, banner_2560x1440.png

Output: assets/channels/<id>/brand/
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parent.parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(REPO))

BANNER = (2560, 1440)
SAFE = (1546, 423)            # YouTube's all-device safe area, centred
TITLE_PX = (100, 120)         # debate R2 Q6
TAG_PX = (44, 52)
LOGO = 800                    # YouTube profile picture upload size
LOGO_FILL = 0.82              # mark size inside the circular avatar crop

BRAND = {
    "cl-space": {"mark": "A gold planet with a single blue orbital ring sweeping around it",
                 "banner": "A planetary horizon at the bottom edge, distant galaxies and faint thin scientific orbital lines across a deep midnight navy sky, calm and spacious, darkest in the centre band",
                 "tagline": "The universe, explained", "font": "Inter-Black.ttf"},
    "cl-history": {"mark": "An open antique book drawn as a clean gold outline",
                   "banner": "A panorama of ancient architecture - columns, a lighthouse, a domed temple - painted on aged parchment with faint fragments of a timeline, warm and calm, plain darker parchment in the centre band",
                   "tagline": "History, told straight", "font": "georgiab.ttf"},
    "cl-world": {"mark": "A turquoise globe with one bold yellow route arrow curving over it",
                 "banner": "Isometric interconnected ports, railways, cities and glowing trade routes across a dark ocean-teal world, clean and calm, with an empty darker centre band",
                 "tagline": "How the world works", "font": "Inter-Black.ttf"},
}
SUBLINE = "New documentaries every week"


def font_path(name: str) -> str:
    for p in (REPO / "assets" / "fonts" / name, Path("C:/Windows/Fonts") / name,
              REPO / "assets" / "fonts" / "Inter-Black.ttf"):
        if p.is_file():
            return str(p)
    raise FileNotFoundError(name)


def conf(cid: str) -> dict:
    return json.loads((REPO / "channels" / f"{cid}.json").read_text(encoding="utf-8"))


def mark_prompt(cid: str, style: str) -> str:
    c = conf(cid)["brand_colors"]
    return (f"A minimal flat vector logo mark for a documentary YouTube channel: {BRAND[cid]['mark']}. "
            f"One bold simple shape, centred, filling about 70% of the frame, on a plain solid background "
            f"of RGB {tuple(c['bg'])}. Two or three flat colours from RGB {tuple(c['accent'])}, "
            f"{tuple(c['accent2'])}, {tuple(c['accent3'])}. Must stay readable at 48x48 pixels: "
            "thick strokes, no fine detail, no gradients, no shadows, no text or letters.")


def banner_prompt(cid: str, style: str) -> str:
    return f"{style}\n\nSubject: wide channel banner artwork. {BRAND[cid]['banner']}."


def fit(draw, text: str, path: str, lo: int, hi: int, budget: float):
    from PIL import ImageFont
    for size in range(hi, lo - 1, -2):
        f = ImageFont.truetype(path, size)
        if draw.textlength(text, font=f) <= budget:
            return f, True
    return ImageFont.truetype(path, lo), False


def compose(cid: str) -> dict:
    from PIL import Image, ImageDraw, ImageFilter
    sys.path.insert(0, str(REPO))
    from factverse.visual_v3.camera import cover
    out = REPO / "assets" / "channels" / cid / "brand"
    c = conf(cid)
    col = {k: tuple(v) for k, v in c["brand_colors"].items()}
    mark = next(out.glob("art_mark.*"), None)
    art = next(out.glob("art_banner.*"), None)
    rep = {"channel": cid}
    if mark:
        m = Image.open(mark).convert("RGB")
        s = min(m.size)
        m = m.crop(((m.width - s) // 2, (m.height - s) // 2, (m.width + s) // 2, (m.height + s) // 2))
        # YouTube shows the avatar as a circle: keep the mark inside it with an 18 % margin
        logo = Image.new("RGB", (LOGO, LOGO), m.getpixel((4, 4)))
        inner = int(LOGO * LOGO_FILL)
        logo.paste(m.resize((inner, inner), Image.LANCZOS), ((LOGO - inner) // 2, (LOGO - inner) // 2))
        logo.save(out / "logo_800.png")
        logo.resize((48, 48), Image.LANCZOS).resize((192, 192), Image.NEAREST).save(out / "logo_48_preview.png")
        rep["logo"] = str(out / "logo_800.png")
    if art:
        b = cover(Image.open(art), *BANNER)
        # darken the safe band so the title reads on any art
        band = Image.new("L", BANNER, 0)
        sx, sy = (BANNER[0] - SAFE[0]) // 2, (BANNER[1] - SAFE[1]) // 2
        ImageDraw.Draw(band).rectangle((sx - 120, sy - 40, sx + SAFE[0] + 120, sy + SAFE[1] + 40), fill=150)
        band = band.filter(ImageFilter.GaussianBlur(90))
        b = Image.composite(Image.new("RGB", BANNER, col["bg"]), b, band)
        d = ImageDraw.Draw(b, "RGBA")
        fp = font_path(BRAND[cid]["font"])
        name = c.get("channel_name", cid)
        logo_w = 0
        if mark:
            lm = Image.open(out / "logo_800.png").resize((200, 200), Image.LANCZOS)
            circ = Image.new("L", (200, 200), 0)
            ImageDraw.Draw(circ).ellipse((0, 0, 199, 199), fill=255)
            logo_w = 200 + 50
        tf, ok1 = fit(d, name, fp, *TITLE_PX, SAFE[0] - logo_w - 40)
        tag = BRAND[cid]["tagline"] + "  \u00b7  " + SUBLINE
        gf, ok2 = fit(d, tag, font_path("Inter-Black.ttf") if cid != "cl-history" else fp, *TAG_PX, SAFE[0] - 40)
        tw = d.textlength(name, font=tf)
        block_w = logo_w + tw
        x0 = (BANNER[0] - block_w) / 2
        ty = sy + SAFE[1] / 2 - tf.size * 0.95
        if mark:
            b.paste(lm, (int(x0), int(ty + tf.size * 0.55 - 100)), circ)
        d.text((x0 + logo_w, ty), name, font=tf, fill=(*col["accent3"], 255) if cid == "cl-history" else (255, 255, 255, 255))
        gw = d.textlength(tag, font=gf)
        d.text(((BANNER[0] - gw) / 2, ty + tf.size * 1.35), tag, font=gf, fill=(*col["accent"], 235))
        b.save(out / "banner_2560x1440.jpg", quality=92)   # YouTube cap 6 MB; PNG was 5.7 MB
        rep.update(banner=str(out / "banner_2560x1440.jpg"), title_fits=ok1, tagline_fits=ok2,
                   title_px=tf.size, tagline_px=gf.size)
    return rep


def make_art(cid: str) -> list:
    import chatgpt_desk as desk
    styles = json.loads((HERE / "styles.json").read_text(encoding="utf-8"))
    out = REPO / "assets" / "channels" / cid / "brand"
    out.mkdir(parents=True, exist_ok=True)
    res = []
    # strictly sequential: make_image returns only after the file is saved and the chat deleted
    res.append(desk.make_image(mark_prompt(cid, styles[cid]), out / "art_mark", aspect="square 1:1"))
    res.append(desk.make_image(banner_prompt(cid, styles[cid]), out / "art_banner"))
    return res


if __name__ == "__main__":
    action, cid = sys.argv[1], sys.argv[2]
    print(json.dumps(make_art(cid) if action == "art" else compose(cid), indent=1))
