import json

import pytest

from evaluation_runner import (
    check_forbidden_fields,
    load_cases,
    save_predictions,
)


@pytest.mark.parametrize(
    "field",
    [
        "ground_truth",
        "reference_answers",
        "simulation",
        "scenario_family",
        "hidden_branches",
    ],
)
def test_forbidden_fields_rejected(field):
    with pytest.raises(ValueError, match="Forbidden field"):
        check_forbidden_fields({field: "secret"})


def test_nested_forbidden_field_rejected():
    with pytest.raises(ValueError, match="Forbidden field"):
        check_forbidden_fields(
            {"incident": {"ground_truth": "secret"}}
        )


def test_allowed_fields_accepted():
    check_forbidden_fields(
        {"case_id": "TEST-001", "opening_message": "Test incident"}
    )


def test_load_cases(tmp_path, monkeypatch):
    import evaluation_runner

    path = tmp_path / "cases.json"
    path.write_text(
        json.dumps([{"case_id": "TEST-001"}]),
        encoding="utf-8",
    )
    monkeypatch.setattr(evaluation_runner, "INPUT_FILE", path)

    assert load_cases() == [{"case_id": "TEST-001"}]


def test_non_list_input_rejected(tmp_path, monkeypatch):
    import evaluation_runner

    path = tmp_path / "cases.json"
    path.write_text(json.dumps({"case_id": "TEST-001"}), encoding="utf-8")
    monkeypatch.setattr(evaluation_runner, "INPUT_FILE", path)

    with pytest.raises(ValueError, match="Expected a JSON list"):
        load_cases()


def test_save_predictions(tmp_path):
    output = tmp_path / "predictions.json"
    save_predictions([], output)

    assert json.loads(output.read_text(encoding="utf-8")) == []


def test_non_list_predictions_rejected(tmp_path):
    output = tmp_path / "predictions.json"

    with pytest.raises(ValueError, match="Predictions must be a list"):
        save_predictions({}, output)

    assert not output.exists()


def test_mock_predictions(tmp_path):
    from evaluation_runner import run_mock_predictions

    input_file = tmp_path / "cases.json"
    output_file = tmp_path / "predictions.json"

    input_file.write_text(
        json.dumps([{"case_id": "SYNTHETIC-001"}]),
        encoding="utf-8",
    )

    results = run_mock_predictions(input_file, output_file)

    assert len(results) == 1
    assert results[0]["case_id"] == "SYNTHETIC-001"
    assert results[0]["mock"] is True
    assert results[0]["status"] == "NOT_EVALUATED"
    assert results[0]["assessment"] is None

    saved = json.loads(output_file.read_text(encoding="utf-8"))
    assert saved == results
