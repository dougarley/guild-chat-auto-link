"""PROTOTYPE, throwaway. Answers "Tooltip image look: mockups for retail and Forever".

Fetches real Wowhead tooltips, draws them with Pillow in a few looks, and writes
out/preview.html: every look at desktop and phone width, per-item vs stacked.

Run:  uv run --with pillow prototype_tooltip/mockups.py
"""

import base64
import html
import io
import json
import re
import urllib.request
from html.parser import HTMLParser
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

HERE = Path(__file__).parent
OUT = HERE / "out"
HEADERS = {"User-Agent": "Mozilla/5.0 (compatible; guild-chat-auto-link)"}
ITEMS = {  # (version prefix, name) -> found via search like bot.py
    "forever": ["Murloc Scale Belt", "Boots of Valor", "Thunderfury, Blessed Blade of the Windseeker"],
    "": ["Marvelous Mood Ring", "Arcanist Crown"],
}
COLORS = {
    "q0": "#9D9D9D", "q1": "#FFFFFF", "q2": "#1EFF00", "q3": "#0070DD", "q4": "#A335EE",
    "q5": "#FF8000", "q6": "#E6CC80", "q7": "#00CCFF", "q8": "#FF2020", "q": "#FFD100",
    "moneygold": "#FFD100", "moneysilver": "#C7C7CF", "moneycopper": "#C8602C",
    "c1": "#C69B6D", "c2": "#F48CBA", "c3": "#AAD372", "c4": "#FFF468", "c5": "#FFFFFF",
    "c6": "#C41E3A", "c7": "#0070DD", "c8": "#3FC7EB", "c9": "#8788EE", "c10": "#00FF98",
    "c11": "#FF7C0A", "c12": "#A330C9", "c13": "#33937F",
}
WHITE = "#FFFFFF"


def get_json(url):
    req = urllib.request.Request(url, headers=HEADERS)
    with urllib.request.urlopen(req, timeout=15) as r:
        return json.loads(r.read())


def fetch(version, name):
    prefix = f"/{version}" if version else ""
    q = urllib.parse.quote(name)
    data = get_json(f"https://www.wowhead.com{prefix}/search/suggestions-template?q={q}")
    hit = next(r for r in data["results"] if r.get("type") == 3 and r["name"].lower() == name.lower())
    tip = get_json(f"https://nether.wowhead.com{prefix}/tooltip/item/{hit['id']}")
    icon = urllib.request.urlopen(urllib.request.Request(
        f"https://wow.zamimg.com/images/wow/icons/large/{tip['icon']}.jpg", headers=HEADERS), timeout=15).read()
    return tip, Image.open(io.BytesIO(icon)).convert("RGB")


class Lines(HTMLParser):
    """Tooltip HTML -> list of lines; each line = {"left": [(text, color)], "right": [...], "indent": bool}."""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.lines, self.colors, self.skip, self.indent, self.side = [], [WHITE], 0, 0, "left"
        self.stack = []  # (tag, pushed_color, skip, indent)
        self.newline()

    def newline(self):
        if not self.lines or self.lines[-1]["left"] or self.lines[-1]["right"]:
            self.lines.append({"left": [], "right": [], "indent": self.indent > 0})
        else:
            self.lines[-1]["indent"] = self.indent > 0
        self.side = "left"

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag == "br":
            if self.lines[-1]["left"] or self.lines[-1]["right"]:
                self.newline()
            else:  # second <br> in a row = blank spacer line
                self.lines[-1]["left"].append((" ", WHITE))
                self.newline()
            return
        if tag in ("table", "tr", "div"):
            self.newline()
        if tag == "th":
            self.side = "right"
        cls = (a.get("class") or "").split()
        color = next((COLORS[c] for c in cls if c in COLORS), None)
        m = re.search(r"color:\s*(#[0-9a-fA-F]{6})", a.get("style") or "")
        color = m.group(1) if m else color
        skip = any(c in ("whtt-droppedby", "whtt-dropchance") for c in cls)
        indent = "indent" in cls
        if tag in ("img", "input"):
            return
        self.stack.append((tag, color is not None, skip, indent))
        if color:
            self.colors.append(color)
        self.skip += skip
        self.indent += indent
        self.lines[-1]["indent"] |= indent

    def handle_endtag(self, tag):
        if tag in ("br", "img", "input"):
            return
        while self.stack:
            t, pushed, skip, indent = self.stack.pop()
            if pushed:
                self.colors.pop()
            self.skip -= skip
            self.indent -= indent
            if t == tag:
                break
        if tag in ("table", "tr", "div"):
            self.newline()
        if tag.startswith("money"):
            pass

    def handle_data(self, data):
        if self.skip or not data.strip() and not data:
            return
        data = re.sub(r"\s+", " ", data)
        if not data.strip() and not self.lines[-1][self.side]:
            return
        self.lines[-1][self.side].append((data, self.colors[-1]))


