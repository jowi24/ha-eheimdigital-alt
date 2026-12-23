"""Load the vendored client library as `lib`, without Home Assistant.

The integration directory must not be on sys.path: its select.py would hide the
standard library module of the same name.
"""

import importlib.util
import sys
from pathlib import Path

_INIT = (
    Path(__file__).parents[1]
    / "custom_components"
    / "eheimdigital_alt"
    / "lib"
    / "__init__.py"
)
_SPEC = importlib.util.spec_from_file_location("lib", _INIT)
_LIB = importlib.util.module_from_spec(_SPEC)
sys.modules["lib"] = _LIB
_SPEC.loader.exec_module(_LIB)
