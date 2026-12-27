"""Initialize the portal database from an externally supplied NEET data package.

The question bank and source images are intentionally not stored in this code
repository. Place the licensed/approved package under data/ as documented in
docs/NEET_DATA.md before running this script.
"""

from pathlib import Path

from backend.database import Base, engine, SessionLocal
from backend import models
from backend.config import DATA_DIR
from backend.ingestion.bulk_import import import_neet
from backend.ingestion.answer_keys import import_answer_keys


def main():
    Base.metadata.create_all(engine)
    question_dir = DATA_DIR / "question_bank" / "neet"
    required = [
        question_dir / "neet_pyq.csv",
        question_dir / "question_metadata.csv",
        question_dir / "image_map.csv",
    ]
    if not all(path.is_file() for path in required):
        print(
            "NEET data package not found; database schema is ready, but no "
            "questions were imported. See docs/NEET_DATA.md."
        )
        return

    with SessionLocal() as db:
        print(import_neet(db, directory=question_dir, images_dir=DATA_DIR / "images"))
        ledger = DATA_DIR / "answer_keys" / "neet"
        if (ledger / "answer_ledger.json").is_file() and (ledger / "sources.json").is_file():
            print(import_answer_keys(db, directory=ledger))
        else:
            print("Answer-key ledger not supplied; questions remain unscored until reviewed.")
        db.commit()


if __name__ == "__main__":
    main()
