"""T3 — Oryx name coverage: every normalised name in every file is mapped (to a category or null),
known garbage, empty, or starts with 'losses'."""

from collections import defaultdict


def test_t3_oryx_name_coverage(mappings, oryx_rows, norm_name):
    types = mappings["oryx_types"]
    garbage = set(mappings["oryx_known_garbage"])
    countries = set(mappings["oryx_country_to_side"])
    uncovered = defaultdict(list)
    bad_country = set()
    for d, country, raw_name, _ in oryx_rows:
        if country not in countries:
            bad_country.add((d, country))
        n = norm_name(raw_name)
        if n == "" or n.startswith("losses") or n in garbage or n in types:
            continue
        uncovered[(country, n)].append(d)
    assert not bad_country, f"unknown countries: {sorted(bad_country)[:10]}"
    assert not uncovered, "unmapped Oryx names: " + "; ".join(
        f"{c}/{n!r} ({v[0]}..{v[-1]}, {len(v)} rows)" for (c, n), v in sorted(uncovered.items()))
    assert len(oryx_rows) > 0


def test_t3_quality_report_skip_counts(mappings, oryx_rows, norm_name, quality):
    """The skip counts reported in the quality report agree with an independent count."""
    types = mappings["oryx_types"]
    garbage = set(mappings["oryx_known_garbage"])
    empty = losses = 0
    garb, null = defaultdict(int), defaultdict(int)
    for _, _, raw_name, _ in oryx_rows:
        n = norm_name(raw_name)
        if n == "":
            empty += 1
        elif n.startswith("losses"):
            losses += 1
        elif n in garbage:
            garb[n] += 1
        elif n in types and types[n] is None:
            null[n] += 1
    sk = quality["skipped"]
    assert sk["empty"] == empty
    assert sk["losses_prefix"] == losses
    assert sk["known_garbage"] == dict(garb)
    assert sk["mapped_null"] == dict(null)
