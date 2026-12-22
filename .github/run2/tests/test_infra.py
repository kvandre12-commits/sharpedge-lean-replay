#!/usr/bin/env python3
"""Lightweight infrastructure test harness for BSD replay (synthetic checkpoints).

Exercises every checkpoint handoff, missing-artifact, disk-guard, skipped-dependency
and failure-propagation path WITHOUT compiling BSD or touching the network.

Run:  python3 test_infra.py            (exit 0 iff all checks pass)
Deps: stdlib only. Invokes the REAL .github/run2/bsd_ckpt.sh via bash.
"""
import os, shutil, subprocess, sys, tempfile, textwrap

REPO = os.environ.get("BSD_REPO_ROOT") or os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", ".."))
CKPT = os.path.join(REPO, ".github/run2/bsd_ckpt.sh")
RESULTS = []

def check(name, cond, detail=""):
    RESULTS.append((name, bool(cond), detail))
    print(f"[{'PASS' if cond else 'FAIL'}] {name}" + (f" -- {detail}" if detail and not cond else ""))

def run_ckpt(*args, env=None, cwd=None):
    e = dict(os.environ); e.update(env or {})
    p = subprocess.run(["bash", CKPT, *args], capture_output=True, text=True, env=e, cwd=cwd)
    return p.returncode, (p.stdout + p.stderr)

def make_tree(root, files):
    """files: dict relpath -> bytes"""
    build = os.path.join(root, ".lake/build")
    for rel, data in files.items():
        dest = os.path.join(build, rel)
        os.makedirs(os.path.dirname(dest), exist_ok=True)
        with open(dest, "wb") as f: f.write(data)
    return build

