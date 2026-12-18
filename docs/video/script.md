# CurbSight demo video: the script, told as a story

**Length:** 2:45 (hard limit 2:50) · **Voice:** first person ("I"), calm, like explaining it to a friend · **About 400 words**: read it aloud with a timer first; if it runs long, cut the lines marked *(cut first)*.
**One video for both hackathons:** it names neither event. **Made by:** me, alone: a phone, a laptop, Clipchamp.

## The story in one breath

An inspector at a cart has to judge every item from memory, by each city's rules, on paper → that work is proven to cut contamination and it's now the law, but it's slow → I asked: what if the tag wrote itself from one photo? → here it is, at the cart → the city sees whether it worked → the honest part: the model isn't perfect, so the person stays in charge → back to the same cart, and the tag now names exactly what's wrong.

The opening image (a cart, a paper tag) comes back at the end. That return is what makes it feel like a story.

## Who makes what: animation or your footage

| Time | Scene | 🎬 Animation (Remotion, made for you) | 🎥 You film / 📱 you screen-record |
|---|---|---|---|
| 0:00–0:15 | 1 Picture this | — | 🎥 **the cart:** hand lifts the lid, the three items, a hand writing the paper tag |
| 0:15–0:38 | 2 Why it matters | 🎬 **`S2-WhyItMatters`** (23 s): "1 in 5", the bag and battery, the Spokane bars, SB 1383's three duties, the paper tags | — |
| 0:38–0:46 | 3 The idea | 🎬 **`S3-TheIdea`** (8 s): the paper tag turns into a phone, "CurbSight" | — |
| 0:46–1:13 | 4 At the cart | — | 🎥 hand taking the photo · 📱 **phone screen:** result, Remove, Add an item, Confirm, Notice |
| 1:13–1:29 | 4 Notice, resident | — | 📱 notice on the phone · 💻 **laptop screen:** the resident's page, tap Español |
| 1:29–1:40 | 4 City switch | 🎬 **`S4-CitySwitch`** (11 s): the real Boise and San Francisco screens side by side | — |
| 1:40–2:03 | 5 Did it work? | — | 💻 **laptop screen:** dashboard, simulated box, week slider, "Did the tags work?", CSV |
| 2:03–2:28 | 6 The honest part | 🎬 **`S6-HonestPart`** (25 s): 0.02 → 0.63 → 0.78, "a person confirms", $0 | — |
| 2:28–2:38 | 7 Back to the cart | — | 🎥 **the same cart:** lid closing, the printed notice on the handle |
| 2:38–2:45 | 7 End card | 🎬 **`S7-EndCard`** (7 s): CurbSight, the live link, GitHub | — |

**Your footage: about 1:30 in total; animation: about 1:15.** The animations are silent: your voiceover and the music go on top in Clipchamp. They're in `C:\Users\ronia\Videos\curbsight-remotion\out\final\`.

---

## Rules for every shot

- **No faces, house numbers, licence plates or street signs.** Film the cart from above, or from the side against a wall or fence.
- **Only the numbers in this file**, worded as here (sources are in [`brief-for-other-tools.md`](brief-for-other-tools.md)).
- **"Simulated" is visible** whenever dashboard numbers are on screen (the yellow box).
- **The inspector decides.** Never show or say the app works without a person confirming.
- **The inspector in the story is "they"** (no name, no gender): it's a role, not a real person.
- **Phone recordings** are portrait: put them in the middle of the 16:9 frame on a flat background, or in a phone frame. Do Not Disturb on.
- **Captions** burned in; fix *CurbSight, SB 1383, YOLO, Boise, Español*.
- **Music:** one track, upbeat but not loud; duck it under the voice. Small whoosh or pop on scene changes.

---

## The script

### 1 · Picture this · 0:00–0:15 · 🎥 you film

| On screen | Voiceover |
|---|---|
| Close-up: a hand lifts the lid of a blue recycling cart. Inside: a plastic bag, a glass jar, a battery. Then a hand writes on a paper tag (print page 4 of `docs/time-study/sheets.html`). *Hook clip if made: the cart and items, animated.* | "Picture an inspector on a recycling route. They lift a lid: a plastic bag, a glass jar, a battery. Which of these is wrong *in this city*? They decide from memory, write it on a paper tag, and move on." |

