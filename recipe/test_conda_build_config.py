import collections
import os
from pathlib import Path

import yaml

# Compiler and stdlib versions are written unquoted throughout this repository
# (including migrations), and test_stdlib_pinnings.py matches them that way.
UNQUOTED_FLOAT_ALLOWED = {
    "c_stdlib_version",
    "cuda_compiler_version",
    "cuda_compiler_version_min",
    "hip_compiler_version",
}

# Keys that name the same package (or outputs of one feedstock) and must
# always carry the same pin.
MATCHING_PINS = [
    ("attr", "libattr"),
    ("coin_or_cbc", "coincbc"),
    ("gdal", "libgdal", "libgdal_core"),
    ("libkml", "libkml_devel"),
]

FLOAT_TAG = "tag:yaml.org,2002:float"


if "CONDA_BUILD" in os.environ:
    CBC_PATH = Path(os.environ["PREFIX"]) / "conda_build_config.yaml"
else:
    CBC_PATH = Path(__file__).resolve().parent / "conda_build_config.yaml"
CBC_TEXT = CBC_PATH.read_text(encoding="utf-8")
CBC_ROOT = yaml.compose(CBC_TEXT, Loader=yaml.SafeLoader)


def _scalars(node, key=None):
    if isinstance(node, yaml.ScalarNode):
        yield key, node
    elif isinstance(node, yaml.SequenceNode):
        for child in node.value:
            yield from _scalars(child, key)
    elif isinstance(node, yaml.MappingNode):
        for k, v in node.value:
            yield from _scalars(v, key if key is not None else k.value)


def _where(key, node):
    return f"{CBC_PATH.name}:{node.start_mark.line + 1} {key}: {node.value!r}"


def test_version_pins_are_quoted():
    """A plain 2.10 is read as the float 2.1 by yaml.safe_load (e.g. the bot)."""
    resolver = yaml.resolver.Resolver()
    bad = [
        _where(key, node)
        for key, node in _scalars(CBC_ROOT)
        if node.style is None
        and key not in UNQUOTED_FLOAT_ALLOWED
        and resolver.resolve(yaml.ScalarNode, node.value, (True, False)) == FLOAT_TAG
    ]
    assert not bad, "Quote these version pins, e.g. '2.10':\n" + "\n".join(bad)


def test_no_stray_quotes_in_values():
    """Mismatched quotes like '5.15" swallow the following lines into one value."""
    bad = [
        _where(key, node)
        for key, node in _scalars(CBC_ROOT)
        if any(c in node.value for c in "'\"\n")
    ]
    assert not bad, "Values with mismatched quotes:\n" + "\n".join(bad)


def test_no_duplicate_top_level_keys():
    counts = collections.Counter(k.value for k, _ in CBC_ROOT.value)
    dups = sorted(k for k, n in counts.items() if n > 1)
    assert not dups, f"Keys defined more than once: {dups}"


def test_matching_pins():
    data = yaml.load(CBC_TEXT, Loader=yaml.BaseLoader)
    bad = []
    for group in MATCHING_PINS:
        pins = {key: data.get(key) for key in group}
        if len({str(v) for v in pins.values()}) > 1:
            bad.append(str(pins))
    assert not bad, "These keys must carry the same pin:\n" + "\n".join(bad)
