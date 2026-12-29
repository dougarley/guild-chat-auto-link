# 2. Resolve Links by name, with a Kind priority

Date: 2026-12-29
Status: accepted

A Link reaches the bot as a bare `[Name]`: the bridge drops the in-game
hyperlink's ID and Kind, so items, quests and achievements look identical.
We resolve each Link by exact name in the Game version's Wowhead section and,
when several entities share the name, post one: item, then achievement, then
quest, then Wowhead's own order within a Kind. This keeps every existing item
result unchanged.

## Considered options

- **Post every match:** noisy, and duplicate quest titles across expansions
  would flood the channel.
- **Post nothing when ambiguous:** WoW Forever lists each Legacy-point
  achievement twice under the same name, so these would never post.
- **Fall back to retail when the Game version has no match:** retail and Forever
  quests and achievements differ in IDs and text, so a fallback would show
  wrong details.

## Consequences

- A name shared across Kinds always shows the higher-priority one; the other
  can't be linked.
- Exact-name matching is the only guard against casual `[text]` in chat
  matching a quest title. Revisit if it gets noisy.
