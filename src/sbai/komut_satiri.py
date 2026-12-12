"""Command-line interface: `python -I -m sbai <command> [--config config/default.yaml]` (SPEC §14).

fetch [--latest] [--force] | build | backtest | forecast | plan [--window W] | report | all [--window W] [--latest]

rev. 10: the LP budget allocation step (`optimize`) was removed; the pipeline ends at the per-category budget need.
"""

from __future__ import annotations

import argparse
import sys
import time

from sbai.ayarlar import DEFAULT_CONFIG, Settings, load_settings
from sbai.yardimci import SbaiError, log, setup_logging

def _parser() -> argparse.ArgumentParser:
    common = argparse.ArgumentParser(add_help=False)
    common.add_argument("--config", default=DEFAULT_CONFIG,
                        help=f"configuration file (default: {DEFAULT_CONFIG}, relative to the project root)")
    p = argparse.ArgumentParser(prog="python -I -m sbai",
                                description="War-data-driven enemy spending forecast & own budget need")
    sub = p.add_subparsers(dest="command", required=True)
    pf = sub.add_parser("fetch", parents=[common], help="fetch raw sources with git and write data/raw/MANIFEST.json")
    pf.add_argument("--latest", action="store_true", help="use the remote HEAD instead of the pinned commit")
    pf.add_argument("--force", action="store_true", help="delete a non-matching raw dir and fetch again")
    sub.add_parser("build", parents=[common], help="ingest raw data and build the monthly panel + quality report")
    sub.add_parser("backtest", parents=[common],
                   help="backtest of all models over the last 12 months and model comparison")
    sub.add_parser("forecast", parents=[common], help="final 1..5-month LightGBM forecasts from origin = end_month")
    pp = sub.add_parser("plan", parents=[common], help="costing + budget need (all windows)")
    pp.add_argument("--window", type=int, default=None, help="window to print (all are computed)")
    sub.add_parser("report", parents=[common], help="Turkish HTML/Markdown report + calistirma_ozeti.json")
    pa = sub.add_parser("all", parents=[common], help="fetch -> build -> backtest -> forecast -> plan -> report")
    pa.add_argument("--window", type=int, default=3, help="window printed by plan (all are computed)")
    pa.add_argument("--latest", action="store_true")
    return p


def _check_window(settings: Settings, window: int | None) -> None:
    allowed = [int(w) for w in settings.cfg["forecast"]["report_windows"]]
    if window is not None and window not in allowed:
        raise SbaiError(f"--window must be one of {allowed}, got {window}")


def run_all(settings: Settings, window: int, latest: bool) -> None:
    from sbai.model_testi import run_backtest
    from sbai.veri_indirme import run_fetch
    from sbai.kayip_tahmini import run_forecast
    from sbai.aylik_panel import run_build
    from sbai.butce_ihtiyaci import run_plan
    from sbai.rapor import run_report, turkish_summary

    t0 = time.perf_counter()
    steps = [("fetch", lambda: run_fetch(settings, latest=latest, force=False)),
             ("build", lambda: run_build(settings)),
             ("backtest", lambda: run_backtest(settings)),
             ("forecast", lambda: run_forecast(settings)),
             ("plan", lambda: run_plan(settings, window=window)),
             ("report", lambda: run_report(settings))]
    for name, fn in steps:
        s = time.perf_counter()
        log.info("=== all: %s ===", name)
        fn()
        log.info("=== all: %s done in %.1f s ===", name, time.perf_counter() - s)
    elapsed = time.perf_counter() - t0
    text = turkish_summary(settings, elapsed_s=elapsed)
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
            from sbai.veri_indirme import run_fetch
            run_fetch(settings, latest=args.latest, force=args.force)
        elif args.command == "build":
            from sbai.aylik_panel import run_build
            run_build(settings)
        elif args.command == "backtest":
            from sbai.model_testi import run_backtest
            run_backtest(settings)
        elif args.command == "forecast":
            from sbai.kayip_tahmini import run_forecast
            run_forecast(settings)
        elif args.command == "plan":
            _check_window(settings, args.window)
            from sbai.butce_ihtiyaci import run_plan
            run_plan(settings, window=args.window)
        elif args.command == "report":
            from sbai.rapor import run_report
            run_report(settings)
        elif args.command == "all":
            _check_window(settings, args.window)
            run_all(settings, args.window, args.latest)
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
