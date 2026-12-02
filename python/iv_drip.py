"""IV drip models: Tate's law drop-size simulator and Hagen-Poiseuille flow calculator.

Single source of truth for every number on the IV drip page. Two models,
both closed form:

- Tate's law (drop size): a drop falls when its weight equals the surface
  tension force around the tip, corrected by the Harkins-Brown factor.
  The tip radius is calibrated so water at 20 degrees C gives exactly the
  printed drop factor.
- Hagen-Poiseuille (flow rate): the giving set, catheter, and roller clamp
  act as resistances in series, driven by the hydrostatic head minus the
  venous back-pressure.

Units are SI throughout: metre, kilogram, second, pascal, newton per metre.
"""

import math

G = 9.80665  # standard gravitational acceleration, m/s^2


# ---------------------------------------------------------------------------
# Harkins-Brown correction factor
# ---------------------------------------------------------------------------

def harkins_brown_factor(x):
    """Harkins-Brown correction factor psi, dimensionless.

    x is r / V^(1/3), with r the tip radius in metres and V the drop volume
    in cubic metres. Valid for 0 <= x <= 1.2. The Lee-Chan-Pogaku 7th-order
    polynomial fit to the Harkins and Brown (1919) and Wilkinson (1972)
    data: Lee, Chan, Ravindra and Khan, Polymer Bulletin 69 (2012) 471-489,
    equation 3. Reported accuracy: 0.47% mean deviation, 1.95% maximum
    deviation from the experimental data. The factor falls from 1 at x = 0
    to a minimum of about 0.60 near x = 0.85, then rises slowly (0.65 at
    x = 1.2). Spot checks: psi(0.31) = 0.729 against the Harkins-Brown
    tabulated 0.7208; psi(1.07) = 0.625 against the Open STEM Lab value
    0.605-0.625.
    """
    if x < 0.0 or x > 1.2:
        raise ValueError("r / V^(1/3) = %.3f is outside the fitted range 0 to 1.2" % x)
    return (
        1.000
        - 0.9121 * x
        - 2.109 * x ** 2
        + 13.38 * x ** 3
        - 27.29 * x ** 4
        + 27.53 * x ** 5
        - 13.58 * x ** 6
        + 2.593 * x ** 7
    )


# ---------------------------------------------------------------------------
# Temperature dependence
# ---------------------------------------------------------------------------

DGAMMA_DT = -0.15e-3  # surface tension temperature coefficient, N/m/K
# Water: -0.15 mN/m/K near 20 degrees C (72.8 at 20 C, 69.6 at 40 C).
# Applied to every aqueous liquid; labelled approximate on the page.


def water_density_kg_m3(temp_c):
    """Density of water in kg/m^3 at temp_c in degrees C (Kell, 1975).

    Kell's rational fit for air-free water at one atmosphere, G. S. Kell,
    Journal of Chemical and Engineering Data 20 (1975) 97-105: a
    fifth-order polynomial in t (degrees C) divided by a linear term.
    Valid 0 to 150 degrees C; this project uses 0 to 40 degrees C. Gives
    999.84 at 0 C, 998.20 at 20 C, 992.21 at 40 C.
    """
    if temp_c < 0.0 or temp_c > 40.0:
        raise ValueError("temperature %.1f C is outside 0 to 40 C" % temp_c)
    t = temp_c
    numerator = (
        999.83952
        + 16.945176 * t
        - 7.9870401e-3 * t ** 2
        - 46.170461e-6 * t ** 3
        + 105.56302e-9 * t ** 4
        - 280.54253e-12 * t ** 5
    )
    denominator = 1.0 + 16.87985e-3 * t
    return numerator / denominator


# ---------------------------------------------------------------------------
# Tate's law: liquid properties at 20 degrees C
# ---------------------------------------------------------------------------

