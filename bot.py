"""Discord bot: turns [Item Name] in bridged WoW guild chat into Wowhead item embeds.

Run:   DISCORD_TOKEN=... python bot.py
Test:  python bot.py --test "Chris: [Murloc Scale Belt]"   (no Discord needed; also saves each Tooltip image)
"""

import asyncio
import glob
import html
import io
import json
import os
import re
import sys
import time
from html.parser import HTMLParser
from urllib.parse import quote

import aiohttp
from PIL import Image, ImageDraw, ImageFont

# Wowhead site section: "forever", "classic", "tbc", ... or "" for retail.
WOWHEAD_VERSION = os.environ.get("WOWHEAD_VERSION", "forever").strip("/")
# Comma-separated channel IDs to watch. Empty = every channel the bot can see.
CHANNEL_IDS = {int(c) for c in os.environ.get("CHANNEL_IDS", "").replace(" ", "").split(",") if c}
# Where to post the embeds. Default is a reply in the same channel; set one of
# these when that is blocked (WoW guild-chat-linked channels reject bot posts).
WEBHOOK_URL = os.environ.get("WEBHOOK_URL", "").strip()
OUTPUT_CHANNEL_ID = int(os.environ.get("OUTPUT_CHANNEL_ID", "").strip() or 0)
MAX_ITEMS_PER_MESSAGE = int(os.environ.get("MAX_ITEMS_PER_MESSAGE", "5"))
CACHE_FILE = os.environ.get("CACHE_FILE", "item_cache.json")
MISS_TTL = 6 * 3600  # re-check unknown names after this long (new items get added)

PREFIX = f"/{WOWHEAD_VERSION}" if WOWHEAD_VERSION else ""
SEARCH_URL = f"https://www.wowhead.com{PREFIX}/search/suggestions-template?q={{q}}"
TOOLTIP_URL = f"https://nether.wowhead.com{PREFIX}/tooltip/{{kind}}/{{id}}"
PAGE_URL = f"https://www.wowhead.com{PREFIX}/{{kind}}={{id}}"
ICON_URL = "https://wow.zamimg.com/images/wow/icons/large/{icon}.jpg"
HEADERS = {"User-Agent": "Mozilla/5.0 (compatible; guild-chat-auto-link)"}

BRACKET_RE = re.compile(r"\[([^\[\]\n]{3,80})\]")
QUALITY_COLORS = {
    0: 0x9D9D9D, 1: 0xFFFFFF, 2: 0x1EFF00, 3: 0x0070DD,
    4: 0xA335EE, 5: 0xFF8000, 6: 0xE6CC80, 7: 0x00CCFF,
}
# Wowhead search type id per Kind, in priority order when one name fits several (ADR 0002).
KIND_TYPES = {"item": 3, "achievement": 10, "quest": 5}
TITLE_GOLD = 0xFFD100  # embed colour for Kinds without a quality
QUESTIONMARK_ICON = "inv_misc_questionmark"  # drawn when a Link's own icon can't be downloaded
ALT_TEXT_LIMIT = 1024  # Discord's max attachment description

# ---- Tooltip image ----------------------------------------------------------
FONTS_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "fonts")
# A font dropped in fonts/local/ (gitignored, e.g. a licensed Friz Quadrata) wins over bundled Marcellus.
FONT_FILE = next(iter(sorted(glob.glob(os.path.join(FONTS_DIR, "local", "*.[ot]tf")))),
                 os.path.join(FONTS_DIR, "Marcellus-Regular.ttf"))
RENDER_TIMEOUT = 2  # seconds
MAX_IMAGE_HEIGHT = 1600
SCALE = 2  # drawn at 2x so Discord's downscale stays crisp; sizes below are 1x * SCALE
BODY_PX, TITLE_PX, PAD, TEXT_W, MIN_TEXT_W = 14 * SCALE, 17 * SCALE, 9 * SCALE, 300 * SCALE, 180 * SCALE
ICON_PX, ICON_GAP, INDENT, COLUMN_GAP = 44 * SCALE, 4 * SCALE, 12 * SCALE, 16 * SCALE
IMAGE_W = ICON_PX + ICON_GAP + TEXT_W + 2 * PAD  # 732
CANVAS_BG, BOX_BG, BORDER, HAIRLINE = (49, 51, 56), (8, 13, 33), (60, 66, 84), (150, 150, 160)

