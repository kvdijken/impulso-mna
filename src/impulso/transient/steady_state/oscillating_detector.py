from typing import Tuple

import numpy as np
from scipy.signal import correlate, correlation_lags, find_peaks

from ...components.component import Context
from .steady_state_detector import SteadyStateDetector, SteadyStateAnalysisStatus, Signal, registry


OSCILLATING_STEADY_STATE = "oscillating_detector"

class OscillatingSteadyStateDetector(SteadyStateDetector):

    __id__: str = OSCILLATING_STEADY_STATE

    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        _lags = correlation_lags(self._window, self._window)
        self._mask = _lags > 0
        self._lags_pos = _lags[self._mask]

    def _determine_period(self, x: Signal) -> Tuple[int, float]:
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


    def steady_state(self, x: Signal, ctx: Context) -> SteadyStateAnalysisStatus:
        result = ctx.result
        # Get the data to test for steady state
        tail = x[:,-self._window:]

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
            result.relative_error = np.max(diff_abs)
            result.estimated_period = period * ctx.dt
            result.periods_checked = 2
            result.correlation = correlation
        return result



registry.register(OscillatingSteadyStateDetector)
