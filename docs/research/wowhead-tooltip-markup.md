# Wowhead tooltip markup: retail vs WoW Forever

Answers issue #4. Primary source: the live JSON returned by
`https://nether.wowhead.com/tooltip/item/<id>` (retail) and
`https://nether.wowhead.com/forever/tooltip/item/<id>` (Forever), fetched 2026-11-29 with the bot's
User-Agent. Response shape for both: `{"name","quality","icon","tooltip":"<html>"}`; unknown ids return
`{"error":"Entity not found"}` (HTTP 200). Wowhead publishes no spec for this markup, so everything
below is observed, not documented. Rows marked "not observed" were not found in any sample.

Hex colours in the "Proposed visual role" column are my proposals from the in-game/Wowhead stylesheet convention, not values present in the API response (the API ships class names only, apart from retail inline name-description colours).

Samples: Forever 19019 Thunderfury, 13262 Ashbringer, 18348 Quel'Serrar, 14551 Edgemaster's Handguards,
6948 Hearthstone, 3010 Fine Sand, 10399 Blackened Defias Armor, 22001 Spaulders of Heroism.
Retail 19019, 13262, 207783 Cruel Dreamcarver, 16795 Arcanist Crown, 100032 Tyrannical Gladiator's Silk
Trousers, 124033 Torch of the Damned, 128862 Ebonchill, 215132 Marvelous Mood Ring, 215134 Fractured
Gemstone Locket, 42944 Balanced Heartseeker, 140038 Dusty Focusing Crystal.

## Overall skeleton (identical in both sections)

```
<table><tr><td>                      <- block 1: name .. stats .. durability, class/race lists
  <b class="qN">Name</b>
  <span class="q"><br>Item Level <!--ilvl-->N</span>
  <br>Binds when picked up
  <table width="100%"><tr><td>Slot</td><th><span class="q1">Armor/Weapon type</span></th></tr></table>
  stats ... <br>Durability a / b
</td></tr></table>
<table><tr><td>                      <- block 2: requires, effects, flavor, set, sell price
  Requires Level N<br> ... effects ... flavor ... sell price
</td></tr></table>
```

Lines are separated by `<br>` (or `<br />`). Numbers are wrapped in HTML comments (`<!--rtg32-->2`,
`<!--stat7-->+8`), which `tooltip_to_text` already strips. Comments are also stable markers a
renderer can use instead of CSS classes (see "Useful comment anchors").

## Structure catalogue