WHITE = "#FFFFFF"
TEXT_COLORS = {f"q{q}": f"#{c:06X}" for q, c in QUALITY_COLORS.items()} | {
    "q": "#FFD100", "q8": "#FF2020",
    "moneygold": "#FFD100", "moneysilver": "#C7C7CF", "moneycopper": "#C8602C",
    "c1": "#C69B6D", "c2": "#F48CBA", "c3": "#AAD372", "c4": "#FFF468", "c5": "#FFFFFF",
    "c6": "#C41E3A", "c7": "#0070DD", "c8": "#3FC7EB", "c9": "#8788EE", "c10": "#00FF98",
    "c11": "#FF7C0A", "c12": "#A330C9", "c13": "#33937F",
}
SKIPPED_CLASSES = {"whtt-droppedby", "whtt-dropchance"}  # Wowhead site extras, not in-game text
LINE_TAGS = ("table", "tr", "div")  # opening or closing one starts a new line
EMPTY_TAGS = ("br", "img", "input")  # no content, so nothing to push onto the colour stack


class TooltipLines(HTMLParser):
    """Tooltip HTML -> lines of {"left": [(text, color)], "right": [...], "indent": bool, "gap": bool}.

    "right" holds a two-column row's <th> side; a "gap" line is a <br><br> half-line spacer.
    A left-aligned <th> (an achievement's criteria) is a second column: its <br> lines pair with the
    <td>'s lines, marked "columns": True.
    """

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.lines: list[dict] = []
        self.colors = [WHITE]
        self.open_tags: list[tuple[str, bool, bool, bool]] = []  # (tag, pushed a colour, skipped, indented)
        self.skip = self.indent = 0
        self.side = "left"
        self.td_start = 0  # line the current <td> began on
        self.col_row: int | None = None  # line a second-column <th> is writing to
        self._new_line()

    def _blank(self) -> bool:
        line = self.lines[-1]
        return not (line["left"] or line["right"] or line["gap"])

    def _new_line(self):
        if self.lines and self._blank():
            self.lines[-1]["indent"] = self.indent > 0
        else:
            self.lines.append({"left": [], "right": [], "indent": self.indent > 0, "gap": False})
        self.side = "left"

    def handle_starttag(self, tag, attrs):
        if tag == "br" and self.col_row is not None:
            if self.lines[self.col_row]["right"]:
                self.col_row += 1
                if self.col_row == len(self.lines):
                    self.lines.append({"left": [], "right": [], "indent": False, "gap": False})
            return
        if tag == "br":
            if self._blank():
                self.lines[-1]["gap"] = True
            self._new_line()
            return
        if tag in LINE_TAGS:
            self._new_line()
        if tag == "td":
            self.td_start = len(self.lines) - 1
        if tag == "th":
            self.side = "right"
            if "text-align: left" in (dict(attrs).get("style") or ""):
                self.col_row = self.td_start
        if tag in EMPTY_TAGS:  # br was handled above
            return
        a = dict(attrs)
        classes = (a.get("class") or "").split()
        color = next((TEXT_COLORS[c] for c in classes if c in TEXT_COLORS), None)
        inline = re.search(r"color:\s*(#[0-9a-fA-F]{6})", a.get("style") or "")
        color = inline.group(1) if inline else color
        skip, indent = bool(SKIPPED_CLASSES.intersection(classes)), "indent" in classes
        self.open_tags.append((tag, color is not None, skip, indent))
        if color:
            self.colors.append(color)
        self.skip += skip
        self.indent += indent
        self.lines[-1]["indent"] |= indent

    def handle_endtag(self, tag):
        if tag in EMPTY_TAGS:  # `<br />` arrives as start + end; it must not pop a colour
            return
        while self.open_tags:
            t, pushed, skip, indent = self.open_tags.pop()
            if pushed:
                self.colors.pop()
            self.skip -= skip
            self.indent -= indent
            if t == tag:
                break
        if tag == "th":
            self.col_row = None
        if tag in LINE_TAGS:
            self._new_line()

    def handle_data(self, data):
        if self.col_row is not None:
            line = self.lines[self.col_row]
            line["columns"] = True
            segs = line["right"]
        else:
            segs = self.lines[-1][self.side]
        text = re.sub(r"\s+", " ", data)
        if not self.skip and (text.strip() or segs):
            segs.append((text, self.colors[-1]))


