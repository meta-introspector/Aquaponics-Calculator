"""Core algorithms for aquaponics analytics."""

from .alerts import Alert, check_threshold, calculate_warn_range
from .filters import hampel_filter, ewma
from .water import nh3_fraction, do_saturation, tan_capacity_q10
from .dynamics import cstr_concentration
from .growth import tgc_growth
from .kpis import survival_rate, condition_factor, feed_conversion_ratio

__all__ = [
    "Alert", "check_threshold", "calculate_warn_range",
    "hampel_filter", "ewma", "nh3_fraction", "do_saturation",
    "tan_capacity_q10", "cstr_concentration", "tgc_growth",
    "survival_rate", "condition_factor", "feed_conversion_ratio",
]

