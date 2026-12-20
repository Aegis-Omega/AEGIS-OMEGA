import ZeroCountingBoundV1
import MellinDecayEstimateV1

/-!
AEGIS Ω — Astra route C: sub-quadratic shell count and zero-side summability.

The pinned Jensen/Hadamard provider bounds cumulative multiplicity in centered
norm balls by `C * r ^ (λ + ε)` for every `ε > 0`. With `λ = 1`, `ε = 1/2` the
canonical height-shell multiplicity mass is `O((n + 1) ^ (3/2))`. Paired with
the already machine-checked cubic shell Mellin decay of the compact-smooth
class, the shell mass is `O((n + 1) ^ (-3/2))`, hence summable. Neither the
linear shell count (route B) nor quartic Mellin decay (route A) is needed.

RH-independent. Does not prove the autocorrelation bridge, the explicit
formula, the Weil criterion, or RH.

ASTRA_ROUTE_C_SUBQUADRATIC_SHELL_COUNT
WEIL_COMPACT_SMOOTH_ZERO_SIDE_SUMMABLE
AUTOCORRELATION_COMPACT_SMOOTH_BRIDGE_OPEN
EXPLICIT_FORMULA_OPEN
RH_EQUIVALENCE_OPEN
-/

open Set Filter Topology
open Complex

noncomputable section

/-- Shell multiplicity mass is bounded by `A * (n + 1) ^ (3/2)`. -/
def HasThreeHalvesShellMultiplicityBoundV1 : Prop :=
  ∃ A : ℝ, 0 ≤ A ∧
    ∀ n : ℕ,
      ZeroHeightShellMultiplicityMassV1 n ≤
        A * (((n : ℝ) + 1) ^ (3 / 2 : ℝ))

/-- Cumulative multiplicity of nontrivial zeta zeros in centered norm balls
is `O(r ^ (3/2))` for all sufficiently large radii (provider with `ε = 1/2`). -/
theorem li_zeta_cumulative_three_halves_multiplicity_bound_v1 :
    ∃ R0 C : ℝ, 0 ≤ C ∧
      ∀ r : ℝ, R0 ≤ r →
        (∑ᶠ rho : LiCriterion.NontrivialZero,
          if ‖rho.1‖ ≤ r then
            (analyticOrderNatAt riemannZeta rho.1 : ℝ)
          else 0) ≤ C * r ^ (3 / 2 : ℝ) := by
  let Z : Hadamard.ZeroSet LiCriterion.riemannXi := LiCriterion.xiZeroSet
  letI : Countable Z.Zero := by
    dsimp [Z, LiCriterion.xiZeroSet]
    infer_instance
  have hzeros :
      ∀ s : ℂ, LiCriterion.riemannXi s = 0 ↔
        ∃ rho : Z.Zero, s = Z.z rho := by
    intro s
    simpa [Z, LiCriterion.xiZeroSet] using
      (LiCriterion.xi_zeros_are_nontrivial_zeros (s := s))
  have hinj : Function.Injective Z.z := by
    intro rho sigma h
    exact Subtype.ext h
  have hne : ∀ rho : Z.Zero, Z.z rho ≠ 0 := by
    intro rho
    simpa [Z, LiCriterion.xiZeroSet] using rho.ne_zero
  obtain ⟨R0, C, hC, hbound⟩ :=
    Hadamard.OrderOne.sum_multiplicity_zeros_le_rpow_of_order_le
      (f := LiCriterion.riemannXi)
      LiCriterion.xi_entire
      LiCriterion.XiGrowth.riemannXi_hasFiniteOrder
      (lam := (1 : ℝ))
      LiCriterion.XiGrowth.riemannXi_order_le_one
      (by norm_num)
      Z hzeros hinj hne
      (1 / 2 : ℝ) (by norm_num)
  refine ⟨R0, C, hC, ?_⟩
  intro r hr
  have hb := hbound r hr
  dsimp [Z, LiCriterion.xiZeroSet] at hb
  have hmult :
      (∑ᶠ rho : LiCriterion.NontrivialZero,
        if ‖rho.1‖ ≤ r then
          (analyticOrderNatAt riemannZeta rho.1 : ℝ)
        else 0) =
      (∑ᶠ rho : LiCriterion.NontrivialZero,
        if ‖rho.1‖ ≤ r then
          (analyticOrderNatAt LiCriterion.riemannXi rho.1 : ℝ)
        else 0) := by
    apply finsum_congr
    intro rho
    split_ifs <;> simp [li_xi_zeta_multiplicity_eq_v1]
  rw [hmult]
  calc
    (∑ᶠ rho : LiCriterion.NontrivialZero,
      if ‖rho.1‖ ≤ r then
        (analyticOrderNatAt LiCriterion.riemannXi rho.1 : ℝ)
      else 0) ≤ C * r ^ ((1 : ℝ) + 1 / 2) := hb
    _ = C * r ^ (3 / 2 : ℝ) := by norm_num

