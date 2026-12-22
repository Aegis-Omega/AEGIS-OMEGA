# Weil criterion converse: `FinalSignResidualV1 → RiemannHypothesis`

Status: `LOCAL_KERNEL_CHECKED` (lean `--trust=0`; not yet a hosted exact-head job).
RH: `NOT_PROVEN`. Authority effect: `NONE`.

This directory supplies the converse of `RHImpliesFinalSignResidualV1` (in `../route_c/`).
Together they give

```lean
theorem final_sign_residual_iff_riemannHypothesis_v1 :
    AEGIS.RHFinalClosureV1.FinalSignResidualV1 ↔ RiemannHypothesis
```

- `RiemannHypothesis` is Mathlib's own definition.
- `#print axioms` gives `[propext, Classical.choice, Quot.sound]`.
- This is an **equivalence**, not a proof of RH. Unconditional `FinalSignResidualV1`, the
  arithmetic sign inequality, is still open.

## Proof (`RHOfFinalSignResidualV1.lean`, new)

1. **Off-line zero.** Assume RH fails. The functional equation (`riemannZeta_one_sub`) then
   gives a nontrivial zero with `Re > 1/2`. Take `ρ₀`, the zero at that height with the largest
   real part; it exists because the zeros in a compact set are finite. Its centered exponent is
   `λ₀ = ρ₀ - 1/2`, with `0 < Re λ₀ < 1/2`.
2. **Test function.** `exists_moment_zero_seed_two_strip_points_v11` gives a moment-zero `g`
   with `M g(ρ₀) ≠ 0` and `M g(1 - conj ρ₀) ≠ 0`. The coefficient is
   `a₀ = mult(ρ₀) · M g(ρ₀) · conj M g(1 - conj ρ₀)`, so `a₀ ≠ 0`.
3. **Laplace side.** Under `FinalSignResidualV1`, the Laplace transform `L` of the zero
   translation kernel is holomorphic on `Re w > 0` (`zero_kernel_laplace_analyticOnNhd_v12`).
   On `Re w > 1/2`, `L = Σ aρ/(w-λρ)` (`zero_kernel_laplace_eq_resolvent_v12`).
4. **Isolating the pole.** The other centered zeros keep a uniform distance from the segment
   `[λ₀, λ₀+2]`: finitely many zeros lie near it, and the zero with the largest real part
   excludes the rest. So `H = Σ_{ρ≠ρ₀} aρ/(w-λρ)` is holomorphic on a neighborhood `U` of the
   segment (`differentiableOn_tsum_of_summable_norm`), and the resolvent equals
   `a₀/(w-λ₀) + H`.
5. **Identity theorem.** Let `W` be a convex strip to the right of `λ₀`. On `W`,
   `L = a₀/(w-λ₀) + H`.
6. **Contradiction.** As `x → 0⁺`, `x·L(λ₀+x) → 0`, but `x·(a₀/x + H(λ₀+x)) → a₀`. So
   `a₀ = 0`, a contradiction.

## Origin of the inputs

- **Unchanged from `Aegis-Omega/AEGIS-OMEGA@589adf04`** (`sovereign-omega-v2/formal/bridges/lean`,
  historical #606): `RHZeroKernelBoundV11`, `WeilMomentAnnihilatorV1`.
- **Ported to Lean 4.33.1 / Mathlib `0df444a3`:** `WeilZeroTranslationV11`, `WeilZeroTwoPointV11`,
  `WeilZeroKernelHermitianV11`, `RHZeroKernelLaplaceV12`, `RHZeroKernelLaplaceAnalyticV12`,
  `WeilStrictStripSeedV11`. Diffs are in `patches/`.
  - The port changes proofs only.
  - It adds a `Countable` instance for the zero index.
  - It fixes one statement typo: in `RHZeroKernelLaplaceV12`, the integrand was missing its
    variable `t`.
- **Other dependencies:** fin78 closure oleans (sources equal to
  `proof/rh-zero-counting-bound-v1@c85a58ca` apart from license headers), and the Li provider
  `35df682f`.

## Verification

- Clean rebuild of all 13 modules into an empty obj directory: `DONE 13 FAIL 0`.
- No `sorryAx`.
- Hashes are in `SHA256SUMS`.

Classification: `lean_kernel` (local) for the equivalence only.

## Hosted exact-head replay

`.github/workflows/rh-weil-converse-exact-head.yml` compiles the full 83-module import
closure from source with `lean --trust=0` (Lean 4.33.1, Mathlib `0df444a3`, Li provider
`35df682f` rebound as in the fork replay): `route_c/` (3), this directory (10) and
`deps/` (70). `deps/` holds the closure sources taken verbatim from the formal-conjectures
release `l138-close-run-49978710522-final` (`close.tar.gz`, sha256
`8d31d3db27b193bc66332e240044d0a2f640e921cea6a2afb645ed52b831da5e`); hashes in
`DEPS.sha256`. The job fails on any build error, any `sorry`, or if either the equivalence
or the converse uses axioms other than `[propext, Classical.choice, Quot.sound]`.
This replays the equivalence `FinalSignResidualV1 ↔ RiemannHypothesis`; it does not prove RH.
