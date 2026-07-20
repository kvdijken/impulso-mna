from typing import Tuple

import numpy as np
from scipy.signal import correlate, correlation_lags, find_peaks

from ...components.component import Context
from .steady_state_detector import SteadyStateDetector, SteadyStateAnalysisStatus, Signal, registry


OSCILLATING_STEADY_STATE = "oscillating_detector"

class OscillatingSteadyStateDetector(SteadyStateDetector):

    __id__: str = OSCILLATING_STEADY_STATE

    def _determine_period(self, x: Signal) -> Tuple[int, float]:
        '''
        Determine the period of the signal using autocorrelation.
        Returns the period in samples and the correlation at that period.
        If no period is found, returns (0, 0.0).
        '''

        # Determine the period of the signal using autocorrelation

        # Prepare a auto correlation matrix
        corr = np.zeros(2*len(x[0])-1)

        # Calculate the autocorrelation for each relevant signal (each row of x)
        # and sum them up to get a combined autocorrelation
        for i in range(x.shape[0]):
            # Remove the mean because the DC component otherwise
            # dominates the autocorrelation and can obscure the
            # periodic structure.
            y = x[i] - np.mean(x[i])
            # Normalize the signal to have unit variance to avoid scaling issues
            y /= np.std(y) if np.std(y) != 0 else 1
            # Add the autocorrelation of the current signal to the combined
            # autocorrelation
            c = correlate(y, y, mode='full')
            corr += c

        lags = correlation_lags(self._window, self._window)

        # Keep only positive lags
        mask = lags > 0
        corr_pos = corr[mask]
        lags_pos = lags[mask]

        # Find peaks in the correlation
        peaks, _ = find_peaks(corr_pos)

        if peaks.size == 0:
            # No peaks found, treat as DC
            return 0, 0.0

        # Noise in the signal may cause peaks as well.
        # Find the largest non-zero peak, that will
        # give us the period
        i = peaks[np.argmax(corr_pos[peaks])]
        period_samples = lags_pos[i]

        # Calculate the correlation at the detected period
        correlation = corr_pos[i] / np.max(corr_pos)

        return period_samples, correlation # type: ignore



    def steady_state(self, x: Signal, ctx: Context) -> SteadyStateAnalysisStatus:
        met, result = self.prerequisites_met(ctx, x.shape[1], x.shape[0])
        if met:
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
