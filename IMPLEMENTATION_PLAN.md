# IMPLEMENTATION PLAN

## Project Overview
The AI Economic Intelligence platform is an automated system designed to scrape, deduplicate, and analyze economic news from various Indonesian sources. It performs NLP-based topic classification, sentiment analysis, and evaluates the risk/opportunity impacts of macroeconomic events across 25+ specific industries in Indonesia. 

**Primary users and their goals:**
- **Economic Analysts & Business Strategists:** To gain real-time, data-driven insights into how current events impact various sectors.
- **Policymakers:** To monitor public sentiment and macroeconomic trends based on recent news cycles.

**Non-goals (what this project explicitly does NOT do):**
- Does NOT execute automated trading or financial transactions.
- Does NOT provide personal financial advice.
- Does NOT act as a manual news moderation platform.

## Tech Stack
*   **Backend Framework:** FastAPI — High-performance asynchronous Python API framework.
*   **Database ORM:** SQLAlchemy (Async) with `aiomysql` — For asynchronous, efficient database operations.
*   **Database:** MySQL — Relational database for storing articles, analysis, and structured impact data.
*   **Scheduling:** APScheduler — For managing automated cron-based scraping and ingestion pipelines.
*   **Scraping:** BeautifulSoup4, Feedparser, httpx — To extract text content and metadata from RSS feeds and raw HTML pages.
*   **NLP / AI:** Transformers (HuggingFace), Langchain, FAISS, Sentence-Transformers — For sentiment analysis, zero-shot classification, embeddings, and RAG capabilities.
*   **LLM Providers:** Google Gemini API (Primary) with OpenRouter Fallback Chain (Nvidia Nemotron, GPT OSS) for robust Chatbot processing.
*   **Frontend Framework:** React 19 + Vite — Modern, extremely fast development environment and UI library.
*   **Styling:** Tailwind CSS v3 — Utility-first CSS framework for rapid, consistent UI development.
*   **Charting:** Recharts v3.8 — React charting library for dashboard visualizations.

## Architecture
**Pattern chosen:** Client-Server with Monolithic Backend (Modular Service-based architecture internally). Chosen for simplicity of deployment while maintaining clear boundaries between data ingestion, processing, and the presentation/API layers.

**Key modules and their responsibilities:**
- `Ingestion`: Scrapers (Google, OJK, BI, BPS, RSS) and the Article Filter (handles deduplication via Union-Find).
- `NLP Pipeline`: Manages zero-shot topic classification and sentiment scoring using HuggingFace models.
- `Impact Engine`: Generates specific Opportunities, Risks, and Recommendations per industry based on news content.
- `API Routers`: FastAPI endpoints serving Dashboard statistics, News feeds, Analysis details, Industry Recommendations, and the Chatbot.

**Data flow diagram:**
```text
[External Sources: Google News, BI, OJK, BPS]
        |
        v
(Raw Articles)
        |
        v
[Ingestion Layer: Article Filter (Union-Find Deduplication)]
        |
        v
(Unique Articles)
        |
        v
[NLP Pipeline: Topic Classification & Sentiment Analysis]
        |
        v
[Impact Engine: Risk/Opportunity/Recommendation Generation]
        |
        v
[MySQL Database]  <--->  [FastAPI Backend]  <--->  [React Frontend (Dashboard)]
```

**External dependencies and integrations:**
- Public RSS Feeds & Institutional Portals (Google News, BI, BPS, OJK).
- HuggingFace Models (for local NLP processing).
- Google Gemini API (Primary Chatbot LLM).
- OpenRouter API (Fallback mechanism for LLM generation).

## Coding Standards
*   **Language conventions:** Python 3.1x (async/await, PEP8, type hinting), JavaScript/React 19 (ES6+, Functional Components, Hooks).
*   **Naming conventions:** 
    - `snake_case` for Python functions, variables, and file names.
    - `PascalCase` for Python classes and React components.
    - `camelCase` for JavaScript variables and functions.
