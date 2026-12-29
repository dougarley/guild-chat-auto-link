# Guild Chat Auto Link

A Discord bot that turns item, quest and achievement names written in bridged WoW guild chat into Wowhead details.

## Language

**Link**:
A name in square brackets, such as `[Murloc Scale Belt]`, in a bridged chat message, naming an item, quest or achievement. A Link carries only the name, never its Kind.
_Avoid_: item link, item tag, bracket

**Kind**:
What a Link refers to: an item, a quest or an achievement. When one name fits several, item beats achievement and achievement beats quest. WoW Forever's goals that grant Legacy Points are achievements, not a Kind of their own.
_Avoid_: type, category, legacy goal

**Game version**:
Which WoW release a bot instance serves (retail, WoW Forever, Classic, TBC, ...). Set once per deployment, it decides which Wowhead section every Link is looked up in, whatever its Kind.
_Avoid_: flavor, realm type

**Tooltip**:
The in-game details panel for a Link: an item's name, stats, effects, flavor text and sell price; a quest's level, summary and requirements; an achievement's description and criteria.
_Avoid_: item card, item info

**Tooltip image**:
A picture of a Tooltip drawn to look like the in-game panel and posted in Discord.
_Avoid_: tooltip render, screenshot

**Text embed**:
A Tooltip shown as text in the description of a Discord embed, with its icon, if it has one, as the thumbnail; what a Link gets when its Tooltip image can't be drawn.
_Avoid_: fallback embed, plain embed
