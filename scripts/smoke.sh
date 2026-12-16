#!/usr/bin/env bash
# Installs the wheel built into dist/ into a fresh virtual environment and imports it from outside
# the source tree. The tests run against src/, so nothing else finds a module, the type marker or a
# licence file the wheel leaves out.
#
# Build first (python -m build). PYTHON names the interpreter the environment is made with.
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
PYTHON="${PYTHON:-python3}"
WORK="$(mktemp -d)"
trap 'rm -rf "$WORK"' EXIT

shopt -s nullglob
wheels=("$ROOT"/dist/ltr8_iregex-*.whl)
if [ "${#wheels[@]}" -ne 1 ]; then
  echo "smoke: expected one wheel in dist/, found ${#wheels[@]}; build first" >&2
  exit 1
fi

"$PYTHON" -m venv "$WORK/venv"
VENV_PYTHON="$WORK/venv/bin/python"

packages() {
  "$VENV_PYTHON" -m pip list --format=freeze --disable-pip-version-check
}

echo "==> the family alone"
before="$(packages)"
# The wheel installs itself and ltr8-unicode-units, its one dependency, from the index.
"$VENV_PYTHON" -m pip install --quiet --disable-pip-version-check "${wheels[0]}"
added="$(comm -13 <(printf '%s\n' "$before" | sort) <(packages | sort) | cut -d= -f1 | tr '\n' ' ')"
if [ "$added" != "ltr8-iregex ltr8-unicode-units " ]; then
  echo "smoke: the wheel installed more than itself and ltr8-unicode-units" >&2
  printf '%s\n' "$added" >&2
  exit 1
fi

cat > "$WORK/check.py" <<'PY'
import pathlib
import sys

import ltr8.iregex
from ltr8.iregex import IRegexSyntaxError, parse_iregex

installed = pathlib.Path(ltr8.iregex.__file__).resolve()
if not installed.is_relative_to(pathlib.Path(sys.prefix).resolve()):
    sys.exit(f"imported from {installed}, not from the environment")

sku = parse_iregex("[A-Z]{3}-[0-9]{4}")
if not sku.matches("ABC-1234") or sku.matches("ABC-1234 "):
    sys.exit("wrong match")
if not parse_iregex("\\p{Lu}+").matches("ABC"):
    sys.exit("wrong category match")
try:
    parse_iregex("\\d{4}")
except IRegexSyntaxError as error:
    if error.position != 0:
        sys.exit(f"refused at {error.position}")
else:
    sys.exit("\\d{4} was not refused")

expected = [
    "GeneralCategorySource",
    "IRegex",
    "IRegexConstraintError",
    "IRegexLimitError",
    "IRegexParserError",
    "IRegexSyntaxError",
    "Limit",
    "parse_iregex",
]
if ltr8.iregex.__all__ != expected:
    sys.exit(f"__all__ is {ltr8.iregex.__all__}")
PY

cat > "$WORK/package.py" <<'PY'
import importlib.metadata
import pathlib
import sys

import ltr8.iregex

if not (pathlib.Path(ltr8.iregex.__file__).parent / "py.typed").is_file():
    sys.exit("no py.typed")

distribution = importlib.metadata.distribution("ltr8-iregex")
licence_files = distribution.metadata.get_all("License-File") or []
for name in ("LICENSE", "NOTICE"):
    if name not in licence_files:
        sys.exit(f"the metadata names no {name}: {licence_files}")
    if not distribution.read_text(f"licenses/{name}"):
        sys.exit(f"the distribution carries no {name}")
if distribution.metadata["License-Expression"] != "Apache-2.0":
    sys.exit(f"licence {distribution.metadata['License-Expression']}")
PY

# Isolated, and from a directory that is not the checkout, so only the environment is importable.
echo "==> imports from outside the source tree, parses, matches and refuses"
(cd "$WORK" && "$VENV_PYTHON" -I check.py)

echo "==> carries its type marker, licence and notice"
(cd "$WORK" && "$VENV_PYTHON" -I package.py)

echo "smoke: OK"
