# Captions, emphasis and visual hierarchy

## Captions

- Captions exist so the video works muted. Every spoken line gets one. **(A: TikTok recommends captions; research PDF clarity gate)**
- Spelling of game names is non-negotiable: the glossary fixes most, and the low-confidence list from `ss caption` shows what to check by hand. **(research PDF: "wrong game names")**
- **Phrase vs word-by-word.** Word highlight (PVP, PROMO, CHOICE presets) suits fast, energetic narration. Phrase captions (SKIT, AISCENE) suit story narration where reading whole thoughts matters. **(D)** **WORLD now shows one word at a time as it is spoken, a tiny word ("a", "I", "in") riding with the next, a page always ending at punctuation, speaker colours kept (`"captionWords": 1` in `config/formats.json`; override per edit with `"caption_words"`).** **(O: owner, 2026-11-30, "do what the data suggests"; C: edit-study §9, story Shorts median 2 words, fast-growing story accounts 1)**
- Elsewhere: one to three words per caption page for fast lines. Break at natural phrase boundaries, never between a name and its verb. **(D)**
- Captions disappear on text cards (automatic) and anywhere the screen already shows the same words. Never show the same words twice. **(D)**
- But a card must then show **the whole spoken line**. A card reading "In my world..." over the spoken line "In my world, everyone gets one slug" leaves a muted viewer without the rule. Either put the full line on the card, or set `"captions": true` on that scene and keep the card text short and different. *(Found in the first toolkit review, 2026-11-24.)* **(D)**

## Emphasis (`"emphasis"` in edit files)

Emphasise the word that carries the new information in that line:
- **Names** the viewer must learn: Floppy, Inferno (recognition is a goal; the research PDF wants viewers to "get the joke because Floppy appears").
- **Stakes and reversals**: "missed", "one shot", "but", "so".
- **The payoff word**: "hops", "dream".

Don't emphasise:
- more than one or two words per caption page;
- function words, or every noun;
- words in a line that's already the visual punchline. Let the picture carry it.

(All **D**: test emphasis density as an experiment if it matters.)

## Visual hierarchy (one focal point at a time)

Order of importance on screen: **the action** > hook (first seconds only) > captions > label > end card text.
- The hook box sits at the top and disappears after about 2.5 s. If the hook and the first caption say the same thing, drop one of them.
- Only one moving text element at a time. If the hook animates in, captions wait or stay still.
- Accent colour = "look here". Use it for emphasis words and the hook only. Each preset has one accent; don't add more colours.
- Labels ("Fictional story", "AI-generated scene") stay small and constant. They inform; they shouldn't compete.
- Read the frame sheet (`ss sheet`) as a thumbnail strip: if you can't tell what each frame is about in half a second, the hierarchy is wrong.

## Dialogue captions (2026-11-25)

- Captions use the **approved script's words** with measured timing (`ss dialogue`), never raw recognition output. Words the performer didn't say are flagged, not captioned. **(S: benchmark)**
- One caption per spoken line when it has six words or fewer: a punchline never splits ("I never said it / was." was the failure). Longer lines split into balanced pieces at punctuation. **(S)**
- Each speaker's lines take their colour from `config/cast.json` (Floppy lime, Rammstone orange, Aquabeek blue). No word-by-word bouncing on dialogue; a deadpan line stays still. A page clears 350 ms after its last word, so held silences read as silence. **(D)**
- Font: Kalam Bold with a charcoal ink edge, about 108 px (Kalam draws small). The label sits at about 12% from the top, clear of platform UI. **(A: safe areas; owner font choice)**
