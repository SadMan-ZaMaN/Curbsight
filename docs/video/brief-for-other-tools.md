# Brief for any tool that makes or edits the CurbSight video

Give this file and [`script.md`](script.md) to the tool (Gemini, Antigravity, a video plugin, a person). Together they hold everything needed: what the product is, the timings, the words, the look, and the only numbers allowed.

## What CurbSight is (one paragraph)

CurbSight is a web app for city cart inspectors. The inspector opens a curbside recycling cart and takes a photo on their phone. Two open-source object detectors (YOLO11s, fine-tuned by us, and YOLOE) find items such as plastic bags, foam, food, glass, textiles and batteries. Each city's own rules, stored as one YAML file per city, decide which items are wrong in that cart and what the resident should do instead. The inspector removes wrong boxes or adds missed items, confirms, and the app writes a notice with a QR code; the resident scans it and reads the notice on their phone, in their language (English or Spanish for Boise). A city dashboard shows a map, weekly trends, an estimate of whether tagging worked, and the records California's SB 1383 asks for. It's live at https://curbsight.onrender.com and the code is at https://github.com/SadMan-ZaMaN/Curbsight.

## The video

- 16:9, 1920×1080, 30 fps, **2:50 at most** (aim for 2:45). Captions burned in.
- It must not name any hackathon (it's used for two).
- No faces, house numbers, licence plates or street signs.
- Voiceover: calm, plain, first person plural ("we") or neutral. About 400 words. The words are in `script.md`; keep them, or shorten them, but don't add claims.

## Look

| | |
|---|---|
| Background | flat blue `#1f5fae` (the recycling cart lid); darker panels `#163f73` |
| Text | white on blue; near-black `#141414` on white cards |
| Accent | hi-vis yellow `#ffd400`, for the **one** thing that matters in each shot (a cart tag's colour) |
| Hazard | red `#d3271c`, only for batteries/fire |
| Font | Public Sans, 800 for titles, 600 for body (free, Google Fonts; the file is also in `app/static/vendor/`) |
| Style | flat shapes, no gradients, no glow, no stock "AI" imagery (no robots, no brains, no circuit patterns, no purple). Motion: things slide up 40 px and fade in; bars grow from zero. Calm, not flashy. |
| Logo | the word "CurbSight" in Public Sans 800, "Sight" in yellow |

## Numbers you may use (and nothing else)

| Claim | Exact wording | Source |
|---|---|---|
| Contamination | "About 1 in 5 things in a recycling cart doesn't belong" (typical range 15–25%) | National Academies 2025 (15–20% average); The Recycling Partnership |
| Tagging works | tagged routes −12.9 points, routes without tags −3.4 points | Spokane County cart tagging study, 2020 |
| The law | SB 1383: inspect every route every year, notify the household, keep records | 14 CCR §18984.5 |
| Model | plastic bags in real bin footage it never trained on, mAP50: 0.02 (first model) → 0.63 (more real bin data) → 0.78 (larger model, YOLO11s) | our own test, held-out recording sessions |
| Model, honestly | weak on phone photos so far; a person confirms every notice | our own test |
| City switch | the same photo of two glass jars: Boise's blue cart "2 wrong items", San Francisco's blue recycling cart "Nothing wrong found" | the app, checked 2026-12-18 |
| Dashboard | about 10 points (95% range −16.5 to −3.8), **on a simulated city**: always say "simulated" | the app's dashboard |
| Cost | $0: open-source models, a free GPU for training, free hosting | |

**Never say or show:** that it detects batteries reliably (not measured); that the dashboard numbers are real results; a time saving (unless the time study's real result has been analysed: see `script.md`, backup shots); "AI replaces inspectors".

## The animated clips already made

Six clips are rendered from `docs/video/clips/*.html` with `docs/video/render_clips.py` into `C:\Users\ronia\Videos\curbsight-clips\` (A1 hook, A2 problem, A3 title, A4 city switch, A5 how it works, A6 model + end card). To change one, edit its HTML (plain CSS animations; the timings are the `animation-delay` values in seconds) and run `python docs/video/render_clips.py a4-city-switch`. A tool that makes clips its own way should match the timings, words and colours above and in `script.md`.

## Photo credit

The two-jar photo is from the TACO dataset (Proença & Simões, 2020), CC BY 4.0: the credit line must stay on screen while it shows.
