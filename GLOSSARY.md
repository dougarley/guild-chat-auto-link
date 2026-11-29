# Guild Chat Auto Link

A Discord bot that turns item names written in bridged WoW guild chat into Wowhead item details.

## Language

**Item link**:
An item name in square brackets, such as `[Murloc Scale Belt]`, in a bridged chat message.
_Avoid_: item tag, bracket

**Game version**:
Which WoW release a bot instance serves (retail, WoW Forever, Classic, TBC, ...). Set once per deployment, it decides which Wowhead section every item is looked up in.
_Avoid_: flavor, realm type

**Tooltip**:
An item's in-game details panel: its name, stats, effects, flavor text and sell price.
_Avoid_: item card, item info

**Tooltip image**:
A picture of a Tooltip drawn to look like the in-game panel and posted in Discord.
_Avoid_: tooltip render, screenshot

**Text embed**:
An item's Tooltip shown as text in the description of a Discord embed, with its icon as the thumbnail; what an item gets when its Tooltip image can't be drawn.
_Avoid_: fallback embed, plain embed
