import yaml
import pytest

from nkprecheck.config import ConfigError, load_config


VALID_CONFIG = {
    "project": {
        "name": "test_project",
        "top_module": "user_macro",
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
        "enabled": True,
        "tool": "yosys",
    },
}


def write_config(tmp_path, config):
    path = tmp_path / "nkprecheck.yaml"
    path.write_text(yaml.safe_dump(config), encoding="utf-8")
    return path


def test_valid_configuration_loads(tmp_path):
    write_config(tmp_path, VALID_CONFIG)

    config = load_config(tmp_path)

    assert config["project"]["name"] == "test_project"
    assert config["project"]["top_module"] == "user_macro"
    assert config["verification"]["simulators"] == ["verilator", "icarus"]
    assert config["synthesis"]["enabled"] is True


def test_synthesis_only_configuration_loads(tmp_path):
    config_data = {
        **VALID_CONFIG,
        "verification": {"enabled": False, "simulators": []},
        "synthesis": {"enabled": True, "tool": "yosys"},
    }
    write_config(tmp_path, config_data)

    config = load_config(tmp_path)

    assert config["verification"]["enabled"] is False
    assert config["verification"]["simulators"] == []
    assert config["synthesis"]["enabled"] is True


@pytest.mark.parametrize(
    ("section", "value"),
    [
        ("verification", "false"),
        ("verification", 1),
        ("synthesis", "true"),
        ("synthesis", 0),
    ],
)
def test_enabled_requires_boolean(tmp_path, section, value):
    config_data = {
        **VALID_CONFIG,
        section: {**VALID_CONFIG[section], "enabled": value},
    }
    write_config(tmp_path, config_data)

    with pytest.raises(ConfigError, match="must be true or false"):
        load_config(tmp_path)


@pytest.mark.parametrize(
    ("simulators", "message"),
    [
        (["verilator", "unknown"], "Supported simulators"),
        (["verilator", "verilator"], "must not contain duplicates"),
        ([], "At least one simulator"),
    ],
)
def test_invalid_simulator_configuration_rejected(tmp_path, simulators, message):
    config_data = {
        **VALID_CONFIG,
        "verification": {"enabled": True, "simulators": simulators},
    }
    write_config(tmp_path, config_data)

    with pytest.raises(ConfigError, match=message):
        load_config(tmp_path)


def test_empty_simulators_allowed_when_verification_disabled(tmp_path):
    config_data = {
        **VALID_CONFIG,
        "verification": {"enabled": False, "simulators": []},
    }
    write_config(tmp_path, config_data)

    config = load_config(tmp_path)

    assert config["verification"]["simulators"] == []


def test_unknown_configuration_section_rejected(tmp_path):
    config_data = {**VALID_CONFIG, "physical_design": {"enabled": True}}
    write_config(tmp_path, config_data)

    with pytest.raises(ConfigError, match="Unknown configuration section"):
        load_config(tmp_path)


def test_missing_configuration_file_rejected(tmp_path):
    with pytest.raises(ConfigError, match="Configuration file not found"):
        load_config(tmp_path)


def test_missing_top_module_rejected(tmp_path):
    config_data = {
        **VALID_CONFIG,
        "project": {"name": "test_project", "top_module": None},
    }
    write_config(tmp_path, config_data)

    with pytest.raises(ConfigError, match="top_module"):
        load_config(tmp_path)


@pytest.mark.parametrize(
    "source_dirs",
    [
        [],
        ["rtl", 123],
        ["   "],
        "rtl",
    ],
)
def test_invalid_rtl_source_directories_rejected(tmp_path, source_dirs):
    config_data = {
        **VALID_CONFIG,
        "rtl": {**VALID_CONFIG["rtl"], "source_dirs": source_dirs},
    }
    write_config(tmp_path, config_data)

    with pytest.raises(ConfigError):
        load_config(tmp_path)


@pytest.mark.parametrize(
    "extensions",
    [
        [],
        [".v", 123],
        ["v"],
        ["   "],
        ".v",
    ],
)
def test_invalid_rtl_extensions_rejected(tmp_path, extensions):
    config_data = {
        **VALID_CONFIG,
        "rtl": {**VALID_CONFIG["rtl"], "extensions": extensions},
    }
    write_config(tmp_path, config_data)

    with pytest.raises(ConfigError):
        load_config(tmp_path)


def test_invalid_yaml_rejected(tmp_path):
    path = tmp_path / "nkprecheck.yaml"
    path.write_text("project: [invalid_yaml", encoding="utf-8")

    with pytest.raises(ConfigError, match="Invalid YAML"):
        load_config(tmp_path)


def test_unsupported_synthesis_tool_rejected(tmp_path):
    config_data = {
        **VALID_CONFIG,
        "synthesis": {"enabled": True, "tool": "openroad"},
    }
    write_config(tmp_path, config_data)

    with pytest.raises(ConfigError, match="Currently supported synthesis tool"):
        load_config(tmp_path)


def test_empty_project_name_rejected(tmp_path):
    config_data = {
        **VALID_CONFIG,
        "project": {"name": " ", "top_module": "user_macro"},
    }
    write_config(tmp_path, config_data)

    with pytest.raises(ConfigError, match="project.name"):
        load_config(tmp_path)
