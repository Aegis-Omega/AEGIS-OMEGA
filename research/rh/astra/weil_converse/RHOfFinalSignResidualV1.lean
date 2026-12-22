import RHZeroKernelLaplaceAnalyticV12
import WeilStrictStripSeedV11
import WeilAutocorrelationMellinV11
import Mathlib.Analysis.Complex.LocallyUniformLimit
import Mathlib.NumberTheory.LSeries.ZetaZeros

/-!
AEGIS Ω — the converse direction FinalSignResidualV1 → RiemannHypothesis.

Argument (classical Weil/Laplace pole contradiction):
* off-line zero ⇒ (functional equation) a zero with Re > 1/2; take the one with
  maximal real part at its height, centred exponent λ₀ = ρ₀ - 1/2, 0 < Re λ₀ < 1/2;
* a moment-zero compact-smooth g with nonzero coefficient a₀ at ρ₀ (strip seed);
* under FinalSignResidualV1 the Laplace transform L of the zero kernel is
  holomorphic on Re w > 0, and L = Σ aρ/(w-λρ) on Re w > 1/2;
* the resolvent minus a₀/(w-λ₀) is holomorphic near the segment [λ₀, λ₀+2];
  by the identity theorem L = a₀/(w-λ₀) + H on a thin strip to the right of λ₀;
* x·L(λ₀+x) → 0 but x·(a₀/x + H) → a₀ ≠ 0 as x → 0⁺. Contradiction.
-/

open Set Filter Topology Complex Metric
open scoped ComplexConjugate

set_option autoImplicit false
noncomputable section

namespace AEGIS.RHOfFinalSignResidualV1

open AEGIS.RHFinalClosureV1
open AEGIS.WeilZeroTwoPointV11
open AEGIS.RHZeroKernelLaplaceV12
open AEGIS.RHZeroKernelLaplaceAnalyticV12
open AEGIS.WeilAutocorrelationMellinV11
open AEGIS.WeilStrictStripSeedV11

theorem zeta_analyticOrderNatAt_ne_zero_c_v1
    (rho : RiemannNontrivialZeroIndexV2) :
    analyticOrderNatAt riemannZeta rho.1 ≠ 0 := by
  have hstrip :=
    riemann_zeta_nontrivial_zero_critical_strip_v1 rho.2.1 rho.2.2
  have hr1 : rho.1 ≠ 1 := by
    intro h
    have hre := congrArg Complex.re h
    simp at hre
    linarith [hstrip.2]
  have hAnal : AnalyticAt ℂ riemannZeta rho.1 :=
    analyticOn_riemannZeta rho.1 (by simpa using hr1)
  have hOrderNeZero : analyticOrderAt riemannZeta rho.1 ≠ 0 :=
    (hAnal.analyticOrderAt_ne_zero).2 rho.2.1
  have hPre : IsPreconnected ({(1 : ℂ)}ᶜ : Set ℂ) :=
    (isConnected_compl_singleton_of_one_lt_rank
      (rank_real_complex ▸ Nat.one_lt_ofNat) (1 : ℂ)).isPreconnected
  have h2mem : (2 : ℂ) ∈ ({(1 : ℂ)}ᶜ : Set ℂ) := by simp
  have hrmem : rho.1 ∈ ({(1 : ℂ)}ᶜ : Set ℂ) := by simpa using hr1
  have h2Anal : AnalyticAt ℂ riemannZeta (2 : ℂ) := analyticOn_riemannZeta 2 (by simp)
  have hz2 : riemannZeta (2 : ℂ) ≠ 0 := riemannZeta_ne_zero_of_one_le_re (by norm_num)
  have h2ord0 : analyticOrderAt riemannZeta (2 : ℂ) = 0 :=
    (h2Anal.analyticOrderAt_eq_zero).2 hz2
  have h2finite : analyticOrderAt riemannZeta (2 : ℂ) ≠ ⊤ := by rw [h2ord0]; simp
  have hfinite : analyticOrderAt riemannZeta rho.1 ≠ ⊤ :=
    analyticOn_riemannZeta.analyticOrderAt_ne_top_of_isPreconnected
      hPre h2mem hrmem h2finite
  intro hnat
  apply hOrderNeZero
  rw [← Nat.cast_analyticOrderNatAt hfinite]
  simp [hnat]

