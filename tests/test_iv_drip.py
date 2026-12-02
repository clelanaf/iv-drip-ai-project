"""Tests for the IV drip reference implementation (python/iv_drip.py).

Covers: Harkins-Brown factor anchors, water density, tip calibration,
Tate's law monotonicity and temperature dependence, Poiseuille scaling and
the laminar guard, prescription-mode inversion, the drops/min link between
the two models, both validation tables, invalid inputs, and a whole-range
sweep over extremes, regime crossovers, and the smallest and largest sizes
in scope.
"""

import math

import pytest

import iv_drip as m


# --- Harkins-Brown factor ---------------------------------------------------

@pytest.mark.parametrize(
    "x, expected, tol",
    [
        (0.0, 1.0, 1e-12),
        (0.31, 0.7208, 0.02),
        (0.95, 0.604, 0.02),
    ],
)
def test_harkins_brown_anchors(x, expected, tol):
    assert abs(m.harkins_brown_factor(x) - expected) < tol


def test_harkins_brown_shape():
    # The correction factor falls from 1 at x = 0 to a minimum of about
    # 0.60 near x = 0.85, then rises slowly. (The test originally assumed a
    # monotonic fall; the polynomial, the LCP paper's fit, and the Open
    # STEM Lab values all show the minimum near 0.85.)
    values = [m.harkins_brown_factor(x) for x in (0.0, 0.3, 0.6, 0.85)]
    assert values == sorted(values, reverse=True)
    assert abs(m.harkins_brown_factor(0.85) - 0.597) < 0.005
    assert m.harkins_brown_factor(1.2) > m.harkins_brown_factor(0.85)


@pytest.mark.parametrize(
    "x, expected, tol",
    [
        (0.31, 0.7208, 0.02),  # Harkins and Brown (1919) tabulated value
        (1.07, 0.625, 0.02),  # Open STEM Lab: r = 3.5 mm, V = 0.035 mL
    ],
)
def test_harkins_brown_literature_anchors(x, expected, tol):
    assert abs(m.harkins_brown_factor(x) - expected) < tol


def test_harkins_brown_out_of_range():
    with pytest.raises(ValueError):
        m.harkins_brown_factor(1.3)
    with pytest.raises(ValueError):
        m.harkins_brown_factor(-0.1)


# --- Water density and surface tension -------------------------------------

@pytest.mark.parametrize(
    "temp_c, expected",
    [(0.0, 999.84), (20.0, 998.20), (40.0, 992.21)],
)
def test_water_density(temp_c, expected):
    assert abs(m.water_density_kg_m3(temp_c) - expected) < 0.05


def test_water_density_out_of_range():
    with pytest.raises(ValueError):
        m.water_density_kg_m3(50.0)


# --- Tip calibration ---------------------------------------------------------

@pytest.mark.parametrize("factor", [15.0, 20.0, 60.0])
def test_calibration_reproduces_printed_factor(factor):
    radius_m = m.calibrate_tip_radius_m(factor)
    assert abs(m.drops_per_ml("water", 20.0, radius_m) - factor) < 1e-9


def test_calibration_tip_radius_ordering():
    # A microdrip set (60 gtt/mL) has a smaller tip than a macrodrip set.
    assert m.calibrate_tip_radius_m(60.0) < m.calibrate_tip_radius_m(20.0)
    assert m.calibrate_tip_radius_m(20.0) < m.calibrate_tip_radius_m(15.0)


def test_calibration_invalid_factor():
    with pytest.raises(ValueError):
        m.calibrate_tip_radius_m(0.0)


# --- Tate's law ---------------------------------------------------------------

def test_lower_surface_tension_means_smaller_drops():
    radius_m = m.calibrate_tip_radius_m(20.0)
    # Lipid (gamma 39) drops are smaller than water drops (gamma 72.8).
    assert m.drop_volume_m3("lipid", 20.0, radius_m) < m.drop_volume_m3(
        "water", 20.0, radius_m
    )
    assert m.drops_per_ml("lipid", 20.0, radius_m) > m.drops_per_ml(
        "water", 20.0, radius_m
    )


