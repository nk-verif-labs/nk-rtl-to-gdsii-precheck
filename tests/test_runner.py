import sys

from nkprecheck import runner


def test_missing_legacy_project_files_rejected(tmp_path, monkeypatch, capsys):
    project = tmp_path / "empty_project"
    project.mkdir()

    monkeypatch.setattr(
        sys,
        "argv",
        ["nkprecheck", "--project", str(project)],
    )

    result = runner.main()
    output = capsys.readouterr().out

    assert result == 2
    assert "PROJECT VALIDATION FAILED" in output
    assert "Makefile" in output
    assert "user_macro.v" in output
    assert "test_user_macro.py" in output


def test_invalid_config_rejected_before_execution(tmp_path, monkeypatch, capsys):
    project = tmp_path / "project"
    project.mkdir()

    config = tmp_path / "nkprecheck.yaml"
    config.write_text("project: [invalid_yaml", encoding="utf-8")

    monkeypatch.setattr(
        sys,
        "argv",
        [
            "nkprecheck",
            "--project", str(project),
            "--config", str(config),
        ],
    )

    result = runner.main()
    output = capsys.readouterr().out

    assert result == 2
    assert "CONFIGURATION ERROR" in output
    assert "Invalid YAML" in output


def test_no_enabled_stages_rejected(tmp_path, monkeypatch, capsys):
    project = tmp_path / "project"
    project.mkdir()
    (project / "rtl").mkdir()
    (project / "rtl" / "design.v").write_text(
        "module user_macro; endmodule\n",
        encoding="utf-8",
    )

    config = tmp_path / "nkprecheck.yaml"
    config.write_text(
        """
project:
  name: empty_stages
  top_module: user_macro
rtl:
  source_dirs: [rtl]
  extensions: [.v]
verification:
  enabled: false
  simulators: []
synthesis:
  enabled: false
  tool: yosys
""",
        encoding="utf-8",
    )

    output_dir = tmp_path / "runs"
    monkeypatch.setattr(
        sys,
        "argv",
        [
            "nkprecheck",
            "--project", str(project),
            "--config", str(config),
            "--output", str(output_dir),
        ],
    )

    result = runner.main()
    output = capsys.readouterr().out

    assert result == 2
    assert "Enable verification or synthesis" in output
    assert not output_dir.exists()


def test_rtl_directory_escape_rejected(tmp_path, monkeypatch, capsys):
    project = tmp_path / "project"
    project.mkdir()

    outside = tmp_path / "outside"
    outside.mkdir()
    (outside / "design.v").write_text(
        "module user_macro; endmodule\n",
        encoding="utf-8",
    )

    config = tmp_path / "nkprecheck.yaml"
    config.write_text(
        f"""
project:
  name: traversal_test
  top_module: user_macro
rtl:
  source_dirs:
    - {outside}
  extensions: [.v]
verification:
  enabled: false
  simulators: []
synthesis:
  enabled: true
  tool: yosys
""",
        encoding="utf-8",
    )

    monkeypatch.setattr(
        sys,
        "argv",
        [
            "nkprecheck",
            "--project", str(project),
            "--config", str(config),
        ],
    )

    result = runner.main()
    output = capsys.readouterr().out

    assert result == 2
    assert "RTL directory escapes project" in output


def test_no_configured_rtl_files_rejected(tmp_path, monkeypatch, capsys):
    project = tmp_path / "project"
    (project / "rtl").mkdir(parents=True)

    config = tmp_path / "nkprecheck.yaml"
    config.write_text(
        """
project:
  name: missing_rtl
  top_module: user_macro
rtl:
  source_dirs: [rtl]
  extensions: [.v, .sv]
verification:
  enabled: false
  simulators: []
synthesis:
  enabled: true
  tool: yosys
""",
        encoding="utf-8",
    )

    monkeypatch.setattr(
        sys,
        "argv",
        [
            "nkprecheck",
            "--project", str(project),
            "--config", str(config),
        ],
    )

    result = runner.main()
    output = capsys.readouterr().out

    assert result == 2
    assert "No configured RTL source files found" in output


def test_missing_configured_rtl_directory_rejected(
    tmp_path, monkeypatch, capsys
):
    project = tmp_path / "project"
    project.mkdir()

    config = tmp_path / "nkprecheck.yaml"
    config.write_text(
        """
project:
  name: missing_rtl_directory
  top_module: user_macro
rtl:
  source_dirs: [rtl]
  extensions: [.v]
verification:
  enabled: false
  simulators: []
synthesis:
  enabled: true
  tool: yosys
""",
        encoding="utf-8",
    )

    monkeypatch.setattr(
        sys,
        "argv",
        [
            "nkprecheck",
            "--project", str(project),
            "--config", str(config),
        ],
    )

    result = runner.main()
    output = capsys.readouterr().out

    assert result == 2
    assert "RTL directory missing" in output


def test_verification_only_run_generates_pass_manifest(
    tmp_path, monkeypatch, capsys
):
    import hashlib
    import json

    project = tmp_path / "project"
    (project / "rtl").mkdir(parents=True)
    (project / "tb").mkdir()

    rtl = project / "rtl" / "design.v"
    rtl.write_text("module user_macro; endmodule\n", encoding="utf-8")
    (project / "Makefile").write_text("all:\n\t@true\n", encoding="utf-8")
    (project / "tb" / "test_design.py").write_text(
        "# mock testbench\n", encoding="utf-8"
    )

    config = tmp_path / "nkprecheck.yaml"
    config.write_text(
        """
project:
  name: runner_test
  top_module: user_macro
rtl:
  source_dirs: [rtl]
  extensions: [.v]
verification:
  enabled: true
  simulators: [verilator, icarus]
synthesis:
  enabled: false
  tool: yosys
""",
        encoding="utf-8",
    )

    output_dir = tmp_path / "runs"

    monkeypatch.setattr(
        sys,
        "argv",
        [
            "nkprecheck",
            "--project", str(project),
            "--config", str(config),
            "--output", str(output_dir),
        ],
    )
    monkeypatch.setattr(runner.shutil, "which", lambda command: "/mock/" + command)
    monkeypatch.setattr(runner, "version", lambda command: "mock-version")

    class MockResult:
        returncode = 0
        stdout = "SIMULATION PASS"
        stderr = ""

    monkeypatch.setattr(
        runner.subprocess, "run", lambda command, **kwargs: MockResult()
    )

    result = runner.main()
    capsys.readouterr()

    assert result == 0

    run_dirs = list(output_dir.iterdir())
    assert len(run_dirs) == 1

    run_dir = run_dirs[0]
    manifest = json.loads(
        (run_dir / "manifest.json").read_text(encoding="utf-8")
    )

    expected_hash = hashlib.sha256(rtl.read_bytes()).hexdigest()

    assert manifest["status"] == "PASS"
    assert manifest["configuration"]["verification_enabled"] is True
    assert manifest["configuration"]["synthesis_enabled"] is False
    assert manifest["simulations"]["verilator"]["status"] == "PASS"
    assert manifest["simulations"]["icarus"]["status"] == "PASS"
    assert manifest["synthesis"] is None
    assert manifest["rtl_sha256"]["rtl/design.v"] == expected_hash
    assert (run_dir / "verilator.log").is_file()
    assert (run_dir / "icarus.log").is_file()
