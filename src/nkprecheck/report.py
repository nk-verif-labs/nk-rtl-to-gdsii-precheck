import argparse
import html
import json
from pathlib import Path


def validate_manifest(data):
    """Validate manifest structure while supporting legacy manifests."""

    for section in ("simulations", "tools", "rtl_sha256"):
        value = data.get(section, {})
        if not isinstance(value, dict):
            return f"'{section}' must be a JSON object."

    simulations = data.get("simulations", {})
    for name, result in simulations.items():
        if not isinstance(result, dict):
            return f"Simulation '{name}' must be a JSON object."

        if "status" in result and not isinstance(result["status"], str):
            return f"Simulation '{name}'.status must be a string."

        if "return_code" in result and type(result["return_code"]) is not int:
            return f"Simulation '{name}'.return_code must be an integer."

        if "log" in result and not isinstance(result["log"], str):
            return f"Simulation '{name}'.log must be a string."

    tools = data.get("tools", {})
    for name, version in tools.items():
        if not isinstance(version, str):
            return f"Tool version for '{name}' must be a string."

    rtl_hashes = data.get("rtl_sha256", {})
    for name, digest in rtl_hashes.items():
        if not isinstance(digest, str):
            return f"SHA-256 value for '{name}' must be a string."

    synthesis = data.get("synthesis")
    if synthesis is not None and not isinstance(synthesis, dict):
        return "'synthesis' must be a JSON object or null."

    if isinstance(synthesis, dict):
        expected_synthesis_types = {
            "status": str,
            "return_code": int,
            "top_module": str,
            "check_problem_counts": list,
            "cell_count": int,
            "log": str,
            "script": str,
            "rtl_files": list,
        }

        for field, expected_type in expected_synthesis_types.items():
            if field not in synthesis:
                continue

            value = synthesis[field]
            valid = (
                type(value) is int
                if expected_type is int
                else isinstance(value, expected_type)
            )
            if not valid:
                type_names = {
                    str: "a string",
                    int: "an integer",
                    list: "a JSON array",
                }
                return (
                    f"'synthesis.{field}' must be "
                    f"{type_names[expected_type]}."
                )

        for field in ("check_problem_counts", "rtl_files"):
            if field in synthesis and not all(
                isinstance(item, str) for item in synthesis[field]
            ) and field == "rtl_files":
                return "'synthesis.rtl_files' must contain only strings."

        if "check_problem_counts" in synthesis and not all(
            type(item) is int for item in synthesis["check_problem_counts"]
        ):
            return "'synthesis.check_problem_counts' must contain only integers."

    configuration = data.get("configuration")
    if configuration is not None:
        if not isinstance(configuration, dict):
            return "'configuration' must be a JSON object."

        expected_types = {
            "project_name": str,
            "top_module": str,
            "rtl_source_dirs": list,
            "rtl_extensions": list,
            "verification_enabled": bool,
            "simulators": list,
            "synthesis_enabled": bool,
            "synthesis_tool": str,
        }

        for field, expected_type in expected_types.items():
            if field in configuration and not isinstance(
                configuration[field], expected_type
            ):
                return (
                    f"'configuration.{field}' must be "
                    f"{expected_type.__name__}."
                )

        for field in ("rtl_source_dirs", "rtl_extensions", "simulators"):
            if field in configuration and not all(
                isinstance(item, str) for item in configuration[field]
            ):
                return f"'configuration.{field}' must contain only strings."

    return None


