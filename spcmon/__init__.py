"""spcmon - statistical process control for production lines.

Shewhart X̄-R / X̄-S / I-MR charts, Western Electric run rules, CUSUM and EWMA,
capability indices and an offline (or Claude) advisor, with a streaming monitor for
edge devices.
"""

from .capability import Capability, capability
from .charts import ControlLimits, Limits, estimate_limits, limits_from_standard, phase1_limits
from .monitor import Alarm, Analysis, SPCMonitor, analyze

__version__ = "0.1.0"

__all__ = [
    "Alarm", "Analysis", "Capability", "ControlLimits", "Limits", "SPCMonitor", "analyze",
    "capability", "estimate_limits", "limits_from_standard", "phase1_limits", "__version__",
]