/-- A zero off the critical line yields a nontrivial zero with Re > 1/2. -/
theorem exists_zero_re_gt_half_of_not_rh_v1 (hRH : ¬ RiemannHypothesis) :
    ∃ z : ℂ, riemannZeta z = 0 ∧ (¬ ∃ n : ℕ, z = -(2 : ℂ) * (n + 1)) ∧
      (1 / 2 : ℝ) < z.re := by
  unfold RiemannHypothesis at hRH
  push_neg at hRH
  obtain ⟨s, hs, htriv0, hs1, hre⟩ := hRH
  have htriv : ¬ ∃ n : ℕ, s = -(2 : ℂ) * (n + 1) := fun ⟨n, hn⟩ => htriv0 n hn
  have hstrip := riemann_zeta_nontrivial_zero_critical_strip_v1 hs htriv
  rcases lt_or_gt_of_ne hre with hlt | hgt
  · refine ⟨1 - s, ?_, ?_, ?_⟩
    · have hn : ∀ n : ℕ, s ≠ -(n : ℂ) := by
        intro n h
        have := congrArg Complex.re h
        simp at this
        linarith [hstrip.1, (Nat.cast_nonneg n : (0 : ℝ) ≤ n)]
      rw [riemannZeta_one_sub hn hs1, hs, mul_zero]
    · rintro ⟨n, hn⟩
      have := congrArg Complex.re hn
      simp at this
      linarith [hstrip.2, (Nat.cast_nonneg n : (0 : ℝ) ≤ n)]
    · simp
      linarith
  · exact ⟨s, hs, htriv, hgt⟩

/-- Choose the zero of maximal real part at a given height. -/
theorem exists_rightmost_zero_v1 (z : ℂ) (hz : riemannZeta z = 0)
    (hzt : ¬ ∃ n : ℕ, z = -(2 : ℂ) * (n + 1)) (hzre : (1 / 2 : ℝ) < z.re) :
    ∃ rho0 : RiemannNontrivialZeroIndexV2,
      (1 / 2 : ℝ) < rho0.1.re ∧
      ∀ sigma : RiemannNontrivialZeroIndexV2,
        sigma.1.im = rho0.1.im → sigma.1.re ≤ rho0.1.re := by
  let K : Set ℂ := (fun x : ℝ => (x : ℂ) + (z.im : ℂ) * I) '' Icc z.re 1
  have hK : IsCompact K := isCompact_Icc.image (by fun_prop)
  have hF := hK.inter_riemannZetaZeros_finite
  have hzK : z ∈ K ∩ riemannZetaZeros := by
    have hstrip := riemann_zeta_nontrivial_zero_critical_strip_v1 hz hzt
    refine ⟨⟨z.re, ⟨le_rfl, hstrip.2.le⟩, ?_⟩, ?_⟩
    · apply Complex.ext <;> simp
    · exact mem_riemannZetaZeros.mpr hz
  obtain ⟨w, hwF, hwmax⟩ := Set.exists_max_image _ Complex.re hF ⟨z, hzK⟩
  obtain ⟨⟨x, hx, rfl⟩, hwz⟩ := hwF
  have hwz' : riemannZeta ((x : ℂ) + (z.im : ℂ) * I) = 0 := mem_riemannZetaZeros.mp hwz
  have hwre : ((x : ℂ) + (z.im : ℂ) * I).re = x := by simp
  have hwim : ((x : ℂ) + (z.im : ℂ) * I).im = z.im := by simp
  have hwnt : ¬ ∃ n : ℕ, ((x : ℂ) + (z.im : ℂ) * I) = -(2 : ℂ) * (n + 1) := by
    rintro ⟨n, hn⟩
    have := congrArg Complex.re hn
    simp at this
    linarith [hx.1, (Nat.cast_nonneg n : (0 : ℝ) ≤ n)]
  refine ⟨⟨_, hwz', hwnt⟩, ?_, ?_⟩
  · show (1 / 2 : ℝ) < ((x : ℂ) + (z.im : ℂ) * I).re
    rw [hwre]; linarith [hx.1]
  · intro sigma hsig
    show sigma.1.re ≤ ((x : ℂ) + (z.im : ℂ) * I).re
    by_contra hcon
    push_neg at hcon
    have hs := riemann_zeta_nontrivial_zero_critical_strip_v1 sigma.2.1 sigma.2.2
    have hsigK : sigma.1 ∈ K ∩ riemannZetaZeros := by
      refine ⟨⟨sigma.1.re, ⟨?_, hs.2.le⟩, ?_⟩, mem_riemannZetaZeros.mpr sigma.2.1⟩
      · rw [hwre] at hcon; linarith [hx.1]
      · have him : sigma.1.im = z.im := by
          rw [hsig]; exact hwim
        apply Complex.ext <;> simp [him]
    have := hwmax _ hsigK
    linarith

