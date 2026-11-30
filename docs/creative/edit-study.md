# Edit study

What well-edited short-form videos do, measured from real playback. The findings are turned into tools per phase in `config/edit/toolkit.json` (`ss edit`; video-editing skill, edit-toolkit reference); claims are in the evidence ledger `EDIT-STUDY-202611`.

## 1. Owner's reference: @phinnyblx devlog (2026-11-30)

`https://vm.tiktok.com/ZN89JJ8Jp/` (post 7712897819970931990): a dev announcing their Roblox game after the game that inspired it was taken down. The owner chose it as "a perfect example of a well-edited video with good sound effects" for general promotion, not for its views.

Access: downloads are off. Video recorded from the owner's Chrome tab (ddagrab, muted player) and lined up with the post's original sound (Apify `socialscrapers~tiktok-scraper`, music `playUrl`) using TikTok's progress bar: loop starts at 17.98 s in the recording, 46.24 s long. Local files only (gitignored): `media/research/tiktok-genre/examples/phinnyblx_7712897819970931990_{screen.mkv,sound.m4a,ref.mp4}`. Transcript by Whisper small with word times. Stems by Demucs htdemucs. Cuts by frame histogram, checked on contact sheets.

Implemented/verified measurements:

| What | Measured |
| --- | --- |
| Length | 46.2 s, 210 spoken words (4.5 words/s, fast and continuous, no pauses) |
| Visual changes | 63 (0.72 s average, 0.67 s median, 2.5 s longest). Every phrase gets a new picture: a cut, a punch-in or a new presenter pose. |
| Presenter | One avatar cut out over B-roll for the whole video. Each pose acts out the line: face-palm on "nuked off Roblox", arms crossed on "definitely", pointing on "finally". |
| B-roll | The dead game's page with its player count, the Discover page "all looking for something new", gameplay of the rival game, then the reveal of their own game |
| Captions | One word at a time, large white bold with a dark outline, lower middle, in sync with the voice. Key word in capitals: "NUKED". No other on-screen text of their own. |
| Visual effects | Used only for meaning: a pixel-dissolve on "nuked off Roblox", a blurred inset teasing the game on "finally time to show you", an emoji on "favorite", a YouTube Subscribe button on "subscribe" |
| Structure | 0–19 s story and stakes, 19–42 s reveal and features, 42–46 s payoff. The last line "this changes everything" runs straight into the first line "This changes everything!", so the video loops seamlessly. |
| Loudness | Mix −17.0 LUFS, peak −0.7 dBFS. Voice −17.4, effects (drum stem) −28.0 (≈ 11 dB under the voice), music (other stem) −34.0 (≈ 17 dB under the voice) |
| Music | Under the whole video (owner heard it from 0 s; corrected 2026-11-30). In 0–19 s it is uneven and tonal (music stem −36.5 dB RMS, harmonic peaks at 215/441/657 Hz). From about 19 s, straight after "that scared me", it settles into a steadier loop (−41.4 dB RMS, block correlation 0.84 vs 0.67). A first reading of "no music before 19 s" came from median levels, which hide music that comes and goes; use RMS and pitch checks, and listen. |
| Effects | Inferred from drum-stem transients, so some may be music hits. About ten in the first 19 s (one every ~2 s), each on a cut that turns the story: "This" (open), "So the game" (1.55 s), a rise on "just" into the "nuked" boom (3.1–5.0 s), "It means" (6.05 s), "they're all looking" (8.85 s), "But here's the thing" (11.85 s), "actual voices" (14.85 s, bass boom), "that scared me" (17.85 s). Effects sit within ±0.1 s of their word. After the music enters, only the Subscribe click stands out (45.0 s, the loudest effect at −17.6 dB). |

Considering (what it suggests for Slugshot, not yet approved):

- One continuous voice-led story, with the picture changing every phrase; a cut alone is not editing, the new picture must show what the line says.
- Keep music under the whole video, well below the voice (about 17 dB), and let it change character at the turn into the reveal (for us, a slug shot).
- One-word synced captions with a single capitalised key word; no badges, part labels or logos (the FLOP pattern below).
- End on a line that flows back into the opening line.

