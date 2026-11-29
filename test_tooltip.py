"""Offline checks for the Tooltip image. Run: python test_tooltip.py

Fixtures in fixtures/ are Wowhead tooltip responses captured once from TOOLTIP_URL.
No golden PNGs: pixel output depends on the Pillow/FreeType version.
"""

import asyncio
import io
import json
import os

from PIL import Image, ImageDraw, ImageFont

import bot

HERE = os.path.dirname(os.path.abspath(__file__))
FIXTURES = ["forever_murloc_scale_belt", "forever_boots_of_valor", "retail_tyrannical_gladiators_silk_trousers"]
GOLD, GREEN, GREY, RED, WHITE = "#FFD100", "#1EFF00", "#9D9D9D", "#FF2020", bot.WHITE


def tooltip(name: str) -> str:
    with open(os.path.join(HERE, "fixtures", name + ".json"), encoding="utf-8") as f:
        return json.load(f)["tooltip"]


def styled(name: str) -> list[tuple]:
    """(left text, colour role, right text, indented) for each non-gap line."""
    return [("".join(t for t, _ in ln["left"]), ln["left"][0][1] if ln["left"] else None,
             "".join(t for t, _ in ln["right"]), ln["indent"])
            for ln in bot.parse_tooltip(tooltip(name)) if not ln["gap"]]


def segments(name: str, prefix: str) -> list[tuple[str, str]]:
    """The (text, colour) segments of the first line starting with prefix."""
    return next(ln["left"] for ln in bot.parse_tooltip(tooltip(name))
                if ln["left"] and ln["left"][0][0].startswith(prefix))


def check_parse():
    belt = styled("forever_murloc_scale_belt")
    assert belt[0] == ("Murloc Scale Belt", "#1EFF00", "", False), belt[0]
    assert ("Item Level 18", GOLD, "", False) in belt
    assert ("Waist", WHITE, "Leather", False) in belt
    assert ("Durability 20 / 20", WHITE, "", False) in belt
    sell = segments("forever_murloc_scale_belt", "Sell Price")
    assert ("2s", "#C7C7CF") in sell and ("60c", "#C8602C") in sell, sell

    boots = styled("forever_boots_of_valor")
    assert ("Equip: Increased Defense +2.", GREEN, "", False) in boots
    assert ("Battlegear of Valor (0/8)", GOLD, "", False) in boots
    assert ("Belt of Valor", GREY, "", True) in boots
    assert ("(3) Set : +15 Strength.", GREY, "", False) in boots
    assert not any("Dropped by" in ln[0] or "Drop Chance" in ln[0] for ln in boots)
    assert any(ln["gap"] for ln in bot.parse_tooltip(tooltip("forever_boots_of_valor")))

    pants = styled("retail_tyrannical_gladiators_silk_trousers")
    assert pants[1] == ("Season 14", "#00FF00", "", False), pants[1]  # name description, inline colour
    assert ("+6 Haste", GREEN, "", False) in pants
    assert ("Legs", WHITE, "Cloth", False) in pants
    assert ("Prismatic Socket", GREY, "", False) in pants
    assert ("Socket Bonus: +2 Versatility", GREY, "", False) in pants
    assert ("Legacy Set: Bonus is inactive", RED, "", False) in pants
    classes = segments("retail_tyrannical_gladiators_silk_trousers", "Classes")
    assert ("Mage", "#3FC7EB") in classes, classes


def check_wrap():
    font = ImageFont.truetype(bot.FONT_FILE, bot.BODY_PX)
    lines = bot.wrap([("Dark Iron Dwarf", WHITE), (", ", WHITE), ("Mechagnome", WHITE)], font,
                     font.getlength("Dark Iron Dwarf,"))
    assert ["".join(t for t, _ in ln).strip() for ln in lines] == ["Dark Iron Dwarf,", "Mechagnome"], lines


def check_render():
    buf = io.BytesIO()
    Image.new("RGB", (56, 56), (200, 120, 40)).save(buf, "JPEG")
    for name in FIXTURES:
        for icon in (buf.getvalue(), None):
            img = Image.open(io.BytesIO(bot.draw_tooltip_image(tooltip(name), icon)))
            assert img.width == bot.IMAGE_W == 732, (name, img.size)
            assert img.height <= bot.MAX_IMAGE_HEIGHT, (name, img.size)

    png, why = asyncio.run(bot.tooltip_image(tooltip("too_tall"), None))
    assert png is None and "1600" in why, why  # too tall -> Text embed
    assert asyncio.run(bot.tooltip_image("", None)) == (None, "no tooltip HTML")


def check_font_covers_fixtures():
    font = ImageFont.truetype(bot.FONT_FILE, 28)

    def glyph(ch):
        im = Image.new("L", (64, 64))
        ImageDraw.Draw(im).text((8, 8), ch, font=font, fill=255)
        return im.tobytes()

    tofu = glyph("")  # private-use code point: guaranteed missing
    chars = {c for name in FIXTURES for ln in styled(name) for c in ln[0] + ln[2] if not c.isspace()}
    missing = sorted(c for c in chars if glyph(c) == tofu)
    assert not missing, f"font has no glyph for {missing}"


if __name__ == "__main__":
    for check in (check_parse, check_wrap, check_render, check_font_covers_fixtures):
        check()
        print("ok", check.__name__)
