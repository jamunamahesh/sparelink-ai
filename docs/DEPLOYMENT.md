# SpareLink AI — Production Deployment Guide (Vercel + Render)

## Architecture
- **Frontend:** Next.js 15 App Router deployed on **Vercel** (Free Hobby tier)
- **Backend:** FastAPI + Uvicorn + OR-Tools + NetworkX + Tesseract OCR deployed via Docker on **Render** (Free Web Service)
- **Database:** Managed **PostgreSQL** on **Render** (Free tier) with Alembic migrations (`alembic upgrade head`)

## Environment Variables

### Render Backend (`render.yaml`)
- `ENVIRONMENT=production`
- `DATABASE_URL` (auto-linked from `sparelink-ai-db`)
- `JWT_SECRET` (auto-generated securely on Render)
- `DEMO_RESET_SECRET` (auto-generated securely on Render)
- `DEMO_MODE=true`
- `FRONTEND_URL=https://<your-vercel-domain>.vercel.app`
- `CORS_ORIGINS=https://<your-vercel-domain>.vercel.app`
- `AI_PROVIDER=deterministic`
- `OCR_PROVIDER=auto`

### Vercel Frontend
- `NEXT_PUBLIC_API_URL=https://<your-render-service>.onrender.com`
- `NEXT_PUBLIC_WS_URL=wss://<your-render-service>.onrender.com`

## Redeploying Future Updates
1. Commit and push changes to your GitHub repository:
   ```powershell
   git add .
   git commit -m "Your update message"
   git push origin main
   ```
2. **Render** and **Vercel** automatically trigger fresh builds on `git push` to `main`.
3. On Render, `backend/Dockerfile` automatically runs `alembic upgrade head` before starting Uvicorn.
