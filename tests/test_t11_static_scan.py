"""T11 — static scan of src/sbai/*.py (SPEC §15, R1): forbid np.random, numpy.random, import random, from random,
sklearn.datasets and faker anywhere in the source text (code, comments and strings), and — via the AST — any import
of those modules in any spelling (e.g. `from numpy import random`). LightGBM's `random_state` parameter is allowed.
The same scan is applied to the tests (except this file, which has to spell the patterns out)."""

import ast
import re
from pathlib import Path

import pytest

PATTERNS = {
    "np.random": re.compile(r"\bnp\s*\.\s*random\b"),
    "numpy.random": re.compile(r"\bnumpy\s*\.\s*random\b"),
    "import random": re.compile(r"\bimport\s+random\b"),
    "from random": re.compile(r"\bfrom\s+random\b"),
    "sklearn.datasets": re.compile(r"\bsklearn\s*\.\s*datasets\b"),
    "faker": re.compile(r"faker", re.IGNORECASE),
}
FORBIDDEN_MODULES = {"random", "numpy.random", "sklearn.datasets", "faker"}
FORBIDDEN_FROM = {("numpy", "random"), ("sklearn", "datasets")}
EXPECTED_MODULES = {"__init__", "__main__", "komut_satiri", "ayarlar", "yardimci", "veri_indirme", "genelkurmay_okuma",
                    "oryx_okuma", "aylik_panel", "model_girdileri", "tahmin_modelleri", "model_testi", "kayip_tahmini",
                    "maliyet_hesabi", "butce_ihtiyaci", "rapor"}


def _violations(path: Path) -> list[str]:
    text = path.read_text(encoding="utf-8")
    out = [f"{path.name}:{text.count(chr(10), 0, m.start()) + 1}: {name!r}"
           for name, rx in PATTERNS.items() for m in rx.finditer(text)]
    for node in ast.walk(ast.parse(text, filename=str(path))):
        if isinstance(node, ast.Import):
            out += [f"{path.name}:{node.lineno}: import {a.name}" for a in node.names
                    if a.name in FORBIDDEN_MODULES or a.name.split(".")[0] == "faker"]
        elif isinstance(node, ast.ImportFrom) and node.module:
            if node.module in FORBIDDEN_MODULES or node.module.split(".")[0] == "faker":
                out.append(f"{path.name}:{node.lineno}: from {node.module} import ...")
            out += [f"{path.name}:{node.lineno}: from {node.module} import {a.name}" for a in node.names
                    if (node.module, a.name) in FORBIDDEN_FROM]
    return out


def test_t11_src_has_no_synthetic_data_generators(root):
    files = sorted((root / "src" / "sbai").glob("*.py"))
    assert EXPECTED_MODULES <= {p.stem for p in files}, "src/sbai is missing modules listed in SPEC §3"
    bad = [v for p in files for v in _violations(p)]
    assert not bad, "forbidden random/synthetic-data generators in src/sbai:\n" + "\n".join(bad)


def test_t11_tests_have_no_synthetic_data_generators(root):
    files = [p for p in sorted((root / "tests").glob("*.py")) if p.resolve() != Path(__file__).resolve()]
    assert files
    bad = [v for p in files for v in _violations(p)]
    assert not bad, "forbidden random/synthetic-data generators in tests:\n" + "\n".join(bad)


@pytest.mark.parametrize("snippet", ["import numpy as np\nx = np.random.default_rng(0)\n",
                                     "from numpy import random as r\n", "import random\n",
                                     "from sklearn import datasets\n", "from faker import Faker\n",
                                     "from sklearn.datasets import make_regression\n"])
def test_t11_scanner_detects_forbidden_usage(snippet, tmp_path):
    """The scanner itself works (scans a code snippet; nothing is executed)."""
    p = tmp_path / "snippet.py"
    p.write_text(snippet, encoding="utf-8")
    assert _violations(p)


def test_t11_random_state_is_allowed(tmp_path):
    p = tmp_path / "ok.py"
    p.write_text("params = {'random_state': 42, 'deterministic': True}\n", encoding="utf-8")
    assert not _violations(p)