# gamma is surface tension in N/m, rho is density in kg/m^3.
# Property values are approximate (labelled so on the page).
# Water: 72.8 mN/m, 998 kg/m^3 at 20 C (standard).
# Blood: gamma 53-56 mN/m measured at 20-22 C (Hrncir and Rosina,
# PMID 9728499: 55.89 +- 3.57 mN/m); 55 mN/m used here.
# Plasma: literature range about 50-55 mN/m; 54 mN/m used here.
# Lipid emulsion 20%: no direct value retrieved; expected 30-40 mN/m
# (phospholipid surfactants); 39 mN/m used here.
# Saline, D5W, lactated Ringer's: near-water values.
LIQUIDS = {
    "water": (72.8e-3, 998.0),
    "saline": (73.0e-3, 1005.0),  # 0.9% sodium chloride
    "d5w": (73.0e-3, 1010.0),  # 5% dextrose in water
    "lactated_ringers": (73.0e-3, 1003.0),
    "plasma": (54.0e-3, 1025.0),  # 5% albumin / plasma
    "blood": (55.0e-3, 1060.0),  # whole blood
    "lipid": (39.0e-3, 995.0),  # lipid emulsion 20%
}

LIQUID_NAMES = {
    "water": "Water",
    "saline": "0.9% saline",
    "d5w": "D5W",
    "lactated_ringers": "Lactated Ringer's",
    "plasma": "5% albumin / plasma",
    "blood": "Whole blood",
    "lipid": "Lipid emulsion 20%",
}


def _liquid_properties(liquid, temp_c):
    """Return (gamma in N/m, rho in kg/m^3) for liquid at temp_c in degrees C."""
    if liquid not in LIQUIDS:
        raise ValueError("unknown liquid: %s" % liquid)
    gamma_20, rho_20 = LIQUIDS[liquid]
    gamma = gamma_20 + DGAMMA_DT * (temp_c - 20.0)
    rho = rho_20 * water_density_kg_m3(temp_c) / water_density_kg_m3(20.0)
    return gamma, rho


def calibrate_tip_radius_m(drop_factor_gtt_per_ml):
    """Tip radius in metres, calibrated so water at 20 C gives exactly the
    printed drop factor in drops per mL.

    Solves V = 2 pi r gamma f / (rho g) for r by fixed-point iteration,
    with V = 1 mL / drop_factor. A different giving set (15, 20, 60 gtt/mL)
    has a different tip radius.
    """
    if drop_factor_gtt_per_ml <= 0.0:
        raise ValueError("drop factor must be positive")
    volume_m3 = 1.0e-6 / drop_factor_gtt_per_ml
    gamma, rho = _liquid_properties("water", 20.0)
    radius_m = volume_m3 * rho * G / (2.0 * math.pi * gamma * 0.7)
    for _ in range(100):
        factor = harkins_brown_factor(radius_m / volume_m3 ** (1.0 / 3.0))
        new_radius_m = volume_m3 * rho * G / (2.0 * math.pi * gamma * factor)
        if abs(new_radius_m - radius_m) < 1.0e-13:
            radius_m = new_radius_m
            break
        radius_m = new_radius_m
    return radius_m


def drop_volume_m3(liquid, temp_c, tip_radius_m):
    """Volume of one drop in m^3, from Tate's law with the Harkins-Brown
    correction, solved implicitly by fixed-point iteration on V:

        V = 2 pi r gamma f(r / V^(1/3)) / (rho g).
    """
    gamma, rho = _liquid_properties(liquid, temp_c)
    volume_m3 = 2.0 * math.pi * tip_radius_m * gamma * 0.7 / (rho * G)
    for _ in range(100):
        factor = harkins_brown_factor(tip_radius_m / volume_m3 ** (1.0 / 3.0))
        new_volume_m3 = 2.0 * math.pi * tip_radius_m * gamma * factor / (rho * G)
        if abs(new_volume_m3 - volume_m3) < 1.0e-16:
            volume_m3 = new_volume_m3
            break
        volume_m3 = new_volume_m3
    return volume_m3


def drops_per_ml(liquid, temp_c, tip_radius_m):
    """Drops per mL for liquid at temp_c in degrees C."""
    return 1.0e-6 / drop_volume_m3(liquid, temp_c, tip_radius_m)


def drops_per_min(liquid, temp_c, tip_radius_m, rate_ml_per_h):
    """Drops per minute at the ordered rate in mL/h."""
    if rate_ml_per_h < 0.0:
        raise ValueError("ordered rate must not be negative")
    return rate_ml_per_h / 60.0 * drops_per_ml(liquid, temp_c, tip_radius_m)


def drops_in_15_s(liquid, temp_c, tip_radius_m, rate_ml_per_h):
    """Drops counted in 15 s at the ordered rate in mL/h."""
    return drops_per_min(liquid, temp_c, tip_radius_m, rate_ml_per_h) / 4.0


