# NEET data package (kept outside Git)

The exam portal code is maintained in this repository, but the question bank,
answer research ledger, and original question images are separate data assets.
They are intentionally excluded from Git history and Docker build contexts so
that code reviews remain focused and repository clones stay small.

## Expected local layout

Obtain the approved data package from the project maintainer through the
project's authorized storage channel. Do not scrape, redistribute, or publish
the source papers/images unless the relevant rights permit it.

Place the files in this layout at the repository root:

```text
data/
├── question_bank/neet/
│   ├── neet_pyq.csv
│   ├── question_metadata.csv
│   └── image_map.csv
├── images/
│   └── ... original PNG files referenced by image_map.csv ...
└── answer_keys/neet/
    ├── answer_ledger.json
    └── sources.json
```

The three CSV files and all referenced images are required for question import.
The answer-key ledger and source manifest are optional; without them, questions
remain unscored until an administrator reviews and approves answers.

## Initialize

After supplying the package, run:

```bash
.venv/bin/python -m scripts.seed_db
```

The importer validates the CSV schema, question hashes, unique row mappings,
subjects, years, and image paths before importing records. Re-running it is
idempotent and preserves existing administrator review work.

For Docker, mount the data directory read-only at `/app/data` when starting
the container. The image intentionally does not contain private or large data
assets. The application can start without the package, but the exam catalog
will not contain NEET questions until the data is mounted and imported.

Never commit `data/`, local database files, secrets, virtual environments,
caches, or generated build output. The repository's `.gitignore` and
`.dockerignore` enforce these boundaries.