### 2 · Why it matters · 0:15–0:38 · 🎬 animation `S2-WhyItMatters`

| On screen | Voiceover |
|---|---|
| Big text: "About 1 in 5 things in a recycling cart doesn't belong." Quick cuts: a tangled bag; a battery with a spark. | "About one in five things in a recycling cart doesn't belong. Plastic bags jam the sorting machines. Batteries start fires in trucks." |
| Two bars: tagged routes −12.9 points, routes without tags −3.4 (Spokane County study). | "And tagging works. In Spokane, routes with tags that named the actual items cut contamination by 12.9 points, against 3.4 on routes without them." |
| "California SB 1383": three ticks: inspect every route · notify the household · keep the records. Then a stack of paper tags. | "In California, it's now the law: inspect every route, tell the household, keep the records. But it's still done by eye, on paper, one cart at a time." |

### 3 · The idea · 0:38–0:46 · 🎬 animation `S3-TheIdea`

| On screen | Voiceover |
|---|---|
| The word **CurbSight** appears; the paper tag from scene 1 turns into a phone. | "So I asked: what if the tag could write itself from one photo, with the city's rules instead of memory? That's CurbSight." |

### 4 · At the cart · 0:46–1:40 · 🎥📱💻 you record (the city switch at 1:29 is 🎬 `S4-CitySwitch`)

Use the **live link**, recycling cart, Boise. Open it **a minute before** you record (the free server sleeps and takes about a minute to wake). A photo then takes about 7–8 s: cut the wait to 1 s in the edit.

| Time | On screen | Voiceover |
|---|---|---|
| 0:46–0:52 | Phone propped up, filming your hand opening the lid and taking the photo. Or straight to the screen recording. | "Here's the same inspector with CurbSight. Open the lid, take one photo." |
| 0:52–1:04 | **Phone screen recording:** the numbered boxes; scroll to the list with close-ups; zoom (in the edit) on one item's fix-it text. | "Two detectors find the items; the city's own rules decide which are wrong, and what to do instead." |
| 1:04–1:13 | **Phone screen recording:** tap **Remove** on a wrong box, then **Add an item…** for something the camera missed. | "The model isn't perfect, so the inspector stays in charge. One tap removes a mistake; anything it missed can be added." |
| 1:13–1:20 | **Phone screen recording:** **Confirm inspection** → **Notice**. | "Confirm, and the notice is ready: the photo, each wrong item numbered, the city's own fix." |
| 1:20–1:29 | **Laptop recording** of the resident's page (from the notice's QR code), tapping **Español**. | "The resident scans the code and reads it on their phone, in their own language." |
| 1:29–1:40 | **City switch** (a clip, or the screenshots `02-result-boise.png` and `08-result-san-francisco.png` side by side): the same photo of two jars. | "And every city is different. Same photo, two glass jars: in Boise, both are wrong; in San Francisco, both are fine. Each city is just one plain rules file." |

### 5 · Did it work? · 1:40–2:03 · 💻 you screen-record

https://curbsight.onrender.com/dashboard, browser zoom 125%.

| Time | On screen | Voiceover |
|---|---|---|
| 1:40–1:48 | The yellow **Simulated data** box, then the map; drag the week slider. | "Back at the office, every confirmed inspection lands on the city's map. This city is simulated, built to behave like the Spokane study." |
| 1:48–1:58 | **Did the tags work?**: hold on the chart (the estimate, its range, zero on the axis). It reads −10.0 points, 95% range −16.5 to −3.8 (checked 2026-12-18). The simulation was built to have an effect, so this shows the method, not a real result. | "So a city can ask: did the tags work? Tagged routes against routes left alone: about ten points here, with an honest range." |
| 1:58–2:03 | **SB 1383 records** → click the CSV download. | "And the records the law asks for are one click." *(cut first)* |