/-- A moment-zero compact-smooth test with nonzero coefficient at a zero. -/
theorem exists_nonzero_coefficient_c_v1 (rho : RiemannNontrivialZeroIndexV2) :
    ∃ g : WeilCompactSmoothGV1, WeilMomentConditionsV1 g ∧
      WeilZeroCoefficientV11 g rho ≠ 0 := by
  have hs := riemann_zeta_nontrivial_zero_critical_strip_v1 rho.2.1 rho.2.2
  obtain ⟨g, hm, h1, h2⟩ :=
    exists_moment_zero_seed_two_strip_points_v11 rho.1 (1 - conj rho.1)
      hs.1 hs.2 (by simp; linarith [hs.2]) (by simp; linarith [hs.1])
  refine ⟨g, hm, ?_⟩
  unfold WeilZeroCoefficientV11 WeilZeroIndexSummandV1
  rw [weil_autocorrelation_mellin_factorization_v11]
  refine mul_ne_zero ?_ (mul_ne_zero h1 ?_)
  · exact_mod_cast zeta_analyticOrderNatAt_ne_zero_c_v1 rho
  · exact (map_ne_zero (starRingEnd ℂ)).mpr h2

/-- Positive minimum of a positive function on a finite set. -/
theorem exists_pos_le_of_finite_v1 {ι : Type*} (s : Set ι) (hs : s.Finite)
    (f : ι → ℝ) (hf : ∀ i ∈ s, 0 < f i) : ∃ ε : ℝ, 0 < ε ∧ ∀ i ∈ s, ε ≤ f i := by
  classical
  by_cases hne : hs.toFinset.Nonempty
  · refine ⟨hs.toFinset.inf' hne f, ?_, ?_⟩
    · rw [Finset.lt_inf'_iff]
      intro i hi
      exact hf i (hs.mem_toFinset.mp hi)
    · intro i hi
      exact Finset.inf'_le _ (hs.mem_toFinset.mpr hi)
  · refine ⟨1, one_pos, ?_⟩
    intro i hi
    exact absurd ⟨i, hs.mem_toFinset.mpr hi⟩ hne

/-- Uniform separation of the other centred zeros from the segment [λ₀, λ₀+2]. -/
theorem exists_segment_separation_v1 (rho0 : RiemannNontrivialZeroIndexV2)
    (hmax : ∀ sigma : RiemannNontrivialZeroIndexV2,
        sigma.1.im = rho0.1.im → sigma.1.re ≤ rho0.1.re) :
    ∃ c : ℝ, 0 < c ∧ ∀ sigma : RiemannNontrivialZeroIndexV2, sigma ≠ rho0 →
      ∀ x ∈ Icc (0 : ℝ) 2,
        2 * c ≤ ‖WeilCenteredZeroExponentV12 sigma -
          (WeilCenteredZeroExponentV12 rho0 + (x : ℂ))‖ := by
  set l0 := WeilCenteredZeroExponentV12 rho0
  let T : Set ℂ := (fun x : ℝ => l0 + (x : ℂ)) '' Icc 0 2
  have hTc : IsCompact T := isCompact_Icc.image (by fun_prop)
  have hTne : T.Nonempty := ⟨l0 + ((0 : ℝ) : ℂ), 0, ⟨le_rfl, by norm_num⟩, rfl⟩
  let A : Set RiemannNontrivialZeroIndexV2 :=
    {sigma | sigma ≠ rho0} ∩
      Subtype.val ⁻¹' (closedBall rho0.1 4 ∩ riemannZetaZeros)
  have hA : A.Finite := by
    apply Set.Finite.subset
      (((isCompact_closedBall rho0.1 4).inter_riemannZetaZeros_finite).preimage
        Subtype.val_injective.injOn)
    exact inter_subset_right
  have hpos : ∀ sigma ∈ A, 0 < infDist (WeilCenteredZeroExponentV12 sigma) T := by
    intro sigma hsig
    rw [← hTc.isClosed.notMem_iff_infDist_pos hTne]
    rintro ⟨x, hx, hxe⟩
    apply hsig.1
    have hval : sigma.1 = rho0.1 + (x : ℂ) := by
      have : WeilCenteredZeroExponentV12 sigma = l0 + (x : ℂ) := hxe.symm
      simp only [l0, WeilCenteredZeroExponentV12] at this
      linear_combination this
    have him : sigma.1.im = rho0.1.im := by rw [hval]; simp
    have hre : sigma.1.re = rho0.1.re + x := by rw [hval]; simp
    have hle := hmax sigma him
    have hx0 : x = 0 := le_antisymm (by linarith) hx.1
    apply Subtype.ext
    rw [hval, hx0]; simp
  obtain ⟨ε, hε, hεle⟩ := exists_pos_le_of_finite_v1 A hA _ hpos
  refine ⟨min (ε / 2) 1, by positivity, ?_⟩
  intro sigma hne x hx
  have hc2 : 2 * min (ε / 2) 1 ≤ ε := by
    have := min_le_left (ε / 2) 1; linarith
  have hc2' : 2 * min (ε / 2) 1 ≤ 2 := by
    have := min_le_right (ε / 2) 1; linarith
  by_cases hin : sigma.1 ∈ closedBall rho0.1 4
  · have hsA : sigma ∈ A := ⟨hne, hin, mem_riemannZetaZeros.mpr sigma.2.1⟩
    have h1 := hεle sigma hsA
    have h2 : infDist (WeilCenteredZeroExponentV12 sigma) T ≤
        dist (WeilCenteredZeroExponentV12 sigma) (l0 + (x : ℂ)) :=
      infDist_le_dist_of_mem ⟨x, hx, rfl⟩
    rw [dist_eq_norm] at h2
    linarith
  · have hfar : 4 < ‖sigma.1 - rho0.1‖ := by
      simpa [mem_closedBall, dist_eq_norm] using hin
    have hdiff : WeilCenteredZeroExponentV12 sigma - (l0 + (x : ℂ)) =
        (sigma.1 - rho0.1) - (x : ℂ) := by
      simp only [l0, WeilCenteredZeroExponentV12]; ring
    rw [hdiff]
    have htri := norm_sub_norm_le (sigma.1 - rho0.1) (x : ℂ)
    have hxn : ‖(x : ℂ)‖ ≤ 2 := by
      rw [Complex.norm_real, Real.norm_eq_abs, abs_of_nonneg hx.1]; exact hx.2
    linarith

/-- **Converse direction.** -/
theorem riemannHypothesis_of_final_sign_residual_v1
    (hF : FinalSignResidualV1) : RiemannHypothesis := by
  classical
  by_contra hRH
  obtain ⟨z, hz, hzt, hzre⟩ := exists_zero_re_gt_half_of_not_rh_v1 hRH
  obtain ⟨rho0, hrho0re, hmax⟩ := exists_rightmost_zero_v1 z hz hzt hzre
  obtain ⟨g, hm, ha0⟩ := exists_nonzero_coefficient_c_v1 rho0
  obtain ⟨c, hc, hsep⟩ := exists_segment_separation_v1 rho0 hmax
  set l0 := WeilCenteredZeroExponentV12 rho0 with hl0
  set a := WeilZeroCoefficientV11 g
  have hl0re : 0 < l0.re := by
    simp only [l0, WeilCenteredZeroExponentV12, Complex.sub_re]; norm_num; linarith
  -- the neighbourhood U of the segment
  let U : Set ℂ := ⋃ x ∈ Icc (0 : ℝ) 2, ball (l0 + (x : ℂ)) c
  have hUo : IsOpen U := isOpen_biUnion (fun _ _ => isOpen_ball)
  have hUsep : ∀ w ∈ U, ∀ sigma : RiemannNontrivialZeroIndexV2, sigma ≠ rho0 →
      c ≤ ‖w - WeilCenteredZeroExponentV12 sigma‖ := by
    intro w hw sigma hne
    obtain ⟨x, hx, hwx⟩ := mem_iUnion₂.mp hw
    have h1 := hsep sigma hne x hx
    have h2 : ‖w - (l0 + (x : ℂ))‖ < c := by simpa [dist_eq_norm] using hwx
    have h3 := norm_sub_le_norm_sub_add_norm_sub
      (WeilCenteredZeroExponentV12 sigma) w (l0 + (x : ℂ))
    rw [norm_sub_rev (WeilCenteredZeroExponentV12 sigma) w] at h3
    linarith
  have hl0U : l0 ∈ U := mem_iUnion₂.mpr ⟨0, ⟨le_rfl, by norm_num⟩, by simpa using hc⟩
  -- the regular part H
  let f : ℂ → RiemannNontrivialZeroIndexV2 → ℂ := fun w sigma =>
    a sigma / (w - WeilCenteredZeroExponentV12 sigma)
  let H : ℂ → ℂ := fun w => ∑' sigma, ite (sigma = rho0) 0 (f w sigma)
  have hu : Summable (fun sigma => ‖a sigma‖ / c) :=
    (zero_coefficient_norm_summable_v12 g).div_const c
  have hbound : ∀ sigma, ∀ w ∈ U, ‖ite (sigma = rho0) 0 (f w sigma)‖ ≤ ‖a sigma‖ / c := by
    intro sigma w hw
    by_cases h : sigma = rho0
    · simp only [h, if_true, norm_zero]; positivity
    · simp only [h, if_false, f, norm_div]
      exact div_le_div_of_nonneg_left (norm_nonneg _) hc (hUsep w hw sigma h)
  have hHdiff : DifferentiableOn ℂ H U := by
    apply differentiableOn_tsum_of_summable_norm hu _ hUo hbound
    intro sigma
    by_cases h : sigma = rho0
    · simp only [h, if_true]; exact differentiableOn_const _
    · simp only [h, if_false, f]
      apply DifferentiableOn.div (differentiableOn_const _)
        (differentiableOn_id.sub_const _)
      intro w hw hzero
      have := hUsep w hw sigma h
      rw [sub_eq_zero.mpr (by simpa [sub_eq_zero] using hzero), norm_zero] at this
      linarith
  have hsplit : ∀ w ∈ U, w ≠ l0 →
      WeilZeroResolventV12 g w = a rho0 / (w - l0) + H w := by
    intro w hw _
    have hs : Summable (Function.update (f w) rho0 0) := by
      refine Summable.of_norm_bounded hu (fun sigma => ?_)
      rw [Function.update_apply]
      exact hbound sigma w hw
    unfold WeilZeroResolventV12
    exact hs.tsum_eq_add_tsum_ite' rho0
  -- the strip W
  let W : Set ℂ := ({w : ℂ | l0.re < w.re} ∩ {w : ℂ | w.re < l0.re + 2}) ∩
    ({w : ℂ | l0.im - c < w.im} ∩ {w : ℂ | w.im < l0.im + c})
  have hWo : IsOpen W :=
    ((isOpen_lt continuous_const Complex.continuous_re).inter
      (isOpen_lt Complex.continuous_re continuous_const)).inter
    ((isOpen_lt continuous_const Complex.continuous_im).inter
      (isOpen_lt Complex.continuous_im continuous_const))
  have hWconv : Convex ℝ W :=
    (Convex.inter (convex_halfSpace_re_gt l0.re) (convex_halfSpace_re_lt (l0.re + 2))).inter
      (Convex.inter (convex_halfSpace_im_gt (l0.im - c)) (convex_halfSpace_im_lt (l0.im + c)))
  have hWU : W ⊆ U := by
    rintro w ⟨⟨h1, h2⟩, ⟨h3, h4⟩⟩
    simp only [mem_setOf_eq] at h1 h2 h3 h4
    refine mem_iUnion₂.mpr ⟨w.re - l0.re, ⟨by linarith, by linarith⟩, ?_⟩
    rw [mem_ball, dist_eq_norm]
    refine lt_of_le_of_lt (Complex.norm_le_abs_re_add_abs_im _) ?_
    have hr : (w - (l0 + ((w.re - l0.re : ℝ) : ℂ))).re = 0 := by simp
    have hi : (w - (l0 + ((w.re - l0.re : ℝ) : ℂ))).im = w.im - l0.im := by simp
    rw [hr, hi, abs_zero, zero_add, abs_sub_lt_iff]
    constructor <;> linarith
  have hWne : ∀ w ∈ W, w ≠ l0 := by
    intro w hw h; rw [h] at hw; exact lt_irrefl l0.re hw.1.1
  have hWpos : W ⊆ ZeroLaplaceRightHalfPlaneV12 := by
    intro w hw; show 0 < w.re; linarith [show l0.re < w.re from hw.1.1]
  have hmemW : ∀ x : ℝ, 0 < x → x < 2 → l0 + (x : ℂ) ∈ W := by
    intro x h0 h2
    refine ⟨⟨?_, ?_⟩, ⟨?_, ?_⟩⟩ <;> simp only [mem_setOf_eq, Complex.add_re,
      Complex.add_im, Complex.ofReal_re, Complex.ofReal_im, add_zero] <;> linarith
  have hL := zero_kernel_laplace_analyticOnNhd_v12 hF g hm
  have hRan : AnalyticOnNhd ℂ (fun w => a rho0 / (w - l0) + H w) W := by
    apply DifferentiableOn.analyticOnNhd _ hWo
    apply DifferentiableOn.add
    · apply DifferentiableOn.div (differentiableOn_const _)
        (differentiableOn_id.sub_const _)
      intro w hw h0; exact hWne w hw (sub_eq_zero.mp h0)
    · exact hHdiff.mono hWU
  -- base point w1 = l0 + 3/2
  have hw1W : l0 + ((3 / 2 : ℝ) : ℂ) ∈ W := hmemW _ (by norm_num) (by norm_num)
  have heq1 : WeilZeroKernelLaplaceV12 g =ᶠ[𝓝 (l0 + ((3 / 2 : ℝ) : ℂ))]
      (fun w => a rho0 / (w - l0) + H w) := by
    have hV : {w : ℂ | (1 / 2 : ℝ) < w.re} ∩ W ∈ 𝓝 (l0 + ((3 / 2 : ℝ) : ℂ)) := by
      apply (IsOpen.inter (isOpen_lt continuous_const Complex.continuous_re) hWo).mem_nhds
      exact ⟨by simp; linarith, hw1W⟩
    filter_upwards [hV] with w hw
    rw [zero_kernel_laplace_eq_resolvent_v12 g w hw.1]
    exact hsplit w (hWU hw.2) (hWne w hw.2)
  have hEq := (hL.mono hWpos).eqOn_of_preconnected_of_eventuallyEq hRan
    hWconv.isPreconnected hw1W heq1
  -- limits along x → 0⁺
  have hxW : ∀ x ∈ Ioo (0 : ℝ) 2, l0 + (x : ℂ) ∈ W := by
    intro x hx; exact hmemW x hx.1 hx.2
  have hev : (fun x : ℝ => (x : ℂ) * WeilZeroKernelLaplaceV12 g (l0 + x)) =ᶠ[𝓝[>] (0 : ℝ)]
      (fun x : ℝ => a rho0 + (x : ℂ) * H (l0 + x)) := by
    filter_upwards [Ioo_mem_nhdsGT (show (0 : ℝ) < 2 by norm_num)] with x hx
    rw [hEq (hxW x hx)]
    have hx0 : (x : ℂ) ≠ 0 := by exact_mod_cast hx.1.ne'
    simp only [add_sub_cancel_left]
    field_simp
  have hLc : ContinuousAt (WeilZeroKernelLaplaceV12 g) l0 :=
    (hL l0 hl0re).continuousAt
  have hHc : ContinuousAt H l0 := (hHdiff.continuousOn).continuousAt (hUo.mem_nhds hl0U)
  have hshift : Tendsto (fun x : ℝ => l0 + (x : ℂ)) (𝓝 0) (𝓝 l0) := by
    have : Continuous (fun x : ℝ => l0 + (x : ℂ)) := by fun_prop
    simpa using this.tendsto 0
  have hof : Tendsto (fun x : ℝ => (x : ℂ)) (𝓝 0) (𝓝 0) := by
    simpa using (Complex.continuous_ofReal.tendsto 0)
  have hlim1 : Tendsto (fun x : ℝ => (x : ℂ) * WeilZeroKernelLaplaceV12 g (l0 + x))
      (𝓝[>] (0 : ℝ)) (𝓝 0) := by
    have := hof.mul (hLc.tendsto.comp hshift)
    simpa using this.mono_left nhdsWithin_le_nhds
  have hlim2 : Tendsto (fun x : ℝ => a rho0 + (x : ℂ) * H (l0 + x))
      (𝓝[>] (0 : ℝ)) (𝓝 (a rho0)) := by
    have := (tendsto_const_nhds (x := a rho0) (f := 𝓝 (0 : ℝ))).add
      (hof.mul (hHc.tendsto.comp hshift))
    simpa using this.mono_left nhdsWithin_le_nhds
  have := tendsto_nhds_unique (hlim1.congr' hev) hlim2
  exact ha0 this.symm

end AEGIS.RHOfFinalSignResidualV1

#print axioms AEGIS.RHOfFinalSignResidualV1.riemannHypothesis_of_final_sign_residual_v1
