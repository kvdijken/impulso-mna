'''
Detects steady state by comparing the mean of
two windows of length self._window/2.

This may be useful for noisy signals on top
of a slowly changing signal.
'''
from typing import Type, Optional
from dataclasses import dataclass

import numpy as np
from numpy.typing import NDArray

from ...components.component import Context
from .steady_state_detector import SteadyStateDetector, SteadyStateAnalysisStatus, Signals, registry


MEAN_STEADY_STATE: str = "mean_detector"

@dataclass
class MeanSteadyStateAnalysisStatus(SteadyStateAnalysisStatus):
    mean: Optional[NDArray] = None

    def __str__(self):
        s = super().__str__()
        if self.mean is not None:
            # TODO: Is this usefull? Mean values for analysed
            # signals in steady state detection usually are
            # not the same as mean values for the metrics
            # in the circuit we are interested in.
            s += f"  Mean values: {self.mean}\n"
        return s


class MeanSteadyStateDetector(SteadyStateDetector):
    '''
    Implements a steady state detector which checks
    if the mean values for the two halves of the
    detection window have changed within tolerances.
    This may allow for a periodic signal to be
    classified as steady state.

    This different from the DCSteadyStateDetector
    which checks if the standard deviation of the
    signals within the detection period is within
    tolerance. This may a periodic signal never
    to be classified as steady state if its amplitude
    is above threshold.
    '''

    __id__: str = MEAN_STEADY_STATE
    status_class: Type[SteadyStateAnalysisStatus] = MeanSteadyStateAnalysisStatus

    def results(self,
                ctx: Context,
                error_metric: NDArray, # 1D, one value per signal
                rms: NDArray # 1D, one value per signal
                ) -> SteadyStateAnalysisStatus:
        result: SteadyStateAnalysisStatus = ctx.result # type: ignore

        relative_error = error_metric / rms # 1D, one value per signal

        # Calculate the margin between the absolute difference between the periods
        # and the maximum error per signal. This is later used for reporting on
        # the worst performing signal.
        max_error = self._abs_tol + self._rel_tol * rms # 1D, one value per signal
        margin = max_error - error_metric # 1D, one value per signal

        # Find the critical signal, the signal with the smallest margin
        critical = np.argmin(margin) # index of the smallest nmargin

        # Find the signal with the largest relative error
        idx = np.argmax(relative_error)
        result.max_relative_error_component = ctx.signal_info[idx]
        result.max_relative_error = relative_error[idx] # 0D, max relative error over all signals
        result.rms_max_rel_err_component = rms[idx]

        # Find the signal with the largest absolute error
        idx = np.argmax(error_metric)
        result.max_absolute_error_component = ctx.signal_info[idx]
        result.max_absolute_error = error_metric[idx]
        result.rms_max_abs_err_component = rms[idx]

        result.steady = np.all(margin > 0) # type: ignore

        result.abs_diff = error_metric
        result.rms_last = rms
        result.idx_critical = critical
        result.critical = ctx.signal_info[critical]
        result.margin = margin[critical]

        return result

    def steady_state(self, x: Signals, ctx: Context) -> MeanSteadyStateAnalysisStatus:
        # Calculate metric
        half = self._window // 2
        mean_last = np.mean(x[:,-half:],axis=1) # 1D, mean of 2nd halve per signal
        mean_prev = np.mean(x[:,-2*half:-half],axis=1) # 1D, mean of 1st halve per signal
        mean_diff = np.abs(mean_last - mean_prev) # 1D, difference between means of 1st and 2nd halves, per signal

        # Calculate RMS
        rms_last = np.sqrt(np.mean(x[:,-half:]**2, axis=1, keepdims=False)) # 1D, per signal
        rms_last = np.maximum(rms_last, 1e-12) # protect against divbyzero, 1D, per signal

        # Compute final result of this analysis
        ctx.result = self.results(ctx, mean_diff, rms_last)

        ctx.result.mean = mean_last # type: ignore

        return ctx.result # type: ignore


registry.register(MeanSteadyStateDetector)
