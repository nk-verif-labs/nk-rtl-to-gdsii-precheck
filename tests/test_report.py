import json
import sys

from nkprecheck import report


def test_report_generates_html_and_escapes_metadata(
    tmp_path, monkeypatch, capsys
):
    run_dir = tmp_path / "run"
    run_dir.mkdir()

    manifest = {
        "run_id": "report_test",
        "source_project": "<script>alert('x')</script>",
        "started_utc": "2026-12-19T00:00:00Z",
        "completed_utc": "2026-12-19T00:01:00Z",
        "status": "PASS",
        "version": "0.1.0",
        "simulations": {},
        "synthesis": None,
        "tools": {},
        "rtl_sha256": {},
    }

    manifest_path = run_dir / "manifest.json"
    manifest_path.write_text(
        json.dumps(manifest),
        encoding="utf-8",
    )

    output_path = run_dir / "report.html"

    monkeypatch.setattr(
        sys,
        "argv",
        [
            "nkprecheck-report",
            "--manifest", str(manifest_path),
            "--output", str(output_path),
        ],
    )

    result = report.main()
    output = capsys.readouterr().out

    assert result == 0
    assert "HTML report generated" in output
    assert output_path.exists()

    html = output_path.read_text(encoding="utf-8")

    assert "<!doctype html>" in html
    assert "RTL-to-GDSII Precheck" in html
    assert "report_test" in html
    assert "&lt;script&gt;" in html
    assert "<script>alert('x')</script>" not in html
    assert "physical-design, timing, DRC and LVS" in html


def test_missing_manifest_returns_error(tmp_path, monkeypatch, capsys):
    missing = tmp_path / "missing.json"

    monkeypatch.setattr(
        sys,
        "argv",
        ["nkprecheck-report", "--manifest", str(missing)],
    )

    result = report.main()
    output = capsys.readouterr().out

    assert result == 2
    assert "Manifest not found" in output


def test_invalid_json_returns_error(tmp_path, monkeypatch, capsys):
    manifest = tmp_path / "manifest.json"
    manifest.write_text("{invalid json", encoding="utf-8")

    monkeypatch.setattr(
        sys,
        "argv",
        ["nkprecheck-report", "--manifest", str(manifest)],
    )

    result = report.main()
    output = capsys.readouterr().out

    assert result == 2
    assert "Invalid manifest JSON" in output


def test_non_object_json_returns_error(tmp_path, monkeypatch, capsys):
    manifest = tmp_path / "manifest.json"
    manifest.write_text("[]", encoding="utf-8")

    monkeypatch.setattr(
        sys,
        "argv",
        ["nkprecheck-report", "--manifest", str(manifest)],
    )

    result = report.main()
    output = capsys.readouterr().out

    assert result == 2
    assert "Manifest root must be a JSON object" in output


def test_invalid_manifest_structures_rejected():
    import pytest

    from nkprecheck.report import validate_manifest

    invalid_manifests = [
        ({"simulations": []}, "'simulations' must be a JSON object."),
        ({"tools": "yosys"}, "'tools' must be a JSON object."),
        ({"rtl_sha256": []}, "'rtl_sha256' must be a JSON object."),
        (
            {"simulations": {"verilator": []}},
            "Simulation 'verilator' must be a JSON object.",
        ),
        (
            {"synthesis": []},
            "'synthesis' must be a JSON object or null.",
        ),
        (
            {"synthesis": {"rtl_files": "rtl/top.v"}},
            "'synthesis.rtl_files' must be a JSON array.",
        ),
        (
            {"configuration": []},
            "'configuration' must be a JSON object.",
        ),
        (
            {"configuration": {"verification_enabled": "true"}},
            "'configuration.verification_enabled' must be bool.",
        ),
    ]

    for manifest, expected_error in invalid_manifests:
        assert validate_manifest(manifest) == expected_error


def test_invalid_manifest_nested_field_types_rejected():
    from nkprecheck.report import validate_manifest

    invalid_manifests = [
        (
            {"simulations": {"verilator": {"return_code": "zero"}}},
            "Simulation 'verilator'.return_code must be an integer.",
        ),
        (
            {"simulations": {"verilator": {"status": 123}}},
            "Simulation 'verilator'.status must be a string.",
        ),
        (
            {"tools": {"yosys": 123}},
            "Tool version for 'yosys' must be a string.",
        ),
        (
            {"rtl_sha256": {"rtl/top.v": 123}},
            "SHA-256 value for 'rtl/top.v' must be a string.",
        ),
        (
            {"synthesis": {"cell_count": "sixteen"}},
            "'synthesis.cell_count' must be an integer.",
        ),
        (
            {"synthesis": {"status": 123}},
            "'synthesis.status' must be a string.",
        ),
    ]

    for manifest, expected_error in invalid_manifests:
        assert validate_manifest(manifest) == expected_error