*   **Error handling:** Use FastAPI `HTTPException` for API errors. Explicit `try-except` blocks must wrap pipeline operations with safe fallbacks. No silent failures. Validate all inputs at boundaries.
*   **Logging:** Use the Python `logging` module (`app.core.logger`) for key operations, failures, and pipeline transitions. Avoid `print()` spam.
*   **Testing requirements:** 
    - Unit testing for core pipeline algorithms (e.g., Union-Find deduplication, NLP processors).
    - Integration testing for all FastAPI endpoints.
    - e2e testing for critical frontend workflows.

## File Structure
```text
/
├── .env                        # Environment configurations
├── requirements.txt            # Backend dependencies
├── IMPLEMENTATION_PLAN.md      # This file (Single Source of Truth)
├── app/                        # Backend FastAPI Application
│   ├── api/                    # API Routers (news.py, analysis.py, etc.)
│   ├── core/                   # Configuration and Logger (config.py, logger.py)
│   ├── database/               # Models, Connection, and Schema
│   ├── repositories/           # Database access layer (SQLAlchemy wrappers)
│   ├── schemas/                # Pydantic models (domain.py, base.py)
│   ├── services/               # Core logic
│   │   ├── impact/             # Industry impact engines
│   │   ├── ingestion/          # Scrapers and Deduplication
│   │   ├── nlp/                # Topic and Sentiment pipelines
│   │   └── rag/                # Chatbot logic
│   └── main.py                 # Application entry point and Scheduler
└── frontend/                   # React + Vite Frontend Application
    ├── src/
    │   ├── api/                # Axios client and API wrappers
    │   ├── components/         # Reusable UI components (Navbar, Sidebar)
    │   ├── layouts/            # Page wrappers (MainLayout.jsx)
    │   ├── pages/              # Route components (Dashboard, News, etc.)
    │   ├── App.jsx             # React Router configuration
    │   └── main.jsx            # React DOM entry
    ├── tailwind.config.js      # Tailwind styling tokens
    └── package.json            # Frontend dependencies
```

## Implementation Phases
*   **Phase 1: MVP Core Pipeline** — Data Scraping, Database Schema, Basic NLP, and Foundation API. — [Success: Data flows successfully from internet to DB].
*   **Phase 2: Industry Impact & Frontend** — Implement Impact engines, stand up React dashboard, integrate UI with backend API. — [Success: Users can view categorized news and industry recommendations on the web UI].
*   **Phase 3: RAG Chatbot Integration** — Integrated Google Gemini SDK and OpenRouter for context-aware queries, utilizing a Multi-Provider Fallback Chain (Gemini -> Nemotron -> GPT-OSS). — [Success: Users can ask questions with high-availability failovers].
*   **Phase 4: Production Deployment** — Dockerization, CI/CD setup, production database optimization. — [Success: App runs smoothly in a production environment via Docker].
*   **Phase 5: Dashboard Advanced Controls** — Add robust frontend controls for triggering pipelines, running/resetting analysis manually, and purging data. — [Success: User manages data lifecycle fully via UI].
*   **Phase 6: Premium Visual Overhaul** — Implement a Vercel/Bloomberg inspired modern dark theme using specific hex codes. — [Success: UI reflects a premium Enterprise AI aesthetic].
*   **Phase 7: RAG Chatbot System** — Implement context retrieval (RAG) so the chatbot reads sentiment analysis and industry recommendations from the local database. Enforce strict prompt boundaries to reduce hallucinations and require source citations (e.g., "Berdasarkan [Sumber] tanggal [Tanggal]..."). Unrelated queries yield "Maaf, data tidak ditemukan atau diluar jangkauan". — [Success: Chatbot answers accurately using local DB context with strict citations].
*   **Phase 8: Enhanced Sentiment Analyzer** — Implement a layered sentiment analysis strategy featuring an expanded dictionary (90+ phrases, 65+ words) and a 5-criteria weighting framework (Specificity, Economic Amplitude, Directional Clarity, Domain Precision, Negation Risk). Integrates a greedy longest-match algorithm for phrase matching and tanh-based confidence scoring to eliminate false neutrals in Indonesian financial news. — [Success: Complex economic headlines like "Rupiah Jeblok" or geopolitical events are accurately classified].
*   **Phase 9: Industry Sentiment Badge** — Tambahkan indikator sentimen agregat per-industri di halaman Recommendation, ditampilkan tepat di bawah judul "Strategic Insights". Backend mengaggregasi nilai `sentiment_score` dari 10 data `IndustryImpact` terbaru (urut berdasarkan `impact_score` tertinggi) untuk menghasilkan satu nilai sentimen & skor akhir per industri. Frontend menampilkannya sebagai badge berwarna (Hijau = Positive, Merah = Negative, Kuning = Neutral) dengan format "Sentiment Industrial: Positive 0.77". — [Success: User dapat langsung membaca kesimpulan sentimen satu baris tanpa perlu membaca semua risiko/peluang secara manual].
*   **Phase 10: FAISS Semantic Search (Current)** — Mengganti pencarian keyword naif di RAG Chatbot dengan semantic search menggunakan FAISS dan model `intfloat/multilingual-e5-small`. Ingestion pipeline akan memproses vektor secara otomatis dan menyimpan `article_id` ke dalam FAISS IndexFlatL2 + IndexIDMap. File Index di-load ke memory saat FastAPI startup. — [Pending: RAG Chatbot dapat menemukan artikel berdasarkan makna konteks, bukan sekadar keyword eksak].
*   **Current phase: Phase 10**

