# 🚀 CareerOS — Autonomous AI Career Operating System

> "A team of AI career assistants continuously helping you get better jobs automatically."

![Python](https://img.shields.io/badge/Python-3.9%2B-blue)
![Flask](https://img.shields.io/badge/Flask-3.1-green)
![Ollama](https://img.shields.io/badge/Ollama-qwen2.5%3A3b-orange)
![SQLite](https://img.shields.io/badge/Database-SQLite-lightgrey)

---

## 📋 Table of Contents

- [Overview](#overview)
- [Features](#features)
- [Architecture](#architecture)
- [Quick Start](#quick-start)
- [Prerequisites](#prerequisites)
- [Installation](#installation)
- [Usage Guide](#usage-guide)
- [Project Structure](#project-structure)
- [Tech Stack](#tech-stack)
- [Agent System](#agent-system)
- [API Reference](#api-reference)
- [Roadmap](#roadmap)
- [Troubleshooting](#troubleshooting)

---

## 🌟 Overview

CareerOS is a **multi-agent AI system** that automates your job search workflow. It runs locally on your machine, uses open-source AI models, and acts like a team of career assistants working 24/7 to:

- Parse and understand your resume
- Match you with the best jobs
- Optimize your resume for each job (ATS-friendly)
- Track your applications
- Prepare you for interviews *(Phase 2)*
- Draft recruiter outreach *(Phase 4)*

**Hardware-friendly**: Designed for 6GB GPU / 12GB RAM. All AI runs locally via Ollama.

---

## ✨ Features (Phase 1)

### 🤖 Agent 1 — Resume Parser
- Upload resume PDF → AI extracts structured profile
- Parses: name, skills, experience, education, projects
- Generates semantic embeddings for matching

### 🎯 Agent 3 — Job Matcher
- Paste any job description → instant match analysis
- **4-signal scoring**: semantic similarity (40%), skill overlap (30%), experience match (15%), keyword overlap (15%)
- Identifies missing skills
- Tracks and ranks all your job opportunities

### 📝 Agent 4 — Resume Optimizer
- Tailors your resume for each specific job
- Rewrites professional summary
- Reorders skills by relevance
- Adds truthful keywords (never fabricates!)
- Before/After ATS score comparison

### 📊 Dashboard
- Real-time stats: jobs tracked, match scores, optimized resumes
- Agent activity feed
- Quick actions

---

## 🏗️ Architecture

```
                    ┌─────────────────────────┐
                    │     Flask Web Server     │
                    │    (Port 5000)           │
                    └────────┬────────────────┘
                             │
              ┌──────────────┼──────────────┐
              │              │              │
        ┌─────▼─────┐ ┌─────▼─────┐ ┌─────▼──────┐
        │  Profile   │ │    Job    │ │  Resume    │
        │  Agent     │ │  Matcher  │ │  Optimizer │
        └─────┬─────┘ └─────┬─────┘ └─────┬──────┘
              │              │              │
        ┌─────▼──────────────▼──────────────▼─────┐
        │              Services Layer              │
        │  ┌──────────┐ ┌──────────┐ ┌──────────┐ │
        │  │  Ollama   │ │Embedding │ │Scheduler │ │
        │  │  Service  │ │ Service  │ │ Service  │ │
        │  └──────────┘ └──────────┘ └──────────┘ │
        └────────────────────┬────────────────────┘
                             │
                    ┌────────▼────────┐
                    │  SQLite Database │
                    │  (careeros.db)   │
                    └─────────────────┘
```

---

## ⚡ Quick Start

```bash
# 1. Navigate to the project
cd Desktop\CareerOS

# 2. Install dependencies
pip install -r requirements.txt

# 3. Start Ollama (in a separate terminal)
ollama serve

# 4. Pull the AI model (first time only)
ollama pull qwen2.5:3b

# 5. Launch CareerOS
python run.py

# 6. Open in browser
# http://127.0.0.1:5000
```

---

## 📦 Prerequisites

| Software | Version | Purpose |
|----------|---------|---------|
| **Python** | 3.9+ | Core runtime |
| **Ollama** | Latest | Local LLM inference |
| **qwen2.5:3b** | Via Ollama | Resume optimization & keyword extraction |
| **pip** | Latest | Package management |

### Hardware Requirements

| Resource | Minimum | Recommended |
|----------|---------|-------------|
| GPU VRAM | 4 GB | 6 GB |
| RAM | 8 GB | 12 GB |
| Storage | 2 GB | 5 GB |

---

## 📥 Installation

### Step 1: Install Python Dependencies

```bash
cd Desktop\CareerOS
pip install -r requirements.txt
```

### Step 2: Install Ollama

Download from [ollama.com](https://ollama.com) and install.

```bash
# Start Ollama server
ollama serve

# Pull the AI model (first time only, ~2GB download)
ollama pull qwen2.5:3b
```

### Step 3: Run CareerOS

```bash
python run.py
```

Open http://127.0.0.1:5000 in your browser.

---

## 📖 Usage Guide

### 1. Upload Your Resume

1. Go to **Profile** page (sidebar → 👤 Profile)
2. Drag & drop your resume PDF into the upload zone
3. Wait for AI parsing (10-30 seconds)
4. Review the extracted profile — edit if needed

### 2. Add a Job

1. Go to **Jobs** page (sidebar → 💼 Job Matches)
2. Click **"Add Job"** button
3. Fill in: Job Title, Company, Location
4. **Paste the full job description** (most important!)
5. Click **"Add Job & Compute Match"**
6. AI will analyze and score the match automatically

### 3. Optimize Your Resume

1. Go to **Resume Optimizer** (sidebar → 📄 Resume Optimizer)
2. Select a job from the dropdown
3. Click **"Generate Optimized Resume"**
4. Review:
   - ATS score before vs. after
   - Rewritten summary
   - Reordered skills
   - Added keywords
5. Copy the optimized content for your application

### 4. Track Your Progress

- Use the **Dashboard** to see overall stats
- Change job statuses: New → Applied → Interview → Offer/Rejected
- Filter and sort jobs by match score, date, or status

---

## 📁 Project Structure

```
CareerOS/
├── run.py                          # 🚀 Entry point — run this!
├── app.py                          # Flask app factory + API routes
├── config.py                       # All configuration settings
├── requirements.txt                # Python dependencies
│
├── agents/                         # 🤖 AI Agents
│   ├── profile_agent.py            # Resume parsing + profile extraction
│   ├── job_matcher_agent.py        # Job-profile matching engine
│   └── resume_optimizer_agent.py   # Resume tailoring for ATS
│
├── services/                       # ⚙️ Core Services
│   ├── ollama_service.py           # Ollama LLM wrapper (retry logic)
│   ├── embedding_service.py        # Sentence-transformers + FAISS
│   └── scheduler_service.py        # APScheduler background tasks
│
├── database/                       # 💾 Database Layer
│   ├── schema.sql                  # SQLite table definitions
│   └── db.py                       # Connection factory + CRUD helpers
│
├── templates/                      # 🎨 Frontend HTML (Jinja2)
│   ├── base.html                   # Base layout with sidebar
│   ├── dashboard.html              # Command Center
│   ├── profile.html                # Profile management
│   ├── jobs.html                   # Job listing + matching
│   └── resume.html                 # Resume optimization
│
├── static/                         # 🎨 Frontend Assets
│   ├── css/style.css               # Premium dark glassmorphism theme
│   └── js/
│       ├── app.js                  # Core utilities (API, toast, etc.)
│       ├── dashboard.js            # Dashboard page logic
│       ├── profile.js              # Profile page logic
│       └── jobs.js                 # Jobs + resume page logic
│
└── data/                           # 📊 Runtime Data (auto-created)
    ├── careeros.db                 # SQLite database
    ├── uploads/                    # Uploaded resume PDFs
    ├── resumes/                    # Generated resumes
    └── faiss_index/                # Cached vector indices
```

---

## 🛠️ Tech Stack

| Layer | Technology | Version |
|-------|-----------|---------|
| **Backend** | Flask | 3.1.3 |
| **Database** | SQLite | Built-in |
| **LLM** | Ollama (qwen2.5:3b) | 0.6.2 |
| **Embeddings** | all-MiniLM-L6-v2 | via sentence-transformers 5.5.1 |
| **Vector Search** | FAISS | 1.14.2 |
| **PDF Parsing** | pdfplumber | 0.11.9 |
| **Scheduler** | APScheduler | 3.11.2 |
| **Frontend** | HTML + CSS + Vanilla JS | — |

---

## 🤖 Agent System

### Agent Communication

Agents communicate through **SQLite** (shared database) and **shared service singletons**:

```
Agent 1 (Profile) ──saves──▶ SQLite ◀──reads── Agent 3 (Matcher)
                                      ◀──reads── Agent 4 (Optimizer)
```

### Background Automation (APScheduler)

| Job | Interval | Purpose |
|-----|----------|---------|
| Health Check | 30 min | Verify Ollama connection |
| Match Recompute | 60 min | Update all job scores |

---

## 🔌 API Reference

### Profile APIs

| Method | Endpoint | Description |
|--------|----------|-------------|
| `POST` | `/api/profile/upload` | Upload resume PDF |
| `GET` | `/api/profile` | Get structured profile |
| `PUT` | `/api/profile` | Update profile fields |

### Job APIs

| Method | Endpoint | Description |
|--------|----------|-------------|
| `POST` | `/api/jobs` | Add job (paste JD) |
| `GET` | `/api/jobs` | List all jobs + scores |
| `GET` | `/api/jobs/<id>/match` | Detailed match breakdown |
| `PUT` | `/api/jobs/<id>` | Update job fields |
| `POST` | `/api/jobs/<id>/optimize` | Generate optimized resume |
| `GET` | `/api/jobs/<id>/optimized-resume` | Get saved optimized resume |

### Utility APIs

| Method | Endpoint | Description |
|--------|----------|-------------|
| `GET` | `/api/stats` | Dashboard statistics |
| `GET` | `/api/agents/status` | Agent health status |

---

## 🗺️ Roadmap

| Phase | Status | Features |
|-------|--------|----------|
| **Phase 1** | ✅ Done | Profile Engine + Job Matching + Resume Optimizer + Dashboard |
| **Phase 2** | 🔜 Next | Interview Prep Agent + Analytics/Feedback Engine |
| **Phase 3** | 📋 Planned | Automated Job Discovery (13 platforms) |
| **Phase 4** | 📋 Planned | Recruiter Outreach + LinkedIn Content Agent |

### Phase 3 Platform Coverage (Planned)

| Platform | Type | Auto-Apply |
|----------|------|------------|
| LinkedIn | Jobs | Easy Apply (15/day limit) |
| Naukri | Jobs (India) | Full auto (30/day limit) |
| Indeed | Jobs (Global) | Full auto (20/day limit) |
| Glassdoor | Jobs | Scrape only |
| Wellfound | Startup Jobs | Full auto |
| YC Jobs | YC Startups | Scrape only |
| WeWorkRemotely | Remote | Scrape only |
| Remote.co | Remote | Scrape only |
| Arc.dev | Remote Dev | Scrape only |
| Upwork | Freelance | Draft proposals |
| Freelancer | Freelance | Draft bids |
| PeoplePerHour | Freelance | Draft bids |
| Guru | Freelance | Draft quotes |

---

## 🔧 Troubleshooting

### "Ollama generate failed after 3 retries"
- **Cause**: Ollama server not running or model not pulled
- **Fix**:
  ```bash
  ollama serve          # Start Ollama
  ollama pull qwen2.5:3b  # Pull the model
  ```
- Note: The app works without Ollama — it falls back to the default profile and skips LLM-based features.

### "Address already in use" on port 5000
- Another process is using port 5000
- **Fix**: Kill it or change `FLASK_PORT` in `config.py`

### Slow first startup
- The embedding model (`all-MiniLM-L6-v2`) downloads ~90MB on first run
- Subsequent starts are fast (~3-5 seconds)

### Resume parsing issues
- Only PDF files are supported in Phase 1
- Make sure the PDF contains selectable text (not scanned images)

---

## 👤 Default User Profile

The system comes pre-configured for:

| Field | Value |
|-------|-------|
| Name | Rahul Sharma |
| Location | Indore |
| Skills | Python, FastAPI, Flask, ML/DL, NLP, CV, RAG, LLMs, TensorFlow, OpenCV, etc. |
| Experience | ~3 years |
| Target Roles | AI Engineer, ML Engineer, Data Scientist, NLP Engineer, LLM Engineer, Python Developer |
| Salary Range | 8-15 LPA |

Upload your resume to override these defaults with AI-extracted data.

---

## 📄 License

This project is for personal use by Rahul Sharma.

---

## 🚀 Production Deployment

### Environment configuration
1. Copy the template: `cp .env.example .env`
2. Set a strong secret key:
   ```bash
   python -c "import secrets; print(secrets.token_hex(32))"
   # paste the output as FLASK_SECRET_KEY in .env
   ```
3. Production defaults are applied automatically — `FLASK_DEBUG=0`, `FLASK_ENV=production`.

### Run with a production WSGI server
```bash
# Windows / any platform (uses waitress, includes the background scheduler)
python serve.py

# Linux hosts (gunicorn, Flask app only):
waitress-serve --port 5000 wsgi:application      # windows
gunicorn -w 4 -b 0.0.0.0:5000 wsgi:application   # linux
```
*Note:* the APScheduler background jobs (health check, match recompute) run only
via `python run.py` / `python serve.py`. Pure WSGI deployments (`wsgi:application`)
serve without the scheduler — launch via `serve.py` behind a reverse proxy if you
need background automation.

> **Ollama** must be reachable (`ollama serve` + `ollama pull qwen2.5:3b`) for
> LLM-powered features. Without it the app degrades gracefully (rule-based parsing,
> empty keyword extraction).

---

## 🧪 Testing

Run the full integration test suite (covers page rendering, profile, job match,
optimization, stats, agent status, upload validation, and error cases):

```bash
venv\\Scripts\\python.exe -m unittest discover -s tests -v
```

Tests use an isolated temporary database and real embeddings/LLM where available,
so they exercise the true flows without touching your live data.

---

**Built with ❤️ by CareerOS AI Team**
