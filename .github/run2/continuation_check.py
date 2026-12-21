#!/usr/bin/env python3
"""Verify that a resumed `lake build` slice genuinely CONTINUES instead of
rebuilding restored oleans.

Inputs (all produced inside the shard job):
  --before  sorted .olean relative paths present BEFORE the slice
  --after   sorted .olean relative paths present AFTER the slice
  --log     the slice's lake build log ("Built <Module> (Ts)" lines)
  --report  JSON report path (always written)

Hard failures (exit 2):
  * an olean present before the slice is missing after it (lost work)
  * a module Lake reports as "Built" during the slice already had its
    olean before the slice (silent recompilation of restored work --
    i.e. Lake traces did not survive the checkpoint/restore cycle)
Warnings only:
  * built-module olean not found in after-list (naming edge cases)
The report also records the last [N/M] progress denominator and the
10 slowest modules in the slice (heavy-tail / precompile timing evidence).
"""
import argparse
import json
import pathlib
import re
import sys

BUILT_RE = re.compile(r"Built\s+(\S+)\s+\(([\d.]+)s\)")
PROG_RE = re.compile(r"\[(\d+)/(\d+)\]")


def read_list(p):
    text = pathlib.Path(p).read_text() if pathlib.Path(p).exists() else ""
    return {ln.strip() for ln in text.splitlines() if ln.strip()}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--before", required=True)
    ap.add_argument("--after", required=True)
    ap.add_argument("--log", required=True)
    ap.add_argument("--report", required=True)
    ap.add_argument("--label", default="slice")
    a = ap.parse_args()

    before, after = read_list(a.before), read_list(a.after)
    log_text = pathlib.Path(a.log).read_text(errors="replace") if pathlib.Path(a.log).exists() else ""
    built = [(m, float(s)) for m, s in BUILT_RE.findall(log_text)]
    # Lake prints dotted module names; find produces paths like
    # lib/lean/A/B/Three.olean. Match by module-path suffix so the
    # rebuild check cannot miss a hit due to differing prefixes.
    def find_by_module(paths, modpath):
        return any(p == modpath or p.endswith("/" + modpath) for p in paths)

    built_paths = {m.replace(".", "/") + ".olean" for m, _ in built}
    rebuilt = sorted({
        p for m, _ in built
        for p in before
        if p.endswith("/" + m.replace(".", "/") + ".olean") or p == m.replace(".", "/") + ".olean"
    })
    lost = sorted(before - after)
    built_not_in_after = sorted(
        p for p in built_paths
        if not find_by_module(after, p)
    )
    prog = PROG_RE.findall(log_text)
    progress = {"done": int(prog[-1][0]), "total": int(prog[-1][1])} if prog else None
    slowest = sorted(built, key=lambda kv: -kv[1])[:10]

    report = {
        "label": a.label,
        "oleans_before": len(before),
        "oleans_after": len(after),
        "oleans_new": len(after - before),
        "built_modules_reported": len(built),
        "progress_last": progress,
        "lost_oleans": lost[:50],
        "lost_count": len(lost),
        "rebuilt_restored_modules": rebuilt[:50],
        "rebuilt_count": len(rebuilt),
        "built_not_in_after": built_not_in_after[:50],
        "slowest_modules": [{"module": m, "seconds": s} for m, s in slowest],
        "verdict": "OK" if not lost and not rebuilt else "VIOLATION",
    }
    pathlib.Path(a.report).write_text(json.dumps(report, indent=1))
    print(f"continuation[{a.label}]: before={len(before)} after={len(after)} "
          f"new={len(after - before)} built={len(built)} progress={progress} "
          f"lost={len(lost)} rebuilt_restored={len(rebuilt)} verdict={report['verdict']}")
    if built_not_in_after:
        print(f"continuation[{a.label}]: WARNING built-not-in-after={built_not_in_after[:5]}")
    return 2 if (lost or rebuilt) else 0


if __name__ == "__main__":
    sys.exit(main())