/-- Canonical injection from one AEGIS height shell into the provider's
nontrivial-zero carrier (same map as in `ZeroCountingBoundV1`, which keeps it
private). -/
private def shell_to_li_nontrivial_zero_c_v1 (n : ℕ) :
    ZeroHeightShellSetV1 n ↪ LiCriterion.NontrivialZero where
  toFun rho := by
    have hstrip :=
      riemann_zeta_nontrivial_zero_critical_strip_v1 rho.1.2.1 rho.1.2.2
    exact ⟨rho.1.1, rho.1.2.1, hstrip.1, hstrip.2⟩
  inj' := by
    intro a b hab
    apply Subtype.ext
    apply Subtype.ext
    exact congrArg (fun rho : LiCriterion.NontrivialZero => rho.1) hab

private theorem shell_norm_le_succ_c_v1
    (n : ℕ) (rho : ZeroHeightShellSetV1 n) :
    ‖rho.1.1‖ ≤ (n : ℝ) + 1 := by
  have hstrip :=
    riemann_zeta_nontrivial_zero_critical_strip_v1 rho.1.2.1 rho.1.2.2
  have hre_nonneg : 0 ≤ rho.1.1.re := hstrip.1.le
  have hre_le : rho.1.1.re ≤ 1 := hstrip.2.le
  have hshell : ZeroHeightShellIndexV1 rho.1 = n := rho.2
  have hceil : |rho.1.1.im| ≤ (Nat.ceil |rho.1.1.im| : ℝ) :=
    Nat.le_ceil |rho.1.1.im|
  have him_le : |rho.1.1.im| ≤ (n : ℝ) := by
    rw [show Nat.ceil |rho.1.1.im| = n by
      simpa [ZeroHeightShellIndexV1] using hshell] at hceil
    exact hceil
  calc
    ‖rho.1.1‖ ≤ |rho.1.1.re| + |rho.1.1.im| :=
      Complex.norm_le_abs_re_add_abs_im rho.1.1
    _ = rho.1.1.re + |rho.1.1.im| := by
      rw [abs_of_nonneg hre_nonneg]
    _ ≤ 1 + (n : ℝ) := add_le_add hre_le him_le
    _ = (n : ℝ) + 1 := by ring

