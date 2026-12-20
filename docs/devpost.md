# Devpost write-up (draft)

Paste each section into the matching Devpost field. Written in the first person because I built the software; change it to "we" only for work the team did together.

---

## Tagline (one line)

One photo of a curbside cart → what's wrong in it under that city's own rules → a notice the resident can read, and the records the city must keep.

## Inspiration

Picture an inspector on a recycling route. They lift a lid and see a plastic bag, a glass jar, a battery. Which of these is wrong *in this city*? They decide from memory, write it on a paper tag, and move on.

That job matters. About 15–25% of what goes into curbside recycling doesn't belong there (the National Academies put the average at 15–20%). Plastic bags wrap around sorting machines; batteries and vapes start fires in trucks. And tagging is one of the few fixes proven to work: in Spokane County, tags that named the actual items cut contamination by 12.9 percentage points, against 3.4 on routes without tags. In California, SB 1383 now makes it the law: every jurisdiction must inspect containers on every route each year, notify households and keep records.

When I chose what to build, I passed on a "scan your bin" app for households: lots of teams build one, and nobody checks its mistakes. I picked this job instead because it's proven, it's legally required, and a city could actually buy something that makes it faster. So I asked: what if the tag could write itself from one photo, using the city's own rules instead of memory?

## What it does

- **At the cart:** the inspector takes one photo on their phone. Two object detectors find contaminants (plastic bags and film, bagged recyclables, food, foam, hoses and cords, batteries and electronics, clothing, food-soiled paper, glass). The city's own rules decide which are wrong in *that* cart and what the resident should do instead. Each item gets a numbered box and a close-up.
- **The inspector stays in charge:** one tap removes a wrong box; anything the camera missed can be added. Blurry or dark photos get a warning. Confirming locks the result.
- **Every city is different:** the same photo of two glass jars is "2 wrong items" in Boise's blue recycle cart and "nothing wrong" in San Francisco's. Each city is one YAML file, written from its official guide, with sources and dates.
- **For the resident:** a notice to print or read on a phone, with the wrong items numbered on the photo and the city's own fix text, in every language of the city (English and Spanish in Boise; English, Spanish and Chinese in San Francisco). A QR code opens the resident's own page.
- **For the city:** a dashboard with a map of routes, weekly trends, the most common contaminants, an estimate of whether tagging worked (difference-in-differences with a 95% bootstrap interval), and SB 1383 route-review records as CSV. It runs on a clearly labelled **simulated** city until a real pilot.

Live: https://curbsight.onrender.com (free server: the first visit can take about a minute).

## How I built it

- **The model:** I fine-tuned Ultralytics **YOLO11s** on four public datasets (TACO, Bower, a synthetic set, and the Remondis Contamination Dataset of real bin contents filmed from collection trucks), mapped onto my 9 classes, on Kaggle's free GPU. I test on data it never trained on: the *last* recording sessions of the bin footage, held out whole. A second model, **YOLOE**, takes class names as text and needs no training; it handles glass, clothing and electronics, where it scored better.
- **Running it cheaply:** both models are exported to **ONNX** and run with ONNX Runtime on a plain CPU, with my own pre- and post-processing: 108 MB of packages instead of 690 MB for PyTorch. I checked my code against Ultralytics box by box: 110 of 110 boxes match.
- **The app:** **FastAPI** with **SQLModel/SQLite**; server-rendered HTML with **htmx** and **Tailwind**, so the phone screen stays light. **Leaflet** with OpenStreetMap tiles for the map; charts drawn on the server as SVG; **segno** for QR codes.
- **Deployment:** one **Docker** image (the app, the rules and both models) on Render's free web service: 0.1 CPU and 512 MB.
- **Testing:** 208 automated tests, and I proved they work: a script puts 96 deliberate bugs into the code, one at a time, and checks that a test fails for each. All 96 were caught.

## Challenges I ran into