def delivered_fraction(liquid, temp_c, tip_radius_m, drop_factor_gtt_per_ml):
    """Fraction of the intended volume delivered when the printed number of
    drops is counted, for a set rated at drop_factor_gtt_per_ml.

    Equal to (printed drops/mL) / (actual drops/mL). Below 1 the patient
    receives less than intended; above 1, more.
    """
    return drop_factor_gtt_per_ml / drops_per_ml(liquid, temp_c, tip_radius_m)


def comparison_table(temp_c, drop_factor_gtt_per_ml, rate_ml_per_h):
    """Comparison table across all liquids at the given settings.

    Returns a list of dicts with keys: liquid, name, drops_per_ml,
    drops_per_min, delivered_percent.
    """
    tip_radius_m = calibrate_tip_radius_m(drop_factor_gtt_per_ml)
    rows = []
    for liquid in LIQUIDS:
        dpm = drops_per_ml(liquid, temp_c, tip_radius_m)
        rows.append(
            {
                "liquid": liquid,
                "name": LIQUID_NAMES[liquid],
                "drops_per_ml": dpm,
                "drops_per_min": drops_per_min(
                    liquid, temp_c, tip_radius_m, rate_ml_per_h
                ),
                "delivered_percent": 100.0
                * delivered_fraction(
                    liquid, temp_c, tip_radius_m, drop_factor_gtt_per_ml
                ),
            }
        )
    return rows


# ---------------------------------------------------------------------------
# Hagen-Poiseuille: flow rate through catheter, tubing, and clamp
# ---------------------------------------------------------------------------

# Catheter inner radius in metres and length in metres, by gauge.
# Nominal values, uncited: flow scales as r^4, so a 10% radius error is
# about a 46% flow error.
CATHETERS = {
    14: (0.85e-3, 45e-3),
    16: (0.70e-3, 45e-3),
    18: (0.50e-3, 32e-3),
    20: (0.40e-3, 32e-3),
    22: (0.30e-3, 25e-3),
    24: (0.25e-3, 19e-3),
}

TUBING_RADIUS_M = 1.5e-3  # giving-set tubing inner radius, m
TUBING_LENGTH_M = 1.8  # giving-set tubing length, m
CLAMP_LENGTH_M = 5.0e-3  # compressed tubing length under the roller clamp, m
P_VENOUS_PA = 7.0 * 133.322  # venous back-pressure, 7 mmHg, Pa

# rho in kg/m^3, mu in Pa s. Blood viscosity is approximate: blood is
# shear-thinning and no non-Newtonian model is used.
FLOW_FLUIDS = {
    "saline": (1000.0, 1.0e-3),
    "blood": (1060.0, 3.5e-3),
}


def _catheter(gauge):
    if gauge not in CATHETERS:
        raise ValueError("unknown gauge: %s" % gauge)
    return CATHETERS[gauge]


def _flow_fluid(fluid):
    if fluid not in FLOW_FLUIDS:
        raise ValueError("unknown fluid: %s" % fluid)
    return FLOW_FLUIDS[fluid]


def fluid_viscosity_mpa_s(fluid):
    """Viscosity of a flow fluid in mPa s (its tabulated value)."""
    _rho, mu = _flow_fluid(fluid)
    return mu * 1.0e3


def _flow_mu_pa_s(fluid, viscosity_mpa_s):
    """Viscosity in Pa s for a flow calculation: the override in mPa s
    when given, otherwise the fluid's tabulated value."""
    if viscosity_mpa_s is None:
        _rho, mu = _flow_fluid(fluid)
        return mu
    if viscosity_mpa_s <= 0.0:
        raise ValueError("viscosity %.3f mPa s must be positive" % viscosity_mpa_s)
    return viscosity_mpa_s * 1.0e-3


def resistance_pa_s_per_m3(mu_pa_s, length_m, radius_m):
    """Poiseuille resistance of one segment, R = 8 mu L / (pi r^4)."""
    return 8.0 * mu_pa_s * length_m / (math.pi * radius_m ** 4)


