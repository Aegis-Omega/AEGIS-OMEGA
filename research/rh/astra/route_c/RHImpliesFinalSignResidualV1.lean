import AstraRouteCExplicitFormulaJoinV1
import WeilAutocorrelationMellinV11

/-!
AEGIS Ω — the conditional direction RH → FinalSignResidualV1.

Under Mathlib's `RiemannHypothesis` every nontrivial zero satisfies
`1 - conj ρ = ρ`, so the Mellin factorization of the autocorrelation turns each
zero summand into `mult(ρ) · ‖M g(ρ)‖²`, which is real and nonnegative. The
moment-zero explicit formula then gives `Re RHS ≤ 0`.

This is the EASY direction of the Weil criterion. It does not prove
FinalSignResidualV1 unconditionally and does not prove RH.

RH_IMPLIES_FINAL_SIGN_RESIDUAL
FINAL_SIGN_RESIDUAL_OPEN
RH_OPEN
-/

open Complex
open scoped ComplexConjugate
open AEGIS.WeilExplicitFormulaV10
open AEGIS.WeilAutocorrelationExplicitFormulaV10
open AEGIS.WeilAutocorrelationMellinV11

noncomputable section

theorem autocorrelation_zero_summand_re_nonneg_of_rh_v1
    (hRH : RiemannHypothesis) (g : WeilCompactSmoothGV1)
    (rho : RiemannNontrivialZeroIndexV2) :
    0 ≤ (WeilZeroIndexSummandV1 (WeilAutocorrelationV1 g) rho).re := by
  have hs := riemann_zeta_nontrivial_zero_critical_strip_v1 rho.2.1 rho.2.2
  have hne : rho.1 ≠ 1 := by
    intro h; rw [h] at hs; norm_num at hs
  have hre : rho.1.re = 1 / 2 := hRH rho.1 rho.2.1 rho.2.2 hne
  have hfix : 1 - conj rho.1 = rho.1 := by
    apply Complex.ext <;> simp [hre] <;> norm_num
  unfold WeilZeroIndexSummandV1
  rw [weil_autocorrelation_mellin_factorization_v11, hfix, Complex.mul_conj]
  simp only [Complex.mul_re, Complex.natCast_re, Complex.natCast_im,
    Complex.ofReal_re, Complex.ofReal_im, zero_mul, sub_zero]
  exact mul_nonneg (Nat.cast_nonneg _) (Complex.normSq_nonneg _)

theorem final_sign_residual_of_riemannHypothesis_v1
    (hRH : RiemannHypothesis) : AEGIS.RHFinalClosureV1.FinalSignResidualV1 := by
  intro g hm
  have hsum := autocorrelation_explicit_formula_hasSum_v1 g hm
  have hre : HasSum (fun rho => (WeilZeroIndexSummandV1 (WeilAutocorrelationV1 g) rho).re)
      (-(WeilExplicitRightSideV1 (WeilAutocorrelationV1 g))).re :=
    Complex.hasSum_re hsum
  have h0 := hre.nonneg (autocorrelation_zero_summand_re_nonneg_of_rh_v1 hRH g)
  simp only [Complex.neg_re] at h0
  linarith

#print axioms autocorrelation_zero_summand_re_nonneg_of_rh_v1
#print axioms final_sign_residual_of_riemannHypothesis_v1
