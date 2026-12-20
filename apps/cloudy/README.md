# Cloudy MVP
Both parts live here without changing the Earth-in CLI at the repository root.

## Vercel (React)
Connect this repository, set the Root Directory to `apps/cloudy`, and use `main`. The Vite build and private API proxy are configured in `vercel.json`. Set these server environment variables in Vercel, not in the frontend:
- `CLOUDY_HF_READ_TOKEN`: fine-grained Hugging Face read token scoped to the private `Ravi8084/deer` Space. Do not use the temporary deploy/write token.
- `CLOUDY_PILOT_ACCESS_CODE`: random trial access code, at least 24 characters. Enter it when Cloudy prompts. Share it only with approved testers.

Until these are set, the frontend won't run a live report. Maps and illustrative areas other than Purnea are not connected to the live backend.

## Hugging Face (Python only)
Deploy `backend/` as the root of a Private Docker Space on port 7860. Runtime secrets: `GEMINI_API_KEY` and `OPENWEATHER_API_KEY`. The Docker image serves health and JSON API routes only; no React bundle. No provider secrets belong in Git.
