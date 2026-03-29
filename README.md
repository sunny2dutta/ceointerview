# CEO Interview Coach V1

V1 is an Expo mobile app paired with a FastAPI backend over an HTTP audio loop.

Transport is intentionally simple:

1. The phone records an answer.
2. The app uploads audio to the backend.
3. The backend transcribes, evaluates, selects the next move, and generates TTS.
4. The app plays the next interviewer response and shows transcript + score.

## Repository layout

```text
backend/
  app/
    api/routes/
    prompts/
    services/
frontend/
  src/
```

The interview prompts are kept separate under `backend/app/prompts/` so interviewer, evaluator, and reflective coach behavior can evolve independently from the API code.

## Backend

### Setup

```bash
cd backend
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
uvicorn app.main:app --reload --port 8000
```

### Environment

If `OPENAI_API_KEY` is present, the backend can be extended to use hosted STT / LLM / TTS flows. The scaffold currently includes a deterministic fallback so the full app loop can still be developed before model plumbing is finalized.

## Google Cloud deployment

This repository is prepared for:

- FastAPI on Cloud Run
- Postgres on Cloud SQL
- media uploads on Cloud Storage
- Expo Android APK builds through EAS

### 1. Provision GCP services

```bash
gcloud config set project ceointerview
gcloud services enable run.googleapis.com cloudbuild.googleapis.com artifactregistry.googleapis.com sqladmin.googleapis.com secretmanager.googleapis.com storage.googleapis.com
```

Create a bucket:

```bash
gsutil mb -l us-central1 gs://ceointerview-audio
```

Create Postgres:

```bash
gcloud sql instances create ceointerview-db \
  --database-version=POSTGRES_16 \
  --cpu=1 \
  --memory=3840MiB \
  --region=us-central1
```

```bash
gcloud sql databases create app --instance=ceointerview-db
gcloud sql users create appuser --instance=ceointerview-db --password=YOUR_STRONG_PASSWORD
```

### 2. Configure backend env vars

Set the backend to use a Postgres URL and Cloud Storage:

```env
DATABASE_URL=postgresql+psycopg://appuser:YOUR_STRONG_PASSWORD@/app?host=/cloudsql/PROJECT:REGION:INSTANCE
API_BASE_URL=https://YOUR_CLOUD_RUN_URL
GOOGLE_CLOUD_PROJECT=ceointerview
GCS_BUCKET_NAME=ceointerview-audio
USE_GCS=true
ENABLE_PLACEHOLDER_TTS=true
```

Example Cloud SQL instance connection name:

```text
ceointerview:us-central1:ceointerview-db
```

### 3. Deploy backend to Cloud Run

Deploy from the `backend/` directory:

```bash
cd backend
gcloud run deploy ceo-interview-api \
  --source . \
  --region us-central1 \
  --allow-unauthenticated \
  --set-env-vars GOOGLE_CLOUD_PROJECT=ceointerview,GCS_BUCKET_NAME=ceointerview-audio,USE_GCS=true,ENABLE_PLACEHOLDER_TTS=true \
  --set-env-vars DATABASE_URL='postgresql+psycopg://appuser:YOUR_STRONG_PASSWORD@/app?host=/cloudsql/ceointerview:us-central1:ceointerview-db' \
  --add-cloudsql-instances ceointerview:us-central1:ceointerview-db
```

After deploy finishes, update `API_BASE_URL` to the Cloud Run service URL for any environment where the backend needs to generate media URLs.

## GitHub Actions deploy on `main`

This repo now includes:

- [.github/workflows/backend-ci.yml](/Users/debaryadutta/ceo_interview/.github/workflows/backend-ci.yml)
- [.github/workflows/deploy-backend.yml](/Users/debaryadutta/ceo_interview/.github/workflows/deploy-backend.yml)
- [backend/cloudrun.env.yaml.example](/Users/debaryadutta/ceo_interview/backend/cloudrun.env.yaml.example)

Behavior:

- every push or PR touching `backend/**` runs backend validation
- every push to `main` touching `backend/**` deploys the FastAPI backend to Cloud Run

### Required GitHub repository variables

Add these as GitHub Actions repository variables:

- `GCP_PROJECT_ID=ceointerview`
- `GCP_REGION=us-central1`
- `CLOUD_RUN_SERVICE=ceo-interview-api`
- `CLOUD_SQL_CONNECTION_NAME=ceointerview:us-central1:ceointerview-db`
- `GCS_BUCKET_NAME=ceointerview-audio`

### Required GitHub repository secrets

Add these as GitHub Actions repository secrets:

- `GCP_WORKLOAD_IDENTITY_PROVIDER`
- `GCP_SERVICE_ACCOUNT`
- `GCP_CREDENTIALS_JSON`
- `DATABASE_URL`

Example `DATABASE_URL`:

```text
postgresql+psycopg://appuser:YOUR_STRONG_PASSWORD@/app?host=/cloudsql/ceointerview:us-central1:ceointerview-db
```

### Recommended GCP auth setup for GitHub Actions

Use Workload Identity Federation so GitHub can deploy without storing a long-lived JSON key.

The service account used by GitHub should have at least:

- `roles/run.admin`
- `roles/iam.serviceAccountUser`
- `roles/cloudbuild.builds.editor`
- `roles/storage.admin`
- `roles/cloudsql.client`

You also need a workload identity pool + provider that trusts your GitHub repo. Once created, store:

- the provider resource name in `GCP_WORKLOAD_IDENTITY_PROVIDER`
- the deployer service account email in `GCP_SERVICE_ACCOUNT`

### Quick fallback auth option

If you have not set up Workload Identity Federation yet, you can use a service account key instead.

In that case:

- set `GCP_CREDENTIALS_JSON` to the full JSON key contents
- leave `GCP_WORKLOAD_IDENTITY_PROVIDER` empty
- leave `GCP_SERVICE_ACCOUNT` empty

The workflow now supports either:

- WIF mode: `GCP_WORKLOAD_IDENTITY_PROVIDER` + `GCP_SERVICE_ACCOUNT`
- JSON mode: `GCP_CREDENTIALS_JSON`

Do not set both modes at the same time.

## Frontend

### Setup

```bash
cd frontend
npm install
npx expo start
```

Set the backend URL in `frontend/src/config.ts` if you are running the API on a different host.

### Android APK build

Set your production API URL through Expo public env vars:

```bash
cd frontend
npm install
npm install -g eas-cli
eas login
eas build:configure
```

Update [eas.json](/Users/debaryadutta/ceo_interview/frontend/eas.json) with your Cloud Run URL, then build an installable APK:

```bash
eas build -p android --profile preview
```

Expo will return a build URL. Open that link on the Android phone to install the APK.

## Implemented V1 endpoints

- `POST /sessions/start`
- `POST /sessions/{id}/turn`
- `POST /sessions/{id}/repeat`
- `POST /sessions/{id}/end`
- `GET /sessions/{id}`

## Current notes

- Local development can still use SQLite.
- Cloud deployment should use Postgres through `DATABASE_URL`.
- Core interview logic stays on the backend.
- The Expo client is intentionally sparse and optimized for the main loop.
- TTS is still a placeholder and should be replaced with a real audio provider before regular use.
