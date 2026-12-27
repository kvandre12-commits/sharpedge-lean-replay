# v1.1.0 — successful Comparator replay, with preserved failure history

This release supersedes the **result status** in `v1.0.0` without rewriting
that historical release. Version 1.0.0 correctly recorded an incomplete
Comparator stage at its publication time. Run 7 later closed that stage.

## Result

[Run 50582966985](https://github.com/kvandre12-commits/sharpedge-lean-replay/actions/runs/50582966985)
completed all frozen gates:

- pinned `openai/math` Beal targets built under Lean 4.34.1;
- both audited theorems reported only `propext`, `Classical.choice`, and
  `Quot.sound`;
- the `lean4export` reader/writer compatibility preflight passed;
- Comparator exported `OAI.NumberTheory.Beal.GCD`;
- Lean's default kernel accepted the solution;
- `Your solution is okay!`;
- `COMPARATOR_EXIT=0`.

Workflow commit: `2c564b293464f4a82b0f9bb3a8b4b4f7e4e4ecdf`.

## Release assets

1. Original GitHub Actions evidence artifact ZIP, ID `17349629580`.
2. Superseding external-review packet v2.
3. `SHA256SUMS.txt` covering both assets.

The reviewer packet contains a 100-file internal manifest that was verified
before release preparation. It includes both the successful and a preserved
failed artifact, exact run metadata, pinned upstream files, workflow history,
and explicit limitations.

## Boundaries

This release reports an independent computational reproduction of a pinned
formal artifact. It does not claim proof authorship, mathematical discovery,
peer review, prize adjudication, or five-kernel reproduction. The historical
proof credit remains with the original OpenAI researchers.

Read [`RUN7_RESULT.md`](RUN7_RESULT.md) before citing the result.
