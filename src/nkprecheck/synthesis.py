"""Yosys synthesis precheck with configurable RTL discovery."""

import re
import shutil
import subprocess
from pathlib import Path


def run_synthesis(
    project,
    output,
    top="user_macro",
    source_dirs=None,
    extensions=None,
):
    project = Path(project).expanduser().resolve()
    output = Path(output).expanduser().resolve()
    output.mkdir(parents=True, exist_ok=True)

    if not isinstance(top, str) or not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_$]*", top):
        return {"status": "FAIL", "reason": "Invalid top module identifier"}

    source_dirs = source_dirs or ["rtl"]
    extensions = extensions or [".v"]

    rtl_files = []
    for directory in source_dirs:
        source_dir = (project / directory).resolve()

        if not source_dir.is_relative_to(project):
            return {"status": "FAIL", "reason": "RTL directory escapes project root"}

        if not source_dir.is_dir():
            return {
                "status": "FAIL",
                "reason": f"RTL source directory not found: {directory}",
            }

        for extension in extensions:
            rtl_files.extend(source_dir.rglob(f"*{extension}"))

    rtl_files = sorted(set(path for path in rtl_files if path.is_file()))

    if not rtl_files:
        return {"status": "FAIL", "reason": "No RTL source files found"}

    yosys = shutil.which("yosys")
    if not yosys:
        return {"status": "NOT_RUN", "reason": "Yosys not found"}

    script = output / "synthesis.ys"
    log_path = output / "synthesis.log"

    commands = []
    for path in rtl_files:
        escaped_path = str(path).replace("\\", "\\\\").replace('"', '\\"')
        read_command = "read_verilog -sv" if path.suffix == ".sv" else "read_verilog"
        commands.append(f'{read_command} "{escaped_path}"')

    commands.extend([
        f"hierarchy -check -top {top}",
        f"synth -top {top}",
        "check",
        "stat",
    ])

    script.write_text("\n".join(commands) + "\n", encoding="utf-8")

    try:
        result = subprocess.run(
            [yosys, "-s", str(script)],
            capture_output=True,
            text=True,
            timeout=1800,
        )
        log = result.stdout + "\n" + result.stderr
        log_path.write_text(log, encoding="utf-8")
    except subprocess.TimeoutExpired as error:
        log = error.stdout or ""
        if isinstance(log, bytes):
            log = log.decode(errors="replace")
        log_path.write_text(log + "\nTIMEOUT\n", encoding="utf-8")
        return {"status": "TIMEOUT", "log": str(log_path)}

    if result.returncode != 0:
        return {
            "status": "FAIL",
            "return_code": result.returncode,
            "log": str(log_path),
        }

    problems = re.findall(r"Found and reported (\d+) problems", log)
    cell_count = re.findall(r"Number of cells:\s+(\d+)", log)

    return {
        "status": (
            "PASS"
            if problems and all(int(value) == 0 for value in problems)
            else "FAIL"
        ),
        "return_code": result.returncode,
        "top_module": top,
        "rtl_files": [str(path.relative_to(project)) for path in rtl_files],
        "check_problem_counts": [int(value) for value in problems],
        "cell_count": int(cell_count[-1]) if cell_count else None,
        "log": str(log_path),
        "script": str(script),
    }
