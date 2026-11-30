# 1. Draw the Tooltip as an image

Date: 2026-11-29
Status: accepted

## Context

Upstream posts each item as a Text embed. Discord embeds can't colour single
lines or change fonts, so the post looks nothing like the in-game Tooltip,
where quality colour, green Equip/Use lines and gold flavour text carry meaning.

## Decision

Render the Tooltip as a PNG with Pillow from Wowhead's tooltip HTML (keeping
its `q0`-`q7` line classes) and attach it to the embed with
`attachment://`. The embed keeps its clickable title and Wowhead link. If
drawing fails or takes over 2 s, the item falls back to the Text embed.

Bundle Marcellus (OFL) as the font, since WoW's Friz Quadrata is commercial;
use a licensed Friz Quadrata from the gitignored `fonts/local/` when present.

## Rejected

- **ANSI code block:** about 8 colours, monospace only, unreliable on mobile.
- **Headless browser screenshot of Wowhead's tooltip:** ~500 MB container and
  fragile.

## Consequences

- Adds `pillow` and a `fonts/` folder to every deployment.
- Rendering can break on unusual tooltip HTML, hence the Text embed fallback
  and `test_tooltip.py` with saved fixtures, run in the Docker build.
