# Deployment

Deploy the React build to Vercel and the FastAPI service and PostgreSQL using Fly.io with Neon, Railway, or Render. Use a single API replica with a persistent volume for private files and the in-process rate limiter. Run the Windows setup locally before connecting the repository to hosting providers.

## 1. FastAPI and PostgreSQL

For **Railway**, create a PostgreSQL service, then connect this repository as a second service with Root Directory `/backend`. The Dockerfile is detected from that root. Add a volume mounted at `/srv/data` and use the private database service's `DATABASE_URL` as a service-variable reference. Enable a public API domain and configure the HTTP health check path as `/health`. [Railway PostgreSQL](https://docs.railway.com/databases/postgresql) · [Volumes](https://docs.railway.com/volumes) · [Health checks](https://docs.railway.com/deployments/healthchecks).

For **Render**, create a Render PostgreSQL database, then add a Docker Web Service from the repository. Set Root Directory to `backend` and let Render use the Dockerfile in that directory. Set `DATABASE_URL` to the internal PostgreSQL URL. Attach a persistent disk to the API service at `/srv/data` and set Health Check Path to `/health`. [Render Docker services](https://render.com/docs/docker) · [Persistent disks](https://render.com/docs/disks) · [Health checks](https://render.com/docs/health-checks).

### Fly.io with Neon

Use working directory backend and its fly.toml. Add the direct Neon connection as DATABASE_URL and generate a new JWT_SECRET in Fly Secrets. Set APP_ENV=production, COOKIE_SECURE=true, COOKIE_SAMESITE=lax, COOKIE_PATH=/api/auth, and CORS_ORIGINS to the exact Vercel frontend origin. Use AI_MODE=mock for the demo.

The checked-in PORT and Fly internal_port both use 8000. Remove any stale PORT override from Fly secrets. Fly checks /health/ready before routing to a Machine. If /health/live responds and /health/ready fails, check the database connection. If both fail after deploy, open Fly **Logs & Errors** and find the first startup or migration error. [Fly HTTP checks](https://docs.fly.io/reference/configuration#http_servicechecks)

Fly Machine root storage is temporary. Attach a volume at /srv/data if uploaded resumes and cached PDFs must survive redeployments.

The Docker start command applies Alembic migrations before booting Uvicorn on the platform's assigned `PORT`. Add backend environment settings in the host's secret manager.

| Setting | Value |
| --- | --- |
| `APP_ENV` | `production` |
| `DATABASE_URL` | The private/internal PostgreSQL connection string |
| `JWT_SECRET` | A new secret generated for this deployment |
| `DATA_DIR` | `/srv/data`; uploads, PDFs, and log directories default to subdirectories |
| `CORS_ORIGINS` | The exact frontend origin, such as `https://app.example.com` |
| `COOKIE_SECURE` | `true` |
| `COOKIE_SAMESITE` | `lax` for the same-site configurations below |
| `COOKIE_PATH` | `/auth` for direct API calls, or `/api/auth` behind the Vercel rewrite |
| `AI_MODE` | `mock` for Demo mode, `gemini` for Gemini, or `openai` for OpenAI |
| `GEMINI_API_KEY` | Google Gemini key in the backend host's secret manager. Required in Gemini mode. |
| `GEMINI_MODEL` | Defaults to `gemini-3.1-flash-lite`. |
| `OPENAI_MODEL` | A text model enabled for your OpenAI project. Defaults to `gpt-4o-mini`. |

The Windows `.env` contains local database credentials and D: paths. Set deployment values directly in the hosting dashboards.

## 2. Vercel frontend

Import the repository with Root Directory `frontend`, Vite as the framework, Build Command `npm run build`, and Output Directory `dist`. The checked-in SPA rewrite supports refreshing a nested React Router route.

For custom domains on the same site, set `VITE_API_URL=https://api.example.com`, use a frontend origin such as `https://app.example.com`, and set the backend's `CORS_ORIGINS` to that frontend origin.

For a `vercel.app` frontend and an API at a different site, serve the API through Vercel so the browser can send refresh cookies on the same origin. Set `VITE_API_URL=/api`. Add the first rewrite below to `frontend/vercel.json`, substituting the backend host. Set `COOKIE_PATH=/api/auth` and use the Vercel frontend origin in `CORS_ORIGINS`. [Vercel rewrites](https://vercel.com/docs/routing/rewrites).

```json
{
  "rewrites": [
    { "source": "/api/:path*", "destination": "https://api.example.com/:path*" },
    { "source": "/(.*)", "destination": "/index.html" }
  ]
}
```

## 3. Verify the deployed flow

Check `/health` on the public API, then register through the frontend and refresh a protected route to verify cookie exchange. Upload a small text PDF, complete an interview, and re-download its report after an API restart to verify persistence. Verify the deployment in Demo mode before enabling live provider calls. Keep provider keys on the API host. Back up both PostgreSQL and the private file volume.

### Verify through Vercel

Once Fly returns 200 from /health/ready, run the hosted smoke check using the exact Vercel frontend origin. Use a Demo mode backend.

~~~powershell
Set-Location D:\AI-Interview-Assistant\backend
.\.venv\Scripts\python.exe -m checks.hosted_smoke https://YOUR-VERCEL-DOMAIN
~~~

The check uses the public /api rewrite. It verifies session refresh, a submitted interview answer, the report and its PDF, then deletes its disposable account.
