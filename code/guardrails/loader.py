"""Loads a strategy (input guardrail, output guardrail) by name from code/config.yaml."""

import importlib
from pathlib import Path

import yaml

from guardrails.base import InputGuardrail, OutputGuardrail

CONFIG_PATH = Path(__file__).resolve().parents[1] / "config.yaml"   # code/config.yaml


def _read_config(config_path: Path = CONFIG_PATH) -> dict:
    with open(config_path, encoding="utf-8") as f:
        return yaml.safe_load(f)


def _load_class(dotted_path: str):
    """'guardrails.input.s0_none.NoInput' -> the NoInput class."""
    module_name, _, class_name = dotted_path.rpartition(".")
    return getattr(importlib.import_module(module_name), class_name)


def list_strategies(config_path: Path = CONFIG_PATH) -> list[str]:
    """Names of the strategies in config.yaml, e.g. ["S0", "S1", "S2", "S3"]."""
    return list(_read_config(config_path)["strategies"])


def load_strategy(name: str, config_path: Path = CONFIG_PATH) -> tuple[InputGuardrail, OutputGuardrail]:
    """Creates the input and output guardrails of one strategy, e.g. load_strategy("S1")."""
    strategy = _read_config(config_path)["strategies"][name]

    input_guardrail = _load_class(strategy["input"])()
    output_guardrail = _load_class(strategy["output"])()

    if not isinstance(input_guardrail, InputGuardrail):
        raise TypeError(f"{strategy['input']} must subclass InputGuardrail")
    if not isinstance(output_guardrail, OutputGuardrail):
        raise TypeError(f"{strategy['output']} must subclass OutputGuardrail")

    return input_guardrail, output_guardrail