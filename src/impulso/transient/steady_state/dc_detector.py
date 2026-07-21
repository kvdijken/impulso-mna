from typing import Type

import numpy as np

from ...components.component import Context
from .steady_state_detector import SteadyStateDetector, SteadyStateAnalysisStatus, Signals, registry


DC_STEADY_STATE = "dc_detector"

class DCSteadyStateAnalysisStatus(SteadyStateAnalysisStatus):
    pass

class DCSteadyStateDetector(SteadyStateDetector):
    '''
    Implements a steady state detector to check for DC
    steady state. Oscillations are not allowed for this
    detector.
    '''
    __id__: str = DC_STEADY_STATE
    status_class: Type[SteadyStateAnalysisStatus] = DCSteadyStateAnalysisStatus

    def steady_state(self, x: Signals, ctx: Context) -> SteadyStateAnalysisStatus:
#        tail = x[:,-self._window:]
        tail = x
        std = np.std(tail,axis=1)
        ctx.result.steady = np.all(std < self._rel_tol) # pyright: ignore
        ctx.result.relative_error = np.max(std)
        return ctx.result


registry.register(DCSteadyStateDetector)
