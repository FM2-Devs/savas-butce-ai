"""T1 — manifest integrity: every listed file's sha256 matches; commit SHAs are 40-hex; Oryx files >= 1700."""

import hashlib
import re


def _sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def test_t1_manifest_integrity(root, cfg, manifest, oryx_files):
    by_id = {s["id"]: s for s in manifest["sources"]}
    assert set(by_id) == {cfg["sources"]["gs"]["id"], cfg["sources"]["oryx"]["id"]}
    for key in ("gs", "oryx"):
        src_cfg = cfg["sources"][key]
        s = by_id[src_cfg["id"]]
        assert re.fullmatch(r"[0-9a-f]{40}", s["commit_sha"]), s["commit_sha"]
        assert s["repo_url"].lower() == src_cfg["repo_url"].lower()
        assert s["fetch_mode"] in ("pinned", "latest")
        if s["fetch_mode"] == "pinned":
            assert s["commit_sha"] == src_cfg["pinned_commit"]
        for k in ("commit_date_iso", "fetched_at_utc"):
            assert isinstance(s[k], str) and s[k]
        assert s["files"], f"no files listed for {s['id']}"
        paths = [f["path"] for f in s["files"]]
        assert paths == sorted(paths)
        for f in s["files"]:
            assert f["path"].startswith(f"data/raw/{s['id']}/"), f["path"]
            p = root / f["path"]
            assert p.is_file(), f"listed file missing: {p}"
            assert p.stat().st_size == f["bytes"], f"size mismatch: {p}"
            assert _sha256(p) == f["sha256"], f"sha256 mismatch: {p}"

    gs = by_id[cfg["sources"]["gs"]["id"]]
    assert [f["path"] for f in gs["files"]] == sorted(
        f"data/raw/{gs['id']}/{rel}" for rel in cfg["sources"]["gs"]["files"])

    ox = by_id[cfg["sources"]["oryx"]["id"]]
    listed = {f["path"] for f in ox["files"]}
    on_disk = {p.relative_to(root).as_posix() for p in oryx_files}
    assert listed == on_disk, "manifest does not list exactly the data/byType/*.csv files on disk"
    assert len(listed) >= cfg["sources"]["oryx"]["min_expected_files"] >= 1700
