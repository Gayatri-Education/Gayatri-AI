# Gayatri Exam Portal

A NEET practice portal built with FastAPI, SQLAlchemy, SQLite, and React/Vite/Tailwind. It runs alongside the [Gayatri AI desktop assistant](../README.md).

## What works

- Student registration and sign-in using password hashing and HttpOnly JWT cookies.
- A validated external bank of **2,240 NEET questions**, covering supplied papers labelled 2015–2026, with **2,240 original source images**. The importer checks row hashes, subjects, years and image mappings, and retains existing reviews on repeat import.
- A clearly labelled **15-question, 20-minute short practice blueprint**: five questions per subject. This is a study session, not an official full-length NEET paper.
- Randomized, non-repeating papers; source-year filters; saved responses; a question palette; local flags; server-enforced timing and automatic submission.
- Immutable paper and answer-key snapshots, negative marking for reviewed mocks, and subject summaries.
- Administrator review with source metadata, images, verified key citations, explanations, revision checks and an audit trail.

Public-source answer research now attaches **947 draft answer proposals**, flags **74 conflicts**, and records **889 mapping cases** and **330 unmatched questions**. See [answer-key research and sources](ANSWER_KEYS.md). None is automatically approved; results distinguish sourced proposals from verified keys, and approved keys can accept multiple correct choices.

**The supplied CSV has no answer keys.** All imported records begin unapproved, including the 633 records flagged for extraction review. Unscored practice is available immediately. Scored mocks remain blocked until each section has sufficient manually approved keys. If reviewed question text or choices change, re-review it before it can be used in new scored mocks; existing attempts retain their original snapshots. No answers, official difficulty ratings, percentiles, or paper authenticity are invented. Practice uses bank questions only; AI gap-fill is not wired into this release.

## Data prerequisite

The question bank and source images are not committed. Obtain the approved package and place it under `data/` as described in [NEET_DATA.md](NEET_DATA.md). The application can start without it, but no NEET questions will be available until the package is supplied and imported.

## Run locally

Requires Python 3.10+ and Node.js 22.12+ (validated here with Python 3.12 and Node 24).

```bash
bash scripts/setup.sh
.venv/bin/uvicorn backend.main:app --host 127.0.0.1 --port 8000
```

Open the running service in your own browser. The built React frontend and API share the same origin. To work on React with hot reload, run `npm run dev --prefix frontend` in a second terminal; Vite proxies `/api` to the backend.

No administrator password is shipped. Create an account using the private prompt:

```bash
.venv/bin/python -m scripts.create_admin --email your-email@example.com --name 'Your Name'
```

Sign in as that administrator to access **Question review**. Do not approve a record based only on its automated difficulty or OCR-confidence label. Inspect all choices against the original image and provide a sourced answer key and explanation.

## Validate

```bash
.venv/bin/python -m pytest
npm run build --prefix frontend
# With the built portal running and Chromium installed:
cd frontend
npx playwright test
```

The API tests use a separate temporary database. Full-dataset browser tests create a student in the running development database and complete a real unscored attempt; set `PORTAL_E2E_FULL_DATASET=1` after supplying the approved NEET package. The administrator source-review browser test also requires an explicitly isolated database: start the API with `PORTAL_STATE_DIR=/tmp/gayatri-answer-e2e-state` after seeding that directory, and run tests with `PORTAL_E2E_STATE_DIR=/tmp/gayatri-answer-e2e-state`. It creates/promotes only its fixture account in that temporary database. Set `PORTAL_TEST_BASE_URL` if the test service uses a port other than 8000. Playwright uses `/usr/bin/chromium` by default on this cloud machine; set `PLAYWRIGHT_CHROMIUM_EXECUTABLE` to another installed Chromium path when needed.

Question-bank files and source images are intentionally distributed separately from this code repository. See [NEET data package instructions](NEET_DATA.md), [architecture](ARCHITECTURE.md), [API contract](API_SPEC.md), [database schema](DB_SCHEMA.md), [deployment](DEPLOYMENT.md), and [implementation status](IMPLEMENTATION_STATUS.md).
