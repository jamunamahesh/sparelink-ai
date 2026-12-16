# Known Limitations & Disclosures

1. **Synthetic Cluster Data:** The 10 organizations, 106 inventory items, machine dependencies, demand baselines, and `SL-001` incident are fictional demonstration data.
2. **Simulated Delivery & Routing:** Delivery milestones, ETAs, and map routes use Haversine estimates and manual/simulated status updates — not live GPS telematics.
3. **OCR Host Dependency:** Real image OCR uses `tesseract` if installed on the host OS; when absent, the parser extracts embedded image metadata/filename/notes and explicitly flags `requires_human_review = True`.
4. **Optional External LLM:** Without `GEMINI_API_KEY` or local `Ollama`, the Recovery Copilot runs in deterministic record-grounded mode.
5. **Local SQLite Default:** Configured for zero-setup SQLite out of the box; PostgreSQL + PostGIS/pgvector is supported via `DATABASE_URL` and `docker-compose.yml`.
