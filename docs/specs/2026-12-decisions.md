# December Spec: Jakob's Decisions

Answered in chat on 2026-12-10. These override the audit's and the spec's defaults.

## Audit (section 5)

| # | Decision |
| --- | --- |
| 1 | Adopt the unwritten rules U-1 to U-12 into DESIGN.md |
| 2 | Update the stale docs to match the code (D-5, D-6, A-1, A-2) |
| 3 | One purple button per wizard page (Next); Read My Keybinds, Add, and Run Speed Test become raised buttons. Same rule for the Keybind Builder |
| 4 | Add an `info` color for mining's Rare blue; derive `warning_wash` and `accent_hover` for the stylesheet's loose hex values |
| 6 | Spec placements S-1 to S-6 as proposed |
| 7 | Adopt the drafted sections 11 to 15 into DESIGN.md as written (he can change them later) |

## Wording (audit W-1 to W-15)

| Item | Decision |
| --- | --- |
| W-1 OCR page description | Keep the current text |
| W-2 Sequences Add tooltip | Change to "Combines sequences into a new one." |
| W-3 Tour, "Enjoy the flight!" | Keep the ! |
| W-4 Donations "Thanks for thinking of it!" | Keep the ! |
| W-5 Browse… | Change to "Browse" |
| W-6 Overlays page description | Keep |
| W-7 Confirmation phrase hint | Remove the hint |
| W-8 Confirm risky commands hint | Keep |
| W-9, W-11 to W-13, W-15 | Make the punctuation and capitalization fixes |
| W-10 Custom Voices hint | Keep |
| W-14 Keybind(s) | Keep |

The kept lines go in `tests/copy-allow.txt` for good, with "Jakob's call" as the reason.

## Spec questions

| Q | Decision |
| --- | --- |
| Q1 | Slow only the breath, not the infall swirls |
| Q2 | **Ask every time** keybinds are applied: edit actionmaps.xml directly (game closed, backed up) or save a layout file to import. Overrides the default |
| Backups | **Keep only the original plus the file from before the latest change** (not 30). Changes `KEEP` in `dudecmd/binds/backups.py` on `epic-a-core` |
| Q5 | "Keybind Builder" |
| Q7 | VKB Gladiator NXT EVO L/R, Virpil Constellation Alpha, Thrustmaster T16000M + TWCS |
| Q8 | Community layout research: a time-boxed report only |
| Q9, Q16 | **The Contract Board and Price Check live in overlays only**, with no tab or panel in the main window. Overrides the default. D6 ("in the main window first, so it's testable before the overlay exists") has to change: build the overlay earlier, or test through a dev-only window |
| Q11 | Read on Accept on by default once OCR is on |
| Q12 | Overlays stay separate windows arranged together |
| Q14 | A pinned note shows only in the layout it was pinned in |
| Contexts | Ship, ground vehicle, and on-foot binds may share a combo; global maps never share. Matches the draft `contexts.json` |

Answered later the same day:

| Q | Decision |
| --- | --- |
| Q3 | README and ARCHITECTURE.md, once Epic A ships: "It reads the game's files and leaves them alone, unless you apply a suggested keybind. Then it backs up your keybinds first, and asks how to apply it." Until then the old line stays true |
| Q4, Q10, Q13 | He shares his actionmaps.xml, his Game.log files, and his Joystick Gremlin profile. Read locally only; anything kept in the repo has names and ids replaced |
| Q6 | The two purposes are "Hands" and "Voice & Macro Pad" |
| Q15 | No email needed: UEX's API page says it's free to use for open or closed, paid or free projects. Still be a good citizen (7B.7: no bulk dumps, User-Agent, attribution) |

No spec questions are open.

A8 (from `2026-12-a8-layers.md` on `epic-a-core`):

| Proposal | Decision |
| --- | --- |
| Soften the lone-modifier (−6 → −1) and per-modifier (−3 → −1.5) weights | Yes, done |
| Allow Shift + F1 to F12 for numbered sets | No: F keys stay out entirely |
| An optional Layer Template from his patterns | Yes, optional, in the Keybind Builder (Epic B) |

## Later decisions

- 2026-12-10: Suggestions never use an F key (F1 to F24) in any combo, the letter F, or
  the player's own interact key (on foot or in a seat), with or without modifiers. A key
  the player picks themselves is still allowed. On `epic-a-core`.
