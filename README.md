# SunoClone – AI Music Generator

An open-source music generation platform similar to Suno AI, powered by [Meta's MusicGen](https://github.com/facebookresearch/audiocraft).

## Features

- **Text-to-music generation** – describe any music and hear it in seconds
- **Multiple genres** – pop, rock, jazz, classical, electronic, hip-hop, lo-fi, cinematic, and more
- **Adjustable parameters** – duration (5–30 s), temperature, guidance coefficient
- **Async processing** – submit a job, poll for completion
- **REST API** with OpenAPI docs
- **Web UI** – responsive dark-mode interface
- **SQLite persistence** – full generation history
- **Mock mode** – works without a GPU for development

---

## Quick Start

### 1. Clone & configure

```bash
git clone <repo-url>
cd sunoclone
cp .env.example .env
# Edit .env – set MODEL_NAME, DEVICE, SECRET_KEY
```

### 2. Docker (recommended)

```bash
docker compose up --build
```

Open http://localhost:8000

### 3. Local development

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --reload
```

---

## API Reference

Interactive docs: http://localhost:8000/docs

### Generate music

```http
POST /api/music/generate
Content-Type: application/json

{
  "prompt": "An upbeat pop song with piano and drums, happy mood",
  "style": "pop",
  "duration": 15,
  "temperature": 1.0,
  "cfg_coef": 3.0
}
```

**Response (202 Accepted)**

```json
{
  "id": "uuid",
  "status": "pending",
  ...
}
```

### Poll status

```http
GET /api/music/{id}
```

When `status` is `"completed"`, the response includes `file_url` for playback/download.

### List generations

```http
GET /api/music/?page=1&per_page=20
```

---

## Model Options

| Model | Size | Quality | GPU RAM |
|-------|------|---------|---------|
| `facebook/musicgen-small`  | 300 M | Good    | ~4 GB  |
| `facebook/musicgen-medium` | 1.5 B | Better  | ~8 GB  |
| `facebook/musicgen-large`  | 3.3 B | Best    | ~16 GB |

Set `MODEL_NAME` in `.env` or `docker-compose.yml`.

---

## Architecture

```
frontend/          Static HTML/CSS/JS UI
app/
  main.py          FastAPI app + lifespan hooks
  models/
    database.py    SQLAlchemy async models + DB init
    schemas.py     Pydantic request/response schemas
  services/
    music_generator.py  MusicGen singleton wrapper
  routes/
    music.py       /api/music endpoints
config.py          Pydantic-settings configuration
```

---

## License

MIT