def clamp_resistance_pa_s_per_m3(mu_pa_s, closure):
    """Roller-clamp resistance: a compressed tubing segment of length
    CLAMP_LENGTH_M whose radius is r_tubing * (1 - closure).

    closure is 0 (fully open) to below 1 (fully closed). At closure 0 the
    clamp adds about 2.5e6 Pa s/m^3, negligible next to the catheter.
    """
    if closure < 0.0 or closure >= 1.0:
        raise ValueError("clamp closure %.3f is outside [0, 1)" % closure)
    radius_m = TUBING_RADIUS_M * (1.0 - closure)
    return resistance_pa_s_per_m3(mu_pa_s, CLAMP_LENGTH_M, radius_m)


def flow_rate_m3_per_s(gauge, fluid, height_m, closure=0.0, viscosity_mpa_s=None):
    """Volume flow rate in m^3/s, from Q = dP / (R_catheter + R_tubing
    + R_clamp), with dP = rho g h - P_venous.

    height_m is the vertical distance from the fluid surface in the bag to
    the cannula tip. viscosity_mpa_s overrides the fluid's viscosity in
    mPa s; None uses the fluid's tabulated value. Returns 0 when the head
    does not exceed the venous back-pressure.
    """
    if height_m < 0.0:
        raise ValueError("bag height must not be negative")
    radius_m, length_m = _catheter(gauge)
    rho, _mu = _flow_fluid(fluid)
    mu = _flow_mu_pa_s(fluid, viscosity_mpa_s)
    driving_pa = rho * G * height_m - P_VENOUS_PA
    if driving_pa <= 0.0:
        return 0.0
    total_r = (
        resistance_pa_s_per_m3(mu, length_m, radius_m)
        + resistance_pa_s_per_m3(mu, TUBING_LENGTH_M, TUBING_RADIUS_M)
        + clamp_resistance_pa_s_per_m3(mu, closure)
    )
    return driving_pa / total_r


def flow_rate_ml_per_h(gauge, fluid, height_m, closure=0.0, viscosity_mpa_s=None):
    """Volume flow rate in mL/h."""
    return flow_rate_m3_per_s(gauge, fluid, height_m, closure, viscosity_mpa_s) * 3.6e9


def reynolds_number(gauge, fluid, flow_m3_per_s, viscosity_mpa_s=None):
    """Reynolds number in the catheter: Re = 2 rho Q / (pi r mu)."""
    radius_m, _length_m = _catheter(gauge)
    rho, _mu = _flow_fluid(fluid)
    mu = _flow_mu_pa_s(fluid, viscosity_mpa_s)
    return 2.0 * rho * flow_m3_per_s / (math.pi * radius_m * mu)


def is_turbulent(reynolds):
    """Laminar guard: Poiseuille is valid only for Re below about 2000."""
    return reynolds > 2000.0


def time_to_empty_h(flow_m3_per_s, bag_volume_ml):
    """Time in hours to empty a bag of bag_volume_ml at flow_m3_per_s."""
    if flow_m3_per_s <= 0.0:
        return float("inf")
    return bag_volume_ml * 1.0e-6 / flow_m3_per_s / 3600.0


def prescription_closure(gauge, fluid, height_m, target_ml_per_h, viscosity_mpa_s=None):
    """Clamp closure that delivers target_ml_per_h, by inverting the
    resistance model.

    viscosity_mpa_s overrides the fluid's viscosity in mPa s; None uses
    the fluid's tabulated value. Returns (closure, status) with closure
    in [0, 1) and status one of: "ok", "exceeds wide-open flow" (target
    above the fully-open flow), "clamp nearly closed" (closure above
    0.99).
    """
    if target_ml_per_h <= 0.0:
        raise ValueError("ordered rate must be positive")
    radius_m, length_m = _catheter(gauge)
    rho, _mu = _flow_fluid(fluid)
    mu = _flow_mu_pa_s(fluid, viscosity_mpa_s)
    driving_pa = rho * G * height_m - P_VENOUS_PA
    if driving_pa <= 0.0:
        return 0.0, "no flow: head does not exceed venous back-pressure"
    target_m3_per_s = target_ml_per_h * 1.0e-6 / 3600.0
    resistance_needed = driving_pa / target_m3_per_s
    resistance_fixed = resistance_pa_s_per_m3(
        mu, length_m, radius_m
    ) + resistance_pa_s_per_m3(mu, TUBING_LENGTH_M, TUBING_RADIUS_M)
    resistance_clamp = resistance_needed - resistance_fixed
    if resistance_clamp <= clamp_resistance_pa_s_per_m3(mu, 0.0):
        return 0.0, "exceeds wide-open flow"
    radius_clamp_m = (
        8.0 * mu * CLAMP_LENGTH_M / (math.pi * resistance_clamp)
    ) ** 0.25
    closure = 1.0 - radius_clamp_m / TUBING_RADIUS_M
    if closure >= 0.99:
        return closure, "clamp nearly closed"
    return closure, "ok"


