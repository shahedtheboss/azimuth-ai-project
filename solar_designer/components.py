"""
Equipment datasheets as Python objects.

A datasheet is the PDF every manufacturer publishes for a panel/inverter/battery.
The numbers below are TYPICAL values for a 550 W mono-PERC panel (the most common
size sold in Bangladesh for rooftop C&I projects in recent years). Before using the
tool for a real project, replace them with the exact datasheet of the panel the
company actually buys — values differ slightly between brands.
"""

from dataclasses import dataclass


@dataclass
class PanelDatasheet:
    name: str
    pmax_w: float          # Rated power at STC (1000 W/m², 25 °C cell, AM1.5) — the "550 W"
    length_m: float        # Long side
    width_m: float         # Short side
    voc_v: float           # Open-circuit voltage (nothing connected) — the HIGHEST voltage the panel makes
    vmp_v: float           # Voltage at maximum power (normal working voltage)
    isc_a: float           # Short-circuit current — the HIGHEST current
    imp_a: float           # Current at maximum power
    gamma_pmax: float      # Power temperature coefficient, per °C (e.g. -0.0035 = -0.35 %/°C)
    beta_voc: float        # Voc temperature coefficient, per °C (voltage RISES when cold) — used in Lesson 6
    alpha_isc: float       # Isc temperature coefficient, per °C (tiny)
    max_system_v: float = 1500.0   # Highest system voltage the panel's insulation is rated for (datasheet "max system voltage")

    @property
    def area_m2(self):
        return self.length_m * self.width_m

    @property
    def efficiency(self):
        """Fraction of sunlight turned into electricity at STC."""
        return self.pmax_w / (1000 * self.area_m2)


TYPICAL_550W_MONO_PERC = PanelDatasheet(
    name="Typical 550 W mono-PERC (144 half-cut cells)",
    pmax_w=550,
    length_m=2.278,
    width_m=1.134,
    voc_v=49.9,
    vmp_v=41.9,
    isc_a=14.0,
    imp_a=13.13,
    gamma_pmax=-0.0035,
    beta_voc=-0.0027,
    alpha_isc=0.00048,
)


@dataclass
class InverterDatasheet:
    """What the inverter datasheet says about its DC (panel-side) input. Used for string sizing (Lesson 6)."""
    name: str
    rated_ac_kw: float
    max_dc_v: float            # NEVER exceed this on the DC input (can destroy the inverter)
    mppt_min_v: float          # below this the inverter cannot track the panels' best point
    mppt_max_v: float          # above this it still works but cannot track (clips/derates)
    n_mppt: int                # number of independent MPPT trackers
    strings_per_mppt: int      # string inputs (connectors) per tracker
    max_current_per_mppt_a: float   # highest working current one tracker can handle
    max_isc_per_mppt_a: float       # highest short-circuit current one tracker can handle


# ⚠ ILLUSTRATIVE values in the usual range for a 100 kW three-phase string inverter — NOT a specific
# product. Before a real project, replace with the datasheet of the inverter the company actually buys.
TYPICAL_100KW_STRING_INVERTER = InverterDatasheet(
    name="Typical 100 kW three-phase string inverter (placeholder)",
    rated_ac_kw=100,
    max_dc_v=1100,
    mppt_min_v=200,
    mppt_max_v=1000,
    n_mppt=10,
    strings_per_mppt=2,
    max_current_per_mppt_a=30,
    max_isc_per_mppt_a=40,
)
