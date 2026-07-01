# Implements steady state detector

from typing import Protocol, Tuple
import numpy as np
from numpy.typing import NDArray
from scipy.signal import correlate, correlation_lags, find_peaks


type Signal = NDArray[np.float64] # Only 2D allowed


class SteadyState(Protocol):

    def steady_state(self, x: Signal) -> bool:
        # first dimension is component
        # second dimension is time
        ...


class DCSteadyState(SteadyState):

    def __init__(self, *,
                 window: int = 100,
                 tol: float = 1e-4):
        self._window = window
        self._tol = tol

    def steady_state(self, x: Signal) -> bool:
        if x.ndim != 2:
            raise ValueError("Expected a 2D array")

        # Check if there is sufficient data
        # second dimension is time
        if x.shape[1] < self._window:
            # Insufficient data
            return False

        tail = x[:,-self._window:]
        std = np.std(tail,axis=1)
        return np.all(std < self._tol) # pyright: ignore




class SteadyStateWithPeriodics(SteadyState):

    def __init__(self, *,
                 window: int = 100,
                 tol: float = 1e-4):
        self._window = window
        self._tol = tol

    def _determine_period(self, x: Signal) -> int:
        # Determine the period of the signal using autocorrelation
        # side-effect: x will be changed!

        # The unit of the period is samples, not seconds. To convert
        # to seconds, multiply by dt.

        # Remove the mean because the DC component otherwise
        # dominates the autocorrelation and can obscure the
        # periodic structure.
        x -= np.mean(x)

        # Compute the autocorrelation
        correlation = correlate(x,x)
        lags = correlation_lags(self._window, self._window)

        # Keep only positive lags
        mask = lags > 0
        correlation_pos = correlation[mask]
        lags_pos = lags[mask]

        # Find peaks
        peaks, _ = find_peaks(correlation_pos)

        # Noise in the signal may cause peaks as well.
        # Find the larrgest non-zero peak, that will
        # give us the period
        best_peak = peaks[np.argmax(correlation_pos[peaks])]
        period_samples = lags_pos[best_peak]

        # First peak corresponds to one period
        period_samples = lags_pos[peaks[0]]

        return period_samples

# CoPilot suggestion:
#        autocorr = np.correlate(x[0], x[0], mode='full')
#        autocorr = autocorr[autocorr.size // 2:]
         # Find the first peak in the autocorrelation
#        peaks = np.where((autocorr[1:-1] > autocorr[:-2]) & (autocorr[1:-1] > autocorr[2:]))[0] + 1
#        if len(peaks) == 0:
#            return 0  # No period found
#        return peaks[0]  # Return the first peak as the period


    def steady_state(self, x: Signal) -> bool:
        if x.ndim != 2:
            raise ValueError("Expected a 2D array")

        # Check if there is sufficient data
        # second dimension is time
        if x.shape[1] < self._window:
            # Insufficient data
            return False

        # Get the data to test for steady state
        tail = x[:,-self._window:]

        # Try to determine the period of the signal
        period = self._determine_period(tail)

        if period == 0:
            # No period found, treat as DC
            print("No period found, treating as DC")
            std = np.std(tail,axis=1)
            return np.all(std < self._tol) # pyright: ignore
        else:
            # Compare the last period with the previous period
            # If the difference is below tolerance, we are in
            # steady state
            print(f"Period found: {period} samples")
            last_period = tail[:,-period:]
            prev_period = tail[:,-2*period:-period]
            diff = np.abs(last_period - prev_period)
            print(f"Max difference between last two periods: {np.max(diff)}")
            return np.all(diff < self._tol) # type: ignore