def main():
    tmp = tempfile.mkdtemp(prefix="bsd-infra-test-")
    try:
        # ---------- synthetic lean root ----------
        lean = os.path.join(tmp, "lean"); os.makedirs(lean)
        make_tree(lean, {
            "lib/lean/OAI/NumberTheory/BSD/WeakBSD.olean": b"FAKE-OLEAN-BSD" * 100,
            "lib/lean/OAI/NumberTheory/BSD/Aux.olean": b"FAKE-AUX" * 50,
            "bin/cache-junk.txt": b"not an olean",
        })
        stage = os.path.join(tmp, "stage")

        # T1: pack happy path (floor override keeps tiny synthetic tree passable)
        rc, out = run_ckpt("pack", lean, stage, env={"BSD_CKPT_MIN_FREE_G": "0"})
        check("T1 pack happy path exits 0", rc == 0, out[-500:])
        check("T1b pack emits manifest+tar+shas",
              all(os.path.exists(os.path.join(stage, f)) for f in
                  ("manifest.txt", "build.tar.gz", "build.tar.sha256", "manifest.sha256")))

        # T2: verify-tar happy
        rc, out = run_ckpt("verify-tar", stage)
        check("T2 verify-tar happy exits 0", rc == 0, out[-300:])

        # T3: restore happy (fresh lean root) + tree identical
        lean2 = os.path.join(tmp, "lean2")
        rc, out = run_ckpt("restore", stage, lean2)
        check("T3 restore happy exits 0", rc == 0, out[-300:])
        b1 = open(os.path.join(lean, ".lake/build/lib/lean/OAI/NumberTheory/BSD/WeakBSD.olean"), "rb").read()
        b2 = open(os.path.join(lean2, ".lake/build/lib/lean/OAI/NumberTheory/BSD/WeakBSD.olean"), "rb").read()
        check("T3b restored bytes identical", b1 == b2)

        # T4: corruption detection (flip a byte in tarball copy -> sha mismatch BEFORE extract)
        stage_bad = os.path.join(tmp, "stage-bad"); shutil.copytree(stage, stage_bad)
        with open(os.path.join(stage_bad, "build.tar.gz"), "r+b") as f:
            f.seek(10); orig = f.read(1); f.seek(10); f.write(bytes([orig[0] ^ 0xFF]))
        rc, out = run_ckpt("restore", stage_bad, os.path.join(tmp, "lean-bad"))
        check("T4 corrupted tarball rejected (exit 2)", rc == 2 and "sha256 mismatch" in out, f"rc={rc} {out[-300:]}")

        # T5: manifest-only refusal (exit 3, the silent-fresh-start guard)
        stage_mo = os.path.join(tmp, "stage-mo"); os.makedirs(stage_mo)
        shutil.copy(os.path.join(stage, "manifest.txt"), os.path.join(stage_mo, "manifest.txt"))
        rc, out = run_ckpt("restore", stage_mo, os.path.join(tmp, "lean-mo"))
        check("T5 manifest-only artifact refused (exit 3)", rc == 3 and "manifest-only" in out, f"rc={rc} {out[-300:]}")

        # T6: empty dir -> plain die (exit 2), strict variant message
        empty = os.path.join(tmp, "empty"); os.makedirs(empty)
        rc, out = run_ckpt("restore", empty, os.path.join(tmp, "lean-e"))
        check("T6 empty artifact dir rejected (exit 2)", rc == 2 and "no tar/tar.gz" in out, f"rc={rc} {out[-300:]}")
        rc, out = run_ckpt("restore", "--strict", stage, os.path.join(tmp, "lean-strict"))
        check("T6b strict restore happy exits 0", rc == 0, out[-200:])

        # T7: disk guard fail-closed (impossible floor)
        stage_disk = os.path.join(tmp, "stage-disk")
        rc, out = run_ckpt("pack", lean, stage_disk, env={"BSD_CKPT_MIN_FREE_G": "999999"})
        check("T7 disk guard fails closed (exit 2, nothing packed)",
              rc == 2 and "insufficient free disk" in out and not os.path.exists(os.path.join(stage_disk, "build.tar.gz")),
              f"rc={rc} {out[-300:]}")

        # T8: snapshot/verify-list round-trip + mismatch detection
        lst = os.path.join(tmp, "snap.txt")
        rc, out = run_ckpt("snapshot", os.path.join(lean, ".lake/build"), lst)
        lines = open(lst).read().splitlines()
        check("T8 snapshot lists only *.olean, sorted", rc == 0 and len(lines) == 2 and lines == sorted(lines), out[-200:])
        man = os.path.join(tmp, "man.txt")
        rc, out = run_ckpt("manifest", os.path.join(lean, ".lake/build"), man)
        rc2, out2 = run_ckpt("verify-list", os.path.join(lean, ".lake/build"), man)
        check("T8b manifest+verify-list round-trip", rc == 0 and rc2 == 0, out2[-200:])
        # tamper: delete a file -> verify-list must fail
        victim = os.path.join(lean, ".lake/build/bin/cache-junk.txt")
        os.remove(victim)
        rc3, out3 = run_ckpt("verify-list", os.path.join(lean, ".lake/build"), man)
        check("T8c verify-list detects missing file (exit 2)", rc3 == 2, f"rc={rc3} {out3[-200:]}")
        with open(victim, "wb") as f: f.write(b"not an olean")

        # T9: unknown subcommand fails closed
        rc, out = run_ckpt("frobnicate")
        check("T9 unknown subcommand exits 2", rc == 2, f"rc={rc}")

        # ---------- SIGPIPE / pipefail propagation (the 51058251811 bug class) ----------
        def bash(snippet):
            p = subprocess.run(["bash", "-c", snippet], capture_output=True, text=True)
            return p.returncode, p.stdout + p.stderr

        # Synthetic "landrun --help": prints 50 lines then exits 0.
        fakebin = os.path.join(tmp, "fake-landrun")
        with open(fakebin, "w") as f:
            f.write("#!/bin/sh\ni=1\nwhile [ $i -le 200000 ]; do echo \"help-line-$i\"; i=$((i+1)); done\n")
        os.chmod(fakebin, 0o755)

        # OLD pattern (reproduces exit 141 under pipefail)
        rc_old_s, out_old = bash(f'set -o pipefail; {fakebin} --help 2>&1 | head -n 5 | cat >/dev/null; echo "PIPELINE_RC=$?"')
        rc_old = int(out_old.rsplit("PIPELINE_RC=",1)[1].split()[0]) if "PIPELINE_RC=" in out_old else -1
        check("T10 OLD head-pipe pattern reproduces SIGPIPE failure (141) under pipefail",
              rc_old == 141, f"rc={rc_old} (expected the historical bug)")

        # NEW pattern (capture-then-truncate, as patched): must succeed, show 5 lines, and
        # a genuinely failing binary must STILL fail loudly (no blanket suppression).
        newpat = textwrap.dedent(f'''
            set -o pipefail
            LR="{fakebin}"
            {{ "$LR" --help > "{tmp}/h.txt" 2>&1; st=${{PIPESTATUS[0]}}; head -n 5 "{tmp}/h.txt"; [ "$st" -eq 0 ] || {{ echo "LANDRUN --help FAILED exit=$st"; exit "$st"; }}; }}
        ''')
        rc_new, out_new = bash(newpat)
        check("T11 NEW capture pattern exits 0 with good binary", rc_new == 0, f"rc={rc_new} {out_new[-200:]}")
        check("T11b NEW pattern shows first 5 lines and suppresses rest of stream", out_new.count("help-line-") == 5 and "help-line-5" in out_new and "help-line-6" not in out_new and "help-line-200000" not in out_new)

        failbin = os.path.join(tmp, "fake-fail")
        with open(failbin, "w") as f: f.write("#!/bin/sh\necho boom >&2\nexit 7\n")
        os.chmod(failbin, 0o755)
        newpat_fail = newpat.replace(fakebin, failbin)
        rc_f, out_f = bash(newpat_fail)
        check("T12 NEW pattern propagates real failure (exit 7, not suppressed)", rc_f == 7 and "FAILED exit=7" in out_f, f"rc={rc_f} {out_f[-200:]}")

        # ---------- workflow static checks ----------
        bsd = open(os.path.join(REPO, ".github/workflows/lean-replay-bsd.yml")).read()
        rec = open(os.path.join(REPO, ".github/workflows/lean-replay-bsd-recovery.yml")).read()
        beal = open(os.path.join(REPO, ".github/workflows/lean-replay-beal.yml")).read()
        check("T13 BSD single-job is dispatch-only (no push trigger)", "\n  push:\n" not in bsd[:2000] and "workflow_dispatch:" in bsd[:2000])
        check("T14 recovery is dispatch-only (no push trigger)", "push:" not in rec.split("jobs:")[0])
        # Beal untouched by the repair: historic push trigger still present, historic SIGPIPE site unchanged (|| true form)
        check("T15 Beal workflow untouched (push trigger + its own landrun-help form intact)",
              "push:" in beal.split("jobs:")[0] and 'landrun --help 2>&1 | head -n 5' in beal)
        check("T16 no residual bare `cmd | head` SIGPIPE sites in BSD workflows",
              all(s not in bsd + rec for s in ('"$LR" --help 2>&1 | head', 'landrun --help 2>&1 | head')))
        check("T17 BSD criteria strings intact (exit AND phrase gate)",
              'COMPARATOR GATE PASS: exit=0 AND phrase present' in rec and 'ComparatorChallenges/BSD.json' in rec)

        # ---------- gating simulation (exec the audited simulator) ----------
        sim = os.path.join(os.path.dirname(os.path.abspath(__file__)), "gating_sim.py")
        p = subprocess.run([sys.executable, sim], capture_output=True, text=True)
        check("T18 gating simulation runs", p.returncode == 0 and "comparator-check=success" in p.stdout, p.stderr[-300:])
        check("T19 gating: verify-mode happy reaches comparator-check",
              "mode=verify -> resume-build=skipped" in p.stdout and "comparator-check=success" in p.stdout.split("verify happy")[1].split("\n")[0])
        check("T20 gating: full resume failure blocks downstream (fail-closed chain)",
              "axiom-audit=skipped" in p.stdout.split("full resume-build FAIL")[1].split("\n")[0])

    finally:
        shutil.rmtree(tmp, ignore_errors=True)

    failed = [n for n, ok, _ in RESULTS if not ok]
    print(f"\n{len(RESULTS)-len(failed)}/{len(RESULTS)} checks passed" + (f"; FAILED: {failed}" if failed else ""))
    return 1 if failed else 0

if __name__ == "__main__":
    sys.exit(main())
