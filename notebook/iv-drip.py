# /// script
# requires-python = ">=3.12"
# dependencies = [
#     "marimo",
#     "plotly",
# ]
# ///

import marimo

__generated_with = "0.26.0"
app = marimo.App(width="medium")


@app.cell
def _():
    # Installer cell (mandatory for hosted sessions: header
    # auto-installation is unreliable there). Installs plotly only when it
    # is not already present; a failed install does not stop the notebook,
    # and the setup cell then reports the missing import plainly.
    import importlib.util
    import subprocess
    import sys

    if importlib.util.find_spec("plotly") is None:
        subprocess.run(
            [sys.executable, "-m", "pip", "install", "plotly"],
            check=False,
            capture_output=True,
        )
    installer = True
    return (installer,)


@app.cell
def _(installer):
    # The installer parameter is a dependency edge, not a value: it makes
    # the setup cell run only after the installer cell has run. The guard
    # below is the use that keeps the edge visible to the formatter.
    if not installer:
        raise RuntimeError("the installer cell did not run")
    import marimo as mo
    import plotly.graph_objects as go

    return go, mo


@app.cell
def _():
    # Okabe-Ito palette (colour-blind safe). Used for every figure in this
    # notebook and on the project page; colour is always double-encoded
    # with marker shape or line style.
    OKABE_ITO = [
        "#0072B2",
        "#E69F00",
        "#009E73",
        "#CC79A7",
        "#56B4E9",
        "#D55E00",
        "#F0E442",
    ]
    return (OKABE_ITO,)


@app.cell
def _():
    # __INLINE_MODULE__: python/iv_drip.py
    # Local development import of the reference implementation. The build
    # replaces this cell with the inlined module for the published
    # self-contained notebook (a mirrored notebook never imports a
    # repository-local package). The return tuple lists every name the
    # cells below use; the inlined variant defines the same names.
    import sys as _sys
    from pathlib import Path

    _sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "python"))
    from iv_drip import (
        CATHETERS,
        LIQUIDS,
        LIQUID_NAMES,
        calibrate_tip_radius_m,
        comparison_table,
        delivered_fraction,
        drop_volume_m3,
        drops_in_15_s,
        drops_per_min,
        drops_per_min_from_flow,
        drops_per_ml,
        flow_rate_m3_per_s,
        flow_rate_ml_per_h,
        is_turbulent,
        prescription_closure,
        reynolds_number,
        selftest,
        time_to_empty_h,
        validate_deck_table,
        validate_manufacturer_table,
    )

    return (
        CATHETERS,
        LIQUIDS,
        LIQUID_NAMES,
        calibrate_tip_radius_m,
        comparison_table,
        delivered_fraction,
        drop_volume_m3,
        drops_in_15_s,
        drops_per_min,
        drops_per_min_from_flow,
        drops_per_ml,
        flow_rate_m3_per_s,
        flow_rate_ml_per_h,
        is_turbulent,
        prescription_closure,
        reynolds_number,
        selftest,
        time_to_empty_h,
        validate_deck_table,
        validate_manufacturer_table,
    )


@app.cell
def _(mo):
    mo.md(r"""
    # Counting drops from an IV drip

    This notebook is the editable companion to the IV drip project page.
    It computes the same two models from the same reference
    implementation (`python/iv_drip.py`): the Tate's law drop-size
    simulator and the Hagen-Poiseuille flow calculator. The two models
    connect through the drop rate: drops per minute equals the flow
    rate multiplied by the drops per millilitre.

    Symbols used below: $V$ is the volume of one drop in millilitres,
    $n$ is the drops per millilitre, $\gamma$ is the surface tension in
    millinewtons per metre, $\rho$ is the density in kilograms per cubic
    metre, $r$ is the tip radius in millimetres, $Q$ is the volumetric
    flow rate in millilitres per hour, $D$ is the catheter diameter in
    millimetres, $h$ is the vertical distance from the fluid surface in
    the bag to the cannula tip in metres, and $Re$ is the Reynolds
    number (dimensionless). Property values are approximate; the page
    and the notebook both carry that label.
    """)


