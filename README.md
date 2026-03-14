# PDF QA Bot

Upload any PDF. Ask questions. Get streamed answers with page citations.

**Live demo:** https://karimelhakim.github.io/pdf-qa-bot
**Backend API:** Set via Render.com (see deploy guide below)

## Stack

| Layer | Local | Deployed |
|-------|-------|----------|
| LLM | Ollama + Llama 3.2 | Groq + Llama 3.3 70B |
| Embeddings | sentence-transformers | sentence-transformers |
| Vector DB | ChromaDB (in-memory) | ChromaDB (in-memory) |
| Backend | FastAPI | Render.com (free) |
| Frontend | React + Vite | GitHub Pages |

## Local Setup

### 1. Prerequisites
- [Ollama](https://ollama.com) installed and running
- Python 3.11+
- Node.js 18+

### 2. Pull the local model
```bash
ollama pull llama3.2
```

### 3. Backend
```bash
cd backend
python -m venv .venv
.venv/Scripts/activate      # Windows
# source .venv/bin/activate  # Mac/Linux
pip install -r requirements.txt
cp ../.env.example .env      # edit if needed
python run.py
```
Backend runs at http://localhost:8000

### 4. Frontend
```bash
cd frontend
npm install
npm run dev
```
Frontend runs at http://localhost:5173

## Deployment

### Backend → Render.com
1. Go to [render.com](https://render.com) → New Web Service
2. Connect your GitHub repo
3. Render auto-detects `backend/render.yaml`
4. Add `GROQ_API_KEY` in Render dashboard → Environment
5. Copy the Render URL (e.g. `https://pdf-qa-bot-backend.onrender.com`)

### Frontend → GitHub Pages
1. Go to repo Settings → Secrets → add `RENDER_BACKEND_URL` = your Render URL
2. Push to `main` → GitHub Actions auto-deploys to GitHub Pages

## Project Structure
```
pdf-qa-bot/
├── backend/
│   ├── app/
│   │   ├── api/routes.py        # HTTP endpoints
│   │   ├── core/config.py       # env-based config
│   │   └── services/
│   │       ├── pdf_service.py   # PDF extraction + chunking
│   │       ├── vector_store.py  # embeddings + search
│   │       └── llm_service.py   # LLM streaming
│   ├── requirements.txt
│   └── render.yaml              # Render deploy config
├── frontend/
│   └── src/
│       ├── App.jsx              # main UI
│       └── api.js               # backend calls
└── .github/workflows/deploy.yml # CI/CD
```
