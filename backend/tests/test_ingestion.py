import csv
import hashlib

import pytest

from backend.ingestion.bulk_import import COLUMNS, validate_package


def make_package(root):
    bank = root / "bank"
    images = root / "images"
    bank.mkdir()
    images.mkdir()
    question = {
        "question": "A sample question?",
        "subjects": "Physics",
        "difficulty": "Easy",
        "option_a": "A",
        "option_b": "B",
        "option_c": "C",
        "option_d": "D",
        "year": "2025",
    }
    digest = hashlib.sha256(question["question"].encode()).hexdigest()
    with (bank / "neet_pyq.csv").open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=COLUMNS)
        writer.writeheader()
        writer.writerow(question)
    metadata_fields = [
        "question_id", "csv_row", "question_sha256", "subject",
        "reference_image", "review_flags",
    ]
    with (bank / "question_metadata.csv").open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=metadata_fields)
        writer.writeheader()
        writer.writerow({
            "question_id": "fixture-001", "csv_row": 1,
            "question_sha256": digest, "subject": "Physics",
            "reference_image": "fixture.png", "review_flags": "",
        })
    image_fields = ["csv_row", "question_id", "question_sha256", "image_path"]
    with (bank / "image_map.csv").open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=image_fields)
        writer.writeheader()
        writer.writerow({
            "csv_row": 1, "question_id": "fixture-001",
            "question_sha256": digest, "image_path": "fixture.png",
        })
    (images / "fixture.png").write_bytes(b"test image placeholder")
    return bank, images


def test_valid_package_passes_schema_hash_and_image_checks(tmp_path):
    bank, images = make_package(tmp_path)
    questions, metadata = validate_package(bank, images)
    assert len(questions) == 1
    assert metadata[1]["question_id"] == "fixture-001"


def test_corrupted_question_hash_is_rejected(tmp_path):
    bank, images = make_package(tmp_path)
    with (bank / "neet_pyq.csv").open(encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    rows[0]["question"] += " tampered"
    with (bank / "neet_pyq.csv").open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=COLUMNS)
        writer.writeheader()
        writer.writerows(rows)
    with pytest.raises(ValueError, match="hash mismatch"):
        validate_package(bank, images)


def test_missing_source_image_is_rejected(tmp_path):
    bank, images = make_package(tmp_path)
    (images / "fixture.png").unlink()
    with pytest.raises(ValueError, match="Missing or unsafe"):
        validate_package(bank, images)
