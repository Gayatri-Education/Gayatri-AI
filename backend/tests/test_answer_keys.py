import hashlib
import json
from pathlib import Path

import pytest
from sqlalchemy import select

from backend.database import SessionLocal
from backend.models import User, Question
from backend.ingestion.answer_keys import import_answer_keys, read_ledger
from backend.tests.conftest import register


def write_fixture_ledger(directory, question, *, published=False):
    directory.mkdir(parents=True, exist_ok=True)
    source_url = "https://raw.githubusercontent.com/example/neet-keys/main/key.pdf"
    source = {
        "id": "fixture-source",
        "url": source_url,
        "sha256": "a" * 64,
    }
    evidence = {
        "kind": "official_key_mirror",
        "source_id": source["id"],
        "source_url": source_url,
        "locator": "page 1, question 1",
        "accepted_options": ["B"],
        "option_mapping": ["A", "B", "C", "D"],
    }
    row = {
        "question_id": question.external_id,
        "question_sha256": hashlib.sha256(question.text.encode()).hexdigest(),
        "status": "sourced_candidate",
        "accepted_options": ["B"],
        "published": published,
        "evidence": [evidence],
    }
    (directory / "sources.json").write_text(json.dumps({"sources": [source]}))
    (directory / "answer_ledger.json").write_text(
        json.dumps({"schema_version": 1, "questions": [row]})
    )
    return directory


def test_fixture_ledger_import_and_repeat_import_preserve_reviews(tmp_path, exam):
    with SessionLocal() as db:
        question = db.scalar(select(Question).where(Question.external_id == "fixture-0"))
        ledger_dir = write_fixture_ledger(tmp_path / "keys", question)
        rows = read_ledger(ledger_dir)
        assert len(rows) == 1
        assert rows[0]["accepted_options"] == ["B"]
        first = import_answer_keys(db, ledger_dir)
        assert first == {"attached": 1, "preserved_approved": 0, "stale_or_missing": 0}
        db.refresh(question)
        assert question.correct_option == "B"
        assert not question.approved
        assert question.explanation == ""

        question.approved = True
        question.correct_option = "D"
        question.explanation = "Retain reviewer correction"
        db.commit()
        again = import_answer_keys(db, ledger_dir)
        assert again["preserved_approved"] == 1
        assert question.correct_option == "D"
        assert question.explanation == "Retain reviewer correction"

        question.text += " edited after ledger creation"
        db.commit()
        stale = import_answer_keys(db, ledger_dir)
        assert stale["stale_or_missing"] == 1


def test_ledger_rejects_auto_publication_and_invalid_source(tmp_path, exam):
    with SessionLocal() as db:
        question = db.scalar(select(Question).where(Question.external_id == "fixture-0"))
        ledger_dir = write_fixture_ledger(tmp_path / "keys", question, published=True)
        with pytest.raises(ValueError, match="cannot publish"):
            read_ledger(ledger_dir)

        write_fixture_ledger(ledger_dir, question)
        document = json.loads((ledger_dir / "answer_ledger.json").read_text())
        document["questions"][0]["evidence"][0]["source_url"] = "https://example.com/changed.pdf"
        (ledger_dir / "answer_ledger.json").write_text(json.dumps(document))
        with pytest.raises(ValueError, match="changed source citation"):
            read_ledger(ledger_dir)

def test_proposed_keys_are_hidden_until_submission_and_never_scored(client, exam):
    register(client)
    with SessionLocal() as db:
        q = db.scalar(select(Question))
        q.approved = False
        q.metadata_json = json.dumps(
            {
                "sourced_answer": {
                    "status": "sourced_candidate",
                    "accepted_options": ["A"],
                    "evidence": [],
                    "published": False,
                }
            }
        )
        db.commit()
    attempt = client.post(
        "/api/attempts", json={"exam_id": exam, "mode": "practice"}
    ).json()
    assert all(
        "sourced_answer" not in q and "accepted_options" not in q
        for q in attempt["questions"]
    )
    client.post(f"/api/attempts/{attempt['id']}/submit")
    result = client.get(f"/api/results/{attempt['id']}").json()
    proposed = next(q for q in result["questions"] if q["sourced_answer"])
    assert proposed["sourced_answer"]["accepted_options"] == ["A"]
    assert proposed["accepted_options"] == [] and proposed["correct_option"] is None
    assert result["raw_score"] is None
    assert client.get("/api/admin/answer-key-coverage").status_code == 403


