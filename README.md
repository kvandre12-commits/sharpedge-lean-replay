# SharpEdge Lean replay

Evidence-preserving replay of the Beal formalization in `openai/math` at
commit `d8a83e95f2784780115951f4e26343f0de305676`, using Lean 4.34.1 and
Mathlib `d13f23b723b8a846827a245b89c10fc7d3f11612`.

## Current result

[Run 50582966985](https://github.com/kvandre12-commits/sharpedge-lean-replay/actions/runs/50582966985)
completed successfully on 2026-12-20:

- the pinned Beal targets compiled;
- the axiom audit reported exactly `propext`, `Classical.choice`, and
  `Quot.sound`, with no reported `sorryAx` dependency;
- `lean4export` passed a Lean 4.34.1 compatibility preflight;
- Comparator exported `OAI.NumberTheory.Beal.GCD`;
- Lean's default kernel accepted the solution;
- Comparator printed `Your solution is okay!` and `COMPARATOR_EXIT=0`.

See [`RUN7_RESULT.md`](RUN7_RESULT.md) for pins, evidence hashes, limitations,
and the preserved failure history.

## Claim boundary

This is an independent computational reproduction of a pinned formal artifact.
It is **not** authorship of the proof, mathematical peer review, prize
adjudication, or a claim that SharpEdge discovered a proof of the Beal
conjecture. Proof credit remains with the original OpenAI researchers.
Andrew V. Sutherland's separate verification used broader kernel diversity;
this replay used Comparator's Lean default-kernel path.

## Releases

- `v1.0.0` preserves the earlier incomplete Comparator stage.
- `v1.1.0` supersedes the result status with the successful Run 7 evidence.
  The earlier release remains unchanged as historical evidence.
