import numpy as np

from ...components.component import Context
from .steady_state_detector import SteadyStateDetector, SteadyStateAnalysisStatus, Signal, registry


CONSTANT_STEADY_STATE = "dc_detector"

class DCSteadyStateDetector(SteadyStateDetector):
    '''
    Implements a steady state detector to check for DC
    steady state. Oscillations are not allowed for this
    detector.
    '''
    __id__: str = CONSTANT_STEADY_STATE

    def steady_state(self, x: Signal, ctx: Context) -> SteadyStateAnalysisStatus:
        met, result = self.prerequisites_met(ctx, x.shape[1], x.shape[0])
        if met:
            tail = x[:,-self._window:]
            std = np.std(tail,axis=1)
            result.steady = np.all(std < self._rel_tol) # pyright: ignore
            result.relative_error = np.max(std)
        return result


registry.register(DCSteadyStateDetector)