## Decisions Log
*   **[2026-06-08] Decision:** Implement 5-criteria weighted keyword framework for sentiment analysis | **Reason:** Resolves sentiment classification errors (e.g. false neutrals in "Rupiah Jeblok" or "Serangan Israel ke Lebanon") on Indonesian financial headlines without the overhead of heavy local models | **Alternatives considered:** Relying purely on external zero-shot APIs, hosting a heavy fine-tuned IndoBERT model.
*   **[2026-06-05] Decision:** Use Union-Find algorithm for deduplication | **Reason:** Highly efficient for grouping related articles based on a Jaccard similarity threshold (55%) | **Alternatives considered:** K-Means clustering, basic pairwise filtering.
*   **[2026-06-05] Decision:** Use Tailwind CSS v3 instead of v4 | **Reason:** Compatibility issues with standard PostCSS configurations and Vite during initial setup | **Alternatives considered:** Tailwind v4, standard CSS modules.
*   **[2026-06-05] Decision:** Fix FastAPI Dependency Injection | **Reason:** `Depends(get_db_session)` crashed due to it being an `@asynccontextmanager`. Swapped to `get_db` standard async generator for API routes | **Alternatives considered:** Using middleware.
*   **[2026-06-09] Decision:** Implement Docker environment | **Reason:** To standardize development and production environments, prevent "works on my machine" issues, and enable hot-reloading within containers using Bind Mounts and WSL2 polling.

## Docker Implementation Guide
**Cara Menjalankan Proyek dengan Docker (Development Mode):**
1. Pastikan **Docker Desktop** sudah berjalan (khususnya untuk Windows 11/WSL 2).
2. Buka terminal di root folder proyek (`AI_Economic_Intelligence_Industry`).
3. Jalankan perintah: `docker compose up -d --build`
4. **Akses Layanan:**
   - **Frontend (React/Vite):** http://localhost:5173
   - **Backend API Docs (FastAPI):** http://localhost:8000/docs
5. **Catatan Hot Reload:** File React (`/frontend`) dan Python (`/app`) sudah di-*mount* ke dalam container. Setiap perubahan kode di editor Anda akan langsung memuat ulang aplikasi tanpa perlu *rebuild*.
6. **Melihat Log:** Ketik `docker compose logs -f`
7. **Mematikan Server:** Ketik `docker compose down`

## AI Interaction Rules
*   **Always read this document at the start of a new session**
*   **Never change architecture without updating this document**
*   **Never introduce a new dependency without adding it to Tech Stack section**
*   **If a requirement is ambiguous, ask before implementing**
