# Achievement and quest tooltips: how hard to add?

Question: can the bot also turn `[Achievement]` and `[Quest]` links in guild chat into Tooltip images, and is "achievements and Legacy things are the same on Forever" true?

Short answer: moderate, about 80-150 lines in `bot.py` plus fixtures and tests. The renderer already copes with most of the markup. The hard part is not drawing; it is knowing which kind of thing `[Name]` is. The "same on Forever" hunch is mostly refuted (see below).

Primary sources: live JSON fetched 2026-12-29 with the bot's User-Agent; samples saved outside the repo (scratchpad `samples/`: `ach_*`, `q_*`, `sug_*` files). Wowhead publishes no spec for these endpoints, so everything is observed, not documented.

## 1. What reaches the bot

- The bot only sees Discord message text and embed descriptions (`bot.py:408`) and matches `\[([^\[\]\n]{3,80})\]` (`bot.py:41`, same regex upstream: https://github.com/catagris/guild-chat-auto-link/blob/main/bot.py line 37). No ID is available; the in-game link is already flattened to `[Name]` by the time Discord shows it.
- In game the real hyperlinks carry IDs (https://warcraft.wiki.gg/wiki/Hyperlinks): `|Hachievement:achievementID:guid:completed:month:day:year:crit1:crit2:crit3:crit4|h[Level 110]|h` and `|Hquest:questID:questLevel:...|h[Hour of Reckoning]|h`. The bridge does not forward these. Not verified: exactly how Battle.net's guild-chat relay writes the text (it is a Blizzard feature with no public spec). README and `GLOSSARY.md` assume plain `[Name]`.
- Consequence: item, quest and achievement links look identical (`[Name]`), so the bot must resolve by name against Wowhead search, as it does for items today.

## 2. Wowhead endpoints

Search (`/<ver>/search/suggestions-template?q=`) returns typed results. Observed type ids: 3 item (`ITEM_TYPE`, `bot.py:46`), 5 quest, 10 achievement, 6 spell. Quest results carry no `icon`; achievement results do (`achievement_zone_elwynnforest`).

Tooltip endpoints, all `nether.wowhead.com/[<ver>/]tooltip/<kind>/<id>`:

| Kind | JSON keys | Icon in JSON | Quality |
|---|---|---|---|
| item | `name, quality, icon, tooltip, spells` | yes | yes |
| achievement | `icon, name, tooltip, tooltip2` (empty) | yes | no |
| quest | `name, tooltip` | no | no |

Unknown id: `{"error":"Entity not found"}` with HTTP 404 for achievement/quest (items in the existing notes returned 200; treat both as a miss).

## 3. Does Forever equal retail? Mostly no

Observed (retail = no prefix):

| Lookup | Result |
|---|---|
| achievement 6 "Level 10" | retail, `mop-classic`, `wotlk`: identical, "10 Points". `forever` and `classic`: 404 |
| achievement 2336 "Insane in the Membrane", 4477 "Looking For Many" | retail only; `forever` 404 |
| achievement 776 "Explore Elwynn Forest" | exists in both but differs: retail has "10 Points" and "Account-wide progress" and 11 criteria with ids `cr1685..`; Forever has no points line, criteria ids `cr123352..`, and a different list (adds Stormwind City, Forest's Edge, drops Westbrook Garrison) |
| achievement 40133 | Forever only (a `[DNT]` Season-of-Discovery entry); retail 404 |
| quest 176 "WANTED: Hogger" | both exist, text differs: Forever `Level 11`, "Slay the gnoll Hogger..."; retail `Level 1`, "Deal with 'The Hogger Situation'" |
| quest 28 "Trial of the Lake" | retail title gets "(Obsolete)"; Forever does not |
| quest 95991 "WANTED: Ghostmaw" | Forever only; retail 404. Quest 26000 is retail only |
| search `Level 10`, `Insane in the Membrane` on `/forever/` | no matching achievement (only `[DNT]` entries) |

So: IDs are not shared, and content is not identical, between Forever and retail. A single retail lookup would give wrong or missing results for a Forever guild. Reading of the user's hunch: "achievements are account-wide and the same everywhere" is true of retail-family versions (retail, MoP, WotLK return identical Level 10) but not of `forever`/`classic`, which have their own achievement set. I found nothing in the endpoints about a "Legacy" category; not verified what "Legacy things" meant.

Practical rule: keep using the one configured `WOWHEAD_VERSION` for all three kinds, as items do now (`bot.py:23-37`). Unlike items, there is no cross-version fallback that is safe.

## 4. Markup the renderer sees

Ran `parse_tooltip` and `draw_tooltip_image` on Forever 776, retail 4477, Forever quest 176 and 28 (all rendered without error; PNGs next to the samples).

Already handled: title in `b.q` (gold `#FFD100`, from `TEXT_COLORS["q"]`), `q0` grey spans/cells, `<br />` gaps, `Requirements:` as `span.q`.

Needs work:

1. **Two-column criteria list** (achievement 776): the list is a nested `<table>` whose `td` and `th` are two left-aligned columns of `<br>`-separated lines. `TooltipLines` treats `th` as the right-aligned side of ONE line, so the right column collapses into one misplaced entry ("Goldshire" paired with "Eastvale Logging Camp") and the other five right-hand entries vanish. Fix: render `td` lines then `th` lines as stacked lines (or true columns). Achievements with a single-column list (4477) are fine.
2. **Quest level** (`<th><b class="q0">Level 11</b></th>` on the title row): parsed into `right` of line 0, but `draw_tooltip_image` draws only `lines[0]["left"]` (`bot.py:202`), so the level is silently dropped. Small fix: draw `right` on the title row.
3. **Title colour**: achievements and quests are gold (`q`), not quality-coloured. `make_embed` uses `QUALITY_COLORS[item["quality"]]` (`bot.py:385`); these need a fixed colour and a `quality` default.
4. **Points / "Account-wide progress"**: `<span class="q0">10 Points</span>` sits on the title line (grey, title font) and `Account-wide progress` is a plain row. Renders acceptably; moving points to the right of the title is cosmetic.
5. **`&lt;Name&gt;` reward title** parses to `<Name>` fine.
6. **Icons**: achievements have an icon in the tooltip JSON and search result, usable with `ICON_URL` (`bot.py:38`). Quests have none; `icon()` already falls back to the question-mark icon (`bot.py:306-313`), or the quest could be drawn with no icon box.
7. **Not seen**: quest reward items, money, XP, and objectives with progress counts were absent from the samples. The anonymous tooltip appears to be a short summary only (description plus `Requirements:`), so there is less to draw than for items. A few more samples (a quest with rewards on retail, a meta-achievement) would be worth fetching before finalising.

## 5. Where the change lands

| Where | Change | Size |
|---|---|---|
| `bot.py` constants (`:34-39`) | `TOOLTIP_URL`/`ITEM_URL` become per-kind; add `quest`/`achievement` URL templates (`/<ver>/quest=<id>`, `/<ver>/achievement=<id>`; page URL pattern not fetched, same scheme as `item=`) | ~10 lines |
| `ItemResolver.resolve` (`:321-358`) | match search results of type 3, 5 or 10, record `kind`; tooltip fetch by kind; handle missing `quality`/`icon`; cache key must include kind (`:332`, name alone would collide) and old cache entries have no `kind` | ~30-40 lines |
| Ambiguity | decide a rule when one name matches several kinds (e.g. a quest and an item both called "Level Up"-style names, or "WANTED: X" duplicates across expansions). Today the first exact item wins; there is no signal in `[Name]` to pick | open question |
| `TooltipLines` (`:76-145`) | stacked `td`/`th` columns, only inside nested tables | ~15 lines |
| `draw_tooltip_image` (`:200-204`) | draw title row `right` | ~5 lines |
| `make_embed`, `run_test`, dedupe by `item["id"]` (`:365`) | colour by kind; dedupe on `(kind, id)` because ids are only unique per kind | ~10 lines |
| `test_tooltip.py`, `fixtures/` | add `forever_achievement_776`, `forever_quest_176` JSON and asserts | ~30 lines |
| `GLOSSARY.md`, README | "Item link" is item-only wording: rename or add terms; mention `MAX_ITEMS_PER_MESSAGE` now counts all kinds | docs |

## 6. Risks and open questions

- **False positives.** The bot currently stays silent unless a bracket exactly matches an item name. Adding quests (many thousands, often common phrases) and achievements raises the chance that casual `[text]` matches. Mitigation: prefer items first, then achievements, then quests; or require exact name only (already the rule).
- **Name collisions across kinds and across duplicate quests** (retail has many quests with identical titles; search order is Wowhead's). Without the link's ID the bot may show the wrong one. Fix would need the raw hyperlink, which the bridge doesn't send.
- **Forever has an incomplete achievement set** (Level 10 absent), so a guild can link an achievement the bot cannot find; it then stays silent like a miss.
- **Rate**: three kinds per message multiply search calls only if each kind is searched separately; one search covers all types, so cost is unchanged.
- **Unofficial endpoints** (same caveat as `README.md` Notes).

## Verdict

Moderate, not large: one small refactor to make `resolve` kind-aware, two renderer fixes, fixtures and tests. Roughly a day including review. The riskiest part is name-based matching, not rendering.

## Not verified

- Battle.net guild-chat relay's exact Discord text for achievement and quest links.
- What "Legacy things" refers to; no Legacy-specific field was seen in any response.
- Quest tooltips with rewards, achievement meta lists, and `classic`/`tbc`/`cata` per-version differences beyond the IDs listed above.
- Wowhead page URL patterns for quest/achievement in `/forever/` (assumed to follow `item=`).