@app.cell
def _(mo):
    mo.md(r"""
    ## Drop-size simulator

    A drop falls when its weight equals the surface tension force around
    the tip (Tate's law): $m g = 2 \pi r \gamma f$, where $m$ is the
    drop mass in kilograms, $g$ is the gravitational acceleration
    ($9.81\ \mathrm{m\,s^{-2}}$), and $f$ is the Harkins-Brown
    correction factor (dimensionless, about $0.6$--$1.0$). The tip radius
    $r$ is calibrated so that water at $20\ ^{\circ}\mathrm{C}$ gives
    exactly the printed drop factor.
    """)


@app.cell
def _(LIQUID_NAMES, mo):
    liquid = mo.ui.dropdown(
        options={name: key for key, name in LIQUID_NAMES.items()},
        value="Water",
        label="Liquid",
    )
    drop_factor = mo.ui.dropdown(
        options=[15, 20, 60],
        value=20,
        label="Tubing drop factor (drops/mL)",
    )
    temperature = mo.ui.slider(
        start=0, stop=40, value=20, step=1, label="Temperature (°C)"
    )
    ordered_rate = mo.ui.slider(
        start=1, stop=500, value=100, step=1, label="Ordered rate (mL/h)"
    )
    return drop_factor, liquid, ordered_rate, temperature


@app.cell
def _(
    calibrate_tip_radius_m,
    delivered_fraction,
    drop_factor,
    drop_volume_m3,
    drops_in_15_s,
    drops_per_min,
    drops_per_ml,
    liquid,
    ordered_rate,
    temperature,
):
    tip_radius_m = calibrate_tip_radius_m(drop_factor.value)
    volume_ml = drop_volume_m3(liquid.value, temperature.value, tip_radius_m) * 1.0e6
    drops_ml = drops_per_ml(liquid.value, temperature.value, tip_radius_m)
    drops_min = drops_per_min(
        liquid.value, temperature.value, tip_radius_m, ordered_rate.value
    )
    drops_15s = drops_in_15_s(
        liquid.value, temperature.value, tip_radius_m, ordered_rate.value
    )
    delivered_pct = (
        100.0
        * delivered_fraction(
            liquid.value, temperature.value, tip_radius_m, drop_factor.value
        )
    )
    return (
        delivered_pct,
        drops_15s,
        drops_min,
        drops_ml,
        tip_radius_m,
        volume_ml,
    )


@app.cell
def _(
    LIQUID_NAMES,
    delivered_pct,
    drop_factor,
    drops_15s,
    drops_min,
    drops_ml,
    liquid,
    mo,
    ordered_rate,
    temperature,
    tip_radius_m,
    volume_ml,
):
    mo.md(
        f"""
        ## Drop size: {LIQUID_NAMES[liquid.value]}

        At {temperature.value} °C, with a {drop_factor.value} drops/mL set
        and an ordered rate of {ordered_rate.value} mL/h:

        - Tip radius $r$ = {tip_radius_m * 1000:.3f} mm (calibrated so water
          at 20 °C gives exactly the printed factor).
        - Drop volume $V$ = {volume_ml:.4f} mL.
        - Drops per millilitre $n$ = {drops_ml:.1f} drops/mL.
        - Drop rate = {drops_min:.1f} drops/min.
        - Drops in 15 s = {drops_15s:.1f}.
        - Volume delivered if the printed factor is counted =
          {delivered_pct:.0f}% of the intended volume.

        Counting the printed factor delivers the intended volume only when
        the liquid forms the same drop size as water. Smaller drops mean
        more drops per millilitre, so the same counted number delivers less
        volume.
        """
    )


@app.cell
def _(comparison_table, drop_factor, mo, ordered_rate, temperature):
    _rows = comparison_table(
        temperature.value, drop_factor.value, ordered_rate.value
    )
    _display_rows = [
        {
            "Liquid": row["name"],
            "Drops per mL": round(row["drops_per_ml"], 1),
            "Drops per min": round(row["drops_per_min"], 1),
            "Drops in 15 s": round(row["drops_per_min"] / 4.0, 1),
            "Delivered (%)": round(row["delivered_percent"], 0),
        }
        for row in _rows
    ]
    mo.ui.table(_display_rows)


