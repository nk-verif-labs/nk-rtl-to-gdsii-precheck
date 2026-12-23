"""Project configuration loading and validation for NK Precheck."""

from pathlib import Path

import yaml


DEFAULT_CONFIG = {
    "project": {
        "name": "unnamed_project",
        "top_module": None,
    },
    "rtl": {
        "source_dirs": ["rtl"],
        "extensions": [".v", ".sv"],
    },
    "verification": {
        "enabled": True,
        "simulators": ["verilator", "icarus"],
    },
    "synthesis": {
        "enabled": False,
        "tool": "yosys",
    },
}


class ConfigError(ValueError):
    """Raised when project configuration is invalid."""


def load_config(project, config_name="nkprecheck.yaml"):
    project = Path(project).expanduser().resolve()
    config_path = project / config_name

    if not config_path.is_file():
        raise ConfigError(f"Configuration file not found: {config_path}")

    try:
        with config_path.open("r", encoding="utf-8") as file:
            user_config = yaml.safe_load(file) or {}
    except yaml.YAMLError as error:
        raise ConfigError(f"Invalid YAML: {error}") from error

    if not isinstance(user_config, dict):
        raise ConfigError("Configuration root must be a YAML mapping")

    config = {
        section: dict(values)
        for section, values in DEFAULT_CONFIG.items()
    }

    for section, values in user_config.items():
        if section not in config:
            raise ConfigError(f"Unknown configuration section: {section}")
        if not isinstance(values, dict):
            raise ConfigError(f"Section '{section}' must be a mapping")
        config[section].update(values)

    project_name = config["project"]["name"]
    if not isinstance(project_name, str) or not project_name.strip():
        raise ConfigError("project.name must be a non-empty string")

    top = config["project"]["top_module"]
    if not isinstance(top, str) or not top.strip():
        raise ConfigError("project.top_module must be a non-empty string")

    for section in ("verification", "synthesis"):
        enabled = config[section]["enabled"]
        if not isinstance(enabled, bool):
            raise ConfigError(f"{section}.enabled must be true or false")

    source_dirs = config["rtl"]["source_dirs"]
    extensions = config["rtl"]["extensions"]
    simulators = config["verification"]["simulators"]

    if not isinstance(source_dirs, list) or not source_dirs:
        raise ConfigError("rtl.source_dirs must be a non-empty list")

    if not isinstance(extensions, list) or not extensions:
        raise ConfigError("rtl.extensions must be a non-empty list")

    if not isinstance(simulators, list):
        raise ConfigError("verification.simulators must be a list")

    if not all(
        isinstance(item, str) and item in {"verilator", "icarus"}
        for item in simulators
    ):
        raise ConfigError("Supported simulators: verilator, icarus")

    if len(simulators) != len(set(simulators)):
        raise ConfigError("verification.simulators must not contain duplicates")

    if config["verification"]["enabled"] and not simulators:
        raise ConfigError(
            "At least one simulator is required when verification is enabled"
        )

    if config["synthesis"]["tool"] != "yosys":
        raise ConfigError("Currently supported synthesis tool: yosys")

    for directory in source_dirs:
        if not isinstance(directory, str) or not directory.strip():
            raise ConfigError("Each RTL source directory must be a non-empty string")

    for extension in extensions:
        if not isinstance(extension, str) or not extension.startswith("."):
            raise ConfigError("RTL extensions must start with '.'")

    return config
