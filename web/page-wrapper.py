"""Thin display wrapper for the IV drip page (runs in Pyodide).

Calls only the reference implementation (python/iv_drip.py) and converts
results to display units. No model arithmetic lives here: every number
comes from a reference function. This file is shown in the Python tab of
the page, and the build checks that it parses and that its outputs match
direct calls to the reference.
"""


def app_tate(liquid, temp_c, drop_factor, rate_ml_per_h):
    """Display values for the drop-size simulator."""
    tip_radius_m = calibrate_tip_radius_m(drop_factor)
    return {
        "tip_radius_mm": tip_radius_m * 1.0e3,
        "drop_volume_ml": drop_volume_m3(liquid, temp_c, tip_radius_m) * 1.0e6,
        "drops_per_ml": drops_per_ml(liquid, temp_c, tip_radius_m),
        "drops_per_min": drops_per_min(
            liquid, temp_c, tip_radius_m, rate_ml_per_h
        ),
        "drops_in_15_s": drops_in_15_s(
            liquid, temp_c, tip_radius_m, rate_ml_per_h
        ),
        "delivered_percent": 100.0
        * delivered_fraction(liquid, temp_c, tip_radius_m, drop_factor),
    }


def app_tate_table(temp_c, drop_factor, rate_ml_per_h):
    """Comparison table rows for the page (adds drops in 15 s)."""
    rows = []
    for row in comparison_table(temp_c, drop_factor, rate_ml_per_h):
        rows.append(
            {
                "name": row["name"],
                "drops_per_ml": row["drops_per_ml"],
                "drops_per_min": row["drops_per_min"],
                "drops_in_15_s": row["drops_per_min"] / 4.0,
                "delivered_percent": row["delivered_percent"],
            }
        )
    return rows


def app_tate_figure(drop_factor):
    """Drops per millilitre against temperature for every liquid."""
    temps = list(range(0, 41, 2))
    radius_m = calibrate_tip_radius_m(drop_factor)
    series = []
    for liquid in LIQUIDS:
        series.append(
            {
                "name": LIQUID_NAMES[liquid],
                "x": temps,
                "y": [drops_per_ml(liquid, t, radius_m) for t in temps],
            }
        )
    return {"temps": temps, "series": series}


def app_flow(gauge, fluid, height_m, closure, bag_volume_ml, ordered_ml_per_h,
             drop_factor, temp_c, viscosity_mpa_s=None):
    """Display values for the flow calculator.

    viscosity_mpa_s overrides the fluid's viscosity in mPa s; None uses
    the fluid's tabulated value. The density still comes from the fluid.
    """
    flow_m3_s = flow_rate_m3_per_s(
        gauge, fluid, height_m, closure, viscosity_mpa_s
    )
    reynolds = reynolds_number(gauge, fluid, flow_m3_s, viscosity_mpa_s)
    tip_radius_m = calibrate_tip_radius_m(drop_factor)
    rx_closure, rx_status = prescription_closure(
        gauge, fluid, height_m, ordered_ml_per_h, viscosity_mpa_s
    )
    return {
        "flow_ml_per_h": flow_rate_ml_per_h(
            gauge, fluid, height_m, closure, viscosity_mpa_s
        ),
        "drops_per_min": drops_per_min_from_flow(
            flow_m3_s, fluid, temp_c, tip_radius_m
        ),
        "reynolds": reynolds,
        "turbulent": is_turbulent(reynolds),
        "time_to_empty_h": time_to_empty_h(flow_m3_s, bag_volume_ml),
        "rx_closure": rx_closure,
        "rx_status": rx_status,
    }


def app_flow_figure():
    """Wide-open flow against gauge, with manufacturer points.

    Fixed at h = 1.0 m, saline, wide open, so the model bars and the
    manufacturer points describe the same conditions.
    """
    table = validate_manufacturer_table()
    return {
        "gauges": [row["gauge"] for row in table],
        "computed": [row["computed_ml_per_min"] for row in table],
        "manufacturer": [row["manufacturer_ml_per_min"] for row in table],
        "fda": [row["fda_ml_per_min"] for row in table],
    }