- **0.02.** My first model, trained on litter photos, found plastic bags well in litter but scored mAP50 **0.02** on real bin footage: it had learned plastic on grass and counters, not in bins. Training on earlier recording sessions of real bins took it to **0.63**, and the larger YOLO11s to **0.78**. Data mattered about four times more than model size.
- **"Battery" was drink cans.** One dataset's documentation said id 6 was battery, the class I needed most. Before using it I cut out about 50 boxes per class and looked: every id was shifted, and there were no batteries at all. Nothing would have crashed; the model would just have learned that cans are batteries.
- **98% wasn't good enough.** My ONNX code first matched Ultralytics on 98.2% of boxes. The cause was the image resize: Pillow averages many pixels when shrinking; the resize the model was trained with uses only the 4 nearest. I rewrote it and got 110 of 110.
- **87 seconds a photo.** On a server with a tenth of a CPU, each model saw the machine's 16 cores and started 8 threads fighting over 0.1 CPU. Reading the real CPU limit brought it to about 6–8 s; a lock so photos are analysed one at a time stopped three photos at once from running out of memory.
- **My own phone photos.** On my first real photos of a household bin, the model found none of the 6 wrong items. I measured that instead of hiding it, added YOLOE for the classes where it did better, and designed the whole flow around a person confirming every result.

## Accomplishments that I'm proud of

- mAP50 **0.78** for plastic bags on real bin footage the model never trained on, from a model that started at 0.02.
- The whole flow works on a phone, live, for **$0**: photo → detections → inspector confirms → notice with QR → dashboard and records.
- Rules as data: a new city is a file, not code, and the same photo gets a different, correct answer in each city.
- Honest numbers: every number in the README comes from a run, the dashboard says "simulated" everywhere, and the warning thresholds for blurry and dark photos were measured on 45 photos (at sharpness 96, the model kept only 36% of its finds).

## What I learned

- Test on what the job really looks like. A score on the wrong kind of data told me almost nothing.
- Look at the data before trusting its labels.
- A free server is a design constraint, not an afterthought: measure under its real limits early.
- Web development, HTTP, HTMX, Docker and git were new to me; I learned them by building this.
- When a model is weak, design the product so a person catches its mistakes, and say so plainly.

## What's next for CurbSight

1. Our own labelled phone photos of real carts, to train and test on the real job.
2. A time study, already designed with printable sheets: the same carts inspected on paper and with the app, by two inspectors who swap methods, to measure seconds per cart.
3. Blur faces and house numbers before photos are stored.
4. More cities, and a pilot with a real route to replace the simulated dashboard.
5. Logins for inspectors and city staff.

## Theme: Rethinking Waste

Curbside recycling carts typically carry 15–25% contamination (plastic film, food-soiled material, hazardous batteries), which jams sorting lines, starts fires and sends loads to landfill. Cart tagging is one of the few interventions proven to reduce it (tags naming the actual items cut contamination 12.9 points against 3.4 on control routes in Spokane County), and California's SB 1383 now requires every jurisdiction to inspect containers on all routes each year, notify households and keep records. But the work is manual and paper-based. CurbSight makes it fast, item-specific and auditable with nothing but a phone, under each city's own rules. Success would be measured by (1) contamination rate on tagged routes against matched control routes, by difference-in-differences with a confidence interval (built and working on a simulated city); (2) inspector seconds per cart against paper (study designed, not yet run); (3) per-class detection precision and recall on held-out data (published: plastic bags in real bin footage, mAP50 0.78); and (4) repeat-violation rate among notified households.

## Built with (Devpost tags)

python · fastapi · sqlite · sqlmodel · htmx · tailwindcss · jinja · leaflet · openstreetmap · yolo · ultralytics · onnx · onnxruntime · kaggle · docker · render · numpy · pillow · three.js · claude-code

## AI tools used (required in the description)

Claude Code (Anthropic) was used throughout as a coding and writing assistant: code, tests, dataset scripts, documentation, and the demo video's script and graphics. Every result was run and checked, and every test was checked to fail when the code is broken on purpose. The Spanish and Chinese notice texts were written with an AI tool and haven't been checked by a native speaker. The video's captions were timed with faster-whisper (OpenAI's Whisper `small.en`, run locally); the caption text is the script's. Music: "Convergence" by Scott Buckley, released under CC BY 4.0 (https://creativecommons.org/licenses/by/4.0/), www.scottbuckley.com.au

## Links

- Live app: https://curbsight.onrender.com
- Code: https://github.com/SadMan-ZaMaN/Curbsight
- Video: https://youtu.be/h0XHq130eD0