def drops_per_min_from_flow(flow_m3_per_s, liquid, temp_c, tip_radius_m):
    """Drops per minute from a volume flow rate: drops/min = Q x drops/mL.

    This is the link between the two models: Poiseuille gives the flow
    rate, Tate's law gives the drops per millilitre.
    """
    flow_ml_per_min = flow_m3_per_s * 60.0e6
    return flow_ml_per_min * drops_per_ml(liquid, temp_c, tip_radius_m)


# ---------------------------------------------------------------------------
# Validation data
# ---------------------------------------------------------------------------

# Deck slide 7, at 20 C, 20 gtt/mL, 100 mL/h:
# (drops/mL, drops/min, delivered percent). The deck's numbers are Claude's,
# labelled approximate in the deck.
DECK_TABLE = {
    "water": (20.0, 33.3, 100.0),
    "saline": (20.1, 33.4, 100.0),
    "d5w": (20.2, 33.7, 99.0),
    "lactated_ringers": (20.0, 33.4, 100.0),
    "plasma": (27.6, 46.0, 73.0),
    "blood": (26.7, 44.4, 75.0),
    "lipid": (36.9, 61.6, 54.0),
}

# Manufacturer gravity-flow rates in mL/min, water, gravity feed.
# MedSource Labs ClearSafe Comfort BC specification and flow rate sheet,
# Rev.06; FDA 510(k) K131555 as cross-check.
MANUFACTURER_FLOW_ML_PER_MIN = {
    14: 297.0,
    16: 220.0,
    18: 94.0,
    20: 61.0,
    22: 36.0,
    24: 20.0,
}
FDA_FLOW_ML_PER_MIN = {
    14: 300.0,
    16: 220.0,
    18: 105.0,
    20: 65.0,
    22: 35.0,
    24: 20.0,
}


def validate_deck_table():
    """Compare the Tate model against the deck's table at 20 C, 20 gtt/mL,
    100 mL/h. Returns a list of dicts with computed and deck values and
    their differences."""
    rows = comparison_table(20.0, 20.0, 100.0)
    out = []
    for row in rows:
        deck_dpm, deck_drops_min, deck_pct = DECK_TABLE[row["liquid"]]
        out.append(
            {
                "liquid": row["liquid"],
                "name": row["name"],
                "computed_drops_per_ml": row["drops_per_ml"],
                "deck_drops_per_ml": deck_dpm,
                "diff_drops_per_ml": row["drops_per_ml"] - deck_dpm,
                "computed_drops_per_min": row["drops_per_min"],
                "deck_drops_per_min": deck_drops_min,
                "diff_drops_per_min": row["drops_per_min"] - deck_drops_min,
                "computed_delivered_percent": row["delivered_percent"],
                "deck_delivered_percent": deck_pct,
                "diff_delivered_percent": row["delivered_percent"] - deck_pct,
            }
        )
    return out


def validate_manufacturer_table(height_m=1.0):
    """Compare the Poiseuille model against the manufacturer gravity-flow
    rates at height_m in metres, saline, wide open (closure 0).

    Returns a list of dicts with computed and manufacturer values, the
    ratio, and the Reynolds number.
    """
    out = []
    for gauge in sorted(CATHETERS):
        flow = flow_rate_m3_per_s(gauge, "saline", height_m, 0.0)
        flow_ml_per_min = flow * 60.0e6
        reynolds = reynolds_number(gauge, "saline", flow)
        out.append(
            {
                "gauge": gauge,
                "computed_ml_per_min": flow_ml_per_min,
                "manufacturer_ml_per_min": MANUFACTURER_FLOW_ML_PER_MIN[gauge],
                "fda_ml_per_min": FDA_FLOW_ML_PER_MIN[gauge],
                "ratio_to_manufacturer": flow_ml_per_min
                / MANUFACTURER_FLOW_ML_PER_MIN[gauge],
                "reynolds": reynolds,
                "turbulent": is_turbulent(reynolds),
            }
        )
    return out