def parse(tip):
    t = tip["tooltip"]
    # money: "25" -> "25g" coloured; keep it textual for the prototype
    for coin, s in (("gold", "g"), ("silver", "s"), ("copper", "c")):
        t = re.sub(rf'(<span class="money{coin}">)(\d+)(</span>)', rf"\1\2{s}\3", t)
    t = re.sub(r"<!--.*?-->", "", t, flags=re.S)
    p = Lines()
    p.feed(t)
    lines = [ln for ln in p.lines if ln["left"] or ln["right"]]
    for ln in lines:  # trim
        for side in ("left", "right"):
            if ln[side]:
                ln[side][0] = (ln[side][0][0].lstrip(), ln[side][0][1])
                ln[side][-1] = (ln[side][-1][0].rstrip(), ln[side][-1][1])
    while lines and not "".join(s for s, _ in lines[-1]["left"]).strip():
        lines.pop()
    return lines


# ---- looks -------------------------------------------------------------------
LOOKS = {
    "A": dict(label="Marcellus, icon outside (Wowhead-style)", font="Marcellus-Regular.ttf", icon="outside"),
    "B": dict(label="Belleza, icon outside", font="Belleza-Regular.ttf", icon="outside"),
    "C": dict(label="Marcellus, icon inside next to title (compact)", font="Marcellus-Regular.ttf", icon="inside"),
}
S = 2  # supersample: draw at 2x so Discord's downscale stays crisp
BODY, TITLE, PAD, MAXW, ICON = 14 * S, 17 * S, 9 * S, 300 * S, 44 * S
BG, BORDER, BORDER_HI = (8, 13, 33), (60, 66, 84), (150, 150, 160)


def wrap(segs, font, maxw):
    """Greedy word wrap over coloured segments -> list of visual lines."""
    words = []
    for text, color in segs:
        for w in re.findall(r"\S+\s*|\s+", text):
            words.append((w, color))
    out, cur, width = [], [], 0
    for w, c in words:
        wl = font.getlength(w.rstrip())
        if cur and width + wl > maxw:
            out.append(cur)
            cur, width = [], 0
            w = w.lstrip()
            if not w:
                continue
        cur.append((w, c))
        width += font.getlength(w)
    out.append(cur)
    return out


