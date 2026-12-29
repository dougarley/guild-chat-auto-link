# Guild Chat Auto Link

A small Discord bot for guilds that bridge World of Warcraft guild chat into
Discord. Item, quest and achievement links arrive in Discord as plain `[Name]`
text; this bot looks each one up on Wowhead and posts an embed with a link to its
Wowhead page and a Tooltip image: its tooltip drawn to look like the in-game one.
Items are coloured by quality, quests and achievements gold. If the image
can't be drawn, it gets a Text embed: the tooltip as text with the icon
instead (quests have no icon).

```
Chris: [Murloc Scale Belt]

  Murloc Scale Belt                 -> wowhead.com/forever/item=5780
  Item Level 18
  Binds when equipped
  Waist · Leather
  42 Armor
  +2 Strength
  +3 Agility
  Durability 20 / 20
  Requires Level 13
  Sell Price: 2s 60c
```

- Only exact name matches get a response, so `[lol]` is ignored. When a name
  fits several things, an item wins over an achievement, and an achievement over
  a quest ([ADR 0002](docs/adr/0002-resolve-links-by-name-with-kind-priority.md)).
- Up to 5 links per message, combined into one post.
- Lookups are cached on disk.

Built for WoW Forever; set `WOWHEAD_VERSION` for other game versions.

## Changes in this fork

This is a fork of [catagris/guild-chat-auto-link](https://github.com/catagris/guild-chat-auto-link).
Upstream posts a Text embed for every item. This fork adds:

- **Tooltip images.** Discord embeds can't colour individual lines or change
  fonts, so a text embed never looks like the in-game tooltip. Each item's
  tooltip is now drawn as a PNG with Pillow (navy box, quality-coloured name,
  green effects, gold flavour text) and attached to its embed, on all three
  output paths (reply, `WEBHOOK_URL`, `OUTPUT_CHANNEL_ID`). Why an image rather
  than other options: [ADR 0001](docs/adr/0001-tooltip-as-image.md).
- **Text embed fallback.** If an image can't be drawn (missing font, odd
  tooltip HTML, a render taking over 2 s), that item gets upstream's Text embed;
  the bot never fails to answer because of drawing.
- **Fonts.** WoW's tooltip font, Friz Quadrata, is commercial and can't be
  shipped here, so the free look-alike Marcellus is bundled (`fonts/`, OFL). A
  licensed Friz Quadrata dropped in the gitignored `fonts/local/` is used
  instead. See [Tooltip font](#tooltip-font).
- **Checks.** `test_tooltip.py` renders saved Wowhead tooltips from
  `fixtures/` offline, and the Docker build runs it so a broken renderer fails
  the build instead of the bot. `--test` also saves the PNGs.
- **Quests and achievements.** Upstream only links items. Quests are drawn
  without an icon, like in game; achievement criteria are drawn in two columns.
  WoW Forever's Legacy-point goals are achievements, so they work too.
- **Cache.** `item_cache.json` entries now keep the raw tooltip HTML the
  renderer needs. Old entries fetch it once; upstream code ignores the field.
- **Project docs.** `GLOSSARY.md` (shared vocabulary such as Tooltip image and
  Text embed) and `docs/agents/` (issue tracker and triage labels for this fork).

## 1. Create the Discord bot

1. https://discord.com/developers/applications -> **New Application** -> **Bot**.
2. Enable **Message Content Intent**.
3. **Reset Token** and copy the token.
4. **OAuth2 -> URL Generator**: scope `bot`; permissions View Channels, Send
   Messages, Embed Links, Read Message History. Open the URL and add the bot to
   your server.
5. Get the guild-chat channel's ID: Discord Settings -> Advanced -> Developer
   Mode, then right-click the channel -> Copy Channel ID.

## 2. Configure

| Variable | Required | Meaning |
| --- | --- | --- |
| `DISCORD_TOKEN` | yes | Bot token from step 1. |
| `CHANNEL_IDS` | no | Channel ID(s) to watch, comma separated. Empty = all channels. |
| `WOWHEAD_VERSION` | no | Wowhead section: `forever` (default), `classic`, `tbc`, ... Empty = retail. |
| `WEBHOOK_URL` | no | Post through this webhook instead of replying. |
| `OUTPUT_CHANNEL_ID` | no | Post in this other channel instead, with a link back to the message. |
| `MAX_ITEMS_PER_MESSAGE` | no | Default 5. Counts links of every kind. |

### Battle.net-linked channels

Discord does not let bots post in channels linked to WoW guild chat through
Battle.net. The bot can read them, but replies fail with
`403 ... error code: 20062`
([discord-api-docs#8628](https://github.com/discord/discord-api-docs/issues/8628),
closed as by design). Use one of:

- `WEBHOOK_URL`: create a webhook on the linked channel (Edit Channel ->
  Integrations -> Webhooks) and paste its URL. Posts appear in Discord only,
  not in game.
- `OUTPUT_CHANNEL_ID`: post the embeds in an ordinary channel such as
  `#item-links`.

If neither is set the bot replies directly, which is right for normal channels.

## 3. Run

### Docker Compose

```sh
cp .env.example .env   # fill in the values
docker compose up -d --build
```

### Portainer / TrueNAS (no build step)

Copy `bot.py`, `requirements.txt`, `fonts/`, `test_tooltip.py` and
`fixtures/` to a folder on the server, then add a stack:

```yaml
services:
  guild-chat-auto-link:
    image: python:3.13-slim
    restart: unless-stopped
    working_dir: /app
    volumes:
      - /path/on/server/guild-chat-auto-link:/app
    environment:
      DISCORD_TOKEN: "paste-token-here"
      CHANNEL_IDS: "paste-channel-id-here"
      WEBHOOK_URL: "paste-webhook-url-here"
      WOWHEAD_VERSION: forever
      PYTHONUNBUFFERED: "1"
    command: sh -c "pip install -q -r requirements.txt && python bot.py"
```

`WEBHOOK_URL` is for a Battle.net-linked channel. Swap it for
`OUTPUT_CHANNEL_ID` to post in another channel, or remove it for an ordinary
channel, where the bot replies directly.

Changing a setting means updating the stack; restarting the container only
reloads `bot.py`.

#### Updating the bot

1. Copy `bot.py`, `requirements.txt`, `fonts/`, `test_tooltip.py` and
   `fixtures/` to `/mnt/user/appdata/guild-chat-auto-link/`.
2. Restart `guild-chat-auto-link-wow-guild` and
   `guild-chat-auto-link-wow-forever`.
3. Check the Tooltip image drawing in each container:
   `docker exec <container> python test_tooltip.py`.

Keep the check out of the start command: if drawing breaks, the bot
still runs and posts Text embeds.

### Tooltip font

Tooltip images use the bundled Marcellus font. To use WoW's own font,
Friz Quadrata, put a licensed copy (`.otf` or `.ttf`) in `fonts/local/` next
to `bot.py` and restart. That folder is gitignored because the font can't be
redistributed. Pick the regular cut with lining figures: an "OS" (old-style
figures) file makes numbers like `+9` and `20` sit unevenly.

## Test without Discord

```sh
uv run --with aiohttp --with pillow bot.py --test "[Boots of Valor]"
```

This prints each Link and saves its Tooltip image as `<name>.png` in
the current folder. `python test_tooltip.py` runs the offline Tooltip image checks.

## Notes

Data comes from Wowhead's search-suggestion and tooltip endpoints, which
are not an official API and may change.

## License

Copyright (c) 2026 William Wilkins. Licensed under the [GNU AGPL-3.0](LICENSE): you may use and modify this, but anything built on it, including a hosted version, must publish its source under the same licence.