# ---------------------------------------------------------------------------
# Self-test (?selftest)
# ---------------------------------------------------------------------------

def selftest():
    """Scriptable self-test. Returns a list of (name, passed, detail)."""
    checks = []

    def check(name, passed, detail):
        checks.append((name, bool(passed), str(detail)))

    # Harkins-Brown factor: anchors from the fitted range.
    check(
        "harkins-brown at x=0 is 1",
        abs(harkins_brown_factor(0.0) - 1.0) < 1e-12,
        harkins_brown_factor(0.0),
    )
    check(
        "harkins-brown at x=0.31 is about 0.72",
        abs(harkins_brown_factor(0.31) - 0.7208) < 0.02,
        harkins_brown_factor(0.31),
    )
    check(
        "harkins-brown at x=0.95 is about 0.60",
        abs(harkins_brown_factor(0.95) - 0.604) < 0.02,
        harkins_brown_factor(0.95),
    )

    # Water density: Kell values.
    check(
        "water density at 20 C is 998.2 kg/m^3",
        abs(water_density_kg_m3(20.0) - 998.2) < 0.1,
        water_density_kg_m3(20.0),
    )

    # Calibration: water at 20 C gives exactly the printed factor.
    for factor in (15.0, 20.0, 60.0):
        radius_m = calibrate_tip_radius_m(factor)
        got = drops_per_ml("water", 20.0, radius_m)
        check(
            "calibration at %g gtt/mL" % factor,
            abs(got - factor) < 1e-9,
            got,
        )

    # Deck table: the aqueous liquids reproduce the deck within 0.1 drops/mL.
    # Plasma is within 1. Blood and lipid differ by up to about 2.2 drops/mL:
    # the deck's values imply gamma_blood about 58 mN/m and a constant
    # correction factor, while the model uses the measured gamma_blood of
    # 55 mN/m and the full Harkins-Brown iteration (the factor falls as
    # drops get smaller). The differences are reported, not tuned away.
    deck_tolerance = {
        "water": 0.1,
        "saline": 0.1,
        "d5w": 0.1,
        "lactated_ringers": 0.1,
        "plasma": 1.0,
        "blood": 3.0,
        "lipid": 3.0,
    }
    for row in validate_deck_table():
        tol = deck_tolerance[row["liquid"]]
        check(
            "deck table %s within %.1f drops/mL" % (row["liquid"], tol),
            abs(row["diff_drops_per_ml"]) < tol,
            row["diff_drops_per_ml"],
        )

    # Poiseuille: resistance scaling R ~ 1/r^4.
    check(
        "resistance scales as 1/r^4",
        abs(
            resistance_pa_s_per_m3(1e-3, 32e-3, 0.4e-3)
            / resistance_pa_s_per_m3(1e-3, 32e-3, 0.8e-3)
            - 16.0
        )
        < 1e-9,
        "ratio 16",
    )

    # Laminar guard: 20G wide open at h = 1.0 m is turbulent; the
    # prescription range is laminar.
    flow_open = flow_rate_m3_per_s(20, "saline", 1.0, 0.0)
    check(
        "20G wide open is turbulent",
        is_turbulent(reynolds_number(20, "saline", flow_open)),
        reynolds_number(20, "saline", flow_open),
    )
    closure, _status = prescription_closure(20, "saline", 0.8, 100.0)
    flow_rx = flow_rate_m3_per_s(20, "saline", 0.8, closure)
    check(
        "prescription mode is laminar",
        not is_turbulent(reynolds_number(20, "saline", flow_rx)),
        reynolds_number(20, "saline", flow_rx),
    )
    check(
        "prescription mode hits the ordered rate",
        abs(flow_rx * 3.6e9 - 100.0) < 0.5,
        flow_rx * 3.6e9,
    )

    # Manufacturer validation: model overpredicts wide-open flow (upper
    # bound) for every gauge, ratio between 1 and 3.
    for row in validate_manufacturer_table():
        check(
            "manufacturer ratio %dG between 1 and 3" % row["gauge"],
            1.0 < row["ratio_to_manufacturer"] < 3.0,
            row["ratio_to_manufacturer"],
        )

    return checks
