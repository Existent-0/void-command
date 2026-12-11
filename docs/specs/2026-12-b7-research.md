# B7: what players commonly put on their sticks (research spike)

Time-boxed, report only (decision Q8). No layout was downloaded, copied or stored, and
nothing here ships. Checked 10 December 2026.

## Where players share stick layouts

| Source | What it is | License |
|---|---|---|
| Subliminal's Curated Bindings (`github.com/Subs-Curated-Bindings`, docs at `subs-curated-bindings.github.io`) | The most active set: one author's curated layouts for VKB Gladiator NXT pairs, VKB STECS, Gunfighter, Thrustmaster SOL-R, Virpil, MOZA. Updated for 4.8; ships a "clear bindings" layout per patch | None stated on the layout repos (all rights reserved); only its SC-FFB tool is GPL-3.0 |
| RSI Spectrum, Hardware forum | Threads with exported XML per stick and patch (Virpil Alpha HOSAS 3.14, X56 3.4.2, Buzzz Killer's VKB set, Aradayn's 4.0 Virpil) | Forum posts; no license. Most are years and many patches old |
| Nexus Mods (Star Citizen) | A few binding files and kneeboards | Per-file author terms |
| starizen.org, hotashelper.com | Sites to upload and view profiles | Site terms; whether starizen.org is still active wasn't confirmed |
| `jllamas/StarCitizenActionMaps` and similar GitHub repos | Personal layouts | No license; last updated 2016 |

## What that means for "Popular choice" hints

- **Too few independent layouts.** The current, maintained layouts come mostly from one
  curator. A figure like "62% put Landing Gear on a hat" would mostly be one person's
  taste, and would read as a crowd's.
- **Most are out of date.** Forum layouts mostly predate 4.0; the game renamed and added
  actions since, so their numbers wouldn't line up with today's actions.
- **Licensing.** Almost nothing carries a license. Counting where binds sit is a fact, not
  a copy, but the spec asks to record each source's license, and the honest record here
  is "none", from very few sources.
- **Devices vary.** Button numbers differ by stick and by firmware profile, so stats need a
  device map per model (B6), and none ship yet.

## Recommendation

Don't build `popular.json` now. Better options, in order:

1. **Ask the players.** Void Command's own users could opt in to sharing counts (never
   files) from the Keybind Builder: which essentials went on a hat, a trigger, a Modifier.
   That's current, per device, and consented. It needs a privacy decision from Jakob first.
2. **Link, don't copy.** For players who want a full ready-made set, the Import a Layout
   File flow (B5) already works with Subliminal's exports; the guide could point there.
3. **Revisit** if a large, licensed collection appears (for example a site with an open
   data export).

🛑 Jakob decides. Nothing ships from this spike.