### 6 · The honest part · 2:03–2:28 · 🎬 animation `S6-HonestPart`

| On screen | Voiceover |
|---|---|
| Bars grow: 0.02 → 0.63 → 0.78, "Finding plastic bags in real bin footage it never trained on (mAP50)". | "The hardest part was the model. My first one scored 0.02 on real bin footage: it had learned plastic bags on grass, not in bins. Training on real bin footage took it to 0.63; a larger model to 0.78." |
| Text: "Weak on phone photos so far → a person confirms every notice." Then "$0 · open-source models · free GPU · free hosting". | "It's still weak on phone photos, and I'd rather say so. That's exactly why a person confirms every notice. All of it is open source, built for zero dollars." |

### 7 · Back to the cart · 2:28–2:45 · 🎥 you film, then 🎬 `S7-EndCard`

| On screen | Voiceover |
|---|---|
| The same cart from scene 1, the lid closing; the printed notice hangs on the handle. Then the end card: **CurbSight**, the live link and the GitHub link. | "Back to that cart. Same three items. But now the tag names exactly what's wrong, in the resident's language, and the city can check whether it works. Tags that name the item work. CurbSight makes writing them take one photo." |

---

## Shooting it alone: the order

1. **Print** one notice (confirm an inspection on the live link → Notice → print) and one paper tag (`docs/time-study/sheets.html`, page 4).
2. **Load a cart** with a plastic bag, a glass jar, a dead remote or old phone (never a swollen battery), plus clean cans and bottles.
3. **Scenes 1 and 7 at the cart:** phone on a stand or a box, filming your hands: the lid opening, the items, writing the paper tag; later the lid closing with the notice on the handle.
4. **Scene 4:** start the phone's screen recording, then do the inspection on the live link.
5. **Scene 4 (resident) and scene 5 on the laptop:** Windows **Win+Alt+R** (Game Bar) or Clipchamp's screen recorder.
6. **Voiceover last**, in a quiet room, phone close to your mouth, one scene at a time.

## Backup shots

| If | Use instead |
|---|---|
| The live link is slow or down | The laptop app through a tunnel (about 0.6 s a photo; `learn/09-workflow.md`), or the screenshots in `C:\Users\ronia\Videos\curbsight-clips\screens\` with a slow zoom. |
| The model finds nothing in the real cart | Keep it: "No items found … look inside, and add anything wrong below" is the inspector staying in charge. Add the items by hand. |
| Running long | Drop the lines marked *(cut first)*, then shorten scene 5. Never cut scene 6's honest line. |

## Words to get right in the captions

CurbSight · SB 1383 · YOLO11s · YOLOE · mAP50 · Boise · San Francisco · Español · Spokane

## Clips and graphics

The animations are made with **Remotion** (videos written as React code). The finished MP4s, 1920×1080 at 30 fps and silent, are in `C:\Users\ronia\Videos\curbsight-remotion\out\final\`: `S2-WhyItMatters` (23 s), `S3-TheIdea` (8 s), `S4-CitySwitch` (11 s), `S6-HonestPart` (25 s), `S7-EndCard` (7 s). The city switch uses the app's real screens.

Their source is in [`remotion/src/`](remotion/src/) (one file per scene, plus `kit.tsx` for the shared look: lid blue, hi-vis yellow, Public Sans, spring motion, and a safety-tape wipe between beats). To change a word or a timing and re-render one scene:

```powershell
cd C:\Users\ronia\Videos\curbsight-remotion
npx remotion studio src/index.ts                                   # preview in the browser, scrub the timeline
npx remotion render src/index.ts S4-CitySwitch out/final/S4-CitySwitch.mp4 --crf=16
```

Timings are in frames (30 a second): `at={45}` means 1.5 s into the scene. If you change the voiceover's pace, stretch a scene in Clipchamp or change its `durationInFrames` in `Root.tsx`. The first, plainer clips (`clips/`, `render_clips.py`) are replaced by these. [`brief-for-other-tools.md`](brief-for-other-tools.md) has the colours, the font and the only numbers allowed.
