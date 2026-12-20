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
  - `AUTOCORRELATION_COMPACT_SMOOTH_BRIDGE`, needed to reach the actual Weil autocorrelation object;
  - `EXPLICIT_FORMULA_THEOREM`;
  - `WEIL_CRITERION_BRIDGE`;
  - `RH_EQUIVALENCE`;
  - `RH`.
- Next minimal theorem: transport cubic shell decay (or any decay with exponent `> 5/2`) to
  the actual autocorrelation object.