@app.cell
def _(
    LIQUIDS,
    LIQUID_NAMES,
    OKABE_ITO,
    calibrate_tip_radius_m,
    drop_factor,
    drops_per_ml,
    go,
):
    temps = list(range(0, 41, 2))
    radius_m = calibrate_tip_radius_m(drop_factor.value)
    tate_fig = go.Figure()
    for index, key in enumerate(LIQUIDS):
        colour = OKABE_ITO[index % len(OKABE_ITO)]
        tate_fig.add_trace(
            go.Scatter(
                x=temps,
                y=[drops_per_ml(key, temp, radius_m) for temp in temps],
                mode="lines+markers",
                name=LIQUID_NAMES[key],
                line=dict(color=colour),
                marker=dict(color=colour, symbol=index),
            )
        )
    tate_fig.update_layout(
        xaxis_title="Temperature (°C)",
        yaxis_title="Drops per mL",
        legend=dict(orientation="h", y=-0.25),
    )
    tate_fig


@app.cell
def _(mo):
    mo.md(r"""
    ## Flow calculator

    The Hagen-Poiseuille relation gives the flow rate through one
    segment of tubing: $Q = \Delta P / R$, where $Q$ is the volumetric
    flow rate in cubic metres per second, $\Delta P$ is the pressure
    drop in pascals, and $R = 8 \mu L / (\pi r^{4})$ is the resistance
    in pascal-seconds per cubic metre, with $\mu$ the viscosity in
    pascal-seconds, $L$ the segment length in metres, and $r$ the inner
    radius in metres. The catheter, the giving-set tubing, and the
    roller clamp act as resistances in series, so the total resistance
    is their sum. The driving pressure is $\Delta P = \rho g h -
    P_{\mathrm{venous}}$, with $P_{\mathrm{venous}} = 7\ \mathrm{mmHg}$
    (about $933\ \mathrm{Pa}$). The Reynolds number is $Re = 2 \rho Q /
    (\pi r \mu)$; above $Re = 2000$ the flow is turbulent and
    Poiseuille's law overpredicts the flow, so the computed rate is an
    upper bound. The viscosity slider varies $\mu$ from 0.5 to
    10 mPa·s as a single value for the whole flow; the density still
    comes from the selected fluid. Blood is shear-thinning, so any
    single viscosity is approximate.
    """)


@app.cell
def _(CATHETERS, mo):
    gauge = mo.ui.dropdown(
        options={f"{g}G": g for g in CATHETERS},
        value="20G",
        label="Catheter gauge",
    )
    fluid = mo.ui.dropdown(
        options={"0.9% saline": "saline", "Whole blood": "blood"},
        value="0.9% saline",
        label="Fluid",
    )
    viscosity = mo.ui.slider(
        start=0.5,
        stop=10.0,
        value=1.0,
        step=0.1,
        label="Viscosity μ (mPa·s; saline 1.0, blood 3.5)",
    )
    height = mo.ui.slider(
        start=0.1, stop=2.0, value=0.8, step=0.05, label="Bag height h (m)"
    )
    closure = mo.ui.slider(
        start=0.0, stop=0.99, value=0.0, step=0.01, label="Roller clamp closure"
    )
    bag_volume = mo.ui.slider(
        start=100, stop=1000, value=1000, step=50, label="Bag volume (mL)"
    )
    ordered = mo.ui.slider(
        start=10, stop=500, value=100, step=5, label="Ordered rate (mL/h)"
    )
    return bag_volume, closure, fluid, gauge, height, ordered, viscosity


