from typing import Optional
from random import random

from ..base import Analysis
from .source import VoltageSource
from ..components.component import Context, Stamper, HasAdmittance, LARGE_CONDUCTANCE


class RandomVoltageSource(VoltageSource, Stamper, HasAdmittance):

    """
    Voltage source component.
    """

    def __component_typename__(self) -> str:
        return "RNDVS"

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
            ctx.z[augm] = self.voltage * (random() - .5) # zero mean random voltage

    def current(self, ctx: Context) -> complex:
        idx = ctx.augm_query_fn(self)
        return ctx.x[idx]



