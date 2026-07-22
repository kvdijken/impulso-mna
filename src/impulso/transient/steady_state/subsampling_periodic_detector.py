from typing import Tuple, Type
import numpy as np

import scipy
from scipy.signal import correlate, correlation_lags, find_peaks
from scipy.interpolate import PchipInterpolator

from ...components.component import Context
from .steady_state_detector import SteadyStateDetector, Signals, registry, SteadyStateAnalysisStatus
from .periodic_detector import PeriodicSteadyStateAnalysisStatus


SUBSAMPLING_STEADY_STATE = "subsampling_periodic_detector"


class SubsamplingDetector(SteadyStateDetector):
    '''Steady state detector for oscillating signals with subsampling'''

    __id__: str = SUBSAMPLING_STEADY_STATE
    status_class: Type[SteadyStateAnalysisStatus] = PeriodicSteadyStateAnalysisStatus

    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        _lags = correlation_lags(self._window, self._window)
        self._mask = _lags > 0
        self._lags_pos = _lags[self._mask]

    def _determine_period(self, x: Signals) -> Tuple[float, float]:
        '''
                                                    ^^^ lag in samples
                                                           ^^^ auto correlation

        Determine the period of the signal using autocorrelation.
        Returns the period in samples (can be fractional) and
        the correlation at that period.
        If no period is found, returns (0, 0.0).
        '''
        # Remove DC component
        y = x - np.mean(x, axis=1, keepdims=True)

        # Normalize to unit variance
        std = np.std(y, axis=1, keepdims=True)
        std[std == 0] = 1
        y /= std

        # Correlate all rows simultaneously
        corr = scipy.signal.correlate(y, y)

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

        # Subsampling
        y1 = corr_pos[i-1]
        y2 = corr_pos[i]
        y3 = corr_pos[i+1]
        delta = 0.5 * (y1 - y3) / (y1 - 2*y2 + y3)
        lag = self._lags_pos[i] + delta # unit: samples

        # Calculate the correlation at the detected period
        correlation = corr_pos[i] / np.max(corr_pos)

        return lag, correlation # type: ignore


    def steady_state(self, x: Signals, ctx: Context) -> PeriodicSteadyStateAnalysisStatus:
        result: PeriodicSteadyStateAnalysisStatus = ctx.result # type: ignore
        # Get the data to test for steady state
#        tail = x[:,-self._window:]
        tail = x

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

        # Per signal calculations:
        diff_abs = np.abs(last - prev) # 2D, window values per signal
        max_diff = np.max(diff_abs, axis=1, keepdims=False) # 1D, per signal
        rms_last = np.sqrt(np.mean(last**2, axis=1, keepdims=False)) # 1D, per signal
        rms_last = np.maximum(rms_last, 1e-12) # protect against divbyzero, 1D, per signal
        relative_error = max_diff / rms_last # 2D, one value per signal

        # Calculate the margin between the absolute difference between the periods
        # and the maximum error per signal. This is later used for reporting on
        # the worst performing signal.
        max_error = self._abs_tol + self._rel_tol * rms_last # per signal
        margin = max_error - max_diff # per signal

        # Find the critical signal, the signal with the smallest margin
        critical = np.argmin(margin) # index of the smallest nmargin

        # Find the signal with the largest relative error
        idx = np.argmax(relative_error)
        result.max_relative_error_component = ctx.signal_info[idx]
        result.max_relative_error = relative_error[idx] # 0D, max relative error over all signals
        result.rms_max_rel_err_component = rms_last[idx]

        # Find the signal with the largest absolut error
        idx = np.argmax(max_diff)
        result.max_absolute_error_component = ctx.signal_info[idx]
        result.max_absolute_error = max_diff[idx]
        result.rms_max_abs_err_component = rms_last[idx]

        result.steady = np.all(margin > 0) # type: ignore
        result.period = period * ctx.dt
        result.periods_checked = 2
        result.correlation = correlation

        # for debugging:
        result.rms_last = rms_last.flatten()
        result.abs_diff = np.max(diff_abs,axis=1,keepdims=True).flatten()
        result.rel_err = (result.abs_diff / result.rms_last).flatten()
        result.idx_critical = critical
        result.critical = ctx.signal_info[critical]
        result.margin = margin[critical]

        return result



registry.register(SubsamplingDetector)