def test_multiple_accepted_keys_score_either_choice_and_snapshot_is_immutable(
    client, exam
):
    user = register(client)
    with SessionLocal() as db:
        db.get(User, user["id"]).role = "admin"
        q = db.scalar(select(Question))
        qid = q.id
        db.commit()
    payload = {
        "correct_option": "A",
        "accepted_options": ["A", "B"],
        "answer_key_source": "Test fixture for multiple accepted final-key answers",
        "explanation": "Either of two choices earns full credit in this fixture.",
        "confirm_source_reviewed": True,
        "version": 1,
    }
    assert (
        client.put(f"/api/admin/questions/{qid}/review", json=payload).status_code
        == 200
    )
    assert (
        client.put(
            f"/api/admin/questions/{qid}/review",
            json=payload | {"version": 2, "accepted_options": ["B"]},
        ).status_code
        == 422
    )
    attempt = client.post(
        "/api/attempts", json={"exam_id": exam, "mode": "mock"}
    ).json()
    client.put(
        f"/api/attempts/{attempt['id']}/answer",
        json={"question_id": qid, "selected_option": "B"},
    )
    # Later review narrows the bank key; the paper still accepts both old choices.
    assert (
        client.put(
            f"/api/admin/questions/{qid}/review",
            json=payload | {"version": 2, "accepted_options": ["A"]},
        ).status_code
        == 200
    )
    client.post(f"/api/attempts/{attempt['id']}/submit")
    result = client.get(f"/api/results/{attempt['id']}").json()
    assert result["raw_score"] == 4
    reviewed = next(q for q in result["questions"] if q["id"] == qid)
    assert reviewed["accepted_options"] == ["A", "B"]


@pytest.mark.parametrize("changed_field", ["text", "options"])
def test_stale_review_is_excluded_from_new_mocks_and_practice_grading(
    client, exam, changed_field
):
    user = register(client)
    with SessionLocal() as db:
        db.get(User, user["id"]).role = "admin"
        question_id = db.scalar(
            select(Question.id).where(Question.subject == "Physics")
        )
        db.commit()
    review = client.put(
        f"/api/admin/questions/{question_id}/review",
        json={
            "correct_option": "A",
            "accepted_options": ["A", "B"],
            "answer_key_source": "Published fixture answer key",
            "explanation": "Either A or B is accepted for the original question.",
            "confirm_source_reviewed": True,
            "version": 1,
        },
    )
    assert review.status_code == 200

    with SessionLocal() as db:
        question = db.get(Question, question_id)
        if changed_field == "text":
            question.text += " Revised after approval."
        else:
            options = json.loads(question.options_json)
            options["A"], options["C"] = options["C"], options["A"]
            question.options_json = json.dumps(options)
        db.commit()

    entry = next(row for row in client.get("/api/exams").json() if row["id"] == exam)
    physics = next(
        section for section in entry["sections"] if section["subject"] == "Physics"
    )
    assert physics["approved_count"] == 0
    assert not entry["mock_ready"]
    mock = client.post("/api/attempts", json={"exam_id": exam, "mode": "mock"})
    assert mock.status_code == 409

    practice = client.post("/api/attempts", json={"exam_id": exam, "mode": "practice"})
    assert practice.status_code == 201
    attempt_id = practice.json()["id"]
    saved = client.put(
        f"/api/attempts/{attempt_id}/answer",
        json={"question_id": question_id, "selected_option": "A"},
    )
    assert saved.status_code == 200
    assert client.post(f"/api/attempts/{attempt_id}/submit").status_code == 200
    result = client.get(f"/api/results/{attempt_id}").json()
    question = next(item for item in result["questions"] if item["id"] == question_id)
    assert question["correct_option"] is None
    assert question["accepted_options"] == []
    assert result["topic_breakdown"]["Physics"]["ungraded"] == 1
