# Khanison Trisat — Portfolio

Personal portfolio site with an AI assistant that answers recruiters' questions about my work, in Thai or English.

- **Frontend:** React + Vite, a Three.js skill map, Thai/English toggle.
- **Chat:** a fine-tuned intent classifier → retrieval over my profile → one Gemini call.
- **Backend:** Python FastAPI, deployed as a Vercel function. The classifier runs as its own small service.

## How the chat answers

1. **Classify.** The question goes to `portfolio-intent`, a `multilingual-e5-small` model I fine-tuned on hand-written Thai and English questions. It picks one of 8 topics: about, skills, experience, education, projects, contact, greeting, off_topic. Test accuracy 95% on 80 held-out questions (an earlier `xlm-roberta-base` version scored 88.75% and was too big for a free server). Model: [huggingface.co/KhanisonKNS/portfolio-intent](https://huggingface.co/KhanisonKNS/portfolio-intent)
2. **Retrieve.** The profile (`BackEnd/data/profile.json`) is split into one chunk per project, skill group, job and degree, embedded with `gemini-embedding-001`. Only chunks from the predicted topic are ranked; if none match well, all chunks are ranked.
3. **Answer.** One Gemini call writes the reply from the top 3 chunks plus the recent conversation. Short greetings are answered without calling the LLM.

If the classifier is asleep or slow (3 s timeout), step 2 simply ranks all chunks, so the chat never waits on it. Gemini calls rotate through several API keys and models when one runs out of free quota.

## Repo layout

| Path | What |
| --- | --- |
| `FrontEnd/` | React site |
| `BackEnd/app/` | FastAPI: `agent.py` (pipeline), `intent.py` (classifier client), `retrieval.py`, `llm.py` (Gemini + key rotation) |
| `BackEnd/data/profile.json` | All site content, Thai and English |
| `api/index.py`, `vercel.json` | Vercel deployment |
| `ml/intent/` | Dataset, training (`train.py`), ONNX int8 export, and the classifier service (`serve/`, Docker) |

## Run locally

```powershell
cd BackEnd
py -3.10 -m venv .venv
.\.venv\Scripts\pip install -r requirements.txt
copy .env.example .env   # add GEMINI_API_KEYS (and CLASSIFIER_URL if the classifier is running)
.\.venv\Scripts\uvicorn app.main:app --reload --port 8000
```

```powershell
cd FrontEnd
npm install
npm run dev   # http://localhost:5173, proxies /api to :8000
```

Classifier service (optional; without it the chat searches every section):

```powershell
cd ml\intent\serve
docker build -t portfolio-intent .
docker run -p 7862:8080 portfolio-intent   # CLASSIFIER_URL=http://localhost:7862/classify
```

## Tests

```powershell
cd BackEnd
.\.venv\Scripts\python -m pytest -q
```

## Retrain the classifier

```powershell
cd ml\intent
python check_data.py      # dataset sanity check
python train.py           # fine-tune + report (out/report.json)
python export_onnx.py     # int8 ONNX, checks accuracy is still >= 85%
```
