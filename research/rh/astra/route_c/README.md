# Astra route C — sub-quadratic shell count, zero-side summability

Status: `LOCAL_KERNEL_CHECKED` (not yet hosted exact-head). RH: `NOT_PROVEN`. Authority effect: `NONE`.

`ASTRA_MASTER_PROMPT.md` asks to compare route A (quartic Mellin decay), route B (linear shell
count) and route C (another summable majorant). Route C closes without A or B:

- The pinned provider `nicholasbulka/li-criterion-rh-equivalence-lean@35df682f`,
  `Hadamard.OrderOne.sum_multiplicity_zeros_le_rpow_of_order_le`, holds for every `ε > 0`.
  `ZeroCountingBoundV1` used `ε = 1`. With `ε = 1/2`, the shell multiplicity mass is
  `O((n+1)^(3/2))`.
- Combined with the already proved cubic shell Mellin decay
  (`weil_compact_smooth_has_cubic_shell_mellin_decay_v1`), the shell mass is
  `O((n+1)^(-3/2))`. Since `3/2 > 1`, the series is summable.

Theorems in `ZeroShellSubquadraticSummabilityV1.lean`:

| theorem | content |
|---|---|
| `li_zeta_cumulative_three_halves_multiplicity_bound_v1` | cumulative multiplicity `≤ C r^(3/2)` |
| `riemann_zeta_has_three_halves_shell_multiplicity_bound_v1` | shell mass `≤ A (n+1)^(3/2)`, RH-independent |
| `three_halves_count_and_cubic_decay_imply_summable_shell_mass_v1` | route C synthesis |
| `weil_compact_smooth_zero_side_summable_v1` | `Summable (ZeroHeightShellMassV1 g.1)` for every `WeilCompactSmoothGV1` |
| `weil_compact_smooth_zero_height_limit_exists_v1` | `WeilZeroHeightLimitExistsV1 g.1` |

`#print axioms` for all four main theorems: `[propext, Classical.choice, Quot.sound]`.

## Verification coordinates

- Compiled with `lean --trust=0`, Lean 4.33.1, Mathlib `0df444a3`, provider `35df682f`.
- Imports `ZeroCountingBoundV1` and `MellinDecayEstimateV1`, from frontier
  `proof/rh-zero-counting-bound-v1@c85a58ca`. The oleans come from a CI-built closure whose
  sources are byte-identical to `c85a58ca` apart from the license header.
- Source sha256: `b25d0acc0c944136e5f5b1c1fa5df322152089aabf54fffc978b3ddbe920026f`.

## Effect on `PROOF_OBLIGATIONS.yaml`

This is a proposal; it has not been written to the ledger.

- `QUARTIC_SHELL_MELLIN_DECAY` and `QUADRATIC_COUNT_QUARTIC_DECAY_SYNTHESIS` are no longer
  needed for the compact-smooth class.
- `WEIL_CLASS_SHELL_SUMMABILITY` is closed for `WeilCompactSmoothGV1`.
- Still open:
  - `WEIL_CRITERION_BRIDGE` (positivity / `FinalSignResidualV1`);
  - `RH_EQUIVALENCE`;
  - `RH`.
- `AUTOCORRELATION_COMPACT_SMOOTH_BRIDGE` and `EXPLICIT_FORMULA_THEOREM`: see the join below.

## Join with the V10 explicit formulas (`AstraRouteCExplicitFormulaJoinV1.lean`)

The fork job (run 37099975406, job 111137438792, head `4153c57a`) compiled
`WeilExplicitFormulaV10` and `WeilAutocorrelationExplicitFormulaV10` from source. This module
imports both, plus route C, and checks the join with `lean --trust=0`:

| theorem | content |
|---|---|
| `weil_compact_smooth_explicit_formula_hasSum_v1` | `HasSum` of the zero series to `M(0)+M(1)-RHS` |
| `weil_compact_smooth_explicit_formula_height_limit_v1` | symmetric height limit equals that value |
| `autocorrelation_explicit_formula_hasSum_v1` | moment-zero autocorrelation: `HasSum` to `-RHS` |
| `autocorrelation_explicit_formula_height_limit_v1` | same as a height limit |

Each one has `#print axioms` = `[propext, Classical.choice, Quot.sound]`.
Source sha256: `200726e5044461a448eee1c9cb8ce12838df79157f02b51a641959e38cb06b7e`.

The tree already contains a proof of zero-series summability:
`ZeroCountingMellinSummabilityV1.weil_compact_smooth_zero_summable_v1`, via the provider's
inverse-square summability. V10 uses it. Route C is therefore an independent second proof, not
the only one. The join only states the explicit formula as `HasSum`, so the `tsum` is not a
junk value. Compact-smoothness of the autocorrelation comes from
`WeilAutocorrelationCompactSmoothV1`.

Still open: positivity of the zero quadratic (`FinalSignResidualV1`), the Weil criterion, and RH.

## Conditional direction: RH → FinalSignResidualV1 (`RHImpliesFinalSignResidualV1.lean`)

- `autocorrelation_zero_summand_re_nonneg_of_rh_v1`: under `RiemannHypothesis`, `1 - conj ρ = ρ`. By
  `weil_autocorrelation_mellin_factorization_v11` each summand then equals `mult(ρ)·normSq(M g(ρ)) ≥ 0`.
- `final_sign_residual_of_riemannHypothesis_v1 : RiemannHypothesis → FinalSignResidualV1`. The proof
  takes the `HasSum` from the join, sums the nonnegative real parts and concludes `Re RHS ≤ 0`.

Both were compiled with `lean --trust=0` and use axioms `[propext, Classical.choice, Quot.sound]`. sha256 `bf2ee3a43dcb89c7b4cc94510b0f2a87e3f472a82a6ac53862cba9d52a1185f0`.

This is only the easy direction of Weil's criterion. An unconditional `FinalSignResidualV1` is
still open. It is at least as strong as the positivity Weil's criterion needs, and the converse
(`FinalSignResidualV1 → RH`) is not yet in this tree.