def render(tip, icon, look):
    cfg = LOOKS[look]
    body = ImageFont.truetype(str(HERE / "fonts" / cfg["font"]), BODY)
    title = ImageFont.truetype(str(HERE / "fonts" / cfg["font"]), TITLE)
    lines = parse(tip)
    inside = cfg["icon"] == "inside"
    lh, tlh = int(BODY * 1.3), int(TITLE * 1.3)
    rows = []  # (y, segs, font, align, x_off, stroke)
    first = lines[0]
    title_x = ICON + PAD // 2 if inside else 0
    y = 0
    for i, seg_line in enumerate(wrap(first["left"], title, MAXW - title_x)):
        rows.append((y, seg_line, title, "left", title_x, 1))
        y += tlh
    if inside:
        y = max(y, ICON + PAD // 3)
    for ln in lines[1:]:
        ind = 12 * S if ln["indent"] else 0
        if ln["right"]:
            rows.append((y, ln["left"], body, "left", ind, 0))
            rows.append((y, ln["right"], body, "right", 0, 0))
            y += lh
            continue
        if all(not s.strip() for s, _ in ln["left"]):
            y += lh // 2
            continue
        for seg_line in wrap(ln["left"], body, MAXW - ind):
            rows.append((y, seg_line, body, "left", ind, 0))
            y += lh
    content_w = MAXW if any(r[3] == "right" for r in rows) else min(MAXW, int(max(
        r[4] + sum(r[2].getlength(s) for s, _ in r[1]) for r in rows)))
    content_w = max(content_w, 180 * S)
    box_w, box_h = content_w + 2 * PAD, y + 2 * PAD - (lh - BODY) // 2
    ox = 0 if inside else ICON + 4 * S
    img = Image.new("RGB", (ox + box_w, max(box_h, ICON)), (49, 51, 56))  # Discord dark embed bg
    d = ImageDraw.Draw(img)
    d.rounded_rectangle([ox, 0, ox + box_w - 1, box_h - 1], radius=4 * S, fill=BG, outline=BORDER, width=S)
    d.rounded_rectangle([ox + S, S, ox + box_w - 1 - S, box_h - 1 - S], radius=3 * S, outline=BORDER_HI, width=1)
    ic = icon.resize((ICON, ICON), Image.LANCZOS)
    if inside:
        img.paste(ic, (ox + PAD, PAD))
        d.rectangle([ox + PAD, PAD, ox + PAD + ICON - 1, PAD + ICON - 1], outline=BORDER_HI, width=S)
    else:
        img.paste(ic, (0, 0))
        d.rectangle([0, 0, ICON - 1, ICON - 1], outline=BORDER_HI, width=S)
    for ry, segs, font, align, xo, stroke in rows:
        x = ox + PAD + xo
        if align == "right":
            x = ox + PAD + content_w - sum(font.getlength(s) for s, _ in segs)
        for s, c in segs:
            d.text((x, PAD + ry), s, font=font, fill=c, stroke_width=stroke, stroke_fill=c)
            x += font.getlength(s)
    return img


def stack(imgs, gap=6 * S):
    w = max(i.width for i in imgs)
    out = Image.new("RGB", (w, sum(i.height for i in imgs) + gap * (len(imgs) - 1)), (49, 51, 56))
    y = 0
    for i in imgs:
        out.paste(i, (0, y))
        y += i.height + gap
    return out


def b64(img):
    buf = io.BytesIO()
    img.save(buf, "PNG", optimize=True)
    return "data:image/png;base64," + base64.b64encode(buf.getvalue()).decode(), len(buf.getvalue())


def main():
    OUT.mkdir(exist_ok=True)
    data = {v: [fetch(v, n) for n in names] for v, names in ITEMS.items()}
    sections = []
    for look, cfg in LOOKS.items():
        cards = []
        for v, items in data.items():
            vname = "WoW Forever" if v else "Retail"
            for tip, icon in items:
                img = render(tip, icon, look)
                fn = f"{look}_{'forever' if v else 'retail'}_{tip['name'][:20].replace(' ', '_').replace(',', '')}.png"
                img.save(OUT / fn)
                uri, size = b64(img)
                cards.append(f'<figure><figcaption>{vname}: {html.escape(tip["name"])} '
                             f'({img.width}x{img.height}, {size // 1024} KB)</figcaption>'
                             f'<div class="embed"><a>{html.escape(tip["name"])}</a><img src="{uri}"></div></figure>')
        sections.append(f'<h2>Look {look}: {cfg["label"]}</h2><div class="grid">{"".join(cards)}</div>')

    # layout: 3-item Forever message, per-item vs stacked, at phone width, look A
    imgs = [render(t, i, "A") for t, i in data["forever"]]
    per = "".join(f'<div class="embed"><a>{html.escape(t["name"])}</a><img src="{b64(im)[0]}"></div>'
                  for (t, _), im in zip(data["forever"], imgs))
    st = stack(imgs)
    st.save(OUT / "stacked.png")
    names = ", ".join(html.escape(t["name"]) for t, _ in data["forever"])
    stacked = f'<div class="embed"><a>{names}</a><img src="{b64(st)[0]}"></div>'
    sections.append(f'<h2>Layout: 3 items in one message, phone width (360px), look A</h2>'
                    f'<div class="phones"><div class="phone"><h3>1. One image per item (3 embeds)</h3>{per}</div>'
                    f'<div class="phone"><h3>2. One stacked image (1 embed)</h3>{stacked}</div></div>')

    page = f"""<!doctype html><meta charset="utf-8"><title>Tooltip Mockups</title>
<style>
body{{background:#313338;color:#dbdee1;font:14px system-ui,sans-serif;margin:16px}}
h2{{margin-top:32px}} .grid{{display:flex;flex-wrap:wrap;gap:16px;align-items:flex-start}}
figure{{margin:0}} figcaption{{font-size:12px;color:#949ba4;margin-bottom:4px}}
.embed{{background:#2b2d31;border-left:4px solid #a335ee;border-radius:4px;padding:8px 12px 12px;margin-bottom:8px;max-width:400px}}
.embed a{{color:#00a8fc;font-weight:600;display:block;margin-bottom:8px}}
.embed img{{display:block;max-width:100%;border-radius:4px;width:calc(var(--w) * 1px)}}
.grid .embed img{{width:auto;max-width:min(100%, 380px)}}
.phones{{display:flex;gap:24px;flex-wrap:wrap}} .phone{{width:360px;border:1px solid #555;border-radius:16px;padding:12px;box-sizing:border-box}}
.phone .embed img{{width:100%}}
</style>
<h1>Tooltip image mockups (PROTOTYPE)</h1>
<p>Real Wowhead data. Images are drawn at 2x and shown downscaled, as Discord does.</p>
{"".join(sections)}"""
    (OUT / "preview.html").write_text(page, encoding="utf-8")
    print("wrote", OUT / "preview.html")


if __name__ == "__main__":
    import urllib.parse  # noqa: E402
    main()