def test_warmer_water_gives_smaller_drops():
    radius_m = m.calibrate_tip_radius_m(20.0)
    assert m.drops_per_ml("water", 40.0, radius_m) > m.drops_per_ml(
        "water", 20.0, radius_m
    )
    assert m.drops_per_ml("water", 20.0, radius_m) > m.drops_per_ml(
        "water", 0.0, radius_m
    )


def test_drops_per_min_scales_with_rate():
    radius_m = m.calibrate_tip_radius_m(20.0)
    assert m.drops_per_min("water", 20.0, radius_m, 200.0) == pytest.approx(
        2.0 * m.drops_per_min("water", 20.0, radius_m, 100.0)
    )


def test_drops_in_15_s_is_quarter_of_drops_per_min():
    radius_m = m.calibrate_tip_radius_m(20.0)
    assert m.drops_in_15_s("water", 20.0, radius_m, 100.0) == pytest.approx(
        m.drops_per_min("water", 20.0, radius_m, 100.0) / 4.0
    )


def test_delivered_fraction_water_is_one():
    radius_m = m.calibrate_tip_radius_m(20.0)
    assert m.delivered_fraction("water", 20.0, radius_m, 20.0) == pytest.approx(1.0)


def test_delivered_fraction_below_one_for_small_drops():
    radius_m = m.calibrate_tip_radius_m(20.0)
    assert m.delivered_fraction("lipid", 20.0, radius_m, 20.0) < 1.0


def test_unknown_liquid():
    radius_m = m.calibrate_tip_radius_m(20.0)
    with pytest.raises(ValueError):
        m.drops_per_ml("coffee", 20.0, radius_m)


# --- Deck validation -----------------------------------------------------------

def test_deck_validation_aqueous_within_tenth():
    for row in m.validate_deck_table():
        if row["liquid"] in ("water", "saline", "d5w", "lactated_ringers"):
            assert abs(row["diff_drops_per_ml"]) < 0.1


def test_deck_validation_all_within_three():
    for row in m.validate_deck_table():
        assert abs(row["diff_drops_per_ml"]) < 3.0


# --- Poiseuille scaling --------------------------------------------------------

def test_resistance_scales_as_one_over_r4():
    assert m.resistance_pa_s_per_m3(1e-3, 32e-3, 0.4e-3) / m.resistance_pa_s_per_m3(
        1e-3, 32e-3, 0.8e-3
    ) == pytest.approx(16.0)


def test_flow_increases_with_height():
    assert m.flow_rate_m3_per_s(20, "saline", 1.0) > m.flow_rate_m3_per_s(
        20, "saline", 0.5
    )


def test_flow_zero_below_venous_pressure():
    # 7 mmHg is about 933 Pa; 0.05 m of saline gives about 490 Pa.
    assert m.flow_rate_m3_per_s(20, "saline", 0.05) == 0.0


def test_flow_falls_as_clamp_closes():
    assert m.flow_rate_m3_per_s(20, "saline", 0.8, 0.0) > m.flow_rate_m3_per_s(
        20, "saline", 0.8, 0.9
    )


def test_clamp_open_adds_negligible_resistance():
    r_open = m.clamp_resistance_pa_s_per_m3(1e-3, 0.0)
    r_cath = m.resistance_pa_s_per_m3(1e-3, 32e-3, 0.4e-3)
    assert r_open < 0.01 * r_cath


def test_clamp_invalid_closure():
    with pytest.raises(ValueError):
        m.clamp_resistance_pa_s_per_m3(1e-3, 1.0)
    with pytest.raises(ValueError):
        m.clamp_resistance_pa_s_per_m3(1e-3, -0.1)


def test_time_to_empty_inf_at_zero_flow():
    assert m.time_to_empty_h(0.0, 1000.0) == float("inf")


# --- Laminar guard ---------------------------------------------------------------

def test_wide_open_20g_is_turbulent():
    flow = m.flow_rate_m3_per_s(20, "saline", 1.0, 0.0)
    assert m.is_turbulent(m.reynolds_number(20, "saline", flow))


def test_smallest_gauge_laminar_wide_open():
    flow = m.flow_rate_m3_per_s(24, "saline", 1.0, 0.0)
    assert not m.is_turbulent(m.reynolds_number(24, "saline", flow))


# --- Prescription mode -----------------------------------------------------------

