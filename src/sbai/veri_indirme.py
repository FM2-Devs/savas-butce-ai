"""SPEC §5 — fetch the two raw sources with git and write data/raw/MANIFEST.json.

Security: the fetched repositories are untrusted data. We only ever run `git` on them (as the SPEC
prescribes, via `git -C <dir>`), never execute or import anything inside them.
"""

from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import time
from pathlib import Path

from sbai.ayarlar import Settings
from sbai.yardimci import SbaiError, log, sha256_file, utc_now_iso, write_json

GIT_NET_TIMEOUT = 600     # clone / fetch / blob-fetching checkout
GIT_LOCAL_TIMEOUT = 120   # purely local git commands
_HEX40 = re.compile(r"[0-9a-f]{40}")
_HTTP_429 = re.compile(r"\b429\b")


def _git_env() -> dict:
    env = dict(os.environ)
    env["GIT_LFS_SKIP_SMUDGE"] = "1"
    env["GIT_TERMINAL_PROMPT"] = "0"
    return env


def run_git(args: list[str], *, timeout: int, network: bool,
            cleanup_on_retry: Path | None = None) -> subprocess.CompletedProcess:
    """Run git with list args. Network commands: on HTTP 429 sleep 5 s and retry exactly once."""
    cmd = ["git", *args]
    for attempt in (1, 2):
        log.info("$ GIT_LFS_SKIP_SMUDGE=1 %s", " ".join(cmd))
        try:
            return subprocess.run(cmd, check=True, timeout=timeout, capture_output=True, text=True,
                                  env=_git_env())
        except subprocess.CalledProcessError as exc:
            stderr = (exc.stderr or "").strip()
            if network and attempt == 1 and _HTTP_429.search(stderr):
                log.warning("git got HTTP 429; sleeping 5 s and retrying once")
                time.sleep(5)
                if cleanup_on_retry is not None and cleanup_on_retry.exists():
                    shutil.rmtree(cleanup_on_retry)
                continue
            raise SbaiError(f"git command failed (exit {exc.returncode}): {' '.join(cmd)}\n{stderr}") from exc
        except subprocess.TimeoutExpired as exc:
            raise SbaiError(f"git command timed out after {timeout} s: {' '.join(cmd)}") from exc
    raise SbaiError(f"git command failed after retry: {' '.join(cmd)}")  # pragma: no cover


def _git_try(args: list[str]) -> str | None:
    """Local, read-only git query; returns stripped stdout or None if git reports an error."""
    try:
        return run_git(args, timeout=GIT_LOCAL_TIMEOUT, network=False).stdout.strip()
    except SbaiError:
        return None


def _head(repo: Path) -> str:
    out = run_git(["-C", str(repo), "rev-parse", "HEAD"], timeout=GIT_LOCAL_TIMEOUT, network=False).stdout.strip()
    if not _HEX40.fullmatch(out):
        raise SbaiError(f"Unexpected HEAD {out!r} in {repo}")
    return out


def _commit_date(repo: Path) -> str:
    out = run_git(["-C", str(repo), "show", "-s", "--format=%cI", "HEAD"],
                  timeout=GIT_LOCAL_TIMEOUT, network=False).stdout.strip()
    if not out:
        raise SbaiError(f"Could not read the commit date of HEAD in {repo}")
    return out


def remote_head(url: str) -> str:
    out = run_git(["ls-remote", url, "HEAD"], timeout=GIT_NET_TIMEOUT, network=True).stdout
    for line in out.splitlines():
        parts = line.split()
        if len(parts) == 2 and parts[1] == "HEAD" and _HEX40.fullmatch(parts[0]):
            return parts[0]
    raise SbaiError(f"Could not determine the remote HEAD of {url}: {out!r}")


# ---------------------------------------------------------------------------
# Source-specific file lists / checks
# ---------------------------------------------------------------------------

def _oryx_rel_dir(src: dict) -> str:
    rel = src["sparse_path"].strip("/")
    if not rel:
        raise SbaiError("Config: sources.oryx.sparse_path must name a directory")
    return rel


def oryx_csv_files(settings: Settings) -> list[Path]:
    src = settings.source("oryx")
    d = settings.raw_dir("oryx") / _oryx_rel_dir(src)
    return sorted(d.glob("*.csv")) if d.is_dir() else []


