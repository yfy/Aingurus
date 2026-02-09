# AINGurus

**AI-Assisted Application Health & Rollout Decision Layer**

> "We don't create new alerts. We add a decision layer."

AINGurus, mevcut monitoring altyapısının (Firebase, Instana, Dataroid) üzerine oturan bir AI-destekli karar katmanıdır. Farklı kaynaklardan gelen sinyalleri korelasyonlayarak risk skoru üretir ve rollout için **CONTINUE / PAUSE / STOP** kararlarını otomatik olarak önerir.

## Tech Stack

- **Backend:** Python 3.11+, FastAPI, Pandas, SciPy
- **AI:** Google Gemini API
- **Frontend:** React + Vite + Tailwind CSS
- **Deploy:** Google Cloud Run + Firebase Hosting
- **Repo:** Azure DevOps

## Quick Start

```bash
# Backend
cd backend
python -m venv venv
source venv/bin/activate  # Windows: venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env  # API key'leri doldurun
uvicorn src.api:app --reload --port 8000

# Frontend
cd frontend
npm install
npm run dev
```

## Project Structure

```
aingurus/
├── backend/
│   ├── src/
│   │   ├── adapters/      # Firebase, Instana, Dataroid, Log adapters
│   │   ├── engine/        # Correlation engine, drift detector
│   │   ├── decision/      # Risk scorer, decision engine
│   │   ├── ai/            # Gemini client, prompts, report generator
│   │   ├── integration/   # Teams notifier, API endpoints
│   │   ├── models/        # Pydantic schemas, enums
│   │   └── utils/         # Config, helpers
│   ├── tests/
│   ├── data/mock/         # Mock data (3 scenarios x 2 platforms)
│   └── requirements.txt
├── frontend/
│   └── src/
│       ├── pages/         # Dashboard, SignalPanel, DecisionDetail
│       └── components/    # RiskGauge, ScenarioSelector, etc.
└── docs/
```

## Team: AINGurus