@app.cell
def _(
    bag_volume,
    calibrate_tip_radius_m,
    closure,
    drop_factor,
    drops_per_min_from_flow,
    flow_rate_m3_per_s,
    flow_rate_ml_per_h,
    fluid,
    gauge,
    height,
    is_turbulent,
    ordered,
    prescription_closure,
    reynolds_number,
    temperature,
    time_to_empty_h,
    viscosity,
):
    flow_ml_h = flow_rate_ml_per_h(
        gauge.value,
        fluid.value,
        height.value,
        closure.value,
        viscosity_mpa_s=viscosity.value,
    )
    flow_m3_s = flow_rate_m3_per_s(
        gauge.value,
        fluid.value,
        height.value,
        closure.value,
        viscosity_mpa_s=viscosity.value,
    )
    reynolds = reynolds_number(
        gauge.value, fluid.value, flow_m3_s, viscosity_mpa_s=viscosity.value
    )
    turbulent = is_turbulent(reynolds)
    empty_h = time_to_empty_h(flow_m3_s, bag_volume.value)
    rx_closure, rx_status = prescription_closure(
        gauge.value,
        fluid.value,
        height.value,
        ordered.value,
        viscosity_mpa_s=viscosity.value,
    )
    # Link between the two models: drops per minute equals the flow rate
    # multiplied by the drops per millilitre, at the drop factor and
    # temperature set in the drop-size panel above.
    _tip_radius_m = calibrate_tip_radius_m(drop_factor.value)
    flow_drops_min = drops_per_min_from_flow(
        flow_m3_s, fluid.value, temperature.value, _tip_radius_m
    )
    return (
        empty_h,
        flow_drops_min,
        flow_ml_h,
        reynolds,
        rx_closure,
        rx_status,
        turbulent,
    )


@app.cell
def _(
    bag_volume,
    closure,
    empty_h,
    flow_drops_min,
    flow_ml_h,
    fluid,
    gauge,
    height,
    mo,
    ordered,
    reynolds,
    rx_closure,
    rx_status,
    turbulent,
    viscosity,
):
    regime = (
        "turbulent — Poiseuille overpredicts, treat the flow as an upper bound"
        if turbulent
        else "laminar"
    )
    if rx_status == "ok":
        prescription = f"estimated clamp closure {rx_closure:.2f}"
    else:
        prescription = rx_status
    mo.md(
        f"""
        ## Flow: {gauge.value}G, {fluid.value}

        At a bag height $h$ of {height.value} m, a viscosity $\\mu$ of
        {viscosity.value:.1f} mPa·s (slider; saline 1.0, blood 3.5),
        and a clamp closure of {closure.value:.2f}:

        - Flow rate $Q$ = {flow_ml_h:.1f} mL/h.
        - Drop rate = {flow_drops_min:.1f} drops/min (from the drop-size panel
          settings).
        - Reynolds number $Re$ = {reynolds:.0f} ({regime}).
        - Time to empty a {bag_volume.value} mL bag =
          {empty_h:.1f} h.
        - Prescription mode, ordered {ordered.value} mL/h: {prescription}.

        Maintenance fluids are typically ordered at 75--125 mL/h. Above
        about 300 drops/min the flow is a continuous stream, not countable
        drops. The catheter radii are nominal and uncited; because the flow
        scales as $r^{4}$, a 10% radius error changes the flow by about 46%.
        """
    )


