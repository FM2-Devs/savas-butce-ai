"""T12 — hash chain (SPEC §17.6/§17.7, §18.3/§18.4): copy the project's processed/output files into a temp project
root, alter one byte of monthly_panel.csv there, and check that the next step raises the "stale outputs" error (and
so does every later step that consumes it); the same for budget_need.csv; and changing one config/reference file
after `plan` (a unit cost, or threat_map) makes optimize and report raise it. The real project directory is never
modified; nothing in data/raw is copied except MANIFEST.json (the steps only read its hash)."""

import csv
import shutil

import pytest
import yaml

from sbai.backtest import run_backtest
from sbai.config import load_settings
from sbai.forecast import run_forecast
from sbai.optimizer import run_optimize
from sbai.planner import run_plan
from sbai.report import consumed_files, run_report
from sbai.utils import SbaiError, sha256_file, verify_inputs


@pytest.fixture()
def project_copy(root, cfg, processed, outputs, need, tmp_path):
    need(processed / "build_meta.json")
    for step in ("backtest", "forecast", "plan", "optimize"):
        need(outputs / f"{step}_meta.json")
    dst = tmp_path / "project"
    shutil.copytree(root / "config", dst / "config")
    (dst / cfg["paths"]["raw"]).mkdir(parents=True)
    shutil.copy2(root / cfg["paths"]["raw"] / "MANIFEST.json", dst / cfg["paths"]["raw"] / "MANIFEST.json")
    shutil.copytree(root / cfg["paths"]["interim"], dst / cfg["paths"]["interim"])
    shutil.copytree(processed, dst / cfg["paths"]["processed"])
    shutil.copytree(outputs, dst / cfg["paths"]["outputs"], ignore=shutil.ignore_patterns("figures", "run.log"))
    return load_settings(root=dst)


def _flip_one_byte(path):
    """Change one digit of the first data row (the header stays intact)."""
    b = bytearray(path.read_bytes())
    i = b.index(b"\n") + 1
    while not chr(b[i]).isdigit():
        i += 1
    b[i] = ord("1") if b[i] != ord("1") else ord("2")
    path.write_bytes(bytes(b))


def test_t12_stale_panel_is_detected(project_copy, root, processed):
    s = project_copy
    real_panel_sha = sha256_file(processed / "monthly_panel.csv")
    # positive control: the copied chain is consistent (every file the report consumes, recursively to MANIFEST)
    verify_inputs(s, "report", consumed_files(s))

    panel = s.path("processed") / "monthly_panel.csv"
    _flip_one_byte(panel)
    assert sha256_file(panel) != real_panel_sha
    with pytest.raises(SbaiError, match=r"stale outputs: .*monthly_panel\.csv.*re-run `build`"):
        run_backtest(s)                          # the next step after build
    for step in (run_forecast, run_plan, run_report):   # later consumers of the panel fail as well
        with pytest.raises(SbaiError, match="stale outputs"):
            step(s)
    assert sha256_file(processed / "monthly_panel.csv") == real_panel_sha, "the real project must not change"


def test_t12_stale_downstream_file_is_detected(project_copy):
    """One altered byte further down the chain (budget_need.csv from `plan`) stops optimize and report."""
    s = project_copy
    _flip_one_byte(s.path("outputs") / "budget_need.csv")
    with pytest.raises(SbaiError, match=r"stale outputs: .*budget_need\.csv.*re-run `plan`"):
        run_optimize(s, 3, 1000.0, "p50")
    with pytest.raises(SbaiError, match=r"stale outputs: .*re-run `plan`"):
        run_report(s)


def _change_unit_cost(s) -> str:
    """unit_costs.csv: one priced unit cost changed in its last digit (still a valid reference file)."""
    p = s.path("unit_costs")
    with open(p, newline="", encoding="utf-8") as fh:
        rows = list(csv.DictReader(fh))
    r = next(r for r in rows if r["priced"].strip().lower() == "true")
    r["unit_cost_usd_m"] = r["unit_cost_usd_m"][:-1] + ("1" if r["unit_cost_usd_m"][-1] != "1" else "2")
    with open(p, "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0]), lineterminator="\n")
        w.writeheader()
        w.writerows(rows)
    return r"stale outputs: `plan` was run on an older config/reference/unit_costs\.csv; re-run `plan`"


def _revert_threat_map_vehicles(s) -> str:
    """The reviewer's case: threat_map.vehicles back to {logistics: 1.0} (a valid mapping) without re-running plan.
    mappings.yaml is also read by build (and every later step), so the earliest stale step is `build`."""
    p = s.path("mappings")
    m = yaml.safe_load(p.read_text(encoding="utf-8"))
    assert m["threat_map"]["vehicles"] != {"logistics": 1.0}
    m["threat_map"]["vehicles"] = {"logistics": 1.0}
    p.write_text(yaml.safe_dump(m, allow_unicode=True, sort_keys=False), encoding="utf-8")
    return (r"stale outputs: `build` was run on an older config/reference/mappings\.yaml \(so were [^)]*`plan`[^)]*\); "
            r"re-run `build`")


@pytest.mark.parametrize("change", [_change_unit_cost, _revert_threat_map_vehicles],
                         ids=["unit_costs", "threat_map_vehicles"])
def test_t12_config_change_after_plan_is_detected(project_copy, root, change):
    """SPEC §18.3/§18.4: changing one config/reference file after `plan` makes optimize and report raise the stale
    error (the config/reference file hashes are part of the chain)."""
    real = {p: sha256_file(p) for p in (root / "config").rglob("*") if p.is_file()}
    pattern = change(project_copy)
    s = load_settings(root=project_copy.root)    # a new CLI invocation reads the changed configuration
    with pytest.raises(SbaiError, match=pattern):
        run_optimize(s, 3, 1000.0, "p50")
    with pytest.raises(SbaiError, match=pattern):
        run_report(s)
    assert {p: sha256_file(p) for p in (root / "config").rglob("*") if p.is_file()} == real, \
        "the real config must not change"