def test_prescription_hits_ordered_rate():
    for gauge in (14, 18, 20, 24):
        closure, status = m.prescription_closure(gauge, "saline", 0.8, 100.0)
        assert status == "ok"
        assert 0.0 <= closure < 1.0
        assert m.flow_rate_ml_per_h(gauge, "saline", 0.8, closure) == pytest.approx(
            100.0, rel=1e-6
        )


def test_prescription_exceeds_wide_open():
    # 14G wide open at 0.8 m delivers far above 500 mL/h, so a 5000 mL/h
    # order is infeasible.
    closure, status = m.prescription_closure(20, "saline", 0.3, 5000.0)
    assert status == "exceeds wide-open flow"
    assert closure == 0.0


def test_prescription_closure_grows_with_smaller_target():
    c_low, _ = m.prescription_closure(20, "saline", 0.8, 50.0)
    c_high, _ = m.prescription_closure(20, "saline", 0.8, 200.0)
    assert c_low > c_high


# --- Link between the two models ---------------------------------------------------

def test_drops_per_min_link():
    radius_m = m.calibrate_tip_radius_m(20.0)
    flow = m.flow_rate_m3_per_s(20, "saline", 0.8, 0.0)
    linked = m.drops_per_min_from_flow(flow, "saline", 20.0, radius_m)
    direct = flow * 60.0e6 * m.drops_per_ml("saline", 20.0, radius_m)
    assert linked == pytest.approx(direct)


# --- Manufacturer validation -------------------------------------------------------

def test_manufacturer_ratios_between_one_and_three():
    for row in m.validate_manufacturer_table():
        assert 1.0 < row["ratio_to_manufacturer"] < 3.0


def test_manufacturer_turbulent_except_24g():
    for row in m.validate_manufacturer_table():
        if row["gauge"] == 24:
            assert not row["turbulent"]
        else:
            assert row["turbulent"]


# --- Viscosity override -----------------------------------------------------------

def test_viscosity_override_defaults_unchanged():
    # None means the fluid's tabulated viscosity: saline 1.0, blood 3.5.
    assert m.flow_rate_m3_per_s(20, "saline", 0.8, 0.0) == pytest.approx(
        m.flow_rate_m3_per_s(20, "saline", 0.8, 0.0, viscosity_mpa_s=1.0)
    )
    assert m.flow_rate_m3_per_s(20, "blood", 0.8, 0.0) == pytest.approx(
        m.flow_rate_m3_per_s(20, "blood", 0.8, 0.0, viscosity_mpa_s=3.5)
    )
    assert m.fluid_viscosity_mpa_s("saline") == pytest.approx(1.0)
    assert m.fluid_viscosity_mpa_s("blood") == pytest.approx(3.5)


def test_viscosity_override_invalid():
    with pytest.raises(ValueError):
        m.flow_rate_m3_per_s(20, "saline", 0.8, 0.0, viscosity_mpa_s=0.0)
    with pytest.raises(ValueError):
        m.flow_rate_m3_per_s(20, "saline", 0.8, 0.0, viscosity_mpa_s=-1.0)
    with pytest.raises(ValueError):
        m.prescription_closure(20, "saline", 0.8, 100.0, viscosity_mpa_s=0.0)


@pytest.mark.parametrize("gauge", [14, 20, 24])
@pytest.mark.parametrize("height", [0.3, 0.8, 2.0])
@pytest.mark.parametrize("closure", [0.0, 0.9])
def test_flow_proportional_to_one_over_mu(gauge, height, closure):
    # Every resistance scales with mu, so at fixed driving pressure
    # Q(mu) is proportional to 1/mu: doubling mu halves the flow.
    q1 = m.flow_rate_m3_per_s(
        gauge, "saline", height, closure, viscosity_mpa_s=1.0
    )
    q2 = m.flow_rate_m3_per_s(
        gauge, "saline", height, closure, viscosity_mpa_s=2.0
    )
    assert q1 / q2 == pytest.approx(2.0, rel=1e-9)


def test_reynolds_falls_as_mu_rises():
    # Re = 2 rho Q / (pi r mu) with Q proportional to 1/mu, so Re is
    # proportional to 1/mu^2: doubling mu quarters the Reynolds number.
    q1 = m.flow_rate_m3_per_s(20, "saline", 0.8, 0.0, viscosity_mpa_s=1.0)
    q2 = m.flow_rate_m3_per_s(20, "saline", 0.8, 0.0, viscosity_mpa_s=2.0)
    re1 = m.reynolds_number(20, "saline", q1, viscosity_mpa_s=1.0)
    re2 = m.reynolds_number(20, "saline", q2, viscosity_mpa_s=2.0)
    assert re1 / re2 == pytest.approx(4.0, rel=1e-9)
    assert re2 < re1