Unresolved: the exact sound of each effect is inferred from stems and timing; Gemini's listen (§3) heard 4–5 per minute but undercounts on this video (34 picture changes vs 63 measured).

## 2. Owner's other references (2026-11-30)

The owner downloaded both posts (downloads enabled); local copies in `media/research/tiktok-genre/examples/owner-downloads/` (gitignored).

**@nordicarcstudios prank** (post 7710604283279904022, 1:1, 70 s; 34,000 plays from 802 followers, 1,438 likes, observed via Apify, P3). The dev of +1 Throw An Eraser joins their first players and uses the admin panel to give one a surprise Kraken throw; caption "*leaves*" is the punchline.

- Sparse voice (73 words in 70 s); long holds on gameplay and the payoff (up to 8.7 s on the Kraken), broken by bursts of 4–6 quick changes between sections.
- Real screen footage: the game page, the server list, the admin panel with a punch-in on the chosen throw.
- Sentence captions at the top, none during the payoff.
- Cut-out reaction clips over the screen on "Oh my god" and "so cute" (third-party meme and streamer clips; for us, only our own cast).
- TV-static transitions between sections; the last one leads back into the first frame.
- The beat runs under the voice and stops dead for each reaction; the music cut and silence make the player leaving funny (Gemini). Deep booms carry the Kraken payoff.
- Very loud mix (−9.8 LUFS, clipping, static bursts near −4 dB): not to copy.

**@zippythedev "Day 8 of making a good Roblox game"** (46 s; the owner reports poor engagement despite good editing).

- TTS voice, 3–4 word captions with a red pill behind the spoken word.
- Every item named gets its own one-second shot; escalates from a plain boar to a four-material hybrid.
- 16 effects in 46 s (Gemini): a whoosh on each section cut, a chime on every item pickup, clicks on UI presses, a fanfare on the "new mutation" popup, a pop when the Discord card appears, a vine boom on the closing face punch-in.
- Weak (Gemini): the Discord plug is about 12 s (a quarter of the video), and the voice is generic. Good effects do not rescue a slow call to action or a premise with no stakes.

## 3. YouTube Shorts study (2026-11-30)