@app.cell
def _(
    CATHETERS,
    OKABE_ITO,
    flow_rate_ml_per_h,
    go,
    validate_manufacturer_table,
):
    # Validation plot, fixed at h = 1.0 m, saline, wide open, so the model
    # bars and the manufacturer points describe the same conditions. The
    # flow axis is logarithmic: the ratio across gauges is about 56.
    gauges = sorted(CATHETERS)
    computed = [
        flow_rate_ml_per_h(g, "saline", 1.0, 0.0) for g in gauges
    ]
    table = validate_manufacturer_table()
    flow_fig = go.Figure()
    flow_fig.add_trace(
        go.Bar(
            x=[f"{g}G" for g in gauges],
            y=computed,
            name="Model, wide open",
            marker_color=OKABE_ITO[0],
        )
    )
    flow_fig.add_trace(
        go.Scatter(
            x=[f"{row['gauge']}G" for row in table],
            y=[row["manufacturer_ml_per_min"] for row in table],
            mode="markers",
            name="MedSource Labs",
            marker=dict(color=OKABE_ITO[5], size=12, symbol="x"),
        )
    )
    flow_fig.add_trace(
        go.Scatter(
            x=[f"{row['gauge']}G" for row in table],
            y=[row["fda_ml_per_min"] for row in table],
            mode="markers",
            name="FDA 510(k) K131555",
            marker=dict(color=OKABE_ITO[1], size=10, symbol="circle-open"),
        )
    )
    flow_fig.update_layout(
        xaxis_title="Catheter gauge",
        yaxis_title="Flow (mL/min)",
        yaxis_type="log",
        legend=dict(orientation="h", y=-0.25),
    )
    flow_fig


@app.cell
def _(mo):
    mo.md(r"""
    ## Validation

    The two tables below compare the model against the reference data
    used in the project: the deck's drop-count table and the
    manufacturers' gravity-flow table. The deck values are the
    presentation's values, labelled approximate; the model values are
    computed from the cited property data. Differences are reported, not
    tuned away.
    """)


@app.cell
def _(mo, validate_deck_table):
    _rows = validate_deck_table()
    _display_rows = [
        {
            "Liquid": row["name"],
            "Model drops/mL": round(row["computed_drops_per_ml"], 2),
            "Deck drops/mL": row["deck_drops_per_ml"],
            "Difference": round(row["diff_drops_per_ml"], 2),
            "Model drops/min": round(row["computed_drops_per_min"], 1),
            "Deck drops/min": row["deck_drops_per_min"],
            "Model delivered (%)": round(row["computed_delivered_percent"], 0),
            "Deck delivered (%)": row["deck_delivered_percent"],
        }
        for row in _rows
    ]
    mo.vstack(
        [
            mo.md(
                "### Drop-count table at 20 °C, 20 drops/mL, 100 mL/h\n\n"
                "Blood and lipid differ from the deck by about 2.2 drops/mL: the "
                "model uses the measured surface tensions (blood 55 mN/m, lipid "
                "39 mN/m) and the full Harkins-Brown iteration, while the deck's "
                "values imply about 58 mN/m for blood and a constant correction "
                "factor."
            ),
            mo.ui.table(_display_rows),
        ]
    )


@app.cell
def _(mo, validate_manufacturer_table):
    _rows = validate_manufacturer_table()
    _display_rows = [
        {
            "Gauge": f"{row['gauge']}G",
            "Model (mL/min)": round(row["computed_ml_per_min"], 1),
            "MedSource (mL/min)": row["manufacturer_ml_per_min"],
            "FDA (mL/min)": row["fda_ml_per_min"],
            "Ratio": round(row["ratio_to_manufacturer"], 2),
            "Re": round(row["reynolds"], 0),
            "Regime": "turbulent" if row["turbulent"] else "laminar",
        }
        for row in _rows
    ]
    mo.vstack(
        [
            mo.md(
                "### Gravity-flow table at h = 1.0 m, saline, wide open\n\n"
                "The model overpredicts the wide-open flow by a factor of 1.6 to "
                "2.6, and the Reynolds number is turbulent for 14G to 22G. "
                "Poiseuille's law is an upper bound at wide-open flow, not a "
                "prediction of the delivered rate."
            ),
            mo.ui.table(_display_rows),
        ]
    )


@app.cell
def _(mo, selftest):
    results = selftest()
    passed = sum(1 for _name, ok, _detail in results if ok)
    _rows = [
        {
            "Check": name,
            "Passed": "yes" if ok else "NO",
            "Detail": detail,
        }
        for name, ok, detail in results
    ]
    mo.vstack(
        [
            mo.md(
                f"## Self-test\n\n{passed} of {len(results)} checks passed."
            ),
            mo.ui.table(_rows),
        ]
    )


if __name__ == "__main__":
    app.run()
