"""Command-line interface: `python -I -m sbai <command> [--config config/default.yaml]` (SPEC §14).

fetch [--latest] [--force] | build | backtest | forecast | plan [--window W] [--scenario s] |
optimize --window W --budget-usd-m B [--scenario s] | report |
all [--budget-usd-m B] [--window W] [--scenario s] [--latest]
"""

from __future__ import annotations

import argparse
import sys
import time

from sbai.config import DEFAULT_CONFIG, Settings, load_settings
from sbai.utils import SbaiError, log, setup_logging

SCENARIO_CHOICES = ["p50", "p90"]


def _parser() -> argparse.ArgumentParser:
    common = argparse.ArgumentParser(add_help=False)
    common.add_argument("--config", default=DEFAULT_CONFIG,
                        help=f"configuration file (default: {DEFAULT_CONFIG}, relative to the project root)")
    p = argparse.ArgumentParser(prog="python -I -m sbai",
                                description="War-data-driven enemy spending forecast & budget optimization")
    sub = p.add_subparsers(dest="command", required=True)
    pf = sub.add_parser("fetch", parents=[common], help="fetch raw sources with git and write data/raw/MANIFEST.json")
    pf.add_argument("--latest", action="store_true", help="use the remote HEAD instead of the pinned commit")
    pf.add_argument("--force", action="store_true", help="delete a non-matching raw dir and fetch again")
    sub.add_parser("build", parents=[common], help="ingest raw data and build the monthly panel + quality report")
    sub.add_parser("backtest", parents=[common],
                   help="rolling-origin backtest, metrics, model selection and conformal intervals")
    sub.add_parser("forecast", parents=[common], help="final 1..5-month forecasts from origin = end_month")
    pp = sub.add_parser("plan", parents=[common], help="costing + budget need (all windows and scenarios)")
    pp.add_argument("--window", type=int, default=None, help="window to print (all are computed)")
    pp.add_argument("--scenario", choices=SCENARIO_CHOICES, default=None, help="scenario to print")
    po = sub.add_parser("optimize", parents=[common], help="optimal allocation of a budget (LP)")
    po.add_argument("--window", type=int, required=True)
    po.add_argument("--budget-usd-m", type=float, required=True, dest="budget")
    po.add_argument("--scenario", choices=SCENARIO_CHOICES, default="p50")
    sub.add_parser("report", parents=[common], help="Turkish HTML/Markdown report + run_summary.json")
    pa = sub.add_parser("all", parents=[common], help="fetch -> build -> backtest -> forecast -> plan -> optimize -> report")
    pa.add_argument("--budget-usd-m", type=float, default=None, dest="budget")
    pa.add_argument("--window", type=int, default=3)
    pa.add_argument("--scenario", choices=SCENARIO_CHOICES, default="p50")
    pa.add_argument("--latest", action="store_true")
    return p


def _check_window(settings: Settings, window: int | None) -> None:
    allowed = [int(w) for w in settings.cfg["forecast"]["report_windows"]]
    if window is not None and window not in allowed:
        raise SbaiError(f"--window must be one of {allowed}, got {window}")


def run_all(settings: Settings, budget: float | None, window: int, scenario: str, latest: bool) -> None:
    from sbai.backtest import run_backtest
    from sbai.fetch import run_fetch
    from sbai.forecast import run_forecast
    from sbai.optimizer import run_examples, run_optimize, run_sweep
    from sbai.panel import run_build
    from sbai.planner import run_plan
    from sbai.report import run_report, turkish_summary

    t0 = time.perf_counter()
    steps = [("fetch", lambda: run_fetch(settings, latest=latest, force=False)),
             ("build", lambda: run_build(settings)),
             ("backtest", lambda: run_backtest(settings)),
             ("forecast", lambda: run_forecast(settings)),
             ("plan", lambda: run_plan(settings, window=window, scenario=scenario)),
             ("optimize (examples)", lambda: run_examples(settings)),
             ("optimize (sweep)", lambda: run_sweep(settings))]
    if budget is not None:
        steps.append(("optimize (user budget)", lambda: run_optimize(settings, window, budget, scenario)))
    steps.append(("report", lambda: run_report(settings)))
    for name, fn in steps:
        s = time.perf_counter()
        log.info("=== all: %s ===", name)
        fn()
        log.info("=== all: %s done in %.1f s ===", name, time.perf_counter() - s)
    elapsed = time.perf_counter() - t0
    text = turkish_summary(settings, elapsed_s=elapsed, user=(window, scenario, budget) if budget is not None else None)
    print(text, flush=True)
    log.info("all finished in %.1f s", elapsed)


def main(argv: list[str] | None = None) -> int:
    args = _parser().parse_args(argv)
    try:
        settings = load_settings(args.config)
    except SbaiError as exc:
        setup_logging(None)
        log.error("%s", exc)
        return 2
    setup_logging(settings.path("outputs") / "run.log")
    log.info("sbai %s (config: %s, root: %s)", args.command, settings.config_path, settings.root)
    try:
        if args.command == "fetch":
            from sbai.fetch import run_fetch
            run_fetch(settings, latest=args.latest, force=args.force)
        elif args.command == "build":
            from sbai.panel import run_build
            run_build(settings)
        elif args.command == "backtest":
            from sbai.backtest import run_backtest
            run_backtest(settings)
        elif args.command == "forecast":
            from sbai.forecast import run_forecast
            run_forecast(settings)
        elif args.command == "plan":
            _check_window(settings, args.window)
            from sbai.planner import run_plan
            run_plan(settings, window=args.window, scenario=args.scenario)
        elif args.command == "optimize":
            _check_window(settings, args.window)
            from sbai.optimizer import run_optimize
            run_optimize(settings, args.window, args.budget, args.scenario)
        elif args.command == "report":
            from sbai.report import run_report
            run_report(settings)
        elif args.command == "all":
            _check_window(settings, args.window)
            run_all(settings, args.budget, args.window, args.scenario, args.latest)
        else:  # pragma: no cover - argparse restricts the choices
            raise SbaiError(f"Unknown command {args.command!r}")
    except SbaiError as exc:
        log.error("FAILED: %s", exc)
        return 1
    except Exception:  # unexpected bug: show the traceback, still fail loudly
        log.exception("FAILED with an unexpected error")
        return 1
    log.info("sbai %s finished OK", args.command)
    return 0


if __name__ == "__main__":  # pragma: no cover
    sys.exit(main())
