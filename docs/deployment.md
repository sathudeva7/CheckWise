# Deploying the API for the demo

The Android APK needs the API on an HTTPS address. This guide puts the API on **Google Cloud Run**
with a **Neon** PostgreSQL database. It runs one instance with the rate limits kept in memory, so
no Redis server is needed.

Not deployed by this guide: the Telegram bot's worker (it needs Redis) and the officer dashboard.

## Decide before deploying

1. **`POST /analyse` is open to anyone.** It runs a full check, Gemini call included, with no
   sign-in and no rate limit. The app does not use it. On a public address it lets anyone spend
   the Gemini quota. Switch it off or protect it before sharing the address.
2. **`ENV=production` shows only verified contacts**, and no entry in
   `backend/app/data/directory.json` has a `verified_on` date yet. In production mode verdicts show
   no hotline numbers. Either verify the entries (owner review), or run the demo with
   `ENV=development`, which shows unverified contacts.

## What you need

- A Google Cloud project with billing turned on, and the `gcloud` tool signed in
  (`gcloud auth login`, then `gcloud config set project <project id>`).
- A Neon project (neon.tech). Create it in **Singapore**, the nearest region to Sri Lanka.
- A **new** Gemini API key from Google AI Studio, and the Flash model name to use.

Never put a secret in a command that is saved in a file or pasted into chat. The commands below
read each secret from the keyboard.

## 1. The database address

In Neon, copy the **direct** connection string (not the pooled one) and rewrite it in this form:

```text
postgresql+asyncpg://<user>:<password>@<host>/<database>?ssl=require
```

The driver is `asyncpg`, so it is `ssl=require`, not `sslmode=require`.

## 2. Create the tables

From `backend/`, with the address from step 1 (typed, not saved):

```sh
read -s DATABASE_URL && export DATABASE_URL
uv run alembic upgrade head
unset DATABASE_URL
```

## 3. Store the secrets in Secret Manager

```sh
gcloud services enable run.googleapis.com cloudbuild.googleapis.com \
  artifactregistry.googleapis.com secretmanager.googleapis.com

read -s V && printf '%s' "$V" | gcloud secrets create suraksha-database-url --data-file=-    # step 1
read -s V && printf '%s' "$V" | gcloud secrets create suraksha-gemini-key --data-file=-      # new key
openssl rand -hex 32 | tr -d '\n' | gcloud secrets create suraksha-user-id-secret --data-file=-
unset V
```

Let Cloud Run read them (the project number is shown by `gcloud projects describe <project id>`):

```sh
for s in suraksha-database-url suraksha-gemini-key suraksha-user-id-secret; do
  gcloud secrets add-iam-policy-binding "$s" \
    --member="serviceAccount:<project number>-compute@developer.gserviceaccount.com" \
    --role="roles/secretmanager.secretAccessor"
done
```

## 4. Deploy

From the repo root. Cloud Build builds `backend/Dockerfile`.

```sh
gcloud run deploy suraksha-api \
  --source backend \
  --region asia-southeast1 \
  --allow-unauthenticated \
  --min-instances 0 --max-instances 1 \
  --memory 512Mi \
  --set-env-vars "ENV=development,RATE_LIMIT_STORE=memory,GEMINI_FLASH_MODEL=<flash model>,GEMINI_TIMEOUT_S=8" \
  --set-secrets "DATABASE_URL=suraksha-database-url:latest,GEMINI_API_KEY=suraksha-gemini-key:latest,USER_ID_SECRET=suraksha-user-id-secret:latest"
```

- `--max-instances 1` is required: the in-memory rate limits are not shared between instances.
- `--min-instances 0` costs nothing when idle, but the first request after a quiet period waits a
  few seconds for the container to start. Use `--min-instances 1` on demo day (it is billed).
- Change `ENV` to `production` once the directory is verified (see "Decide before deploying").

The command prints the service address, `https://suraksha-api-….run.app`.

## 5. Check it

```sh
API=https://suraksha-api-….run.app
curl -s $API/health                                   # {"status":"ok"}
TOKEN=$(curl -s -X POST $API/app/devices -H 'content-type: application/json' \
  -d '{"platform":"android","lang":"en"}' | python3 -c "import json,sys; print(json.load(sys.stdin)['device_token'])")
curl -s -X POST $API/app/check -H "authorization: Bearer $TOKEN" -H 'content-type: application/json' \
  -d '{"text":"BOC Alert: your account is suspended. Verify now at http://boc-verify-lk.top","origin":"sms","lang":"en"}'
```

The last call must return a verdict with `"source":"gemini"`. `"source":"rules_only"` with the
"Basic check (AI unavailable)" label means the Gemini key or model name is wrong.

## 6. Build the APK against it

The address is built into the app. From `mobile/`:

```sh
EXPO_PUBLIC_API_URL=https://suraksha-api-….run.app pnpm exec expo prebuild --platform android
cd android && EXPO_PUBLIC_API_URL=https://suraksha-api-….run.app ./gradlew assembleRelease
```

The APK is `mobile/android/app/build/outputs/apk/release/app-release.apk`. It is signed with the
debug key, which is fine for handing to testers and not for Google Play.

## Checked locally (2026-11-30)

The image was built and run with `RATE_LIMIT_STORE=memory`, a local PostgreSQL and no Redis:
`/health` answered, a device registered, a check returned a labelled basic verdict (no Gemini key
was set), and the eleventh check within a minute was refused with 429. Cloud Run, Neon and the
Gemini call have not been tried yet.

## Taking it down

```sh
gcloud run services delete suraksha-api --region asia-southeast1
```

Delete the Neon project in its console, and delete the three secrets with `gcloud secrets delete`.
