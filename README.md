# CurbSight

**One photo of a curbside cart → what's wrong in it, under that city's own rules → a notice the resident can read on their phone, and the records the city must keep.**

**Try it:** https://curbsight.onrender.com (free server: the first visit can take about a minute to wake it, then about 7–8 s a photo) · **Dashboard:** https://curbsight.onrender.com/dashboard · **Demo video:** https://youtu.be/h0XHq130eD0

<p>
<img src="docs/images/result-boise.jpg" width="240" alt="The inspector's screen: two glass jars boxed and numbered, 'wrong' in Boise's blue recycle cart">
<img src="docs/images/result-san-francisco.jpg" width="240" alt="The same photo under San Francisco's rules: the jars are fine">
<img src="docs/images/dashboard-impact.jpg" width="400" alt="The dashboard's 'Did the tags work?' estimate on the simulated city">
</p>

*Same photo, two cities: glass is wrong in Boise's blue cart and fine in San Francisco's. Right: the city dashboard's impact estimate, on a simulated city.*

## The problem

About **15–25%** of what goes into curbside recycling carts doesn't belong there ([National Academies, 2025](https://www.nationalacademies.org/read/27978/chapter/4): 15–20% on average). Plastic bags wrap around sorting machines, and batteries and vapes start fires in trucks and plants ([Resource Recycling, 2025](https://resource-recycling.com/e-scrap/2025/12/09/vape-fires-cost-waste-recycling-sector-2-5b-yearly/)).

