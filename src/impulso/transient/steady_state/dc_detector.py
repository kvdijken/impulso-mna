from typing import Type

import numpy as np
from quantiphy import Quantity

from ...components.component import Context
from .steady_state_detector import SteadyStateDetector, SteadyStateAnalysisStatus, Signals, registry


DC_STEADY_STATE = "dc_detector"

class DCSteadyStateAnalysisStatus(SteadyStateAnalysisStatus):

    std: np.ndarray | None = None # 1D, per signal, standard deviation of the observation window

    def __str__(self) -> str:
        s = super().__str__()
        if self.max_absolute_error_component:
            s += f"  Signal with highest absolute error: {self.voltage_current(self.max_absolute_error_component)}\n"
            u = self._units(self.max_absolute_error_component)
            s += f"    Absolute error (STD): {Quantity(self.max_absolute_error,units=u).render()}\n"
        return s
    

class DCSteadyStateDetector(SteadyStateDetector):
    '''
    Implements a steady state detector to check for DC
    steady state. Oscillations are not allowed for this
    detector.
    '''
    __id__: str = DC_STEADY_STATE
    status_class: Type[SteadyStateAnalysisStatus] = DCSteadyStateAnalysisStatus

    def steady_state(self, x: Signals, ctx: Context) -> SteadyStateAnalysisStatus:
        result: DCSteadyStateAnalysisStatus = ctx.result

        std = np.std(x,axis=1)
        result.steady = np.all(std < self._abs_tol) # pyright: ignore
        result.std = std

        # Find the signal with the largest absolute error
        result.idx_max_abs = (idx := np.argmax(std))
        result.max_absolute_error_component = ctx.signal_info[idx]
        result.max_absolute_error = std[idx]

        return result


registry.register(DCSteadyStateDetector)
