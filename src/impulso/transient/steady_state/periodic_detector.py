from typing import Tuple, Type
from dataclasses import dataclass

import numpy as np
from scipy.signal import correlate, correlation_lags, find_peaks

from quantiphy import Quantity

from ...components.component import Context, Component
from .steady_state_detector import SteadyStateDetector, SteadyStateAnalysisStatus, Signals, registry


PERIODIC_STEADY_STATE = "oscillating_detector"

@dataclass
class PeriodicSteadyStateAnalysisStatus(SteadyStateAnalysisStatus):
    frequency: str | float = "N\\A"
    correlation: float | str = "N\\A"
    period: float | str = "N\\A" # in seconds, not samples
    periods_checked: int | str = "N\\A" # number of periods checked

    # for debugging:
    rms_last: float | str = "N\\A"
    abs_diff: float | str = "N\\A"
    rel_err: float | str = "N\\A"
    critical: Component = None
    idx_critical: int = None
    margin: float = 0

    def __str__(self):
        s = super().__str__()
        if self.period != "N\\A":
            s += f"  Estimated period: {Quantity(self.period,'s').render()}\n"
            frequency = 1 / self.period # type: ignore
            s += f"  Estimated frequency: {Quantity(frequency,'Hz').render()}\n"
            s += f"  Correlation at estimated period: {self.correlation:.6f}\n"
            s += f"  Periods checked: {self.periods_checked}\n"
#            s += f"  Max. absolute difference: {self.abs_diff}\n"
#            s += f"  RMS: {self.rms_last}\n"
#            s += f"  Relative error per signal: {self.rel_err}\n"
            s += f"  Critical component (smallest tolerance margin): {self.critical.id}\n"
            u = self._units(self.critical)
            s += f"    Absolute error: {Quantity(self.abs_diff[self.idx_critical],units=u).render()}\n"
            s += f"    RMS: {Quantity(self.rms_last[self.idx_critical],units=u).render()}\n"
            s += f"    Relative error: {self.abs_diff[self.idx_critical] / self.rms_last[self.idx_critical]}\n"
            s += f"    Remaining margin: {Quantity(self.margin,units=u).render()}\n"
        return s


class PeriodicSteadyStateDetector(SteadyStateDetector):

    __id__: str = PERIODIC_STEADY_STATE

    status_class: Type[SteadyStateAnalysisStatus] = PeriodicSteadyStateAnalysisStatus

    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        _lags = correlation_lags(self._window, self._window)
        self._mask = _lags > 0
        self._lags_pos = _lags[self._mask]

    def _determine_period(self, x: Signals) -> Tuple[int, float]:
        '''
        Determine the period of the signal using autocorrelation.
        Returns the period in samples and the correlation at that period.
        If no period is found, returns (0, 0.0).
        '''
        # Remove DC component
        y = x - np.mean(x, axis=1, keepdims=True)

        # Normalize to unit variance
        std = np.std(y, axis=1, keepdims=True)
        std[std == 0] = 1
        y /= std

        # Correlate all rows simultaneously
        corr = correlate(y, y)

        # Keep only the autocorrelation row
        corr_pos = corr[y.shape[0] - 1][self._mask]

        # Find peaks in the correlation
        peaks, _ = find_peaks(corr_pos) # indices of the peaks in corr_pos

        if peaks.size == 0:
            # No peaks found, treat as DC
            return 0, 0.0

        # Noise in the signal may cause peaks as well.
        # Find the largest non-zero peak, that will
        # give us the period
        i = peaks[np.argmax(corr_pos[peaks])] # index of the highest peak in corr_pos

        lag = self._lags_pos[i] # unit: samples

        # Calculate the correlation at the detected period
        correlation = corr_pos[i] / np.max(corr_pos)

        return lag, correlation # type: ignore


    def steady_state(self, x: Signals, ctx: Context) -> SteadyStateAnalysisStatus:
        result: PeriodicSteadyStateAnalysisStatus = ctx.result # type: ignore
        # Get the data to test for steady state
#        tail = x[:,-self._window:]
        tail = x

        # Try to determine the period of the signal
        period, correlation = self._determine_period(tail) # period is in samples, not seconds

        if (period > 0) and (period <= self._window // 2):
            # Compare the last period with the previous period
            # If the difference is below tolerance, we are in
            # steady state
            last = tail[:,-period:]
            prev = tail[:,-2*period:-period]
            diff_abs = np.abs(last - prev)
            rms_last = np.sqrt(np.mean(last**2, axis=1, keepdims=True))

            result.steady = np.all(diff_abs < self._abs_tol + self._rel_tol * rms_last) # type: ignore
            result.max_relative_error = np.max(diff_abs)
            result.period = period * ctx.dt
            result.periods_checked = 2
            result.correlation = correlation

            # for debugging
            result.rms_last = rms_last
            result.abs_diff = diff_abs

        return result



registry.register(PeriodicSteadyStateDetector)
