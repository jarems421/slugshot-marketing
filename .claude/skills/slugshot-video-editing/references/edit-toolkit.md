# Edit toolkit: tools per phase, chosen by judgement

The edit research (`docs/creative/edit-study.md`, 2026-11-30) is stored as a toolbox in `config/edit/toolkit.json`. It is not a rulebook: for each beat, ask whether a tool applies, and use it only if it serves the line. A beat left plain is a valid choice.

## What the research says, in one screen

- **Editing doesn't decide hits; the premise does.** Within 20 channels, no edit feature separated each channel's best Shorts from its worst (§6). Spend the testing on premises and hooks.
- **Calm beats busy.** In My World TOP was calmer than FLOP (measured, p = 0.035, §5). Every leaning in §6 points the same way. Restraint is the default.
- **Same DNA, different emphasis per format** (owner decision, §4): story time stays inside the story world with few sounds; devlogs cut to proof and use more UI and reward sounds; pranks hold on the real moment and use silence; skits use fast angles, reaction close-ups and meme sounds on jokes.
- **Each kind of sound has one job** (§3, §6): whoosh for a change of section, click for a UI press, chime for a reward, boom or punch for an impact, pop for text appearing, meme sound for a joke, story foley for a story event, music cut for a reaction.
- **Trust pictures, not sound counts** (§7): Gemini's picture counts are calibrated and repeatable; its sound counts vary 20-50% between runs. Sound figures marked low confidence are a direction, never a target.

## Procedure

1. **Pick the format first**: `story_time` (WORLD), `devlog_promo` (PROMO), `prank_event`, `skit` (SKIT). `.\ss edit tools --format X` shows its emphasis, observed ranges, tools and what to avoid.
2. **Check the premise** before editing (`personal_rule_premise`, `real_event_premise`, `stakes_hook`). If the premise is weak, no edit will save it (zippythedev, §2).
3. **Plan**: `.\ss edit plan <dialogue .txt | script .md> --format X` writes `jobs\plans\<name>.<format>.plan.md`:
   - every beat with a guessed phase (confirm or change it);
   - the candidate tools for that phase and format;
   - each tool's question, when not to use it, how to do it in `ss assemble`, and its evidence.

   Fill the choice column: name the tools you use, or leave the beat plain.
4. **Build** the edit from the choices (scene specs, `sfx` anchored to lines, music beds, emphasis), using the existing guides: directing, audio design, captions.
5. **Check** the edit file: `.\ss edit check jobs\x.json`. It prints advisory notes with their evidence: a missing bed, a long closing card, effect density far above the format, meme or whoosh sounds in story time, too many emphasis words.
6. **Review** the render: `.\ss edit review exports\x.mp4 --format X`:
   - It costs about $0.05 in Gemini (one video pass, two sound-only passes; an effect counts only if two of the three passes hear it).
   - It reports picture changes per minute and the picture types against the format, and adds Gemini's first-viewer notes.
   - The report goes to `out\edit-reviews\`.
7. **Owner proof watch**: their eye and ear decide. Record what changed and why.

## Reading the evidence on a tool

`strength/confidence: note`. Strength: A platform guidance, B research, C measured on other creators' videos, D our hypothesis, S a Slugshot result, O an owner decision. Owner decisions and Slugshot results override C and D. Confidence high means calibrated or measured; low means a direction only.

## Updating the toolkit

New evidence goes into `edit-study.md` first, then into the matching tool's `evidence` or a format's `observed` block. Change a confidence only with a measurement behind it. Run `python -m unittest tests.test_edit_toolkit` after editing the JSON.