def main():
    parser = argparse.ArgumentParser(
        description="Generate an NK Precheck HTML evidence report"
    )
    parser.add_argument("--manifest", required=True, type=Path)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()

    manifest_path = args.manifest.expanduser().resolve()

    try:
        data = json.loads(manifest_path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        print(f"REPORT ERROR: Manifest not found: {manifest_path}")
        return 2
    except PermissionError:
        print(f"REPORT ERROR: Permission denied reading manifest: {manifest_path}")
        return 2
    except UnicodeDecodeError:
        print(f"REPORT ERROR: Manifest is not valid UTF-8: {manifest_path}")
        return 2
    except json.JSONDecodeError as exc:
        print(f"REPORT ERROR: Invalid manifest JSON: {exc}")
        return 2
    except OSError as exc:
        print(f"REPORT ERROR: Could not read manifest: {exc}")
        return 2

    if not isinstance(data, dict):
        print("REPORT ERROR: Manifest root must be a JSON object.")
        return 2

    validation_error = validate_manifest(data)
    if validation_error:
        print(f"REPORT ERROR: Invalid manifest structure: {validation_error}")
        return 2

    run_root = manifest_path.parent

    output = (
        args.output.expanduser().resolve()
        if args.output
        else run_root / "report.html"
    )

    def esc(value):
        return html.escape(str(value))

    def status_class(value):
        return "pass" if value == "PASS" else (
            "not-run" if value in ("NOT_RUN", "SKIPPED") else "fail"
        )

    def artifact_cell(value):
        if not value:
            return '<span class="muted">Not available</span>'

        path = Path(str(value))
        try:
            resolved = path.resolve()
            relative = resolved.relative_to(run_root.resolve())
            label = relative.as_posix()
            return (
                f'<a href="{esc(label)}">{esc(label)}</a>'
            )
        except (ValueError, OSError):
            return f"<code>{esc(path.name)}</code>"

    simulations = data.get("simulations", {})
    synthesis = data.get("synthesis")
    tools = data.get("tools", {})
    rtl_hashes = data.get("rtl_sha256", {})

    overall = data.get("status", "UNKNOWN")
    total_simulations = len(simulations)
    passed_simulations = sum(
        item.get("status") == "PASS"
        for item in simulations.values()
    )
    failed_simulations = total_simulations - passed_simulations
    synthesis_status = (
        synthesis.get("status", "UNKNOWN") if synthesis else "NOT_RUN"
    )

    source_project = data.get("source_project", "unknown")
    source_path = Path(source_project)
    if source_path.is_absolute() or source_path.is_dir():
        source_project_display = source_path.name or source_project
    else:
        source_project_display = source_project

    simulation_rows = "".join(
        "<tr>"
        f"<td>{esc(name)}</td>"
        f"<td class='{status_class(item.get('status', 'UNKNOWN'))}'>"
        f"{esc(item.get('status', 'UNKNOWN'))}</td>"
        f"<td>{esc(item.get('return_code', '—'))}</td>"
        f"<td>{artifact_cell(item.get('log'))}</td>"
        "</tr>"
        for name, item in simulations.items()
    ) or '<tr><td colspan="4">No simulation stages recorded.</td></tr>'

    tool_rows = "".join(
        f"<tr><td>{esc(name)}</td><td>{esc(value)}</td></tr>"
        for name, value in tools.items()
    ) or '<tr><td colspan="2">No tool metadata recorded.</td></tr>'

    hash_rows = "".join(
        f"<tr><td><code>{esc(name)}</code></td>"
        f"<td><code class='hash'>{esc(value)}</code></td></tr>"
        for name, value in rtl_hashes.items()
    ) or '<tr><td colspan="2">No RTL hashes recorded.</td></tr>'

    if synthesis:
        counts = synthesis.get("check_problem_counts", [])
        count_text = ", ".join(str(x) for x in counts) if counts else "Not recorded"
        synthesis_rows = f"""
        <tr><th>Top module</th><td>{esc(synthesis.get('top_module', 'unknown'))}</td></tr>
        <tr><th>Return code</th><td>{esc(synthesis.get('return_code', '—'))}</td></tr>
        <tr><th>Design-check problem counts</th><td>{esc(count_text)}</td></tr>
        <tr><th>Generic synthesized cell count</th><td>{esc(synthesis.get('cell_count', 'Not recorded'))}</td></tr>
        <tr><th>Synthesis log</th><td>{artifact_cell(synthesis.get('log'))}</td></tr>
        <tr><th>Yosys script</th><td>{artifact_cell(synthesis.get('script'))}</td></tr>
        """
    else:
        synthesis_rows = (
            '<tr><td colspan="2">Synthesis was not requested for this run.</td></tr>'
        )

    document = f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>NK Precheck — Evidence Report</title>
<style>
:root {{
  --bg:#f8fafc; --card:#fff; --ink:#0f172a;
  --muted:#64748b; --line:#e2e8f0; --navy:#0f172a;
}}
* {{ box-sizing:border-box; }}
body {{
  margin:0; background:var(--bg); color:var(--ink);
  font-family:Inter,-apple-system,BlinkMacSystemFont,"Segoe UI",sans-serif;
  line-height:1.5;
}}
header {{ background:var(--navy); color:#f8fafc; padding:30px 20px; }}
.wrap {{ max-width:1050px; margin:auto; padding:0 18px; }}
.top {{
  display:flex; justify-content:space-between;
  align-items:center; gap:16px; flex-wrap:wrap;
}}
.eyebrow {{
  color:#94a3b8; font-size:11px; font-weight:700;
  letter-spacing:.12em;
}}
h1 {{ margin:5px 0; font-size:25px; }}
.subtitle {{ color:#cbd5e1; font-size:13px; overflow-wrap:anywhere; }}
.pill {{
  display:inline-block; border-radius:999px; padding:5px 13px;
  font-size:12px; font-weight:800; letter-spacing:.04em;
}}
.pass {{ color:#15803d; font-weight:700; }}
.fail {{ color:#dc2626; font-weight:700; }}
.not-run {{ color:#64748b; font-weight:700; }}
header .pass {{ background:#14532d; color:#dcfce7; }}
header .fail {{ background:#7f1d1d; color:#fee2e2; }}
header .not-run {{ background:#334155; color:#e2e8f0; }}
main {{ padding:25px 0 40px; }}
.kpis {{
  display:grid; grid-template-columns:repeat(auto-fit,minmax(155px,1fr));
  gap:12px; margin-bottom:18px;
}}
.kpi,.card {{
  background:var(--card); border:1px solid var(--line);
  border-radius:11px;
}}
.kpi {{ padding:15px 17px; }}
.kpi .label {{
  color:var(--muted); font-size:11px; font-weight:700;
  text-transform:uppercase; letter-spacing:.06em;
}}
.kpi .value {{ font-size:25px; font-weight:800; margin-top:3px; }}
.card {{ padding:19px 21px; margin-bottom:16px; }}
h2 {{ font-size:16px; margin:0 0 13px; }}
table {{ width:100%; border-collapse:collapse; font-size:13px; }}
th,td {{
  text-align:left; padding:10px; border-bottom:1px solid var(--line);
  vertical-align:top; overflow-wrap:anywhere;
}}
th {{
  color:var(--muted); background:#f8fafc; font-size:10px;
  text-transform:uppercase; letter-spacing:.06em;
}}
code {{
  font-family:ui-monospace,SFMono-Regular,Menlo,monospace;
  font-size:12px; overflow-wrap:anywhere;
}}
.hash {{ color:#334155; word-break:break-all; }}
a {{ color:#2563eb; text-decoration:none; }}
a:hover {{ text-decoration:underline; }}
.muted {{ color:var(--muted); }}
.note {{
  background:#f1f5f9; border-radius:8px; padding:12px 14px;
  color:#475569; font-size:12px;
}}
footer {{
  color:var(--muted); text-align:center;
  font-size:12px; padding:18px;
}}
@media(max-width:600px) {{
  header {{ padding:23px 0; }}
  h1 {{ font-size:21px; }}
  .card {{ padding:15px 12px; overflow-x:auto; }}
  th,td {{ padding:8px; }}
}}
</style>
</head>
<body>
<header>
  <div class="wrap top">
    <div>
      <div class="eyebrow">NK VERIF LABS · ENGINEERING EVIDENCE</div>
      <h1>RTL-to-GDSII Precheck</h1>
      <div class="subtitle">
        Version {esc(data.get('version', 'unknown'))}
        · Run {esc(data.get('run_id', 'unknown'))}
      </div>
      <div class="subtitle">Source: {esc(source_project_display)}</div>
    </div>
    <span class="pill {status_class(overall)}">{esc(overall)}</span>
  </div>
</header>

<main class="wrap">
  <section class="kpis">
    <div class="kpi"><div class="label">Simulators</div>
      <div class="value">{total_simulations}</div></div>
    <div class="kpi"><div class="label">Simulation passes</div>
      <div class="value pass">{passed_simulations}</div></div>
    <div class="kpi"><div class="label">Simulation non-passes</div>
      <div class="value">{failed_simulations}</div></div>
    <div class="kpi"><div class="label">Synthesis</div>
      <div class="value {status_class(synthesis_status)}">{esc(synthesis_status)}</div></div>
    <div class="kpi"><div class="label">RTL files hashed</div>
      <div class="value">{len(rtl_hashes)}</div></div>
  </section>

  <section class="card">
    <h2>Simulation Results</h2>
    <table>
      <thead><tr><th>Simulator</th><th>Status</th><th>Exit code</th><th>Log</th></tr></thead>
      <tbody>{simulation_rows}</tbody>
    </table>
  </section>

  <section class="card">
    <h2>Synthesis Results · Yosys</h2>
    <table><tbody>{synthesis_rows}</tbody></table>
    <p class="note">
      Cell count is a generic synthesis statistic. It is not a
      technology-specific area, PPA, timing, or physical-design result.
    </p>
  </section>

  <section class="card">
    <h2>Environment &amp; Tool Versions</h2>
    <table>
      <thead><tr><th>Tool</th><th>Detected version</th></tr></thead>
      <tbody>{tool_rows}</tbody>
    </table>
  </section>

  <section class="card">
    <h2>RTL Integrity · SHA-256</h2>
    <table>
      <thead><tr><th>Source file</th><th>Digest</th></tr></thead>
      <tbody>{hash_rows}</tbody>
    </table>
  </section>

  <section class="card">
    <h2>Execution Metadata</h2>
    <table>
      <tr><th>Run ID</th><td>{esc(data.get('run_id', 'unknown'))}</td></tr>
      <tr><th>Source project</th><td>{esc(source_project_display)}</td></tr>
      <tr><th>Started UTC</th><td>{esc(data.get('started_utc', 'unknown'))}</td></tr>
      <tr><th>Completed UTC</th><td>{esc(data.get('completed_utc', 'unknown'))}</td></tr>
    </table>
    <p class="note">
      Only stages recorded in this run manifest are represented.
      Missing physical-design, timing, DRC and LVS stages are not
      treated as completed.
    </p>
  </section>
</main>
<footer>NK Verif Labs · Verify with Evidence. Build with Confidence.</footer>
</body>
</html>
"""

    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(document, encoding="utf-8")
    print(f"HTML report generated: {output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
