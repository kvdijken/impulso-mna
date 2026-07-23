'''
Detects steady state by comparing the mean of
two windows of length self._window/2.

This may be useful for noisy signals on top
of a slowly changing signal.
'''
from typing import Type
from dataclasses import dataclass

import numpy as np

from ...components.component import Context
from .steady_state_detector import SteadyStateDetector, SteadyStateAnalysisStatus, Signals, registry


MEAN_STEADY_STATE: str = "mean_detector"

@dataclass
class MeanSteadyStateAnalysisStatus(SteadyStateAnalysisStatus):
    mean: str | float = "N\\A"

    def __str__(self):
        s = super().__str__()
        s += f"  Mean value: {self.mean}\n"
        return s


class MeanSteadyStateDetector(SteadyStateDetector):
    '''
    Implements a steady state detector which checks
    if the mean values of all signals for the two
    halves of the detection window have changed
    within tolerances. This may allow for a periodic
    signal to be classified as steady state.

    This differs from the DCSteadyStateDetector
    which checks if the standard deviation of the
    signals within the detection period is within
    tolerance. This may a periodic signal never
    to be classified as steady state if its amplitude
    is above threshold.
    '''

    __id__: str = MEAN_STEADY_STATE
    status_class: Type[SteadyStateAnalysisStatus] = MeanSteadyStateAnalysisStatus

    def steady_state(self, x: Signals, ctx: Context) -> MeanSteadyStateAnalysisStatus:
        half = self._window // 2
        mean_last = np.mean(x[:,-half:], axis=1)
        mean_prev = np.mean(x[:,-2*half:-half], axis=1)
        mean_diff = np.abs(mean_last - mean_prev)
        rms = np.sqrt(np.mean(x**2, axis=1, keepdims=False)) # 1D, rms per signal
        rms = np.maximum(rms, 1e-12) # protect against divbyzero

        # TODO finish
        
        ctx.result.steady = np.all(mean_diff < self._abs_tol) # type: ignore
        ctx.result.relative_error = mean_diff / mean_last # type: ignore
        ctx.result.mean = mean_last # type: ignore
        return ctx.result # type: ignore


registry.register(MeanSteadyStateDetector)
