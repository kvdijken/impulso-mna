from typing import Optional
from random import gauss

from ..base import Analysis
from .source import VoltageSource
from ..components.component import Context, Stamper, HasAdmittance, LARGE_CONDUCTANCE


class WhiteNoise(VoltageSource, Stamper, HasAdmittance):
    """
    White noise source component.
    """

    def __init__(
        self,
        *,
        sigma: float,
        id: Optional[str] = None,
    ):
        super().__init__(voltage=sigma,id=id)

    def __component_typename__(self) -> str:
        return "GAUSS"

    def admittance(self, s: Optional[complex] = None) -> complex:
        """Calculate admittance (1/impedance) for AC analysis."""
        return LARGE_CONDUCTANCE

    def stamp(self, ctx: Context):
        i, j = ctx.idx_query_fn(self)
        augm = ctx.augm_query_fn(self)
        if i is not None:
            ctx.Y[i, augm] += 1
            ctx.Y[augm, i] -= 1
        if j is not None:
            ctx.Y[j, augm] -= 1
            ctx.Y[augm, j] += 1

        if ctx.analysis_type == Analysis.AC:
            ctx.z[augm] = 0 # volts
        else:
            ctx.z[augm] = gauss(0.0, self.voltage) # volts

    def current(self, ctx: Context) -> complex:
        idx = ctx.augm_query_fn(self)
        return ctx.x[idx]



