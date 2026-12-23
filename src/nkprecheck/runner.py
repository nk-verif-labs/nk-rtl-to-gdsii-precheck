import argparse
import hashlib
import json
import shutil
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

from .config import ConfigError, load_config
from .synthesis import run_synthesis


def sha256(path):
    digest = hashlib.sha256()
    with path.open("rb") as file:
        for chunk in iter(lambda: file.read(65536), b""):
            digest.update(chunk)
    return digest.hexdigest()


def version(command):
    executable = shutil.which(command)
    if not executable:
        return "NOT_FOUND"
    version_args = {
        "cocotb-config": ["--version"],
        "verilator": ["--version"],
        "iverilog": ["-V"],
        "yosys": ["-V"],
    }
    result = subprocess.run(
        [executable, *version_args.get(command, ["--version"])],
        capture_output=True,
        text=True,
        timeout=15,
    )
    return (result.stdout or result.stderr).splitlines()[0]


def main():
    parser = argparse.ArgumentParser(
        description="NK Verif Labs RTL verification precheck"
    )
    parser.add_argument("--project", required=True, type=Path)
    parser.add_argument("--output", type=Path, default=Path("runs"))
    parser.add_argument("--config", type=Path, default=None)
    parser.add_argument(
        "--simulators",
        nargs="+",
        choices=["verilator", "icarus"],
        default=None,
    )
    parser.add_argument(
        "--synthesis",
        action="store_true",
        help="Run Yosys synthesis precheck",
    )
    args = parser.parse_args()

    project = args.project.expanduser().resolve()
    output = args.output.expanduser().resolve()

    config = None
    if args.config is not None:
        config_path = args.config.expanduser().resolve()
        try:
            config = load_config(config_path.parent, config_path.name)
        except ConfigError as error:
            print(f"CONFIGURATION ERROR: {error}")
            return 2

        top_module = config["project"]["top_module"]
        source_dirs = config["rtl"]["source_dirs"]
        extensions = config["rtl"]["extensions"]
        verification_enabled = config["verification"]["enabled"]
        synthesis_enabled = config["synthesis"]["enabled"] or args.synthesis
        simulators = args.simulators or config["verification"]["simulators"]

        rtl_files = []
        for directory in source_dirs:
            source_root = (project / directory).resolve()
            if not source_root.is_relative_to(project):
                print(f"CONFIGURATION ERROR: RTL directory escapes project: {directory}")
                return 2
            if not source_root.is_dir():
                print(f"PROJECT VALIDATION FAILED: RTL directory missing: {source_root}")
                return 2
            for extension in extensions:
                rtl_files.extend(
                    path for path in source_root.rglob(f"*{extension}")
                    if path.is_file()
                )
        rtl_files = sorted(set(rtl_files))

        if not rtl_files:
            print("PROJECT VALIDATION FAILED: No configured RTL source files found")
            return 2

        if not verification_enabled and not synthesis_enabled:
            print("CONFIGURATION ERROR: Enable verification or synthesis")
            return 2

        if verification_enabled:
            required = [project / "Makefile", project / "tb"]
            missing = [
                path for path in required
                if not path.exists()
            ]
            testbenches = list((project / "tb").glob("*.py")) if (project / "tb").is_dir() else []
            if not testbenches:
                missing.append(project / "tb" / "*.py")
            if missing:
                print("PROJECT VALIDATION FAILED")
                for path in missing:
                    print(f"  Missing: {path}")
                return 2
    else:
        top_module = "user_macro"
        source_dirs = ["rtl"]
        extensions = [".v"]
        verification_enabled = True
        synthesis_enabled = args.synthesis
        simulators = args.simulators or ["verilator", "icarus"]
        required = [
            project / "Makefile",
            project / "rtl" / "user_macro.v",
            project / "tb" / "test_user_macro.py",
        ]
        missing = [path for path in required if not path.is_file()]
        if missing:
            print("PROJECT VALIDATION FAILED")
            for path in missing:
                print(f"  Missing: {path}")
            return 2
        rtl_files = sorted(
            path for path in (project / "rtl").rglob("*")
            if path.is_file()
        )

    if verification_enabled and not shutil.which("make"):
        print("ERROR: make is not installed or not on PATH")
        return 2

    if synthesis_enabled and not shutil.which("yosys"):
        print("ERROR: yosys is not installed or not on PATH")
        return 2

    run_id = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    run_root = output / run_id
    run_root.mkdir(parents=True, exist_ok=False)

    manifest = {
        "product": "NK RTL-to-GDSII Precheck",
        "version": "0.1.0",
        "run_id": run_id,
        "started_utc": datetime.now(timezone.utc).isoformat(),
        "source_project": str(project),
        "status": "RUNNING",
        "configuration": {
            "project_name": config["project"]["name"] if config else project.name,
            "top_module": top_module,
            "rtl_source_dirs": source_dirs,
            "rtl_extensions": extensions,
            "verification_enabled": verification_enabled,
            "simulators": simulators if verification_enabled else [],
            "synthesis_enabled": synthesis_enabled,
            "synthesis_tool": config["synthesis"]["tool"] if config else ("yosys" if synthesis_enabled else None),
        },
        "tools": {
            "python": sys.version.split()[0],
            "cocotb": version("cocotb-config"),
            "verilator": version("verilator"),
            "iverilog": version("iverilog"),
            "yosys": version("yosys"),
        },
        "rtl_sha256": {
            str(path.relative_to(project)): sha256(path)
            for path in rtl_files
        },
        "simulations": {},
        "synthesis": None,
    }

    for simulator in (simulators if verification_enabled else []):
        workdir = run_root / simulator
        shutil.copytree(
            project,
            workdir,
            ignore=shutil.ignore_patterns(
                ".git", ".venv", "sim_build", "__pycache__",
                "results.xml", "coverage.dat", "coverage.info"
            ),
        )

        executable = "iverilog" if simulator == "icarus" else "verilator"
        if not shutil.which(executable):
            manifest["simulations"][simulator] = {
                "status": "NOT_RUN",
                "reason": f"{executable} not found",
            }
            continue

        print(f"\nRunning {simulator}...")
        try:
            result = subprocess.run(
                ["make", f"SIM={simulator}"],
                cwd=workdir,
                capture_output=True,
                text=True,
                timeout=1800,
            )
            log = result.stdout + "\n" + result.stderr
            status = "PASS" if result.returncode == 0 else "FAIL"
            returncode = result.returncode
        except subprocess.TimeoutExpired as error:
            log = (error.stdout or "") + "\nTIMEOUT: execution exceeded 1800 seconds"
            if isinstance(log, bytes):
                log = log.decode(errors="replace")
            status = "TIMEOUT"
            returncode = None

        (run_root / f"{simulator}.log").write_text(log)
        manifest["simulations"][simulator] = {
            "status": status,
            "return_code": returncode,
            "log": f"{simulator}.log",
        }
        print(f"{simulator}: {status}")

    if synthesis_enabled:
        synthesis_project = run_root / "synthesis_project"
        shutil.copytree(
            project,
            synthesis_project,
            ignore=shutil.ignore_patterns(
                ".git", ".venv", "sim_build", "__pycache__",
                "results.xml", "coverage.dat", "coverage.info"
            ),
        )
        print("\nRunning Yosys synthesis...")
        manifest["synthesis"] = run_synthesis(
            synthesis_project,
            run_root / "synthesis",
            top=top_module,
            source_dirs=source_dirs,
            extensions=extensions,
        )
        print(f"Yosys synthesis: {manifest['synthesis']['status']}")

    statuses = []
    if verification_enabled:
        statuses.extend(
            item["status"] for item in manifest["simulations"].values()
        )
    if synthesis_enabled:
        statuses.append(manifest["synthesis"]["status"])
    manifest["status"] = (
        "PASS" if statuses and all(s == "PASS" for s in statuses)
        else "FAIL"
    )
    manifest["completed_utc"] = datetime.now(timezone.utc).isoformat()

    manifest_path = run_root / "manifest.json"
    manifest_path.write_text(json.dumps(manifest, indent=2) + "\n")

    print(f"\nOverall result: {manifest['status']}")
    print(f"Evidence directory: {run_root}")
    print(f"Manifest: {manifest_path}")

    return 0 if manifest["status"] == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
