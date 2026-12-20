# Run 7 diagnosis + patch notes (DRAFT — awaiting Kurtis approval, do not push yet)

Prepared 2026-12-20. Companion patch: `.github/workflows/lean-replay-beal.yml`
(+26 lines, 1 file, 2 hunks) on branch `correction/landrun-pipefail` @ run-6 head.
Status: **LOCAL DRAFT ONLY. Not committed, not pushed, no run dispatched.**

## TL;DR

Nothing is wrong with Lean or the Beal formalization. The Beal build is green
4/4 with clean axioms. The Comparator *check* dies because the **olean reader**
(`lean4export`, built with Lean v4.34.0) cannot read oleans **written by**
Lean v4.34.1: `incompatible header`. There is no Comparator/lean4export
`v4.34.1` release (tags jump v4.34.0 → v4.35.0), so pinning the v4.34.0 tag
(run 6) silently kept a v4.34.0-built reader. Run 7 builds the same
lean4export v4.34.0 *source* with Lean v4.34.1 — exact reader/writer match —
plus a fail-fast preflight export so any residual mismatch fails in minutes.

## Evidence chain (all verified 2026-12-20)

1. **Versions in play**
   - openai/math @ `d8a83e95…`: `lean/lean-toolchain` = `leanprover/lean4:v4.34.1`;
     Mathlib `d13f23b7…` (manifest diff pre/post `lake update`: **0 changes**).
   - Comparator: no GitHub *releases*; source tags …`v4.34.0`, `v4.35.0`…
     `v4.34.0`'s toolchain file = v4.34.0; run-6 build log confirms elan
     downloaded **v4.34.0** to build it.
   - lean4export: same tag shape; `v4.34.0` toolchain = v4.34.0; run-6 rev
     `076e8e57…` (= tag v4.34.0, also the rev pinned in Comparator v4.34.0's
     own `lake-manifest.json`).
2. **Who reads oleans?** Comparator never `importModules` (grep: zero hits in
   both v4.34.0 and v4.35.0 Lean sources; README: "We generally adopt a policy
   of not loading olean files"). It spawns `lean4export` sandboxed
   (`safeExport` in `Main.lean`, `LEAN_PATH` passed through), whose
   `Main.lean` line 9 is `let env ← importModules imports {}` — the Lean-core
   call that emits `failed to read file '…Beal.olean', incompatible header`.
3. **Tag is not the lever:** `Comparator/Main.lean` is **byte-identical**
   between v4.34.0 and v4.35.0 (374 lines each, empty diff). Bumping the
   Comparator tag only changes which Lean builds it.
4. **Runs 5–6 died identically** (verified in both logs):
   `uncaught exception: failed to read file '.../ComparatorChallenges/Beal.olean',
   incompatible header` + `COMPARATOR_EXIT=1`, after the challenge itself
   built (8,924 jobs; `sorry` warning at `Beal.lean:26` is the challenge
   statement's own placeholder, expected by design).
5. **Sutherland (MIT) got green** at identical project pins by building the
   judge *newer*: `lake comparator (Lean v4.36.0)` on ndjson exports, plus
   lean4export v4.34.0 exports judged by con-leche/leanchecker/nanoda.
   Direction matters: newer reader ← older writer works; older reader ←
   newer writer fails (our case).

## Run-by-run: six failures, six different causes (why it took six runs)

| Run | Died at | Cause (proven) |
|---|---|---|
| 1 (`49707993034`) | Comparator step, exit 255 | Pipeline/evidence-path defects (comparator URL/artifact paths) |
| 2–3 (`49715639341`, `49719820659`) | Comparator step | Missing `landrun` binary (Comparator dep not built); `make\|tee` masked failures |
| 4 (`50230726002`) | landrun build, exit 101 | landrun is a **Go** project; our make→cargo fallback never existed for it (pipefail correctly surfaced it) |
| 5 (`50292874296`) | Comparator check | Go leg fixed, toolchains built → first `incompatible header` |
| 6 (`50320214933`) | Comparator check | Pinned Comparator/lean4export to v4.34.0 tags → **identical** header failure (reader still v4.34.0-built) |

What never failed: the Lean build itself (all runs), the axiom audit
(`[propext, Classical.choice, Quot.sound]`, no `sorryAx`, both theorems).

## The patch (2 hunks, +26 lines)

1. **Toolchain override for lean4export only:** before `lake build`, write
   `leanprover/lean4:v4.34.1` into the lean4export clone's `lean-toolchain`,
   record it in evidence (`lean4export-toolchain.txt`) and log the resolved
   `lean --version`. Same v4.34.0 source (`076e8e57…`), same everything else.
2. **Preflight step** (new, before Comparator check): run the freshly built
   `lean4export` on `OAI.NumberTheory.Beal.GCD` for `beal_conjecture` under
   the project env; require exit 0, non-empty ndjson containing the target,
   sha256 recorded. Any residual header mismatch now fails in ~2 min at the
   export step instead of ~35 min into the full Comparator run.

Deliberately unchanged: Beal build, axiom audit, Comparator@v4.34.0 build,
landrun Go leg, Comparator invocation/env, evidence upload (`if: always()`).

## Predictions + falsifiers (pre-registered)

- **P1 (main):** preflight export exits 0 → header mismatch is closed by
  exact-match exporter. Comparator then proceeds to export-compare +
  kernel replay (the stage Sutherland needed ~48 min for; our GH runner
  budget is 330 min — watch timeout).
- **F1:** if preflight *still* fails with `incompatible header` despite
  v4.34.1-built lean4export, the toolchain-override didn't take effect
  (elan resolution) — evidence logs will show which Lean built it.
- **F2:** if export succeeds but Comparator's builtin kernel rejects the
  solution export, next suspect is export-format drift between
  v4.34.0-source-exporter-on-4.34.1 and Comparator v4.34.0's parser —
  fallback is Sutherland's split (standalone kernels on ndjson) or
  building Comparator itself with v4.34.1 (Recipe A).
- **Not claimed:** a green Comparator verdict until a run actually prints
  it. Criteria unchanged from the frozen protocol.

## On approval (Kurtis GO required)

```bash
git -C ~/beal-diag/sharpedge-lean-replay add .github/workflows/lean-replay-beal.yml RUN7_DIAGNOSIS_AND_PATCH_NOTES.md
git -C ~/beal-diag/sharpedge-lean-replay commit -m "Run-7: build lean4export with Lean v4.34.1 + header preflight (runs 5-6 incompatible-header)"
git -C ~/beal-diag/sharpedge-lean-replay push origin correction/landrun-pipefail
gh workflow run lean-replay-beal --repo kvandre12-commits/sharpedge-lean-replay --ref correction/landrun-pipefail
```

Then: file run-7 verdict either way (evidence uploads unconditionally);
if green, update the Sutherland letter (03) with the verdict *before*
sending; if red, the preflight log localizes the next layer.
