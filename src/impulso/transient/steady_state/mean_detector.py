'''
Detects steady state by comparing the mean of
two windows of length self._window/2.

This may be useful for noisy signals on top
of a slowly changing signal.
'''
from dataclasses import dataclass

import numpy as np

from ...components.component import Context
from .steady_state_detector import SteadyStateDetector, SteadyStateAnalysisStatus, Signal, registry


MEAN_STEADY_STATE: str = "mean_detector"

@dataclass
class MeanSteadyStateAnalysisStatus(SteadyStateAnalysisStatus):
    mean: str | float = "N\\A"


class MeanSteadyStateDetector(SteadyStateDetector):

    __id__: str = MEAN_STEADY_STATE

    def steady_state(self, x: Signal, ctx: Context) -> MeanSteadyStateAnalysisStatus:
        met, result = self.prerequisites_met(ctx, x, MeanSteadyStateAnalysisStatus)
        if met:
            half = self._window // 2
            mean_last = np.mean(x[:,-half:])
            mean_prev = np.mean(x[:,-2*half:-half])
            mean_diff = np.abs(mean_last - mean_prev)
            print(mean_diff)
            result.steady = mean_diff < self._abs_tol
            result.relative_error = mean_diff / mean_last
            result.mean = mean_last # type: ignore
        return result # type: ignore


registry.register(MeanSteadyStateDetector)
