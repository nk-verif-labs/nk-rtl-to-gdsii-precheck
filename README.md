# NK RTL-to-GDSII Precheck

**By NK Verif Labs**

> Verify with Evidence. Build with Confidence.

NK RTL-to-GDSII Precheck is an evidence-driven RTL verification and synthesis precheck tool designed to help small ASIC and FPGA engineering teams run reproducible checks and generate structured engineering evidence.

The project is part of the broader NK Verif Labs vision: an accessible, integrated RTL-to-GDSII verification and engineering automation ecosystem.

## 1. Product Vision

ASIC development workflows often involve multiple independent tools, scripts, reports, and manual validation steps.

NK Verif Labs aims to bring these workflows together through Python-driven automation.

The long-term vision includes:

- RTL functional verification and regression automation.
- Multi-simulator execution.
- Synthesis and equivalence-check integration.
- Physical design automation.
- Static timing analysis.
- Design rule checking (DRC) and layout-versus-schematic (LVS).
- Reproducible reports and traceable engineering evidence.

The current release is an early local precheck implementation. It does not yet implement the complete RTL-to-GDSII flow.

## 2. Current Release: V1

V1 provides a Linux-first command-line workflow with the following capabilities:

| Capability | Current support |
|---|---|
| YAML-based project configuration | Supported |
| RTL source discovery | Supported |
| Verilator simulation | Supported |
| Icarus Verilog simulation | Supported |
| Generic Yosys synthesis sanity check | Supported |
| Execution logs | Supported |
| RTL SHA-256 checksums | Supported |
| JSON evidence manifest | Supported |
| HTML execution report | Supported |
| Technology-specific PPA analysis | Not implemented |
| Physical design / place and route | Not implemented |
| Static timing analysis | Not implemented |
| DRC / LVS | Not implemented |

The tool is designed to preserve execution results as evidence rather than relying only on terminal output.

## 3. Architecture

The current workflow is organized around these stages:

1. **Configuration** — Load and validate project settings.
2. **RTL discovery** — Identify source files using configured directories and extensions.
3. **Verification** — Run enabled simulators.
4. **Synthesis** — Optionally run a generic Yosys synthesis sanity check.
5. **Evidence collection** — Capture tool versions, execution results, logs, and RTL hashes.
6. **Reporting** — Generate a JSON manifest and HTML report.

```text
RTL Project
    |
    v
YAML Configuration
    |
    v
NK Precheck CLI
    |
    +------> RTL Discovery
    |
    +------> Verilator
    |
    +------> Icarus Verilog
    |
    +------> Yosys (optional)
    |
    v
Evidence Collection
    |
    +------> Execution Logs
    +------> SHA-256 Hashes
    +------> JSON Manifest
    |
    v
HTML Engineering Report
```

## 4. Requirements

- Linux environment
- Python 3.10 or newer
- pip and PyYAML 6.0 or newer
- GNU Make
- Verilator and Icarus Verilog for verification
- Yosys when synthesis is enabled

The target RTL project must provide the Makefile and testbench structure required by its verification workflow.

## 5. Installation

Create and activate a virtual environment:

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -e .
nkprecheck --help
nkprecheck-report --help
```

## 6. Configuration

Example `nkprecheck.yaml`:

```yaml
project:
  name: sky130_cf_precheck_template
  top_module: user_macro

rtl:
  source_dirs:
    - rtl
  extensions:
    - .v
    - .sv

verification:
  enabled: true
  simulators:
    - verilator
    - icarus

synthesis:
  enabled: true
  tool: yosys
```

## 7. Run a Precheck
```bash
nkprecheck \
  --project /path/to/rtl-project \
  --config /path/to/nkprecheck.yaml \
  --output runs/customer_demo
```

Replace the example paths with actual paths on your machine.
## 8. Generate the HTML Report

```bash
nkprecheck-report \
  --manifest runs/customer_demo/<run-id>/manifest.json
```

Replace <run-id> with the actual timestamped directory name.
## 9. Evidence and Reproducibility
Each run is intended to retain:
- Overall execution status.
- Individual simulator results.
- Synthesis status and summary.
- Tool version information.
- RTL source SHA-256 hashes.
- Execution metadata.
- Logs and synthesis scripts.
- JSON manifest.
- HTML engineering report.
A passing precheck means that the enabled checks completed successfully. It does not establish physical signoff readiness.
## 10. Run Tests
python -m pytest -v
## 11. Current Limitations
V1 is an early verification and synthesis precheck, not a complete physical implementation or signoff platform.
- Generic Yosys synthesis results are not technology-specific area or PPA results.
- Successful synthesis does not establish timing closure.
- Place-and-route completion is not currently claimed.
- DRC and LVS signoff are not currently claimed.
- Results depend on configured tools and the input project's verification setup.
## 12. Roadmap
- Improved project and flow configuration.
- Additional verification and regression capabilities.
- Synthesis and equivalence-check integrations.
- Physical design flow integration.
- Timing analysis and report collection.
- DRC and LVS integration.
- Unified evidence dashboards.
- Reproducible multi-stage RTL-to-GDSII workflows.
## 13. Demonstration Results

The recorded customer-demo run used `sky130-cf-precheck-template`.

| Check | Recorded result |
|---|---|
| Verilator simulation | PASS |
| Icarus Verilog simulation | PASS |
| Yosys synthesis sanity check | PASS |
| Overall execution | PASS |
| JSON manifest generation | PASS |
| HTML report generation | PASS |
| RTL SHA-256 collection | PASS |
| Report privacy validation | PASS |

These are recorded V1 demonstration results, not physical-design or signoff results.

## 14. V1 Feature Summary

1. YAML-driven project configuration.
2. Configuration validation.
3. Configurable RTL source directories.
4. Verilog and SystemVerilog source discovery.
5. Verilator simulation.
6. Icarus Verilog simulation.
7. Optional Yosys synthesis.
8. Configurable execution stages.
9. Tool version collection.
10. Execution log collection.
11. RTL SHA-256 checksums.
12. JSON evidence manifest.
13. HTML engineering report.
14. Reproducible output directories.
15. Automated software tests.

## 15. About NK Verif Labs
NK Verif Labs is developing practical verification and engineering automation solutions for semiconductor startups, hardware developers, and small engineering teams.

The strategy is to solve real engineering problems through focused services and reusable automation, progressively building toward an integrated platform.

Verify with Evidence. Build with Confidence.