def parse_tooltip(tooltip_html: str) -> list[dict]:
    """Tooltip HTML -> styled lines (see TooltipLines); the first line is the item name."""
    for coin, suffix in (("gold", "g"), ("silver", "s"), ("copper", "c")):
        tooltip_html = re.sub(rf'(<span class="money{coin}">\d+)', rf"\1{suffix}", tooltip_html)
    parser = TooltipLines()
    parser.feed(tooltip_html)
    parser.close()
    lines = []
    for line in parser.lines:
        for side in ("left", "right"):
            segs = line[side]
            while segs and not segs[-1][0].strip():
                segs.pop()
            while segs and not segs[0][0].strip():
                segs.pop(0)
            if segs:
                segs[0] = (segs[0][0].lstrip(), segs[0][1])
                segs[-1] = (segs[-1][0].rstrip(), segs[-1][1])
                line[side] = [s for s in segs if s[0]]
        if line["left"] or line["right"] or (line["gap"] and lines and not lines[-1]["gap"]):
            lines.append(line)
    while lines and lines[-1]["gap"]:
        lines.pop()
    return lines


def wrap(segs: list[tuple[str, str]], font, max_w: float) -> list[list[tuple[str, str]]]:
    """Greedy word wrap over coloured segments -> visual lines."""
    words: list[list[tuple[str, str]]] = []  # a word can span segments: "Dwarf" + ", " stay together
    for text, color in segs:
        for token in re.findall(r"\S+\s*|\s+", text):
            if words and not words[-1][-1][0][-1].isspace() and not token[0].isspace():
                words[-1].append((token, color))
            else:
                words.append([(token, color)])
    out, cur, width = [], [], 0.0
    for word in words:
        text = "".join(t for t, _ in word)
        if cur and width + font.getlength(text.rstrip()) > max_w:
            out.append(cur)
            cur, width = [], 0.0
        if cur or text.strip():  # no leading space on a wrapped line
            cur += word
            width += font.getlength(text)
    out.append(cur)
    return out


