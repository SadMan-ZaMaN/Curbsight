# CurbSight

**AI-assisted curbside bin inspections for cleaner recycling and compost.**

An inspector photographs an open bin with a phone. CurbSight finds the contaminants (plastic bags, food in the recycling, batteries and more), judges them against *that city's* own rules, and produces a personalized notice for the resident plus the route-review records California cities must keep under SB 1383. No hardware is needed beyond a phone.

> Built for **Arbiter Hacks V1, Theme track: Rethinking Waste**. Work in progress.

## Status

| Part | State |
|---|---|
| City rules engine (YAML) | ✅ San Francisco and Boise, from their official guides |
| Photo ingestion (rotation fix, metadata stripping) | ✅ first version |
| Detection dataset | ✅ public data converted and merged (TACO, Bower, Mendeley synthetic, Remondis bin-camera frames); own photos optional |
| Detector | ✅ YOLO11s trained on a free Kaggle GPU; finds plastic bags in held-out bin contents at mAP50 0.78 (see [Results](#results-so-far)) |
| Photo → verdict pipeline | ✅ `app/pipeline.py`: runs the detector on a CPU with ONNX Runtime (70–160 ms per photo on a laptop, depending on photo size) and judges every item against the city's rules |
| Web app backend | ✅ `app/store.py` + `app/api.py`: upload a photo over HTTP → detections and verdicts → saved in SQLite; about 0.1 s per phone-sized photo and 0.4 s per 12 MP photo on a laptop |
| Inspector's phone screen | ✅ `app/pages.py` + `app/templates/`: take a photo → numbered boxes and a close-up of each item → remove wrong boxes, add missed items → confirm (then locked). Tested in a desktop browser at phone size; not yet on a real phone |
| Notices, resident page, dashboard | ⏳ |

## Repository layout

```
app/      the product: rules engine, pipeline, web app
ml/       data preparation, training and evaluation
rules/    one YAML file per city (what goes in which bin)
tests/    automated tests (pytest)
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

## Run the detector on a photo

The app runs the trained model as an ONNX file with ONNX Runtime, so it needs no PyTorch and no GPU. Export it once (this step needs `pip install ultralytics onnx onnxslim`), which also checks that the app finds the same boxes as Ultralytics:

```powershell
python -m ml.export_onnx ml/models/curbsight_public_remondis_s.pt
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

Inspections are saved in `storage/` (set `CURBSIGHT_STORAGE` to use another folder). It needs the exported model in `ml/models/` (see above). After an update that changes the database tables, delete `storage/` (it holds test data only). Browsers share the phone's location only with HTTPS pages or `localhost`, so to try the screen on a phone during development, give the local server a temporary HTTPS address with a free [Cloudflare quick tunnel](https://developers.cloudflare.com/cloudflare-one/networks/connectors/cloudflare-tunnel/do-more-with-tunnels/trycloudflare/) (no account) in a second terminal, and open the `https://…trycloudflare.com` address it prints:

```powershell
cloudflared tunnel --url http://127.0.0.1:8000
```

The app has no login yet: anyone with that address can see the inspections, including locations, so stop the tunnel (Ctrl+C) when you're done.

## Run the tests

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
pytest
```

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

Software: the detector is [Ultralytics YOLO11](https://github.com/ultralytics/ultralytics) (AGPL-3.0), used for training and export; the app runs the exported model with [ONNX Runtime](https://onnxruntime.ai/) (MIT). The web app uses [FastAPI](https://fastapi.tiangolo.com/) (MIT) on [Starlette](https://starlette.dev/) (BSD-3-Clause), [Uvicorn](https://uvicorn.dev/) (BSD-3-Clause), [SQLModel](https://sqlmodel.tiangolo.com/) (MIT) with [SQLAlchemy](https://www.sqlalchemy.org/) (MIT) and SQLite, and [python-multipart](https://github.com/Kludex/python-multipart) (Apache-2.0). The inspector's screen is rendered with [Jinja2](https://jinja.palletsprojects.com/) (BSD-3-Clause) and uses these files, copied into `app/static/vendor/`: [htmx](https://htmx.org/) 2.0.11 (0BSD), the [Tailwind CSS](https://tailwindcss.com/) 4.3.5 browser build (MIT), and the [Public Sans](https://github.com/uswds/public-sans) typeface (SIL Open Font License 1.1, licence file included). Phone testing during development uses [cloudflared](https://github.com/cloudflare/cloudflared) (Apache-2.0), which isn't part of the app.

## License

MIT. See [LICENSE](LICENSE).