Method: channels resolved by handle and recent uploads (last 60 days, Shorts confirmed via each channel's Shorts playlist) collected with `scripts/yt_collect.py`; four searches ("roblox devlog", "making a roblox game", "my roblox game", "roblox game update"; Shorts, by views) for dev and game-promotion Shorts. Picked per channel: its two most-viewed recent Shorts and its least-viewed (no cross-channel ranking is stored, per YouTube policy). Each video, plus the owner's three downloads, watched by `research/tiktok-genre/gemini_watch.py` (gemini-3.8-flash, 4 frames/s, low resolution, audio included); estimated cost $2.30 for 30 runs. Output: `data/local/research/creative/edit-study/gemini-3.8-flash/` (gitignored). Gemini-reported (P4): timings are approximate, it undercounts fast cuts, and loop detection is unreliable. Pro missed most effects in a test, so Flash was used.

Channels: Guestique, Lana's Life, KreekCraft, LSPLASH, Phinny, InquisitorMaster (PrestonPlayz, Flamingo, TanqR and Ari Gameplays had no usable recent Shorts in the sample); dev and promo Shorts from LstrDev, Yuublox, Mr. Quimby, Genlua, BlushCrunch Studio (Dandy's World's own devlog), rexfnn, Noob Bacon Real and BloxzyViral; low-view devlogs from Thespiny and Eternity (about 31k each).

| Group | Videos | Effects/min | Picture changes/min | First effect |
| --- | --- | --- | --- | --- |
| Creators' top Shorts | 12 | 11.4 | 35 | 0–5 s (one at 11 s) |
| Same creators' weakest Shorts | 4 | 1.6 | 32 | 11 s (three have none) |
| Top dev/promo Shorts | 8 | 13.2 | 24 | 1–4 s (one at 32 s) |
| Low-view devlogs | 2 | 5.1 | 15 | 0 s, 9 s |

Superseded by the paired study (§6): the effect-count differences below came from four creators and do not hold across 20 channels. Kept as history.

- Within a creator, the weaker Short has fewer effects: Lana's Life 23.4 and 7.4 per min vs 0; InquisitorMaster 15.7 and 8.0 vs 0; Guestique 29.2 and 12.7 vs 8.5. KreekCraft is the exception (2.0 and 0 vs 0). Not confirmed in §6; there, top Shorts lean the other way.
- Effects are not enough on their own: zippythedev's poorly performing devlog has 20.9 per min; Dandy's World's own devlog reached 1.7M with almost none (a huge existing audience).
- Each kind of sound has one job (top groups and owner references): whoosh → a cut or transition (19 of 33); click or tick → a word or caption landing, or a UI press (16 of 35); chime or ding → a reveal, reward or number (13 of 21); boom → an impact (12 of 31), also reveals and jokes; pop → text or an overlay appearing; meme sounds → a joke (8 of 17). The effect belongs to what the shot is about (the crash, the purchase, the result), not to background actions.
- Effects sit at or under the voice in about 80% of cases.
- Music: a bed from the first second, quieter than the voice, changing at most once or twice, at the turn: it swells or switches for the payoff, or cuts to silence for a punchline.
- Captions: bold white with a black outline, synced word by word or a few words at a time, the active or key word marked in colour.
- The strongest dev Shorts escalate each beat (brick → horror game; plain pet → four-material hybrid) and show a result immediately after each line.
- Common weak points in all groups: endings that cut off with no punchline or loop, long calls to action or end screens (12–14 s), slow logo intros, and black screens.
- Six of the eight top dev Shorts share one trending premise ("an AI prompt builds my Roblox game"), so their reach is partly the format, not only the edit.

## 4. Shared DNA, different emphasis per format

Confirmed (owner, 2026-11-30): every format has its own editing style with the same DNA; it differs in what it emphasises. A story-time video is not cut like a devlog ("you're not going to be putting in ten different pictures").

Considering, shared DNA (not approved):

1. Hook in the first second: the line states the stakes and the picture shows them.
2. Every picture change and every sound earns its place by serving the line or the story; nothing decorative. Restraint, not density (§5, §6).
3. Sounds mark edit moments (a turn, a reveal, an impact, a joke, text landing), never background actions; each kind of sound keeps its one job (§3).
4. Music sits under the voice and changes only at the turn, or stops for a punchline.
5. Captions synced to the voice; nothing else on screen.
6. Escalate to a payoff; end on a punchline or a loop; a call to action of 3 s at most.

Considering, emphasis per format (not approved; evidence in brackets):

| Format | Pictures | Sound | Emphasis |
| --- | --- | --- | --- |
| Story time (In My World) | Story-world shots: new angles (about 17 a minute) and character close-ups (about 6 a minute) that follow the narration; almost no memes or cutaways (4 meme pictures in 30 Shorts) [§5, §6] | Few: about 3–6 a minute, mostly foley and impacts on story events (punch, gasp, metal pipe, horror sting, boing); top Shorts have fewer and start later [§6] | The premise, the story and the characters' acting |
| Devlog / game promotion | Proof gameplay for claims, UI and screenshots for what is named, meme images to react (shocked, smug, crying, thinking faces) [§6] | About 8–11 a minute: impacts and booms on results, chimes and cash registers on rewards, clicks on UI, whooshes on transitions, vine boom for reactions [§6] | Visible progress and escalating results |
| Real event / prank | Gameplay that follows the event; reaction cams; UI screenshots as the joke; long holds [§2, §6] | About 6–8 a minute, mostly in-game sounds and impacts; meme sounds on punchlines; silence for reactions [§2, §6] | The event and the reaction |
| Skit / comedy | Fast new angles (about 16–22 a minute) and character close-ups for reactions (about 8–10 a minute) [§6] | About 9–12 a minute: foley and impacts on actions, meme sounds on jokes ("huh", vine boom, laugh track) [§6] | Timing and performance |

A slug shot inside any format keeps the hero-shot grammar (whoosh into the shot, impact sound at contact); how many other sounds surround it depends on the format.

## 5. Our TOP vs FLOP sample (In My World, 2026-11-30)

50 TOP and 30 FLOP saved videos, measured with `edit_metrics.py` (scratch) and Demucs on 12 vs 12.

- Cuts are the same in both (~34 per minute, ~1.45 s shots), so cut rate alone does not explain the difference.
- TOP is calmer on screen (motion 13.7 vs 17.2, p = 0.035).
- TOP hooks are clean: one-word captions, a picture that shows the line, bright. FLOP hooks are cluttered with part labels, logos and badges. The same canyon video appears in both tiers; only the flop copy has the overlays.
- No significant sound difference in the 12 vs 12 stems.
- Ours for comparison: Most Feared Slug 11.5 cuts/min (2.9 s shots), Potential Man 23.7 cuts/min (2.2 s shots).


## 6. Paired study: what separates a channel's hits from its misses (2026-11-30)

Method: 20 YouTube channels, 5 per format (story time: Gneef, Ryex, Gelo Stories, playit, GreenBroRants; prank: nobrainjames, Ncraft, Mochi, ShadowT, baconolly; skit: PurpleHat, YourNoobDude, SeekMe, Mashles, PenguRuckus; devlog: RoForge, LstrDev, Mr. Quimby, rexfnn, BeginerDevloper). Per channel, its 3 most-viewed and 3 least-viewed Shorts published 14–90 days before 2026-11-30 (120 videos; the gap is large, e.g. Ryex 15–16M vs 0.3–0.9M). Each watched by `gemini_watch.py` prompt v2, which classifies every picture (edit, type, purpose, relation to the line, emotion) and every sound (category, exact sound, meme name, what it is synced to, what it marks, emotion). Analysed with `research/tiktok-genre/edit_study.py`: per channel, top-3 mean minus bottom-3 mean for 70 features; Wilcoxon signed-rank across the 20 channels with Benjamini-Hochberg correction. Results: `data/local/research/creative/edit-study/gemini-3.8-flash-v2/` (gitignored). Gemini token use for the whole study (v1, v2 and tests): 3.1M in, 0.67M out (about $3.60 at typical Flash rates; check the Google billing page for the real figure).

Calibration (Implemented/verified): on 7 of our In My World videos with measured cut rates, Gemini's picture-change counts are 1.08× the measured rate (Spearman rho 0.93), so picture counts are reliable at normal pacing. Sound counts could not be calibrated the same way, and they are not stable between runs: zippythedev's devlog got 16 effects in the first pass and 2 in the second (owner's references, 2026-11-30). Treat every effects-per-minute figure here as unreliable until Gemini's sound counts are checked for repeatability.

Findings:

- **No editing feature reliably separates hits from misses within a channel.** None of the 70 features survives the false-discovery correction (lowest q = 0.67). With 20 channels the study can only detect large effects; small ones may exist. Each channel edits its hits and misses the same way, so what decides a hit is mostly the premise, the hook and the topic.
- **The leanings, uncorrected, all point to restraint in the hits:** fewer effects (7.1 vs 8.6 a minute, 6 of 20 channels higher in the top), fewer transition whooshes (0.35 vs 0.92, 3 of 20), fewer picture changes (24 vs 28 a minute, 6 of 20), fewer overlays (3 of 20), fewer teases, and a later first effect (15 s vs 8 s, 14 of 20, p = 0.014). This matches §5 (In My World TOP calmer, p = 0.035) and contradicts §3's "more effects is better" from four creators.
- **Story time leans hardest that way:** top Shorts have 2.6 effects a minute vs 6.3 in the bottom (4 of 5 channels fewer), no transition whooshes (0 of 5 higher), and the first effect at 22 s vs 9 s (4 of 5 later).
- **Premise (Considering, from titles; not tested):** top story premises are a rule that touches the viewer's own life and relationships (moms only say yes, hugging swaps ages, a voice in your head, getting hurt means dying, a zero makes you disappear); bottom ones are strange outside things (a sock monster, creeping trees, a ticklish floor, aliens, a shadow world). Top hooks lean on stakes (14 vs 9) over mystery (4 vs 7).

What each format uses (descriptive; reliable for pictures, Gemini-reported for sounds):

- **Story time:** pictures are almost all story-world shots: new angles (1,062) mostly illustrating the line or continuing the story, character close-ups (336) for reactions and emotion, detail close-ups (114). Meme pictures 4 in 30 Shorts. Emotions: tension, fear, shock, wholesome, sadness. Sounds are mostly foley and impacts on story events (punch, gasp, metal pipe, horror sting, boing, poof, glass break); almost no named meme sounds (vine boom 3).
- **Devlog:** proof gameplay to prove claims and reveal results; UI and screenshots to illustrate what is named; meme images (76) to illustrate a line or heighten an emotion (shocked Dexter, thinking monkey, smug M&M, crying SpongeBob, IShowSpeed screaming). Emotions: hype, awe, shock, smug. Sounds: impacts on results, chimes, pops and cash registers on rewards, clicks on UI, whooshes on transitions; vine boom is the main meme sound (16).
- **Prank:** gameplay following the event; UI screenshots used as the joke; reaction cams (creator or streamer reacting). Emotions: absurd, tension, shock, smug. Sounds: in-game sounds and impacts, gasps, meme sounds on punchlines (vine boom, bruh).
- **Skit:** fast new angles and character close-ups for reactions; sounds are foley and impacts on actions, meme sounds on jokes (vine boom, "huh", laugh track, bonk).

Implication (Considering): copy each format's picture and sound vocabulary for craft, but expect hits to come from the premise and hook. Test premises, not edit density; keep edits restrained, especially in story time.

## 7. How far Gemini's counts can be trusted (2026-11-30)

Method: 5 local videos (the owner's three references and two In My World calibration videos), each watched 3 times with video and sound (prompt v2) and 3 times sound-only (`gemini_watch.py --audio-only --run-tag repN`). About $0.30.

Implemented/verified:

- **Picture counts repeat closely** (26/27/25, 21/19/21, 30/34/32, 52/53/53, 35/35/30) and match measured cuts (§6). Picture findings stand.
- **Sound counts do not.** Variation between runs averages about 20% and reaches 50% (zippythedev 2, 9 and 7 effects); only about two thirds of the effects found in one run are found again within 0.6 s in another; the category of the same sound shifts between runs (foley, sting, reward). Sound-only listening is no steadier (about 20%) but hears more in visually busy videos (phinnyblx 9, 8 and 15 vs 5, 2 and 3 with video).

Decision: Gemini's sound data is used only for what kinds of sounds a format uses and what they mark, pooled over many videos. Per-video effect counts and group differences under about 30% are noise: the §6 "fewer effects in hits" leaning (7.1 vs 8.6 a minute) is not evidence either way. Picture-based findings (calm over busy, the vocabularies) are unaffected. For reviewing our own videos, `ss edit review` runs one video pass and two sound-only passes and keeps an effect only when at least two of the three runs hear it within 0.6 s; the owner's ear stays the judge of sound.

## 8. Fast-growing creators (2026-11-30)

Question (owner): established accounts are widely copied, so their style may feel stale; do fast-growing new creators do something different?

Method: TikTok hashtag search via Apify `socialscrapers~tiktok-scraper` (#roblox, #robloxgame, #robloxdev, #robloxgames, #robloxstory, #robloxanimation, #robloxedit, #robloxmemes; 570 videos from 482 accounts, $0.16). Candidates: 5k-300k followers, a video in the last 45 days with at least 100k plays and 3x the follower count. Full posting history for 27 relevant accounts ($0.12; snapshot `data/local/research/creative/tiktok-genre/fast-growers-snapshot-20261130.csv`, P3 relayed counts). Videos studied through the creators' confirmed YouTube copies (8 story videos from 6 accounts; most do not cross-post), with the same Gemini prompt as §6, compared with the 30 established story-channel videos of §6. Social Blade refused automated access (403), so there is no YouTube growth list yet.

Implemented/verified (counts as relayed by Apify, one snapshot):

- **The fastest growers are new "In this town" story accounts started in November 2026**, with repeated hits, not one viral video: neyroblox23 70.7k followers in 8 days (10 of 10 videos over 100k plays), goopie.yt 142k in 18 days (21 of 23), elii.rbl 109k in 24 days (18 of 25), jexario 242k (30 of 30 returned), blokkostories 36.5k in 12 days (6 of 9). On the dev side, kcpdevv 41.7k in 8 days and thecoolbugguy (9 videos, median 1.3M plays).
- They post often (5-14 videos a week), always with an original narrated sound, and run 64-175 s (story medians 80-140 s).

Considering (8 videos; picture figures reliable per §6-7, the sample is small):

- **They cut much faster than established story channels**: 49.6 picture changes a minute vs 26.5 (established top) and 30.2 (established bottom), with one-word captions and a cut on nearly every phrase. Calm still holds in the sense of §5 (steady frames, no overlays: 97% plain cuts, no memes, no cards), but the pace is fast. Within a channel, hits are not busier (§6); across creators, the new wave is much faster. Pace and calm are different things.
- **More faces**: character close-ups are 29% of shots vs 19-22%, and reaction shots 9% vs 3-5%; custom facial expressions carry the jokes.
- **Character voices** (4 of 8) instead of one TTS narrator (established top: 10 of 15 TTS).
- **Style distance**: on a standardised profile of pace, picture types and purposes, fast-growers sit further from the established pack (mean 1.18) than established hits (0.82) or misses (0.96), consistent with the owner's novelty idea.
- **Premises** (from 140 captions): first-person underdog rules with a twist on the narrator ("every kid looks exactly like their dad… except me", "everyone laughed at my weak arms… until", "everyone is a cow except me"), and rules built on whatever is hot right now: the Huss meme ("my name is Huss", 14.7M and 11.8M plays) and popular Roblox games (throw food for animals, steal eggs from monsters). Bottom videos of the same accounts are generic rules with no "me" in them ("everything has a health bar", "everyone is LARPing").
- Rivals: TikTok-native vs YouTube-native style; YouTube copies may differ from the TikTok cut; survivorship (only successes were sampled); the Huss trend lifting everything tagged with it.

Follow-up: re-snapshot the 27 accounts' followers on or after 2026-12-07 (profiles only, about $0.003) to measure growth directly. A YouTube growth list needs another source (vidIQ, needs a credit budget).

## 9. The video-editing skill's untested (D) items checked against the data (2026-11-30)

| Skill item | What the data shows | Status |
| --- | --- | --- |
| Hard cut as default | 94-97% of picture changes in story and skit Shorts are plain cuts (§6) | Supported (C, high) |
| No decorative spin, glitch or swipe transitions | Transition effects 0-1% of changes in every format | Supported (C, high) |
| One or two punch-ins per video | Median 0 per video, max 2 in story | Supported as an upper limit (C, high) |
| Slow push on stills | About 0% slow zooms in every format; these creators animate rather than push stills | No support; keep only for stills we must use |
| Phrase captions for WORLD/story, up to about 6 words | Story Shorts use a median of 2 words per caption; fast-growers 1 | Contradicted (C, medium: Gemini's caption estimate). Owner decision 2026-11-30: follow the data; WORLD now uses one-word captions (`captionWords: 1`) |
| Vary rhythm: quick cuts into one held payoff | Nordic Arc: bursts then an 8.7 s hold (§2) | Supported by one example (C, low) |
| Pace follows information | Pictures mostly illustrate the line (§6); fast-growers cut on each phrase | Supported (C, medium) |
| Underdog hook family | Fast-growers' top premises are first-person underdog rules (§8) | Supported (C, medium) |
| Silence before a punchline; music drop for the payoff | Nordic Arc stops the music at 4 reaction points (§2) | Supported by one example (C, medium) |
| Emphasise 1-2 key words per page | Key word in colour in every strong reference (§1-3) | Supported (C, medium) |
| Dark scenes lose detail; picture before the word; stills; settle with gameplay; AI shot length | No data in these studies | Still D |
