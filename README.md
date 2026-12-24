<div align="center">

# Stink Bug Detector (Kokarca Dedektörü)

**AI-based brown marmorated stink bug detection, population monitoring and early warning for hazelnut orchards**

![Python](https://img.shields.io/badge/Python-3.12-3776AB?logo=python&logoColor=white)
![YOLO11](https://img.shields.io/badge/YOLO11-Ultralytics-111F68)
![FastAPI](https://img.shields.io/badge/FastAPI-0.111-009688?logo=fastapi&logoColor=white)
![React](https://img.shields.io/badge/React-19-61DAFB?logo=react&logoColor=black)
![Android](https://img.shields.io/badge/Android-1.4.0-3DDC84?logo=android&logoColor=white)

<img src="docs/gorseller/web_tespit.jpg" alt="Stink bugs found and boxed in a trap photo" width="85%">

</div>

The brown marmorated stink bug (*Halyomorpha halys*) is an invasive insect that spoils hazelnut kernels. The damage is
often noticed only when the nut is cracked. This project finds and counts the bug in trap photos and branch videos, and
helps growers answer one question: **"Which tree should I check today?"**

It is a graduation project in Computer Engineering at Düzce University, Türkiye, with a focus on the provinces of Düzce
and Sakarya.

## Target insects

| Brown marmorated stink bug | Green shield bug | Southern green stink bug |
|:---:|:---:|:---:|
| <img src="docs/gorseller/tur_kahverengi.jpg" width="220" alt="Brown marmorated stink bug"> | <img src="docs/gorseller/tur_yesil.jpg" width="220" alt="Green shield bug"> | <img src="docs/gorseller/tur_guney_yesil.jpg" width="220" alt="Southern green stink bug"> |
| *Halyomorpha halys* | *Palomena prasina* | *Nezara viridula* |

## Features

- **Trap counting:** boxes and counts the stink bugs in a sticky trap photo.
- **Tree scan:** follows the camera motion in a branch video and counts each bug once.
- **Live scan:** counts bugs in the camera view as you move.
- **Risk score:** gives a 0–100 score based on trap catches, the insect's development stage and temperature.
- **Orchard map and journal:** records how many bugs were seen on each tree and ranks the trees to check first.
- **Fixed camera monitoring:** reports when a camera goes silent, freezes or turns dark.
- **Assistant:** answers questions with sources; it never names a pesticide or a dose.
- **Offline Android app:** does the counting on the phone.

## Web app

| Today | Orchard map |
|:---:|:---:|
| <img src="docs/gorseller/web_bugun.jpg" alt="Today page"> | <img src="docs/gorseller/web_bahce.jpg" alt="Orchard map"> |
| **Species and damage** | **Regional risk map** |
| <img src="docs/gorseller/web_turler.jpg" alt="Species and damage page"> | <img src="docs/gorseller/web_harita.jpg" alt="Regional risk map"> |

*The interface is in Turkish. The menu, the Today page, the live scan and some newer pages are also available in English.
The sample orchard records were generated for demonstration.*

## Android app

<p align="center"><img src="docs/gorseller/telefon.jpg" alt="Four screens from the Android app" width="90%"></p>

## How it works

<p align="center"><img src="docs/gorseller/mimari.png" alt="System architecture" width="85%"></p>

Traps and branches use separate models. The first model, trained on trap images, found only 3.7% of the bugs on
branches; the model trained for branches found 92.9%.

## Results

| Measure | Result | Measured on |
|---|---|---|
| Mean counting error in traps | 8.89 → **0.76** bugs per frame | 79 test frames |
| Precision / recall in traps | 82% / 83% | 79 test frames |
| Recall for bugs never seen in training | 60% (85% for bugs also seen in training) | 524 test bugs |
| Recall on branches | 92.9% (phone model 90.7%) | 392 nature photos |
| Unique count in video | 47 of 49 bugs | 6 **synthetic** videos |

Most of the improvement came from correcting the training labels, not from using a larger model.

<p align="center"><img src="docs/gorseller/takip.png" alt="Mean counting error of the tracking methods" width="70%"></p>

### Known limitations

- The system has not been tried in a real hazelnut orchard or on a real phone; the Android app was tested on an emulator.
- 91% of the bugs in the trap test set also appear in training frames. Accuracy may drop on a different trap.
- The labels were reviewed with an AI tool and have not been confirmed by an entomologist.
- The weather data is real. The trap dates, and the counts of every trap except ORD-01, are simulated.
- The risk score and alert levels have not been validated in the field. The system does not make spraying decisions.

## Installation

Requirements: Windows 10/11, Python 3.12 and Node.js 22. An NVIDIA GPU is optional.

```powershell
cd kokarca-tespit
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install torch==2.4.1 torchvision==0.19.1 --index-url https://download.pytorch.org/whl/cu118
pip install -r requirements.txt
npm --prefix frontend install
powershell -ExecutionPolicy Bypass -File tools\start_app.ps1
```

Open <http://localhost:8000> in your browser. Answers written by Claude are optional: copy `.env.example` to `.env` and
add your own key.

**Android:** the ONNX models are not in the repository. Generate them from the trained weights:

```powershell
python tools\onnx_hazirla.py
```

Build steps (in Turkish): [mobil/MOBIL.md](mobil/MOBIL.md).

**Tests:**

```powershell
pip install pytest httpx
$env:PYTHONPATH = "src"
python -m pytest tests -q
```

Tests that need the dataset are skipped when it is missing.

## Folders

| Folder | Contents |
|---|---|
| [`kokarca-tespit/src/kokarca`](kokarca-tespit/src/kokarca) | Training, detection, counting, risk and evaluation code |
| [`kokarca-tespit/backend`](kokarca-tespit/backend) | FastAPI server |
| [`kokarca-tespit/frontend`](kokarca-tespit/frontend) | React web interface |
| [`kokarca-tespit/models`](kokarca-tespit/models) | Trained weights used by the app |
| [`kokarca-tespit/outputs`](kokarca-tespit/outputs) | Evaluation results and figures |
| [`mobil`](mobil) | Capacitor Android app |

### Not included

Raw images, labels and training runs are not shared. The iNaturalist, GBIF and Open-Meteo data can be downloaded again
with `python -m kokarca.download all`. Only a few reduced trap images are included, for the app's offline demo.

## Authors

- Furkan ALABAŞ
- Muhammed İsa ERKAN

An AI tool (Claude, by Anthropic) was used for writing code, reviewing labels and preparing documents.

## Sources and licences

- The detection models were trained with [Ultralytics YOLO](https://github.com/ultralytics/ultralytics) (AGPL-3.0).
- Weather data from [Open-Meteo](https://open-meteo.com), observation records from [GBIF](https://www.gbif.org) and [iNaturalist](https://www.inaturalist.org), base map © OpenStreetMap contributors.
- The species photos are from iNaturalist and were cropped to squares:
  [brown marmorated stink bug](https://www.inaturalist.org/observations/239465095) (CC0),
  [green shield bug](https://www.inaturalist.org/observations/27273249) (CC0),
  [southern green stink bug](https://www.inaturalist.org/observations/250907727) (© jamie bee, [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)).
- Credits for the photos used in training: [ATTRIBUTION.md](kokarca-tespit/ATTRIBUTION.md).