def test_prescription_closure_falls_with_mu():
    # At fixed target rate, a higher viscosity raises the resistance of
    # the fixed segments, so less clamp resistance is needed to hit the
    # target: the clamp ends up more open, not more closed. (Saline
    # 0.9434, blood 0.9231 at 20G, h = 0.8 m, 100 mL/h.)
    closures = [
        m.prescription_closure(
            20, "saline", 0.8, 100.0, viscosity_mpa_s=mu
        )[0]
        for mu in (0.5, 1.0, 3.5, 10.0)
    ]
    assert closures == sorted(closures, reverse=True)
    assert all(0.0 <= c < 1.0 for c in closures)


def test_prescription_hits_ordered_rate_with_override():
    for mu in (0.5, 1.0, 3.5, 10.0):
        closure, status = m.prescription_closure(
            20, "saline", 0.8, 100.0, viscosity_mpa_s=mu
        )
        assert status == "ok"
        assert m.flow_rate_ml_per_h(
            20, "saline", 0.8, closure, viscosity_mpa_s=mu
        ) == pytest.approx(100.0, rel=1e-6)


# --- Whole-range sweep ---------------------------------------------------------------

@pytest.mark.parametrize("temp_c", [0.0, 20.0, 40.0])
@pytest.mark.parametrize("factor", [15.0, 20.0, 60.0])
@pytest.mark.parametrize("rate", [1.0, 100.0, 1000.0])
def test_tate_sweep_finite_positive(temp_c, factor, rate):
    radius_m = m.calibrate_tip_radius_m(factor)
    for liquid in m.LIQUIDS:
        dpm = m.drops_per_ml(liquid, temp_c, radius_m)
        assert math.isfinite(dpm) and dpm > 0.0
        assert math.isfinite(m.drops_per_min(liquid, temp_c, radius_m, rate))
        assert 0.0 < m.delivered_fraction(liquid, temp_c, radius_m, factor) < 2.0


@pytest.mark.parametrize("gauge", [14, 16, 18, 20, 22, 24])
@pytest.mark.parametrize("height", [0.1, 0.3, 0.8, 1.0, 2.0])
@pytest.mark.parametrize("closure", [0.0, 0.5, 0.9, 0.99])
def test_poiseuille_sweep_finite_nonnegative(gauge, height, closure):
    flow = m.flow_rate_m3_per_s(gauge, "saline", height, closure)
    assert math.isfinite(flow) and flow >= 0.0
    reynolds = m.reynolds_number(gauge, "saline", flow)
    assert math.isfinite(reynolds) and reynolds >= 0.0
    assert math.isfinite(m.time_to_empty_h(flow, 1000.0))


@pytest.mark.parametrize("mu", [0.5, 1.0, 3.5, 10.0])
@pytest.mark.parametrize("gauge", [14, 16, 18, 20, 22, 24])
@pytest.mark.parametrize("height", [0.1, 0.3, 0.8, 1.0, 2.0])
@pytest.mark.parametrize("closure", [0.0, 0.5, 0.9, 0.99])
def test_poiseuille_viscosity_sweep_finite_nonnegative(mu, gauge, height, closure):
    flow = m.flow_rate_m3_per_s(
        gauge, "saline", height, closure, viscosity_mpa_s=mu
    )
    assert math.isfinite(flow) and flow >= 0.0
    reynolds = m.reynolds_number(gauge, "saline", flow, viscosity_mpa_s=mu)
    assert math.isfinite(reynolds) and reynolds >= 0.0
    assert math.isfinite(m.time_to_empty_h(flow, 1000.0))
    closure_rx, status = m.prescription_closure(
        gauge, "saline", height, 100.0, viscosity_mpa_s=mu
    )
    assert math.isfinite(closure_rx) and 0.0 <= closure_rx < 1.0


def test_selftest_all_pass():
    assert all(passed for _name, passed, _detail in m.selftest())