def gs_files(settings: Settings) -> list[Path]:
    base = settings.raw_dir("gs")
    return [base / f for f in settings.source("gs")["files"]]


def _source_files_ok(settings: Settings, key: str) -> tuple[bool, str]:
    if key == "gs":
        missing = [str(p) for p in gs_files(settings) if not p.is_file()]
        return (not missing, f"missing files: {missing}" if missing else "")
    n = len(oryx_csv_files(settings))
    need = settings.source("oryx")["min_expected_files"]
    return (n >= need, f"only {n} CSV files (< {need})" if n < need else "")


# ---------------------------------------------------------------------------
# Clone procedures (SPEC §5, step by step)
# ---------------------------------------------------------------------------

def _clone_gs(url: str, target: Path, wanted: str) -> None:
    run_git(["clone", "--depth", "1", url, str(target)], timeout=GIT_NET_TIMEOUT, network=True,
            cleanup_on_retry=target)
    if _head(target) != wanted:
        run_git(["-C", str(target), "fetch", "--depth", "1", "origin", wanted],
                timeout=GIT_NET_TIMEOUT, network=True)
        run_git(["-C", str(target), "checkout", "--detach", wanted], timeout=GIT_NET_TIMEOUT, network=True)


def _clone_oryx(settings: Settings, url: str, target: Path, wanted: str) -> None:
    src = settings.source("oryx")
    run_git(["clone", "--depth", "1", "--filter=blob:none", "--no-checkout", url, str(target)],
            timeout=GIT_NET_TIMEOUT, network=True, cleanup_on_retry=target)
    run_git(["-C", str(target), "sparse-checkout", "init", "--no-cone"], timeout=GIT_LOCAL_TIMEOUT, network=False)
    sparse_file = target / ".git" / "info" / "sparse-checkout"
    sparse_file.write_bytes(("/" + _oryx_rel_dir(src) + "/\n").encode("ascii"))
    if wanted != _head(target):
        run_git(["-C", str(target), "fetch", "--depth", "1", "--filter=blob:none", "origin", wanted],
                timeout=GIT_NET_TIMEOUT, network=True)
    run_git(["-C", str(target), "checkout", "--detach", wanted], timeout=GIT_NET_TIMEOUT, network=True)
    need = src["min_expected_files"]
    n = len(oryx_csv_files(settings))
    if n < need:
        log.warning("Oryx checkout has only %d CSV files (< %d); running read-tree -mu HEAD", n, need)
        run_git(["-C", str(target), "read-tree", "-mu", "HEAD"], timeout=GIT_NET_TIMEOUT, network=True)
        n = len(oryx_csv_files(settings))
        if n < need:
            raise SbaiError(f"Oryx checkout still has only {n} CSV files (< min_expected_files={need})")


def _existing_state(target: Path) -> tuple[str | None, str | None]:
    if not (target / ".git").is_dir():
        return None, None
    url = _git_try(["-C", str(target), "config", "--get", "remote.origin.url"])
    head = _git_try(["-C", str(target), "rev-parse", "HEAD"])
    return url, head


def _reuse_problems(settings: Settings, key: str, target: Path, url: str, wanted: str,
                    prev: dict | None) -> list[str]:
    """Reasons why an existing source dir may NOT be reused (SPEC §5 + §17.1); empty list = reusable."""
    problems = []
    cur_url, cur_head = _existing_state(target)
    if cur_url is None or cur_url.lower() != url.lower():
        problems.append(f"origin={cur_url!r} (expected {url})")
    if cur_head != wanted:
        problems.append(f"HEAD={cur_head!r} (wanted {wanted})")
    files_ok, why = _source_files_ok(settings, key)
    if not files_ok:
        problems.append(why)
    if problems:
        return problems
    status = _git_try(["-C", str(target), "status", "--porcelain", "--untracked-files=all"])
    if status is None:
        return ["`git status` failed"]
    if status:
        lines = status.splitlines()
        return [f"worktree is not clean ({len(lines)} entries, e.g. {lines[:3]})"]
    if prev and prev.get("commit_sha") == wanted:
        files = gs_files(settings) if key == "gs" else oryx_csv_files(settings)
        cur = {p.relative_to(settings.root).as_posix(): p for p in files}
        old = {f["path"]: f["sha256"] for f in prev.get("files", [])}
        if set(cur) != set(old):
            problems.append(f"file set differs from the previous MANIFEST (only on disk: "
                            f"{sorted(set(cur) - set(old))[:3]}, only in MANIFEST: {sorted(set(old) - set(cur))[:3]})")
        else:
            bad = [rel for rel, path in cur.items() if sha256_file(path) != old[rel]]
            if bad:
                problems.append(f"{len(bad)} file(s) differ from the previous MANIFEST sha256 (e.g. {bad[:3]})")
    return problems