Cities already have a fix that works: **cart tagging**. An inspector opens carts on a route and leaves a tag saying what was wrong. In Spokane County, tags that named the actual items cut contamination by **12.9 percentage points**, against **3.4** on routes without tags ([summary, 2020](https://static.spokanecity.org/documents/solidwaste/recycling/cart-tagging-executive-summary-2020-spokane-county.pdf)). In California it's also **the law**: SB 1383 requires every jurisdiction to inspect containers on every route each year, notify households, and keep records for audits ([14 CCR §18984.5](https://regulations.justia.com/states/california/title-14/division-7/chapter-12/article-3/section-18984-5)).

But it's done by eye and on paper, and what's "wrong" changes from city to city. CurbSight makes that job faster, item-specific and auditable, with nothing but a phone.

## How it works

```
 inspector's phone            server (FastAPI, one container, plain CPU)                       outputs
 ─────────────────            ─────────────────────────────────────────────                    ───────
 photo of the open  ──►  clean the photo (upright, GPS removed, 1600 px)
 cart, city, route        │
                          ├─► YOLO11s (fine-tuned)  ─┐  9 kinds of contaminant,
                          └─► YOLOE (text prompts)  ─┴─ each kind from one model (ONNX Runtime)
                                                      │
                          city rules: rules/<city>.yaml ─► verdict per item: fine / wrong cart /
                                                           hazard + the city's own fix text
                                                      │
 inspector removes a  ◄── numbered boxes + close-ups ─┘
 wrong box, adds a
 missed item, confirms ──► verdicts frozen, saved in SQLite ──►  notice (print or phone, QR code,
                                                                  English / Spanish / Chinese)
                                                             ──►  city dashboard: map, trends,
                                                                  "did the tags work?" estimate,
                                                                  SB 1383 records as CSV
```

- **A person confirms every result.** The model suggests; the inspector removes wrong boxes and adds what it missed. Nothing reaches a resident without that.
- **Rules are data, not code.** Each city is one YAML file, written from the city's official guide, with its sources and retrieval date, and checked when the app starts. Adding a city means writing a file.
- **Built for $0.** Trained on Kaggle's free GPU, runs on a CPU, hosted on a free server (0.1 CPU, 512 MB), so the app was tuned to fit it: one photo at a time, one thread per model.

## What it does

| Part | State |
|---|---|
| City rules engine (YAML) | ✅ San Francisco and Boise, from their official guides |
| Photo ingestion (rotation fix, metadata stripping) | ✅ first version |
| Detection dataset | ✅ public data converted and merged (TACO, Bower, Mendeley synthetic, Remondis bin-camera frames); own photos optional |
| Detector | ✅ YOLO11s trained on a free Kaggle GPU; finds plastic bags in held-out bin contents at mAP50 0.78. A second, untrained model (YOLOE, which takes class names as text) answers for batteries and electronics, clothing and glass (see [Results](#results-so-far)) |
| Photo → verdict pipeline | ✅ `app/pipeline.py`: runs the detectors on a CPU with ONNX Runtime (on a laptop, about 0.11 s per phone photo with YOLO11s alone, 0.29 s with both models) and judges every item against the city's rules |
| Web app backend | ✅ `app/store.py` + `app/api.py`: upload a photo over HTTP → detections and verdicts → saved in SQLite; about 0.1 s per phone-sized photo and 0.4 s per 12 MP photo on a laptop |
| Inspector's phone screen | ✅ `app/pages.py` + `app/templates/`: take a photo → numbered boxes and a close-up of each item → remove wrong boxes, add missed items → confirm (then locked). Tested in a desktop browser at phone size and on a real phone (Chrome, through an HTTPS tunnel) |
| Resident's notice | ✅ after the inspector confirms: the photo with the wrong items numbered, and the city's fix for each, on a phone or printed (one page on Letter or A4), in any language the city's rules file has (English and Spanish for Boise; English, Spanish and Chinese for San Francisco). Each item's verdict is saved at confirmation, so a later change to the rules can't change a notice already given. The printed notice has a QR code to the resident's own page, at a link with 256 random bits that can't be guessed from the notice number. The Spanish and Chinese texts were written with an AI tool and haven't been checked by a native speaker |
| Dashboard | ✅ `/dashboard`: a **simulated** city (`app/sim.py`), eight weeks of recycling-cart inspections on six San Francisco routes, half of them tagged, on a map with a week slider, a weekly trend (tagged against control routes) and the most common contaminants. Made up, and labelled so everywhere; only the size of the tagging effect comes from a real study (Spokane County and City, 2020: −12.9 percentage points on tagged routes, −3.4 on routes without tags) |
| Impact estimate | ✅ on the dashboard, "Did the tags work?": difference-in-differences (tagged routes' change minus control routes') with a bootstrap 95% interval (`app/impact.py`). On the simulated city: −10.0 points (−16.5 to −3.8) from weeks 1–2 to 7–8; with one inspection on each side the interval crosses zero. Over 200 simulated cities the interval contained the true effect 91.5% of the time, a little under 95% (measured 2026-12-16). This shows the method, not that CurbSight's notices work |
| SB 1383 records | ✅ CSV downloads, one row per inspected cart (route, date, what was wrong, whether a notice was left, the notice's link): the simulated city's, and the real **confirmed** inspections. Whether a cart's contents were thrown away (14 CCR §18984.6(a)(5)) isn't recorded: the hauler decides that |
| Deployment | ✅ live at **https://curbsight.onrender.com** (Render's free server: it sleeps when idle, so the first visit can take about a minute, then about 7–8 s a photo). A public demo: no locations are kept, and anyone with the link can see the photos |

## Repository layout

```
app/      the product: rules engine, pipeline, web app
ml/       data preparation, training and evaluation
rules/    one YAML file per city (what goes in which bin)
tests/    automated tests (pytest)
Dockerfile  the web app, the rules and both models in one container (see Run it in Docker)
```

## Data

The model is scored on data it never trains on, and each test set is reported separately:

| Test set | What it is | Measures |
|---|---|---|
| `test_bins` | 431 frames from cameras in collection-truck hoppers ([Remondis Contamination Dataset](https://zenodo.org/records/8248169)): the last recording session of each kind, never trained on (the earlier sessions train); near-duplicate video frames removed | finding plastic bags in real bin contents |
| `test_public` | 3 whole TACO photo sessions held out from training | most classes, on photos the model never saw |
| `test_own` | our own bin photos, taken following [docs/data-collection.md](docs/data-collection.md) and split by scene | the real job (not collected yet) |

Public datasets are mapped onto our 9 classes by [ml/class_map.yaml](ml/class_map.yaml) (every source category is assigned explicitly: one of our classes, background, or "skip the image"):

```powershell
python -m ml.get_taco    # TACO: downloads ~500 images + writes YOLO labels
python -m ml.get_bower   # Bower: converts the downloaded .parquet file (see the script's header)
python -m ml.get_mendeley --zip <path to the downloaded zip>   # synthetic set: rope, cloth, glass (training only)
python -m ml.get_remondis --zip <path to the downloaded zip>   # real bin contents: last sessions test, the rest train
python -m ml.build_dataset --zip   # merge everything into one YOLO dataset + a zip for training
```

Training runs on a free Kaggle GPU with [ml/train_kaggle.ipynb](ml/train_kaggle.ipynb) (upload the zip as a private Kaggle dataset, then run all cells).

### Results so far

All three models were scored in one run on the same held-out test sets (Dec 13, 2026; mAP50 = how well the boxes match the true ones, 0 to 1):

| Model | Training data | `test_bins`: plastic bags in bin contents (1,156 boxes) | `test_public`: plastic film in litter photos (148 boxes) |
|---|---|---|---|
| YOLO11n | public photos only | 0.02 | 0.50 |
| YOLO11n | + earlier Remondis sessions | 0.63 | 0.30 |
| **YOLO11s** | + earlier Remondis sessions | **0.78** (precision 0.76, recall 0.71) | **0.54** |

Training on images that look like the real job (bin contents seen from above) mattered far more than model size. Other classes (glass, foam, rope, …) have too few test boxes in public data to score reliably; that's what our own photos (`test_own`) are for.

**On our first phone photos of a household bin, YOLO11s found none of the 6 wrong items** (a battery, a remote, clothes, a plastic bag, a tissue, a filter cartridge): it boxed the whole pile as plastic film. So we tried [YOLOE](https://docs.ultralytics.com/models/yoloe/), a YOLO that takes the class names as text instead of being trained on them. Its prompts are the words of each class's definition, averaged per class (`ml/export_yoloe.py`). Scored the same way on the same test sets (Dec 14, 2026, exported `.onnx` files):

| mAP50 | YOLO11s | YOLOE small | YOLOE large |
|---|---|---|---|
| `test_bins`: plastic bags in bins | **0.78** | 0.16 | 0.29 |
| `test_public`: plastic film in litter | **0.54** | 0.26 | 0.36 |
| `test_public`: glass (20 boxes) | 0.11 | **0.36** | 0.30 |

YOLOE is much worse at plastic bags, so the app runs **both**: YOLO11s for everything except batteries/electronics, clothing and glass, which come from YOLOE small. Only the glass choice has a test score behind it. At the app's own threshold (confidence 0.25), on the 20 labelled glass items in the held-out litter photos, YOLOE small found 2, plus 1 glass box that matches no labelled glass (an oil bottle both models call glass); YOLO11s found 4, plus 19 glass boxes that match no labelled glass, among them a plastic tray, a foam tray, the sea and a person. Both miss most glass. The public test sets contain no batteries or electronics and only one piece of clothing, so those two come from 5 phone photos of one test bin: YOLOE small found the remote in all 5 and the clothes in 3, and YOLO11s found neither. Neither model found the battery. **Every result is confirmed by the inspector**, who removes wrong boxes and adds missed items.

## Run the detector on a photo

The app runs the trained model as an ONNX file with ONNX Runtime, so it needs no PyTorch and no GPU. Export it once (this step needs `pip install ultralytics onnx onnxslim`), which also checks that the app finds the same boxes as Ultralytics:

```powershell
python -m ml.export_onnx ml/models/curbsight_public_remondis_s.pt
python -m ml.export_yoloe        # optional second model; downloads about 600 MB into a temporary folder
```

Without `ml/models/yoloe_s_curbsight.onnx`, the app runs YOLO11s alone. Instead of exporting, you can download both exported files from the project's GitHub release; each is checked against its SHA-256 checksum:

```powershell
python -m ml.get_models
```

```python
from app.pipeline import analyze

result = analyze("bin.jpg", city="boise", bin_type="recycling")
result.contaminated        # True if anything is in the wrong bin
result.problems            # each wrong item, with the city's fix text (English, Spanish, …)
```

## Run the web app

```powershell
uvicorn app.main:create_app --factory --reload
```

Then open **http://127.0.0.1:8000** for the inspector's screen (on a laptop, "Take photo" opens the file picker), or http://127.0.0.1:8000/docs to try the JSON endpoints. Main ones:

| Endpoint | Does |
|---|---|
| `POST /api/inspections` | upload a photo (`photo`, `city`, `bin_type`, optional `route`, `latitude`, `longitude`) → detections, verdicts and problems; saved |
| `GET /api/inspections` · `GET /api/inspections/{id}` | read them back; add `?lang=es` for Spanish texts |
| `GET /api/inspections/{id}/photo` | the stored photo: upright, at most 1600 px, with its metadata (GPS, phone model) removed |
| `GET /api/cities` | the cities and their bin names |
| `GET /api/simulated` | **simulated data** for the dashboard: weekly contamination per route, tagged vs untagged routes, top items, each cart's weeks contaminated |
| `GET /dashboard` | the city dashboard (simulated data): map, trend, top contaminants, downloads |
| `GET /dashboard/records.csv` | the simulated city's inspections as SB 1383 records (`simulated = yes` on every row) |
| `GET /inspections.csv` | the real, confirmed inspections as SB 1383 records, each with its notice link |
| `GET /inspections/{id}/notice?lang=es` | the resident's notice for a confirmed inspection (a page to read or print), with a QR code to the resident's page |
| `GET /r/{token}?lang=es` | the resident's page, opened from that QR code: the same notice, without the inspector's links |

Inspections are saved in `storage/` (set `CURBSIGHT_STORAGE` to use another folder). It needs the exported model in `ml/models/` (see above). After an update that changes the database tables, delete `storage/` (it holds test data only). Browsers share the phone's location only with HTTPS pages or `localhost`, so to try the screen on a phone during development, give the local server a temporary HTTPS address with a free [Cloudflare quick tunnel](https://developers.cloudflare.com/cloudflare-one/networks/connectors/cloudflare-tunnel/do-more-with-tunnels/trycloudflare/) (no account) in a second terminal, and open the `https://…trycloudflare.com` address it prints:

```powershell
cloudflared tunnel --url http://127.0.0.1:8000
```

The app has no login yet: anyone with that address can see the inspections, including locations, so stop the tunnel (Ctrl+C) when you're done.

## Run it in Docker

The `Dockerfile` packs the app, the city rules and both models into one image (672 MB) that any Docker host can run:

```powershell
docker build -t curbsight .
docker run --rm -p 8000:8000 curbsight
```

Then open http://localhost:8000. The image is set up as a **public demo**: it keeps no locations, the screen warns that anyone with the link can see the photos, and its data lives in `/tmp`, so it's gone when the container restarts. Built from a fresh clone, it downloads the models from the GitHub release.

It is made to fit a small free server. Measured on 2026-12-14 with Docker's limits, for one 12-megapixel photo: 0.55–0.60 s of analysis (0.7–0.8 s for the whole upload) with 2 CPUs, and 6.7–7.8 s (8–10 s for the whole upload) with 0.1 CPU and 512 MB of memory, the size of a free Render web service. Photos sent at the same time are analysed one after another, so memory stays under the limit.

## Run the tests

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
pytest
```

`requirements-app.txt` lists only what the web app needs, pinned to the versions the tests passed with; the Docker image installs that one. `requirements.txt` adds the test and data tools.

## Limitations, honestly

- **The model is strong on one thing.** Plastic bags in real bin footage: mAP50 0.78. Glass, foam and rope score 0.06–0.20 on small test sets; food, soiled paper and textiles about 0; batteries aren't measured (no test set has any). On our first phone photos of a household bin, YOLO11s found none of the 6 wrong items. That's why a person confirms everything.
- **The bin test uses the same truck cameras on later days**, so it doesn't prove performance on phone photos. That needs our own labelled photos ([docs/data-collection.md](docs/data-collection.md)).
- **The dashboard runs on a simulated city.** Only the size of the tagging effect comes from a real study. It shows the method, not that CurbSight's notices work: that needs a real pilot.
- **Not yet measured:** how many seconds an inspection takes with the app against paper. The study is designed and its sheets are ready ([docs/time-study/](docs/time-study/)); it runs after this submission.
- **The Spanish and Chinese notice texts** were written with an AI tool and haven't been checked by a native speaker.
- **Privacy:** stored photos are stripped of their metadata, and the public demo keeps no locations. Faces and house numbers aren't blurred yet.
- **No login yet**: anyone with the link can see the demo's inspections.

## What's next

1. Our own labelled phone photos of real carts, to train and test the model on the real job.
2. The time study: paper against the app, on the same carts, by two inspectors.
3. Blur faces and house numbers before a photo is stored.
4. More cities: one rules file each.
5. Logins for inspectors and city staff.

## Built with

**Languages and frameworks:** Python, FastAPI, Starlette, Uvicorn, Pydantic, SQLModel, SQLAlchemy, SQLite, Jinja2, python-multipart (uploads), PyYAML (city rules), htmx, Tailwind CSS, Leaflet, the Public Sans font (OFL), segno (QR codes), Pillow, pillow-heif (iPhone photos), NumPy, Docker. **Testing and data tools:** pytest, httpx2 (FastAPI's test client), pyarrow (reads one dataset's Parquet file). **Machine learning:** Ultralytics YOLO11 (training and export, on PyTorch), YOLOE with MobileCLIP's text model (class prompts), ONNX Runtime (inference), Kaggle's free GPU (training). **Data:** TACO, Bower, a synthetic Mendeley dataset and the Remondis Contamination Dataset (see [Credits](#credits)); OpenStreetMap tiles. **Hosting:** Render (free web service), GitHub releases for the model files. **Demo video:** graphics in [three.js](https://threejs.org/) with [lemo-opuscar](https://github.com/lemomo-ai/lemo-opuscar) ([credits](docs/video/island/CREDITS.md)); app screens recorded with Playwright; cut in CapCut and finished with FFmpeg; captions timed with faster-whisper; music "Convergence" by Scott Buckley (CC BY 4.0).

**AI tools:** [Claude Code](https://claude.com/claude-code) (Anthropic) was used throughout as a coding and writing assistant: for code, tests, the dataset scripts, the documentation and the demo video's script and graphics. Every result in this README comes from a run of the code, and every test was checked to fail when the code is broken on purpose. The Spanish and Chinese notice texts were also written with an AI tool.


## Credits

Public datasets used for training and testing (each image's source and license is listed in the `sources.csv` written next to it):

| Dataset | License | Used for |
|---|---|---|
| [TACO: Trash Annotations in Context](https://github.com/pedropro/TACO) (Proença & Simões, 2020, [arXiv:2003.06975](https://arxiv.org/abs/2003.06975); data on [Zenodo](https://zenodo.org/records/3587843)) | CC BY 4.0 | plastic film, glass, foam, rope, tissues, food, shoes |
| [Bower waste annotations](https://huggingface.co/datasets/BowerApp/bower-waste-annotations) (BowerApp) | MIT | batteries and electronics, plastic film, glass |
| [A synthetic outdoor waste image dataset with YOLO-format annotations](https://data.mendeley.com/datasets/2x69gjbcz6/2) (Siam & Deb, Mendeley Data V2, 2026, [doi:10.17632/2x69gjbcz6.2](https://doi.org/10.17632/2x69gjbcz6.2)) | CC BY 4.0 | rope and string, clothing, glass |
| [Remondis Contamination Dataset (RCD)](https://zenodo.org/records/8248169) (Iqbal, Barthelemy, Perez & Davies, 2023, [doi:10.5281/zenodo.8248169](https://doi.org/10.5281/zenodo.8248169)) | CC BY 4.0 | plastic bags in real bin contents: earlier recording sessions for training, the last ones for testing |

City rules are summarized from the official guides of [Recology San Francisco](https://www.recology.com/recology-san-francisco/what-goes-where/), [SF Environment](https://www.sfenvironment.org/sfrecycles) and the [City of Boise Curb It program](https://www.cityofboise.org/departments/public-works/curb-it/); each rule file lists its sources and retrieval date, and marks the few rules the guides don't cover.

Class mappings were changed from the originals (our 9 classes instead of theirs); see [ml/class_map.yaml](ml/class_map.yaml).

Software: the detector is [Ultralytics YOLO11](https://github.com/ultralytics/ultralytics) (AGPL-3.0), used for training and export. The second detector is [YOLOE](https://github.com/THU-MIG/yoloe) (Wang et al., 2025, [arXiv:2503.07465](https://arxiv.org/abs/2503.07465); AGPL-3.0), built with Ultralytics. Its class embeddings are computed once, when the model file is built, by the text model of [MobileCLIP](https://github.com/apple/ml-mobileclip) (Vasu et al., 2024, [arXiv:2311.17049](https://arxiv.org/abs/2311.17049)), which is not shipped with the app. Apple Machine Learning Research Model is licensed under the Apple Machine Learning Research Model License Agreement. That agreement allows research use only, so the YOLOE file is used here in a non-commercial student project; for any commercial use, leave out `ml/models/yoloe_s_curbsight.onnx`, and the app runs YOLO11s alone. The app runs the exported models with [ONNX Runtime](https://onnxruntime.ai/) (MIT). The web app uses [FastAPI](https://fastapi.tiangolo.com/) (MIT) on [Starlette](https://starlette.dev/) (BSD-3-Clause), [Uvicorn](https://uvicorn.dev/) (BSD-3-Clause), [SQLModel](https://sqlmodel.tiangolo.com/) (MIT) with [SQLAlchemy](https://www.sqlalchemy.org/) (MIT) and SQLite, and [python-multipart](https://github.com/Kludex/python-multipart) (Apache-2.0). The QR codes are made by [segno](https://github.com/heuer/segno/) (BSD-3-Clause). The inspector's screen is rendered with [Jinja2](https://jinja.palletsprojects.com/) (BSD-3-Clause) and uses these files, copied into `app/static/vendor/`: [htmx](https://htmx.org/) 2.0.11 (0BSD), the [Tailwind CSS](https://tailwindcss.com/) 4.3.5 browser build (MIT), and the [Public Sans](https://github.com/uswds/public-sans) typeface (SIL Open Font License 1.1, licence file included). The dashboard's map uses [Leaflet](https://leafletjs.com/) 1.9.4 (BSD-2-Clause, licence file included), with map tiles and data © [OpenStreetMap](https://www.openstreetmap.org/copyright) contributors, served under the [OSM tile usage policy](https://operations.osmfoundation.org/policies/tiles/). Phone testing during development uses [cloudflared](https://github.com/cloudflare/cloudflared) (Apache-2.0), which isn't part of the app.

Demo video music: "Convergence" by Scott Buckley, released under CC BY 4.0 ([creativecommons.org/licenses/by/4.0](https://creativecommons.org/licenses/by/4.0/)), [www.scottbuckley.com.au](https://www.scottbuckley.com.au). The video's captions were timed with [faster-whisper](https://github.com/SYSTRAN/faster-whisper) (Whisper `small.en`, run locally); their text is the script's.

## License

MIT. See [LICENSE](LICENSE).