| Structure | HTML / classes seen | Forever | Retail | Proposed visual role |
|---|---|---|---|---|
| Item name / quality | `<b class="q0">`..`<b class="q7">` | q0 (Fine Sand), q1-q5 seen | q0-q7 seen (q6 Ebonchill, q7 Balanced Heartseeker) | Title line, bold, coloured by quality: q0 grey, q1 white, q2 green, q3 blue, q4 purple, q5 orange, q6 artifact tan `#E6CC80`, q7 heirloom cyan `#00CCFF` (matches `QUALITY_COLORS`). Left aligned. |
| Name description line | `<!--ndstart-->` ... `<!--ndend-->`; retail only has content, e.g. `<span style="color: #00FF00">Mythic</span>` or `Season 14`, `Starlight Crafted` | empty | present (inline hex colour) | Small line under title, use the inline `color:` hex; indent 0. |
| Item level | `<span class="q">Item Level <!--ilvl-->N</span>`; low-level items add `whtt-extra whtt-ilvl` | present | present | Gold/yellow `#FFD100`, left. (`q` is the default light-yellow text colour.) |
| Binding | plain text after `<!--bo-->`: `Binds when picked up`, `Binds when equipped`, `Unique`, `Unique-Equipped`; retail also `<span class="q7">Binds to Warband</span>` | text only | text + q7 | White, left. Warband line cyan. |
| Two-column row (slot / type) | `<table width="100%"><tr><td>Waist</td><th><span class="q1">Leather</span></th></tr></table>` | yes (Main Hand, One-Hand, Hands/Mail, Shoulder/Plate) | yes; retail neck/ring have an empty `<span class="q1"></span>` in the `th` | `td` white left, `th` white right-aligned, same line. Empty `th` means no right column. |
| Weapon damage / speed row | `<table width="100%"><tr><td><span><!--dmg-->44 - 115 Damage</span></td><th>Speed <!--spd-->1.90</th></tr></table>` then `<!--dps-->(41.84 damage per second)` | yes | yes | Same two-column rule: damage left, speed right. DPS line left, white. |
| Armor / base stats | `<span><!--amr-->201 Armor</span>`, `<span><!--stat3-->+5 Agility</span>`, `<br>` separated | yes | yes | White, left. |
| Secondary / rating stats | `<span class="q2">+<!--rtg32-->2 Critical Strike</span>` | Forever uses `rtg83/93/96/103` only inside Equip lines | yes (rtg24/25/32/36/40/49) | Green `#1EFF00`, left. |
| Resistances | bare text `<br>+8 Fire Resistance` between `<!--rs-->` and `<!--e-->` | yes | yes (low-level scaled) | White, left. |
| Durability | bare text `<br>Durability 125 / 125` after `<!--ps-->` | yes | yes (sometimes after a `<br /><br />`) | White, left. |
| Requires line | bare text `Requires Level <!--rlvl-->60<br>` (position varies: top of block 2 on Forever; after Use text or before set block on retail). Skill/rep requirements (`Requires X (n)`) not observed in these samples | yes | yes | White, left. Never coloured red here (the API cannot know the viewer). |
| Class / race restriction | `<div class="wowhead-tooltip-item-classes">Classes: <a class="c1">Warrior</a>, ...</div>` and `wowhead-tooltip-item-races` with `<a class="q1">` | classes seen (Quel'Serrar) | classes + 17 races seen | `Classes:` label white; names in class colour (`c1` .. `c12`, e.g. mage `#3FC7EB`). Race names white. Left. |
| Equip / Use / Chance on hit | `<span id="useTextN" class="q2">Equip: <!--useEffect..--><a href="/forever/spell=.." class="q2">text</a></span>`. Prefix word is part of the text: `Equip:`, `Use:`, `Chance on hit:`. Some Equip lines are bare `<span class="q2">Equip: ...</span>` with no `a`. Cooldown is plain text after the `a` (`(1 Min Cooldown)`) | yes | yes; retail can nest `<a><a>` (Ashbringer 13262) | Green `#1EFF00` for the whole line including the link text, left, no underline. |
| Flavor text | `<span class="q">&quot;Blade of the Scarlet Highlord&quot;</span>` (note the literal quotes as `&quot;`), always after the effect lines and before the sell price | yes (Ashbringer, Quel'Serrar) | yes (Ashbringer, Ebonchill) | Gold `#FFD100` (same `q` colour as item level), left, optionally italic. Detect by `class="q"` span with quote chars. Not distinguishable from item level by class alone: use the quote marks or position. |
| Sell price | `<div class="whtt-sellprice">Sell Price: <span class="moneygold">25</span> <span class="moneysilver">53</span> <span class="moneycopper">55</span></div>`; coins omitted when zero | yes | yes | White label, then number + coin icon / colour: gold `#FFD100`, silver `#C0C0C0`, copper `#B87333`. Left. |
| Max stack | `<div class="whtt-extra whtt-maxstack">Max Stack: 5</div>` | yes | not observed | White, left. |
| Wowhead-only extras | `<div class="whtt-extra whtt-droppedby">Dropped by: X</div>`, `whtt-dropchance` | yes (Defias set item) | yes | Wowhead site additions, not in-game tooltip text. Recommend dropping from the image, or render as dim grey. |
| Sockets | `<br /><br><a href="/items/gems?filter=81;9;0" class="socket-prismatic q0">Prismatic Socket</a>` one `a` per socket, between `<!--e-->` and `<!--ps-->` | not observed (no socketed Forever item found) | yes; classes `socket-prismatic`, and for artifacts `socket-relic-frost`, `socket-relic-arcane` | Grey `#9D9D9D` line, left, with a small socket-coloured icon if available. The `q0` class gives the grey. |
| Socket bonus | `<!--sb--><span class="q0">Socket Bonus: +<!--ee18:..-->2 Versatility</span>`; may contain an `a` | not observed | yes | Grey `#9D9D9D`, left (inactive style, because the API never reports gems). |
| Set header | `<span class="q"><a href="/forever/item-set=161/defias-leather" class="q">Defias Leather</a> (0/5)</span>` | yes | yes | Gold `#FFD100`, left. Counter `(0/N)` always 0. |
| Set piece list | `<div class="q0 indent"><span><!--si10399--><a href="/item=..">Name</a></span><br />...</div>` | yes | yes (retail `si` comment lists many ids, `si88253:84413:...`) | Grey `#9D9D9D`, **indented** (`indent` class, about 1 tab / 2 spaces), one piece per line. All pieces grey because the API cannot know what is equipped. |
| Set bonuses | `<span class="q0"><span>(2) Set : <a href="/spell=..">Haste increased by 5%.</a></span><br />...</span>` | yes | yes | Grey `#9D9D9D`, left. Always `q0` (inactive); there is no active (`q2`) variant in anonymous responses. |
| Legacy set note | `<span class="q8">Legacy Set: Bonus is inactive</span>` | not observed | yes (Arcanist Crown, Gladiator's Regalia) | `q8` is not a quality; Wowhead styles it red. Use red `#FF2020`, left. |
| Upgrade / Socket-bonus-style retail lines | `Upgrade Level` text not observed in any scanned retail item (anonymous tooltip has no upgrade track) | n/a | not observed | Nothing to map. Revisit if retail support is wanted for bonus-id items. |

## Forever vs retail: what actually differs

1. Link paths: Forever hrefs carry the `/forever/` prefix (`/forever/spell=...`), retail has none. Irrelevant for the image.
2. Forever tooltips are Classic-style: flat stats, numeric `Equip:` effects, `Item Level` equals the original item level (Thunderfury 80 vs retail scaled 40), and the sets list `(2)/(3)/(4)...` bonuses.
3. Retail adds: modern secondary stats as `q2` rating spans, non-empty name-description line, `Binds to Warband` (`q7`), `Legacy Set` (`q8`), sockets and socket bonus, artifact relic slots, up to 17 race names, empty-`th` slot rows for neck/ring.
4. Retail values scale to the player's level when no level is given: the same item id (19019, 13262) returns different levels, damage and text in each section. Retail 13262 turns Ashbringer's proc into an `Equip:` line.
5. Money spans, two-column tables, `q` flavor text, `q2` effects, set `div.q0.indent` and `whtt-*` divs are the same in both.

## Useful comment anchors (stable, class-independent)

`<!--nstart-->/<!--nend-->` name, `<!--ilvl-->`, `<!--bo-->`, `<!--rf-->` before stats, `<!--dmg-->`, `<!--spd-->`,
`<!--dps-->`, `<!--amr-->`, `<!--statN-->`, `<!--rtgN-->`, `<!--ebstats-->..<!--egstats-->` (bonus stat block),
`<!--rs-->..<!--e-->` resistances, `<!--ps-->` end of sockets/stats, `<!--sb-->` socket bonus, `<!--rr-->`/`<!--rlvl-->`
requires, `<!--useText:..-->` effects, `<!--si..-->` set pieces, `<!--pvpEquip-->` before sell price. The current
function discards all comments before parsing (`re.sub(r"<!--.*?-->", "", ...)`), so a renderer that wants anchors must
parse before that line.

## What `tooltip_to_text` flattens or drops

- All colour (`q0`..`q8`, `qN` on stats and effects, `cN` class colours, inline `style="color:#..."` on retail
  name descriptions): everything becomes one plain text colour.
- Right alignment: the two-column table is turned into `Left · Right` on one line via the `</td>\s*<th>` rule. This
  works for slot rows and the damage/speed row, but the `strip(" · ")` also eats a leading or trailing `·`.
- Indentation of the set piece list (`div.q0.indent`): lost, so set pieces look like body text.
- Flavor text is kept but not distinguished from stats (quotes are the only cue).
- Sockets and socket bonus survive as text but with no socket colour or inactive styling.
- Money spans are converted to `25g 53s 55c` text (coin colours and icons lost).
- The `whtt-droppedby` / `whtt-dropchance` divs are kept as normal lines, so "Dropped by: ..." appears in the embed.
- First line is removed only when it equals the item name; the retail name-description line (`Mythic`, `Season 14`)
  stays as line 1 after the name is dropped, with no styling.
- `<br><br>` blank lines are collapsed (the `if line` filter), so retail's spacing around the socket block is lost.