private theorem li_norm_ball_finite_c_v1 (r : ℝ) :
    {rho : LiCriterion.NontrivialZero | ‖rho.1‖ ≤ r}.Finite := by
  rw [← Set.finite_coe_iff]
  let K : Set ℂ := Metric.closedBall (0 : ℂ) |r| ∩ riemannZetaZeros
  have hK : K.Finite :=
    IsCompact.inter_riemannZetaZeros_finite
      (isCompact_closedBall (0 : ℂ) |r|)
  letI : Fintype K := hK.fintype
  let embed : {rho : LiCriterion.NontrivialZero // ‖rho.1‖ ≤ r} → K := fun rho =>
    ⟨rho.1.1, by
      constructor
      · simp only [Metric.mem_closedBall, dist_zero_right]
        exact rho.2.trans (le_abs_self r)
      · exact mem_riemannZetaZeros.mpr rho.1.2.1⟩
  exact Finite.of_injective embed (by
    intro a b hab
    apply Subtype.ext
    apply Subtype.ext
    exact congrArg (fun z : K => z.1) hab)

private theorem shell_multiplicity_mass_le_li_cumulative_c_v1 (n : ℕ) :
    ZeroHeightShellMultiplicityMassV1 n ≤
      ∑ᶠ rho : LiCriterion.NontrivialZero,
        if ‖rho.1‖ ≤ (n : ℝ) + 1 then
          (analyticOrderNatAt riemannZeta rho.1 : ℝ)
        else 0 := by
  letI : Fintype (ZeroHeightShellSetV1 n) :=
    (zero_height_shell_finite_v1 n).fintype
  let e := shell_to_li_nontrivial_zero_c_v1 n
  let f : ZeroHeightShellSetV1 n → ℝ := fun rho =>
    (analyticOrderNatAt riemannZeta rho.1.1 : ℝ)
  let g : LiCriterion.NontrivialZero → ℝ := fun rho =>
    if ‖rho.1‖ ≤ (n : ℝ) + 1 then
      (analyticOrderNatAt riemannZeta rho.1 : ℝ)
    else 0
  have hgfinite : (Function.support g).Finite := by
    apply (li_norm_ball_finite_c_v1 ((n : ℝ) + 1)).subset
    intro rho hrho
    by_cases hle : ‖rho.1‖ ≤ (n : ℝ) + 1
    · exact hle
    · exfalso
      exact hrho (by simp [g, hle])
  have hf : Summable f := Summable.of_finite
  have hg : Summable g := summable_of_hasFiniteSupport hgfinite
  have hle : (∑' rho, f rho) ≤ ∑' rho, g rho :=
    hf.tsum_le_tsum_of_inj e e.injective
      (fun rho _ => by
        dsimp [g]
        split_ifs <;> positivity)
      (fun rho => by
        have hnorm := shell_norm_le_succ_c_v1 n rho
        change (analyticOrderNatAt riemannZeta rho.1.1 : ℝ) ≤
          if ‖(e rho).1‖ ≤ (n : ℝ) + 1 then
            (analyticOrderNatAt riemannZeta (e rho).1 : ℝ)
          else 0
        have heval : (e rho).1 = rho.1.1 := by rfl
        have hball : ‖(e rho).1‖ ≤ (n : ℝ) + 1 := by
          simpa [heval] using hnorm
        rw [if_pos hball, heval])
      hg
  rw [tsum_eq_finsum hgfinite] at hle
  simpa [ZeroHeightShellMultiplicityMassV1, f, g] using hle

private theorem zero_height_shell_multiplicity_mass_nonneg_c_v1 (n : ℕ) :
    0 ≤ ZeroHeightShellMultiplicityMassV1 n := by
  unfold ZeroHeightShellMultiplicityMassV1
  exact tsum_nonneg fun _ => by positivity

/-- RH-independent sub-quadratic shell multiplicity bound. -/
theorem riemann_zeta_has_three_halves_shell_multiplicity_bound_v1 :
    HasThreeHalvesShellMultiplicityBoundV1 := by
  obtain ⟨R0, C, hC, hcum⟩ :=
    li_zeta_cumulative_three_halves_multiplicity_bound_v1
  let N : ℕ := Nat.ceil (max R0 1)
  let S : ℝ := (Finset.range N).sum ZeroHeightShellMultiplicityMassV1
  let A : ℝ := max C S
  have hS : 0 ≤ S := by
    dsimp [S]
    exact Finset.sum_nonneg fun k _ =>
      zero_height_shell_multiplicity_mass_nonneg_c_v1 k
  have hA : 0 ≤ A := hC.trans (le_max_left C S)
  have hCA : C ≤ A := le_max_left C S
  have hSA : S ≤ A := le_max_right C S
  refine ⟨A, hA, ?_⟩
  intro n
  have hr0 : 0 ≤ (n : ℝ) + 1 := by positivity
  by_cases hn : n < N
  · have hsmall : ZeroHeightShellMultiplicityMassV1 n ≤ S := by
      dsimp [S]
      exact Finset.single_le_sum
        (fun k _ => zero_height_shell_multiplicity_mass_nonneg_c_v1 k)
        (Finset.mem_range.mpr hn)
    have hr1 : 1 ≤ (((n : ℝ) + 1) ^ (3 / 2 : ℝ)) :=
      Real.one_le_rpow (by linarith [(Nat.cast_nonneg n : (0 : ℝ) ≤ n)]) (by norm_num)
    calc
      ZeroHeightShellMultiplicityMassV1 n ≤ S := hsmall
      _ ≤ A := hSA
      _ ≤ A * (((n : ℝ) + 1) ^ (3 / 2 : ℝ)) :=
        le_mul_of_one_le_right hA hr1
  · have hNn : N ≤ n := Nat.le_of_not_gt hn
    have hR0N : R0 ≤ (N : ℝ) := by
      calc
        R0 ≤ max R0 1 := le_max_left R0 1
        _ ≤ (Nat.ceil (max R0 1) : ℝ) := Nat.le_ceil (max R0 1)
        _ = (N : ℝ) := by rfl
    have hNnR : (N : ℝ) ≤ (n : ℝ) := by exact_mod_cast hNn
    have hR0r : R0 ≤ (n : ℝ) + 1 := by linarith
    have hshell := shell_multiplicity_mass_le_li_cumulative_c_v1 n
    have hlarge := hcum ((n : ℝ) + 1) hR0r
    have hr2 : 0 ≤ (((n : ℝ) + 1) ^ (3 / 2 : ℝ)) := Real.rpow_nonneg hr0 _
    calc
      ZeroHeightShellMultiplicityMassV1 n ≤
          ∑ᶠ rho : LiCriterion.NontrivialZero,
            if ‖rho.1‖ ≤ (n : ℝ) + 1 then
              (analyticOrderNatAt riemannZeta rho.1 : ℝ)
            else 0 := hshell
      _ ≤ C * (((n : ℝ) + 1) ^ (3 / 2 : ℝ)) := hlarge
      _ ≤ A * (((n : ℝ) + 1) ^ (3 / 2 : ℝ)) :=
        mul_le_mul_of_nonneg_right hCA hr2

/-- `(n + 1) ^ (3/2)` count with cubic Mellin decay gives shell mass at most
`A * B * ((n + 1) ^ (3/2))⁻¹`. -/
theorem three_halves_count_and_cubic_decay_shell_mass_bound_v1
    {f : ℝ → ℂ}
    (hcount : HasThreeHalvesShellMultiplicityBoundV1)
    (hdecay : HasCubicShellMellinDecayV1 f) :
    ∃ K : ℝ, 0 ≤ K ∧ ∀ n : ℕ,
      ZeroHeightShellMassV1 f n ≤ K * ((((n : ℝ) + 1) ^ (3 / 2 : ℝ))⁻¹) := by
  classical
  rcases hcount with ⟨A, hA, hcount_bound⟩
  rcases hdecay with ⟨B, hB, hdecay_bound⟩
  refine ⟨A * B, mul_nonneg hA hB, ?_⟩
  intro n
  letI : Fintype (ZeroHeightShellSetV1 n) :=
    (zero_height_shell_finite_v1 n).fintype
  let t : ℝ := ((n + 1 : ℕ) : ℝ)
  have ht : 0 < t := by dsimp [t]; positivity
  have htn : t = (n : ℝ) + 1 := by dsimp [t]; push_cast; ring
  have hfactor : 0 ≤ B / t ^ 3 := div_nonneg hB (by positivity)
  have hcount_n :
      (∑ rho : ZeroHeightShellSetV1 n,
        (analyticOrderNatAt riemannZeta rho.1.1 : ℝ)) ≤
      A * t ^ (3 / 2 : ℝ) := by
    rw [htn]
    simpa [ZeroHeightShellMultiplicityMassV1, tsum_fintype] using hcount_bound n
  have hterm :
      ∀ rho : ZeroHeightShellSetV1 n,
        ‖WeilZeroIndexSummandV1 f rho.1‖ ≤
          (analyticOrderNatAt riemannZeta rho.1.1 : ℝ) * (B / t ^ 3) := by
    intro rho
    have hm : 0 ≤ (analyticOrderNatAt riemannZeta rho.1.1 : ℝ) := by positivity
    have hmul := mul_le_mul_of_nonneg_left (hdecay_bound n rho) hm
    simpa [WeilZeroIndexSummandV1, norm_mul, t] using hmul
  have hp : 0 < t ^ (3 / 2 : ℝ) := Real.rpow_pos_of_pos ht _
  have hcube : t ^ 3 = t ^ (3 / 2 : ℝ) * t ^ (3 / 2 : ℝ) := by
    rw [← Real.rpow_add ht, show (3 / 2 : ℝ) + 3 / 2 = ((3 : ℕ) : ℝ) by norm_num,
      Real.rpow_natCast]
  calc
    ZeroHeightShellMassV1 f n =
        ∑ rho : ZeroHeightShellSetV1 n, ‖WeilZeroIndexSummandV1 f rho.1‖ := by
      simp [ZeroHeightShellMassV1, tsum_fintype]
    _ ≤ ∑ rho : ZeroHeightShellSetV1 n,
          (analyticOrderNatAt riemannZeta rho.1.1 : ℝ) * (B / t ^ 3) :=
      Finset.sum_le_sum fun rho _ => hterm rho
    _ = (∑ rho : ZeroHeightShellSetV1 n,
          (analyticOrderNatAt riemannZeta rho.1.1 : ℝ)) * (B / t ^ 3) := by
      simpa only [Finset.sum_mul]
    _ ≤ (A * t ^ (3 / 2 : ℝ)) * (B / t ^ 3) :=
      mul_le_mul_of_nonneg_right hcount_n hfactor
    _ = (A * B) * ((t ^ (3 / 2 : ℝ))⁻¹) := by
      rw [hcube]; field_simp
    _ = (A * B) * ((((n : ℝ) + 1) ^ (3 / 2 : ℝ))⁻¹) := by rw [htn]

/-- Route C synthesis: sub-quadratic count plus cubic shell decay makes the
zero-side shell mass summable. -/
theorem three_halves_count_and_cubic_decay_imply_summable_shell_mass_v1
    {f : ℝ → ℂ}
    (hcount : HasThreeHalvesShellMultiplicityBoundV1)
    (hdecay : HasCubicShellMellinDecayV1 f) :
    Summable (ZeroHeightShellMassV1 f) := by
  obtain ⟨K, hK, hbound⟩ :=
    three_halves_count_and_cubic_decay_shell_mass_bound_v1 hcount hdecay
  have hbase : Summable (fun n : ℕ => (((n : ℝ)) ^ (3 / 2 : ℝ))⁻¹) :=
    Real.summable_nat_rpow_inv.mpr (by norm_num)
  have hshift : Summable (fun n : ℕ => ((((n + 1 : ℕ) : ℝ)) ^ (3 / 2 : ℝ))⁻¹) :=
    (summable_nat_add_iff 1).mpr hbase
  have hmaj : Summable (fun n : ℕ => K * ((((n : ℝ) + 1) ^ (3 / 2 : ℝ))⁻¹)) := by
    refine (hshift.mul_left K).congr fun n => ?_
    push_cast; ring_nf
  refine Summable.of_nonneg_of_le (fun n => ?_) hbound hmaj
  unfold ZeroHeightShellMassV1
  exact tsum_nonneg fun _ => norm_nonneg _

/-- The actual RH-independent route-C instance for the declared compact-smooth
Weil class: the zero-side series is absolutely summable and the symmetric
height limit exists. -/
theorem weil_compact_smooth_zero_side_summable_v1 (g : WeilCompactSmoothGV1) :
    Summable (ZeroHeightShellMassV1 g.1) :=
  three_halves_count_and_cubic_decay_imply_summable_shell_mass_v1
    riemann_zeta_has_three_halves_shell_multiplicity_bound_v1
    (weil_compact_smooth_has_cubic_shell_mellin_decay_v1 g)

theorem weil_compact_smooth_zero_height_limit_exists_v1 (g : WeilCompactSmoothGV1) :
    WeilZeroHeightLimitExistsV1 g.1 :=
  shell_mass_implies_height_limit_exists_v1 (weil_compact_smooth_zero_side_summable_v1 g)

#print axioms riemann_zeta_has_three_halves_shell_multiplicity_bound_v1
#print axioms three_halves_count_and_cubic_decay_imply_summable_shell_mass_v1
#print axioms weil_compact_smooth_zero_side_summable_v1
#print axioms weil_compact_smooth_zero_height_limit_exists_v1
