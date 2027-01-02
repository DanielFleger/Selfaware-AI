"""UCP 3.0.8 Module + Plugin Series Builder & Validator (stdlib-only)."""

from tools.ucp_series.build_series import (
    DIFFICULTY_PLUGINS,
    PERSONALITY_PLUGINS,
    BuildResult,
    ValidationReport,
    build_series,
    validate_series,
)
from tools.ucp_series.yaml_codec import YamlParseError, dump_yaml, parse_yaml

__all__ = [
    "DIFFICULTY_PLUGINS",
    "PERSONALITY_PLUGINS",
    "BuildResult",
    "ValidationReport",
    "YamlParseError",
    "build_series",
    "dump_yaml",
    "parse_yaml",
    "validate_series",
]
