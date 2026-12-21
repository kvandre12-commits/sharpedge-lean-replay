# SharpEdge BSD Independent Verification — Protocol & Pre-registration

Frozen 2026-12-20 (local, before any build/Comparator result is observed).
Directors: Kurtis (GO, 2026-12-20). Loyalty to the evidence; failures preserved
with equal prominence. Nothing in this protocol may be tuned after results.

## Objective

Independently verify — or falsify — the claim in OpenAI's December 19, 2026
preprint *On the BSD Conjecture for elliptic curves over Q* and its companion
Lean formalization that the **rank equality** holds: for every elliptic curve
E/Q, alg rank(E(Q)) = ord_{s=1} L(E,s). Three distinct questions, never
conflated:

1. **Kernel acceptance** — does the official Comparator (lean4export export +
   kernel replay) accept the solution against the original challenge?
2. **Statement equivalence** — is the solution's statement definitionally the
   challenge's statement (Comparator's own check), and does that statement
   faithfully represent the classical BSD rank conjecture?
3. **Mathematical peer review** — has any independent expert community
   checked the *mathematics*? (Out of scope for this run; explicitly NOT
   claimed by any outcome here except as "not yet done".)

## Pins (frozen)

| Item | Value |
|---|---|
| Upstream repo | `openai/math` |
| Upstream commit | `25d68c071b4859f800ddbe07a3d51f37830104d2` (main HEAD 2026-12-20T01:19:35Z, PR #10 "Add December 19 mathematics manuscripts and Lean formalizations") |
| Lean toolchain | `leanprover/lean4:v4.34.1` (upstream `lean/lean-toolchain` @ pin) |
| Mathlib rev | `d13f23b723b8a846827a245b89c10fc7d3f11612` (upstream `lean/lake-manifest.json` @ pin; manifest byte-identical to Beal Run-7 manifest, sha256 `b0848e36…`) |
| Challenge | `lean/ComparatorChallenges/BSD.lean` sha256 `425a08ac…`, `BSD.json` sha256 `33ee4265…` |
| Solution entry | `lean/OAI/NumberTheory/BSD/WeakBSD.lean` sha256 `5811142e…` → `OAI.NumberTheory.BSD.RADCOM.main` (+ RankCircuits/modularity bridges) |
| Paper | SHA-256 `3f159abc…` (896 pp., author field "OpenAI", pdfTeX) |
| Comparator | `leanprover/comparator` tag `v4.34.0` rev `d03acab1…` (Run-7 pin, reused) |
| lean4export | `leanprover/lean4export` tag `v4.34.0` rev `076e8e57…` **source built with Lean v4.34.1** (Run-7 correction, reused verbatim) |
| landrun | `Zouuup/landrun` @ `573aa723…`, Go 1.26.0 build (Run-7 leg, reused verbatim) |
| Mirror | `kvandre12-commits/sharpedge-lean-replay` branch `bsd/verification-2026-12-20` (from `correction/landrun-pipefail` @ `2c564b2`) |

## Reuse contract (Beal Run 7)

Run-7 workflow adapted with *only* BSD substitutions: commit pin, build target
(`OAI.NumberTheory.BSD.WeakBSD`), axiom-audit declaration
(`WeierstrassCurve.Affine.Rat.weakBSD`), preflight module/declaration,
`ComparatorChallenges/BSD.json`, artifact names, 355-min timeout (BSD subtree
11,816 files / 81.8 MB vs Beal 655 files), plus additive evidence records
(static sorry scan, frozen-source hashes, runner resources). **Unchanged:**
toolchain installs, Comparator/landrun/lean4export builds (incl. the
v4.34.1-built lean4export override), preflight logic, Comparator
invocation/env, `if: always()` evidence upload. Beal workflow file untouched.
No upstream statement or proof file is modified in any way.

## Pre-registered predictions & falsifiers

- **P1 (build):** `lake build OAI.NumberTheory.BSD.WeakBSD` exits 0 under the
  pinned toolchain/deps. Falsifier: any elaboration/kernel error → build
  verdict FAIL, logs preserved, no Comparator claim.
- **P2 (axioms):** `#print axioms WeierstrassCurve.Affine.Rat.weakBSD` reports
  exactly `[propext, Classical.choice, Quot.sound]`, no `sorryAx`.
  Falsifier: extra axiom or `sorryAx` present.
- **P3 (preflight):** lean4export (v4.34.1-built) exports `weakBSD` from the
  fresh oleans, exit 0. Falsifier: `incompatible header` or missing target →
  infrastructure mismatch, localized in minutes.
- **P4 (Comparator):** `lake env comparator ComparatorChallenges/BSD.json`
  prints "Your solution is okay!", exit 0. Falsifiers: export-compare
  mismatch (statement inequivalence), kernel rejection, timeout.
- **Tier rule:** "kernel-accepted" requires P1+P2+P3+P4 green in one run.
  Anything less is reported at the tier actually reached
  (statement-audited / build-compiles / axiom-clean / kernel-accepted).
  A green Comparator says nothing by itself about statement faithfulness
  (Section 6 of the eventual report) or peer review.

## Evidence contract

Every step's full log, exit code, and timing preserved (`if: always()`
upload, artifact `bsd-verification-evidence`); upstream tarball hash, frozen
source hashes, manifest pre/post-update hashes, tool revs/toolchains,
runner CPU/RAM/disk, build seconds, export size/hash. Failures published
with the same prominence as successes. Verification package published
locally (+ Download copy) only after the evidence supports its conclusions;
no external send without Kurtis GO.

## Known risks (declared in advance)

GH Actions 360-min job ceiling vs an 11,816-file subtree (precompileModules
on RADCOM.Chase may help or dominate); memory pressure on the sandboxed
export/kernel replay of a very large dependency closure; the RADCOM
lakefile elaborator options (`backward.isDefEq.respectTransparency=false`
etc.) are upstream-declared build settings we preserve verbatim and flag in
the report — they affect elaboration caching, not kernel soundness, but a
faithful audit records them.
