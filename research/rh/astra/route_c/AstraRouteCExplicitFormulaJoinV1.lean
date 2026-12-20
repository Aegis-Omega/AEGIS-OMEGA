import ZeroShellSubquadraticSummabilityV1
import WeilAutocorrelationExplicitFormulaV10

/-!
AEGIS Ω — Astra route C joined with the V10 explicit formulas.

`WeilExplicitFormulaV10` and `WeilAutocorrelationExplicitFormulaV10` state the
explicit formula with `∑'` over nontrivial zeros. Route C proves that this zero
series is summable for every compact-smooth test function, and the
autocorrelation of a compact-smooth function is again compact-smooth
(`WeilAutocorrelationCompactSmoothV1`). Hence the `∑'` is a genuine sum: the
zero series `HasSum` to the explicit right side, and the symmetric height
limit exists with that value.

Does not prove positivity of the zero quadratic, the Weil criterion, or RH.

ASTRA_ROUTE_C_EXPLICIT_FORMULA_JOIN
FINAL_SIGN_RESIDUAL_OPEN
RH_OPEN
-/

open Complex
open AEGIS.WeilExplicitFormulaV10
open AEGIS.WeilAutocorrelationExplicitFormulaV10

noncomputable section

theorem astra_route_c_zero_summable_v1 (f : WeilCompactSmoothGV1) :
    Summable (WeilZeroIndexSummandV1 f.1) :=
  zero_summable_of_shell_mass_v1 (weil_compact_smooth_zero_side_summable_v1 f)

/-- The explicit formula as an actual `HasSum`, not a junk-valued `tsum`. -/
theorem weil_compact_smooth_explicit_formula_hasSum_v1 (f : WeilCompactSmoothGV1) :
    HasSum (WeilZeroIndexSummandV1 f.1)
      (mellin f.1 0 + mellin f.1 1 - WeilExplicitRightSideV1 f.1) := by
  rw [← weil_compact_smooth_explicit_formula_v1 f]
  exact (astra_route_c_zero_summable_v1 f).hasSum

theorem weil_compact_smooth_explicit_formula_height_limit_v1 (f : WeilCompactSmoothGV1) :
    HasWeilZeroHeightLimitV1 f.1
      (mellin f.1 0 + mellin f.1 1 - WeilExplicitRightSideV1 f.1) :=
  hasSum_implies_height_limit_v1 (weil_compact_smooth_explicit_formula_hasSum_v1 f)

/-- Moment-zero autocorrelation: the zero series converges to minus the
arithmetic right side. -/
theorem autocorrelation_explicit_formula_hasSum_v1
    (g : WeilCompactSmoothGV1) (hm : WeilMomentConditionsV1 g) :
    HasSum (WeilZeroIndexSummandV1 (WeilAutocorrelationV1 g))
      (-(WeilExplicitRightSideV1 (WeilAutocorrelationV1 g))) := by
  have hs : Summable (WeilZeroIndexSummandV1 (WeilAutocorrelationV1 g)) :=
    astra_route_c_zero_summable_v1 (WeilAutocorrelationCompactSmoothV1 g)
  rw [autocorrelation_explicit_formula_v10 g hm, neg_neg]
  exact hs.hasSum

theorem autocorrelation_explicit_formula_height_limit_v1
    (g : WeilCompactSmoothGV1) (hm : WeilMomentConditionsV1 g) :
    HasWeilZeroHeightLimitV1 (WeilAutocorrelationV1 g)
      (-(WeilExplicitRightSideV1 (WeilAutocorrelationV1 g))) :=
  hasSum_implies_height_limit_v1 (autocorrelation_explicit_formula_hasSum_v1 g hm)

#print axioms weil_compact_smooth_explicit_formula_hasSum_v1
#print axioms weil_compact_smooth_explicit_formula_height_limit_v1
#print axioms autocorrelation_explicit_formula_hasSum_v1
#print axioms autocorrelation_explicit_formula_height_limit_v1
