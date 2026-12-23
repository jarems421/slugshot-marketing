# Game truth sheet (for marketing claims)

Checked against `../slugshot` on 2026-12-23: commit `ea46f56` (2026-12-22) plus about 219 uncommitted files, and `docs/status.md` as it stood that day. The game changes daily: re-check `status.md` before scripting a mechanic, and verify it in the current build before filming. `ss roblox build --check` says whether our filming copy is behind the game.

Labels: **OK** = safe to say/show. **CAPTURE** = only with real footage from the current build. **FICTION** = only as an obvious story or skit (an on-screen label is needed only where staged footage could pass for real gameplay). **NO** = don't use.

## Claims

Knowledge-bank entries quote the claim column word for word: after rewording a claim, run `ss kb validate`.

| Claim | Label | Why |
|---|---|---|
| Slugshot is a Roblox creature-combat game where you shoot slugs from a blaster | OK | Core of `vision.md` and the built game place |
| Slugshot is out / play now | NO | Nothing is published; publishing needs the owner. Use release-timing or follow CTAs |
| Floppy is a small, soft starter-style slug | OK as framing | Final design; "underdog" is a narrative choice, not a game rule |
| Floppy transforms or uses an ability | NO | "Final design; never transforms, so it has no abilities" |
| Floppy belly-flops and hops back into its burrow after a shot | CAPTURE | In the game |
| Floppy deals light damage (7 of 100 HP) with no knockback; the weakest slug, not a useless one | CAPTURE | Owner raised it from 5 to 7 on 2026-11-01. Build-dependent: re-check before stating a number |
| Floppy does nothing / deals zero damage | NO | Contradicts the build. OK only as an obviously exaggerated joke, never as a game fact or Floppy's defining line |
| Slugs transform mid-flight when fired (Inferno, Aquabeek, Boon Doc, Tormato, Phosphoro, Rammstone) | CAPTURE | Transformed forms are in the game place. Tazerling and Arachnet have them too since December |
| Each slug has a Q main and E passive ability | CAPTURE, per slug | See the slug table: some are built, some are range-only, Tazerling's aren't built |
| The lobby: glowing cavern, Slug Grove, portals, volcano | CAPTURE | Heavily reworked in December; the owner's review of the latest pass is still open. 24 resident slugs live in the grove |
| Training happens in Ember Hollow, a lantern-lit cave with a shooting range and a floating-rock parkour lap | CAPTURE | Replaced the old training island on 2026-12-22. The owner approved the look; fixes from their first play await a verdict |
| 1v1 PvP match | CAPTURE | Cinder Rift 1v1 is a greybox. Film a real two-player round before claiming it; most effects haven't been seen with two real players |
| Slugs beat each other by element (fire, water, rock ...) | NO until verified | An element chart is confirmed on paper; check the build before saying it |
| 14 slugs | Avoid | Roster plan (12 acceptable at launch). Nine are in the game place |
| Veylume, an open world where you catch wild slugs | NO | Planning only: story and three area layouts exist on paper, nothing in Roblox. Don't tease it without the owner |
| "In my world, your slug decides your rank" etc. | FICTION | Not a game rule |
| Anything implying free Robux, fake "banned" features, or AI scenes as gameplay | NO | Roblox advertising standards / research PDF |

## Slugs in the game place

Damage is per direct hit out of 100 HP and still being tuned: don't put numbers in a script without checking `experiments/combat/shared/init.luau`.

| Slug | Damage | Abilities (Q main / E passive) | State on 2026-12-23 |
|---|---|---|---|
| Floppy | 7 | none, ever | final |
| Inferno | 25 | Dragon's Breath / Fire Curtain | built; the fire's look is being reworked, so film late |
| Rammstone | 22 | Shove Punch / Rock Wall | punch direction approved; both range-only, Rock Wall review pending |
| Aquabeek | 20 | Crashwave / Mistbank | Crashwave approved in November and reworked since; Mistbank rebuilt after the owner rejected the first look. Both verdicts pending |
| Tormato | 18 | Tornado / Updraft | playable in the range, owner still testing |
| Boon Doc | 15 | Mending Shot / Healing Spring | built, looks approved |
| Phosphoro | 15 | Flash / Lantern | built |
| Tazerling | 15 | Chain Lightning / Livewire | **abilities not built**; model, transformation and claw slash are in (slash approved, larger form pending) |
| Arachnet | 15 | Snapbind / Silkline | designs final; abilities in the range since 2026-12-23, verdict pending, icons rejected and being redone |

Not in the game yet: Frostcrawler, Vinedrill, Flatulorhinkus, Hop Rock, Frightgeist. Don't show or promise them.

Since mid-December, transformed Tormato, Aquabeek and Boon Doc are as big as Inferno and Rammstone (approved). Footage of their smaller forms, or of the old lobby and training island, is out of date: anything filmed before 2026-12-23 shows the November game.

Art direction for synthetic scenes: "Living Comic-Book Fantasy": bold charcoal ink, calm bases, selective glow (`../slugshot/docs/art/style-guide.md`).

Note: `status.md` "Known problems" still says abilities aren't implemented beyond existing shots, while the same file lists several built kits. Treat each ability as unverified until you see it working in the build you film.