def _previous_manifest(settings: Settings) -> dict:
    p = settings.manifest_path
    if not p.is_file():
        return {}
    try:
        data = json.loads(p.read_text(encoding="utf-8"))
        return {s["id"]: s for s in data.get("sources", []) if isinstance(s, dict) and "id" in s}
    except (json.JSONDecodeError, AttributeError, TypeError):
        log.warning("Existing %s is unreadable; it will be replaced", p)
        return {}


def fetch_source(settings: Settings, key: str, latest: bool, force: bool, previous: dict) -> dict:
    src = settings.source(key)
    url, sid = src["repo_url"], src["id"]
    raw_root = settings.path("raw")
    target = settings.raw_dir(key)
    if target.resolve().parent != raw_root.resolve():
        raise SbaiError(f"Refusing to use {target}: not directly under {raw_root}")
    wanted = remote_head(url) if latest else src["pinned_commit"]
    mode = "latest" if latest else "pinned"
    log.info("[%s] wanted commit %s (%s)", sid, wanted, mode)

    reused = False
    if target.exists():
        problems = _reuse_problems(settings, key, target, url, wanted, previous.get(sid))
        if not problems:
            log.info("[%s] %s already at %s (clean worktree, files match the previous MANIFEST); reusing",
                     sid, target, wanted)
            reused = True
        else:
            reason = "; ".join(problems)
            if not force:
                raise SbaiError(f"[{sid}] {target} exists but does not match ({reason}). "
                                f"Re-run with --force to delete it and fetch again.")
            log.warning("[%s] --force: deleting %s (%s)", sid, target, reason)
            shutil.rmtree(target)

    if not reused:
        raw_root.mkdir(parents=True, exist_ok=True)
        if key == "gs":
            _clone_gs(url, target, wanted)
        else:
            _clone_oryx(settings, url, target, wanted)
        fetched_at = utc_now_iso()
    else:
        prev = previous.get(sid, {})
        fetched_at = prev.get("fetched_at_utc") if prev.get("commit_sha") == wanted else None
        if not fetched_at:
            fetched_at = utc_now_iso()

    head = _head(target)
    if head != wanted:
        raise SbaiError(f"[{sid}] HEAD is {head}, expected {wanted}")
    ok, why = _source_files_ok(settings, key)
    if not ok:
        raise SbaiError(f"[{sid}] {why}")
    files = gs_files(settings) if key == "gs" else oryx_csv_files(settings)
    files = sorted(files, key=lambda p: p.relative_to(settings.root).as_posix())
    entries = [{"path": p.relative_to(settings.root).as_posix(), "sha256": sha256_file(p),
                "bytes": p.stat().st_size} for p in files]
    log.info("[%s] %d files recorded, commit %s", sid, len(entries), head)
    return {"id": sid, "repo_url": url, "commit_sha": head, "commit_date_iso": _commit_date(target),
            "fetched_at_utc": fetched_at, "fetch_mode": mode, "files": entries}


def run_fetch(settings: Settings, latest: bool = False, force: bool = False) -> dict:
    previous = _previous_manifest(settings)
    sources = [fetch_source(settings, key, latest, force, previous) for key in ("gs", "oryx")]
    mp = settings.manifest_path
    if mp.is_file():
        try:
            old = json.loads(mp.read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            old = None
        if isinstance(old, dict) and old.get("sources") == sources:
            # identical provenance: keep the file byte-identical so the build hash chain stays valid (SPEC §17.6)
            log.info("MANIFEST unchanged (same commits, files and hashes); %s kept as is", mp)
            return old
    manifest = {"generated_at_utc": utc_now_iso(), "sources": sources}
    write_json(manifest, mp)
    return manifest