def draw_tooltip_image(tooltip_html: str, icon: bytes | None = None) -> bytes:
    """Draw the Tooltip image as PNG bytes. Raises ValueError when it can't be drawn."""
    lines = parse_tooltip(tooltip_html or "")
    if not lines:
        raise ValueError("no tooltip HTML")
    body, title = ImageFont.truetype(FONT_FILE, BODY_PX), ImageFont.truetype(FONT_FILE, TITLE_PX)
    body_lh, title_lh = int(BODY_PX * 1.3), int(TITLE_PX * 1.3)

    def seg_w(segs, font):
        return sum(font.getlength(s) for s, _ in segs)

    # Second column starts after the widest first-column entry; stack the columns if they don't fit.
    cols = [ln for ln in lines if ln.get("columns")]
    col_x = max((seg_w(ln["left"], body) for ln in cols), default=0) + COLUMN_GAP
    if cols and col_x + max(seg_w(ln["right"], body) for ln in cols) > TEXT_W:
        i = lines.index(cols[0])
        stacked = [{"left": ln[side], "right": [], "indent": ln["indent"], "gap": False}
                   for side in ("left", "right") for ln in cols if ln[side]]
        lines = lines[:i] + stacked + lines[i + len(cols):]

    rows = []  # (y, segs, font, x, right-aligned)
    y = 0
    level = lines[0]["right"]  # a quest's "Level 11"
    title_w = TEXT_W - (seg_w(level, body) + COLUMN_GAP if level else 0)
    for segs in wrap(lines[0]["left"], title, title_w):
        rows.append((y, segs, title, 0, False))
        y += title_lh
    if level:
        rows.append(((title_lh - body_lh) // 2, level, body, 0, True))
    for line in lines[1:]:
        x = INDENT if line["indent"] else 0
        if line.get("columns"):
            rows += [(y, line["left"], body, x, False), (y, line["right"], body, col_x, False)]
            y += body_lh
        elif line["gap"]:
            y += body_lh // 2
        elif line["right"]:
            rows += [(y, line["left"], body, x, False), (y, line["right"], body, 0, True)]
            y += body_lh
        else:
            for segs in wrap(line["left"], body, TEXT_W - x):
                rows.append((y, segs, body, x, False))
                y += body_lh

    def row_w(row):
        return row[3] + seg_w(row[1], row[2])

    text_w = TEXT_W if any(r[4] for r in rows) else min(TEXT_W, int(max(map(row_w, rows))))
    text_w = max(text_w, MIN_TEXT_W)
    box_w, box_h = text_w + 2 * PAD, y + 2 * PAD - (body_lh - BODY_PX) // 2
    height = max(box_h, ICON_PX if icon else 0)
    if height > MAX_IMAGE_HEIGHT:
        raise ValueError(f"image would be {height}px tall (max {MAX_IMAGE_HEIGHT})")

    img = Image.new("RGB", (IMAGE_W, height), CANVAS_BG)
    draw = ImageDraw.Draw(img)
    ox = ICON_PX + ICON_GAP if icon else 0  # no icon (a quest) -> no icon space
    draw.rounded_rectangle([ox, 0, ox + box_w - 1, box_h - 1], radius=8 * SCALE, fill=BOX_BG, outline=BORDER, width=SCALE)
    draw.rounded_rectangle([ox + SCALE, SCALE, ox + box_w - 1 - SCALE, box_h - 1 - SCALE], radius=7 * SCALE, outline=HAIRLINE, width=1)
    if icon:
        img.paste(Image.open(io.BytesIO(icon)).convert("RGB").resize((ICON_PX, ICON_PX), Image.LANCZOS), (0, 0))
        draw.rectangle([0, 0, ICON_PX - 1, ICON_PX - 1], outline=HAIRLINE, width=SCALE)
    for row in rows:
        ry, segs, font, x, right = row
        x = ox + PAD + (text_w - row_w(row) if right else x)
        for text, color in segs:
            draw.text((x, PAD + ry), text, font=font, fill=color)
            x += font.getlength(text)
    buf = io.BytesIO()
    img.save(buf, "PNG")
    return buf.getvalue()


async def tooltip_image(tooltip_html: str | None, icon: bytes | None) -> tuple[bytes | None, str]:
    """Render off the event loop: (PNG bytes, "") or (None, why it failed)."""
    if not tooltip_html:
        return None, "no tooltip HTML"
    try:
        png = await asyncio.wait_for(asyncio.to_thread(draw_tooltip_image, tooltip_html, icon), RENDER_TIMEOUT)
        return png, ""
    except TimeoutError:
        return None, f"render took over {RENDER_TIMEOUT}s"
    except Exception as e:
        return None, repr(e)


def tooltip_to_text(tooltip_html: str, name: str) -> str:
    """Flatten Wowhead's tooltip HTML into Discord markdown."""
    t = re.sub(r"<!--.*?-->", "", tooltip_html, flags=re.S)
    for coin, suffix in (("gold", "g"), ("silver", "s"), ("copper", "c")):
        t = re.sub(rf'<span class="money{coin}">(\d+)</span>', rf"\1{suffix}", t)
    t = re.sub(r"</td>\s*<th[^>]*>", " · ", t)          # "Waist · Leather"
    t = re.sub(r"<br\s*/?>|</tr>|</?table[^>]*>|</?div[^>]*>", "\n", t)
    t = re.sub(r"<[^>]+>", "", t)
    lines = [html.unescape(line).strip(" · ") for line in t.split("\n")]
    lines = [line for line in lines if line]
    if lines and lines[0].lower().startswith(name.lower()):  # the embed title shows the name already
        rest = lines[0][len(name):].strip(" · ")  # a quest's "Level 11" shares the name's line
        lines = ([rest] if rest else []) + lines[1:]
    return "\n".join(lines)[:2000]


def kind(item: dict) -> str:
    return item.get("kind", "item")  # cached before Kinds existed: always an item


def page_url(item: dict) -> str:
    return PAGE_URL.format(kind=kind(item), id=item["id"])


class ItemResolver:
    def __init__(self, session: aiohttp.ClientSession):
        self.session = session
        self.sem = asyncio.Semaphore(3)
        self.cache: dict[str, dict] = {}
        self.fallback_icon: bytes | None = None  # question-mark icon, fetched on first need
        try:
            with open(CACHE_FILE) as f:
                self.cache = json.load(f)
        except (OSError, ValueError):
            pass

    def _save(self):
        try:
            with open(CACHE_FILE, "w") as f:
                json.dump(self.cache, f)
        except OSError:
            pass

    async def _get_json(self, url: str):
        async with self.sem, self.session.get(url, headers=HEADERS, timeout=aiohttp.ClientTimeout(total=15)) as r:
            if r.status != 200:
                return None
            return await r.json(content_type=None)

    async def _get_bytes(self, url: str) -> bytes | None:
        try:
            async with self.sem, self.session.get(url, headers=HEADERS, timeout=aiohttp.ClientTimeout(total=15)) as r:
                return await r.read() if r.status == 200 else None
        except (aiohttp.ClientError, TimeoutError):
            return None

    async def icon(self, name: str | None) -> bytes | None:
        """The item's icon, else the question-mark icon, else None (drawn without an icon)."""
        data = await self._get_bytes(ICON_URL.format(icon=name)) if name else None
        if data:
            return data
        if self.fallback_icon is None:
            self.fallback_icon = await self._get_bytes(ICON_URL.format(icon=QUESTIONMARK_ICON))
        return self.fallback_icon

    async def image(self, item: dict) -> tuple[bytes | None, str]:
        """The Link's Tooltip image as (PNG bytes, "") or (None, why it failed). Quests have no icon."""
        if not item.get("html"):
            return None, "no tooltip HTML"
        icon = None if kind(item) == "quest" else await self.icon(item.get("icon"))
        return await tooltip_image(item["html"], icon)

    async def resolve(self, name: str) -> dict | None:
        """Exact (case-insensitive) Link name -> {kind, id, name, quality, icon, text, html}, or None."""
        key = name.strip().lower()
        hit = self.cache.get(key)
        if hit and hit.get("id"):
            if "html" not in hit:  # cached before Tooltip images: fill in the raw HTML once
                tip = await self._get_json(TOOLTIP_URL.format(kind=kind(hit), id=hit["id"]))
                if tip is not None:
                    hit["html"] = tip.get("tooltip", "")
                    self._save()
            return hit
        if hit and time.time() - hit.get("at", 0) < MISS_TTL:
            return None

        data = await self._get_json(SEARCH_URL.format(q=quote(name.strip())))
        if data is None:
            return None  # lookup failed; don't cache so we retry next time
        exact = [r for r in data.get("results", []) if r.get("name", "").lower() == key]
        match, link_kind = next(((r, k) for k, t in KIND_TYPES.items() for r in exact if r.get("type") == t),
                                (None, None))
        if not match:
            self.cache[key] = {"at": time.time()}
            self._save()
            return None

        item = {"kind": link_kind, "id": match["id"], "name": match["name"],
                "quality": match.get("quality", 1), "icon": match.get("icon"), "text": ""}
        tip = await self._get_json(TOOLTIP_URL.format(kind=link_kind, id=item["id"]))
        if tip:
            item["quality"] = tip.get("quality", item["quality"])
            item["icon"] = tip.get("icon") or item["icon"]
            item["html"] = tip.get("tooltip", "")
            item["text"] = tooltip_to_text(item["html"], item["name"])
        self.cache[key] = item
        self._save()
        return item

    async def resolve_message(self, text: str) -> list[dict]:
        names = list(dict.fromkeys(BRACKET_RE.findall(text)))[:MAX_ITEMS_PER_MESSAGE]
        found = await asyncio.gather(*(self.resolve(n) for n in names))
        seen, items = set(), []
        for item in found:  # ids are only unique within a Kind
            if item and (kind(item), item["id"]) not in seen:
                seen.add((kind(item), item["id"]))
                items.append(item)
        return items


def run_bot():
    import discord

    intents = discord.Intents.default()
    intents.message_content = True
    client = discord.Client(intents=intents)
    resolver: ItemResolver | None = None

    def make_embed(item: dict, image_file: str | None) -> "discord.Embed":
        """Tooltip image embed when image_file is set, else the Text embed."""
        embed = discord.Embed(
            title=item["name"],
            url=page_url(item),
            description=None if image_file else item["text"] or None,
            color=QUALITY_COLORS.get(item["quality"], 0xFFFFFF) if kind(item) == "item" else TITLE_GOLD,
        )
        if image_file:
            embed.set_image(url=f"attachment://{image_file}")
        elif item.get("icon") and kind(item) != "quest":
            embed.set_thumbnail(url=ICON_URL.format(icon=item["icon"]))
        return embed

    @client.event
    async def on_ready():
        nonlocal resolver
        if resolver is None:
            resolver = ItemResolver(aiohttp.ClientSession())
        print(f"Logged in as {client.user}; watching "
              f"{'channels ' + str(sorted(CHANNEL_IDS)) if CHANNEL_IDS else 'all channels'}", flush=True)

    @client.event
    async def on_message(message: "discord.Message"):
        # The guild-chat bridge posts as a bot/webhook, so only skip ourselves.
        if message.author.id == client.user.id or resolver is None:
            return
        if CHANNEL_IDS and message.channel.id not in CHANNEL_IDS:
            return
        text = "\n".join([message.content or ""] + [e.description or "" for e in message.embeds])
        if "[" not in text:
            return
        try:
            items = await resolver.resolve_message(text)
            if not items:
                return
            embeds, files = [], []
            for item, (png, error) in zip(items, await asyncio.gather(*map(resolver.image, items))):
                if png is None:
                    print(f"tooltip image failed for {item['name']} ({item['id']}), sending Text embed: {error}",
                          flush=True)
                    embeds.append(make_embed(item, None))
                    continue
                filename = f"tooltip-{kind(item)}-{item['id']}.png"
                files.append(discord.File(io.BytesIO(png), filename=filename,
                                          description=item["text"][:ALT_TEXT_LIMIT] or None))
                embeds.append(make_embed(item, filename))
            # Discord blocks bots from posting in WoW guild-chat-linked channels
            # (error 20062), so a webhook or a separate channel can be used instead.
            if WEBHOOK_URL:
                hook = discord.Webhook.from_url(WEBHOOK_URL, session=resolver.session)
                await hook.send(embeds=embeds, files=files, username="Wowhead")
            elif OUTPUT_CHANNEL_ID:
                out = client.get_channel(OUTPUT_CHANNEL_ID) or await client.fetch_channel(OUTPUT_CHANNEL_ID)
                await out.send(content=message.jump_url, embeds=embeds, files=files)
            else:
                await message.reply(embeds=embeds, files=files, mention_author=False)
        except Exception as e:  # never let one bad message kill the bot
            print(f"error handling message {message.id}: {e!r}", flush=True)

    token = os.environ.get("DISCORD_TOKEN")
    if not token:
        sys.exit("Set DISCORD_TOKEN (see README.md)")
    client.run(token)


async def run_test(text: str):
    async with aiohttp.ClientSession() as session:
        resolver = ItemResolver(session)
        items = await resolver.resolve_message(text)
        if not items:
            print("(no items matched - bot would stay silent)")
        for i in items:
            png, error = await resolver.image(i)
            if png:
                path = os.path.abspath(re.sub(r'[\\/:*?"<>|]', "_", i["name"]) + ".png")
                with open(path, "wb") as f:
                    f.write(png)
                image_line = f"image: {path}"
            else:
                image_line = f"image failed, Text embed instead: {error}"
            print(f"== {i['name']}  ({kind(i)}, quality {i['quality']})\n   {page_url(i)}\n   "
                  f"{ICON_URL.format(icon=i['icon'])}\n   {image_line}\n{i['text']}\n")


if __name__ == "__main__":
    if len(sys.argv) > 2 and sys.argv[1] == "--test":
        asyncio.run(run_test(" ".join(sys.argv[2:])))
    else:
        run_bot()
