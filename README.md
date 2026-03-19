# RoomIX – AI-Powered Interior Design Assistant

An iOS application built with SwiftUI that provides personalised interior design recommendations using **self-hosted ML models** (no external AI APIs). Features culture & theme selection, AR furniture placement (ARKit/RealityKit), VR room preview (SceneKit), Firebase persistence, and a conversational design chatbot.

---

## Tech Stack

| Layer | Technology |
|---|---|
| UI | SwiftUI (iOS 17+), Material 3 design |
| Architecture | MVVM with shared `RoomFlowViewModel` |
| Navigation | `NavigationStack` + `NavigationPath` |
| Auth & Storage | Firebase (Auth, Firestore, Storage) |
| AR | ARKit + RealityKit |
| VR | SceneKit |
| Networking | URLSession (native) |
| Project Gen | [XcodeGen](https://github.com/yonaskolb/XcodeGen) |
| Backend | Python / FastAPI with PyTorch |
| ML | MobileNetV3 classifiers, DialoGPT chatbot, rule-based recommender |

---

## Project Structure

```
roomix/
├── project.yml                        # XcodeGen spec
├── RoomIX/
│   ├── App/
│   │   ├── RoomIXApp.swift            # @main — Firebase init + anonymous auth
│   │   └── AppState.swift             # AppPhase, AppTab, AppRoute, shared state
│   │
│   ├── Theme/
│   │   └── AppTheme.swift             # Material 3 colour + typography tokens
│   │
│   ├── Views/
│   │   ├── Splash/SplashView.swift
│   │   ├── Onboarding/WelcomeView.swift
│   │   ├── Navigation/MainTabView.swift    # Tab bar + NavigationStack routing
│   │   ├── Home/HomeView.swift
│   │   ├── Upload/RoomUploadView.swift     # Camera / photo picker → analyse
│   │   ├── Design/
│   │   │   ├── SelectStyleView.swift       # Culture + theme selection
│   │   │   └── DesignRecommendationsView.swift
│   │   ├── AR/ARFurniturePlacementView.swift
│   │   ├── VR/VRPreviewView.swift          # SceneKit 3D room preview
│   │   ├── Chat/AIChatView.swift
│   │   ├── Profile/ProfileView.swift
│   │   └── Components/
│   │       ├── PrimaryButton.swift
│   │       └── ImagePickerView.swift
│   │
│   ├── Models/
│   │   ├── APIModels.swift            # Request/response DTOs
│   │   ├── DesignTheme.swift          # 7 cultures + 4 themes
│   │   ├── ChatMessage.swift
│   │   └── FurnitureItem.swift        # AR furniture catalogue
│   │
│   ├── ViewModels/
│   │   ├── RoomFlowViewModel.swift    # Shared state for entire design flow
│   │   ├── ARViewModel.swift
│   │   └── ChatViewModel.swift
│   │
│   ├── Services/
│   │   ├── APIService.swift           # URLSession HTTP client → backend
│   │   ├── ARService.swift            # ARKit session config + USDZ loading
│   │   └── FirebaseService.swift      # Auth, Firestore, Storage wrapper
│   │
│   ├── Resources/
│   │   ├── GoogleService-Info.plist   # Firebase config
│   │   └── Info.plist
│   │
│   └── Assets.xcassets/
│
├── backend/
│   ├── main.py                        # FastAPI — wires to ml.inference modules
│   ├── requirements.txt               # PyTorch, transformers, fastapi, etc.
│   ├── .env.example
│   ├── smoke_test.py                  # Quick endpoint smoke test
│   ├── ml/
│   │   ├── configs/config.py          # Central paths, hyperparams, class lists
│   │   ├── data/
│   │   │   ├── common.py              # Splits, transforms, helpers
│   │   │   ├── image_datasets.py      # PyTorch Dataset classes
│   │   │   ├── prepare_room_data.py   # Room dataset prep
│   │   │   └── prepare_style_data.py  # Style dataset prep
│   │   ├── training/
│   │   │   ├── train_room_classifier.py   # MobileNetV3 room-type fine-tuning
│   │   │   └── train_style_classifier.py  # MobileNetV3 style fine-tuning
│   │   ├── inference/
│   │   │   ├── room_analyzer.py       # Room analysis (classifiers + k-means colors)
│   │   │   ├── recommendation_engine.py   # Culture/theme KB + retrieval + rules
│   │   │   └── chatbot.py            # Template KB + optional DialoGPT
│   │   ├── evaluation/
│   │   │   └── evaluate_classifiers.py    # Metrics, confusion matrix, qualitative
│   │   ├── preprocessing/
│   │   │   └── relabeling_plan.py     # Dataset gap analysis + CSV templates
│   │   └── artifacts/                 # Trained model checkpoints + eval metrics
│   │       ├── room_classifier/       # best_weights.pth (87% acc)
│   │       ├── style_classifier/      # best_weights.pth (53% acc)
│   │       └── recommendation/        # Knowledge base JSONs
│   └── dataset/                       # Training datasets (not committed)
```

---

## Cultures & Themes

### Cultures (7)
Indian Traditional · Japanese · Arabic · Mediterranean · Scandinavian · African · Western Modern

### Themes (4)
Gen Z · Royal · Classic · Minimal

---

## Navigation Flow

```
SplashView → WelcomeView → MainTabView
 ├── Home tab      → HomeView
 ├── Design tab    → RoomUploadView
 │                      └─▶ SelectStyleView (culture + theme)
 │                            └─▶ DesignRecommendationsView
 │                                  ├─▶ ARFurniturePlacementView
 │                                  └─▶ VRPreviewView
 ├── AR/VR tab     → ARFurniturePlacementView
 └── Profile tab   → ProfileView
     (Chat accessible via toolbar button → AIChatView sheet)
```

---

## Setup

### Prerequisites

- Xcode 15+ with iOS 17 SDK
- [XcodeGen](https://github.com/yonaskolb/XcodeGen) (`brew install xcodegen`)
- Python 3.10+ (for backend)
- Firebase project with `GoogleService-Info.plist`

### 1. Generate the Xcode Project

```bash
xcodegen generate
open RoomIX.xcodeproj
```

Xcode will resolve the Firebase SPM packages on first open.

### 2. Firebase Setup

Place your `GoogleService-Info.plist` in `RoomIX/Resources/`.
The app uses **anonymous authentication** — no sign-in UI required.

### 3. Run the Backend

```bash
cd backend
python -m venv venv && source venv/bin/activate
pip install -r requirements.txt
uvicorn main:app --reload --host 0.0.0.0 --port 8000
```

No API keys needed — all ML inference runs locally.

### 4. Train Models (optional — pretrained weights included)

```bash
cd backend
python -m ml.training.train_room_classifier    # ~5 min on Apple Silicon (MPS)
python -m ml.training.train_style_classifier   # ~5 min on Apple Silicon (MPS)
python -m ml.evaluation.evaluate_classifiers   # Generate per-class metrics
```

Trained artifacts are saved to `backend/ml/artifacts/`. The backend loads these
on startup. Without them it falls back to pretrained ImageNet features + heuristics.

**Current model accuracy:**
| Model | Test Accuracy | Macro F1 |
|---|---|---|
| Room Classifier (5 classes) | 87.0% | 0.872 |
| Style Classifier (5 styles) | 53.3% | 0.518 |

---

## Dataset Audit

| Dataset | Images | Use | Notes |
|---|---|---|---|
| House_Room_Dataset | 5,250 | Room-type classifier (5 classes) | Clean, well-labelled |
| Pinterest Interior Design | 4,142 | Style classifier (5 styles) | CSV splits provided |
| ecommerce_furniture_dataset_2024.csv | — | Furniture catalogue for recommendations | Product names + descriptions |
| bar.csv | — | Supplementary furniture data | |
| chatbot-data.csv / Conversation.csv | — | Chatbot fine-tuning (future) | Q&A pairs |
| train-00000-of-00001.parquet | — | Additional training data (Parquet) | Large file |
| ADE20K_2017_05_30_consistency | — | Scene segmentation (future) | MIT scene parsing |

---

## Hard Constraints

- **No external AI APIs** — no Anthropic, OpenAI, Google AI, etc.
- **Firebase required** — Auth + Firestore + Storage
- **Self-hosted ML** — all inference via PyTorch / transformers
- **iOS 17+** — uses latest SwiftUI features
- **Bundle ID: `roomix`** — matches Firebase config

---

## Architecture: MVVM

```
View  ──observes──▶  ViewModel  ──calls──▶  Service  ──HTTP──▶  Backend
 │                       │
 │                    @Published
 └──binds/reads──────────┘
```

- **Views** are pure SwiftUI – no business logic.
- **ViewModels** are `@MainActor ObservableObject` – own all state and async work.
- **Services** are plain `final class` singletons – stateless networking/AR helpers.
- **Models** are value types (`struct` / `enum`) – fully `Codable` where needed.

---

## Release / TestFlight

### Build for Device

```bash
xcodegen generate
xcodebuild build -project RoomIX.xcodeproj -scheme RoomIX \
  -destination 'generic/platform=iOS' \
  DEVELOPMENT_TEAM=N3G3PZCV9C
```

### Archive for TestFlight

```bash
xcodebuild archive -project RoomIX.xcodeproj -scheme RoomIX \
  -archivePath build/RoomIX.xcarchive \
  -destination 'generic/platform=iOS' \
  DEVELOPMENT_TEAM=N3G3PZCV9C

xcodebuild -exportArchive \
  -archivePath build/RoomIX.xcarchive \
  -exportPath build/export \
  -exportOptionsPlist ExportOptions.plist
```

Then upload the IPA via **Transporter** or **Xcode Organizer**.

### App Store Metadata

| Field | Value |
|---|---|
| Bundle ID | `roomix` |
| Version | 1.0.0 (Build 1) |
| Display Name | RoomIX |
| Category | Lifestyle / Design |
| Min iOS | 17.0 |
| Devices | iPhone, iPad |

---

## License

Private — all rights reserved.
