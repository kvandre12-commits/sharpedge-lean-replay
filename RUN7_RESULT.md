# Run 7 result: successful pinned Beal replay

## Verdict

GitHub Actions run
[`50582966985`](https://github.com/kvandre12-commits/sharpedge-lean-replay/actions/runs/50582966985)
completed successfully on 2026-12-20 from workflow commit
`2c564b293464f4a82b0f9bb3a8b4b4f7e4e4ecdf`.

The decisive Comparator output was:

```text
Running Lean default kernel on solution.
Lean default kernel accepts the solution
Your solution is okay!
COMPARATOR_EXIT=0
```

## Frozen identities

- Upstream: `openai/math@d8a83e95f2784780115951f4e26343f0de305676`
- Lean: `v4.34.1`, commit `5045d0056413266e57c625dcd7c365b10e377c52`
- Mathlib: `d13f23b723b8a846827a245b89c10fc7d3f11612`
- Comparator: `d03acab1…`, tag `v4.34.0`
- `lean4export`: `076e8e57…`, built with Lean 4.34.1
- `landrun`: `573aa723…`, built with Go 1.26.0
- Challenge: `ComparatorChallenges/Beal.json`
- Solution module: `OAI.NumberTheory.Beal.GCD`

## Observed gates

1. Pinned upstream snapshot fetched and identified.
2. Beal targets built successfully: 5,240 jobs.
3. Axiom audit for both Beal and the Fermat corollary reported exactly:
   `[propext, Classical.choice, Quot.sound]`.
4. `lean4export` successfully opened Lean 4.34.1-generated `.olean` files in
   a fail-fast preflight.
5. Comparator built the challenge, exported the solution, ran Lean's default
   kernel, accepted the solution, and exited zero.
6. Evidence uploaded unconditionally.

## Evidence

- GitHub artifact: `beal-replay-evidence`, ID `17349629580`
- Artifact size: 32,810 bytes
- Artifact SHA-256:
  `9eb46a23e1b321dd98f48d984cf44992bb8f538b83c1b262aebab34fe73ed238`
- Reviewer packet v2 SHA-256:
  `254ea1616bd377e250d4e0b5c9d5613437aab9785ea52b6a29d236c08ed61eca`
- Reviewer packet manifest: 100/100 listed files verified before release
  preparation.

The reviewer packet preserves the original success and failure artifact ZIPs,
run metadata, upstream files at the pin, historical workflows, and a complete
SHA-256 manifest. It labels prospective hardening as `STAGED-UNTESTED`; that
material did not generate the historical result.

## Failure history and correction

The failed attempts remain visible in GitHub Actions and the corrective Git
history. The reviewer packet packages the original artifact ZIPs for failure
run `50230726002` and successful run `50582966985`; intermediate runs 5–6 are
lab-note history and are not packaged as original evidence.

The important final defect was a reader/writer toolchain mismatch:
`lean4export` built under Lean 4.34.0 could not read `.olean` files produced
by Lean 4.34.1 and failed with `incompatible header`.

Run 7 built the pinned `lean4export` source with Lean 4.34.1 and added a
preflight proving that it could open the generated files before Comparator
ran. Acceptance criteria were not weakened.

## Limitations

- Comparator used Lean's default kernel; `enable_nanoda` was false.
- This replay does not reproduce Sutherland's broader five-kernel verification.
- The 1.32 GB preflight export was not retained; its size, hash, and successful
  exit were recorded.
- The GitHub runner exposed Landlock ABI v8; ABI v9 pathname-socket and ABI v10
  UDP restrictions were not enforced.
- The runner image was `ubuntu-latest`; load-bearing source and tool identities
  were recorded or pinned, but the complete host image was not frozen.
- The packet was assembled by the producing lab and awaits independent review.

## Attribution

The proof artifact belongs to the original OpenAI researchers. Andrew V.
Sutherland independently reported a broader verification at matching pins.
SharpEdge's contribution is the pinned replay, compatibility diagnosis,
evidence preservation, and reproducibility record.
