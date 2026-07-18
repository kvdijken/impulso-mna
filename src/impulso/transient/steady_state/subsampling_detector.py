from typing import Tuple
import numpy as np

import scipy
from scipy.signal import correlate, correlation_lags, find_peaks
from scipy.interpolate import PchipInterpolator

from ...components.component import Context
from .steady_state_detector import SteadyStateDetector, SteadyStateAnalysisStatus, Signal, registry


SUBSAMPLING_STEADY_STATE = "subsampling_detector"


class SubsamplingDetector(SteadyStateDetector):
    '''Steady state detector for oscillating signals with subsampling'''

    __id__: str = SUBSAMPLING_STEADY_STATE


    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        _lags = correlation_lags(self._window, self._window)
        self._mask = _lags > 0
        self._lags_pos = _lags[self._mask]

    def _determine_period(self, x: Signal) -> Tuple[float, float]:
        '''
                                                    ^^^ samples
                                                           ^^^ auto correlation

        Determine the period of the signal using autocorrelation.
        Returns the period in samples (can be fractional) and
        the correlation at that period.
        If no period is found, returns (0, 0.0).
        '''

        # Determine the period of the signal using autocorrelation

        if False:
            # Prepare a 1D auto correlation matrix
            corr_pos = np.zeros(2*len(x[0])-1)[self._mask]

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
                corr_pos += scipy.signal.correlate(y, y)[self._mask]
        else:
            # Remove DC component
            y = x - np.mean(x, axis=1, keepdims=True)

            # Normalize to unit variance
            std = np.std(y, axis=1, keepdims=True)
            std[std == 0] = 1
            y /= std

            # Correlate all rows simultaneously
            corr = scipy.signal.correlate(y, y)
            # Sum over the row dimension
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

        # Subsampling
        y1 = corr_pos[i-1]
        y2 = corr_pos[i]
        y3 = corr_pos[i+1]
        delta = 0.5 * (y1 - y3) / (y1 - 2*y2 + y3)
#        lag = lags_pos[i] + delta
        lag = self._lags_pos[i] + delta

        period_samples = lag

        # Calculate the correlation at the detected period
        correlation = corr_pos[i] / np.max(corr_pos)

        return period_samples, correlation # type: ignore


    def steady_state(self, x: Signal, ctx: Context) -> SteadyStateAnalysisStatus:
        met, result = self.prerequisites_met(ctx, x)
        if met:
            # Get the data to test for steady state
            tail = x[:,-self._window:]

            # Try to determine the period of the signal
            period, correlation = self._determine_period(tail) # period is in samples (can be fractional), not seconds

            # Compare the last period with the previous period
            # If the difference is below tolerance, we are in
            # steady state

            # period is a subsampled period
            t = np.arange(tail.shape[1]) # time axis, 1D

            # Create a function to calculate the signal in
            # the previous period at subsample times.
            interp_fn = PchipInterpolator(t, tail, axis=1)

            # Only compare the parts of the signal where both
            # signals are inside the original window, so no
            # extrapolation occurs.
            valid = t >= period

            # Create the shifted signal (previous period)
            # at subsample intervals, within the valid range
            prev = interp_fn(t[valid] - period)

            # Last period within the valid range
            last = tail[:,valid]

            # Check if the shifted previous period and the
            # last period (only in valid range) overlap

            diff_abs = np.abs(last - prev)
            rms_last = np.sqrt(np.mean(last**2, axis=1, keepdims=True))
            relative_error = np.abs(diff_abs) / np.maximum(rms_last, 1e-12) # protect against divbyzero

            result.relative_error = np.max(relative_error)
            result.steady = np.all(diff_abs < self._abs_tol + self._rel_tol * rms_last) # type: ignore
            result.estimated_period = period * ctx.dt
            result.periods_checked = 2
            result.correlation = correlation
        return result



registry.register(SubsamplingDetector)
