from typing import Tuple
import numpy as np
from numpy.typing import NDArray
from scipy.signal import correlate, correlation_lags, find_peaks
from scipy.interpolate import PchipInterpolator

from quantiphy import Quantity

from .components.component import Context
from .steady_state import SteadyState, SteadyStateResult, Signal



class SubsamplingDetector(SteadyState):
    '''Steady state detector for periodic signals with subsampling'''

    def _determine_period(self, x: Signal) -> Tuple[float, float]:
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
        lag = lags_pos[i] + delta

        period_samples = lag

        # Calculate the correlation at the detected period
        correlation = corr_pos[i] / np.max(corr_pos)

        return period_samples, correlation # type: ignore


    def steady(self,
               last: Signal,
               prev: Signal) -> bool:
        '''
        Small signals mostly use the absolute term.
        Large signals mostly use the relative term.
        '''
        diff_abs = np.abs(last - prev)
        rms_last = np.sqrt(np.mean(last**2, axis=1, keepdims=True))
        return np.all(diff_abs < self._abs_tol + self._rel_tol * rms_last) # type: ignore


    def steady_state(self, x: Signal, ctx: Context) -> SteadyStateResult:
        met, result = self.prerequisites_met(ctx, x)
        if met:
            # Get the data to test for steady state
            tail = x[:,-self._window:]

            # Try to determine the period of the signal
            period, correlation = self._determine_period(tail) # period is in samples, not seconds

            # TODO: maybe report as no period detected?
            if period == 0:
                # No period found, treat as DC
                std = np.std(tail,axis=1)
                result.steady = np.all(std < self._rel_tol) # pyright: ignore
                result.relative_error = np.max(std)
            elif period > self._window // 2:
                # Period is too long, treat as DC
                std = np.std(tail,axis=1)
                result.steady = np.all(std < self._rel_tol) # pyright: ignore
                result.relative_error = np.max(std)
            else:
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

                if True:
                    diff_abs = np.abs(last - prev)
                    rms_last = np.sqrt(np.mean(last**2, axis=1, keepdims=True))
                    relative_error = np.abs(diff_abs) / np.maximum(rms_last, 1e-12) # protect against divbyzero
                    result.relative_error = np.max(relative_error)
#                    result.steady = result.relative_error < self._rel_tol # type: ignore
#                    result.steady = np.all(diff_abs < self._rel_tol) # pyright: ignore
                    result.steady = np.all(diff_abs < self._abs_tol + self._rel_tol * rms_last) # type: ignore

                    # TODO implement abs_tol and rel_tol

                else:
                    # First calculate the absolute difference
                    diff_abs = np.abs(last - prev)

                    # Then make it relative (dimensionless)
                    diff_rel = diff_abs / np.abs(last)

                    # Collect the results
                    result.steady = np.all(diff_abs < self._rel_tol) # pyright: ignore
                    result.relative_error = np.max(diff_abs)
                result.estimated_period = period * ctx.dt
                result.periods_checked = 2
                result.correlation = correlation
        return result


