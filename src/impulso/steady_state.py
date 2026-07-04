# Implements steady state detector

from dataclasses import dataclass
from statistics import correlation
from typing import Protocol, Tuple, Optional
import numpy as np
from numpy.typing import NDArray
from scipy.signal import correlate, correlation_lags, find_peaks

from quantiphy import Quantity

from .components.component import Context


type Signal = NDArray[np.float64] # Only 2D allowed



class TransientResult(Protocol):
    def stop(self) -> bool:
        '''Return True if the simulation should stop, False otherwise.'''
        ...

class EndOfTimeResult(TransientResult):
    _endoftime: bool = False

    def __init__(self, endoftime: bool):
        self._endoftime = endoftime

    def stop(self):
        return self._endoftime

@dataclass
class SteadyStateResult(TransientResult):
    window: int # samples
    simulation_time: float # seconds
    signals: int # number of signals (components) in the steady-state detection

    steady: bool = False # reached steady state or not
    too_soon: bool = True # is it too soon still to tell
    too_late: bool = False

    # Only relevant in case of steady state
    relative_error: float | str = "N\\A"

    # For periodic signals only
    correlation: float | str = "N\\A"
    estimated_period: float | str = "N\\A" # in seconds, not samples
    periods_checked: int | str = "N\\A" # number of periods checked

    def stop(self) -> bool:
        return self.steady or self.too_late

    def __str__(self) -> str:
        s = f"Steady state detection result:\n"
        s += f"  Too soon: {self.too_soon}\n"
        s += f"  Too late: {self.too_late}\n"
        s += f"  Steady state reached: {self.steady}\n"
        s += f"  Simulation time: {Quantity(self.simulation_time,'s').render()}\n"
        s += f"  Signals checked: {self.signals}\n"
        s += f"  Window size: {self.window} samples\n"
        s += f"  Relative error: {self.relative_error}\n"
        if self.estimated_period != "N\\A":
            s += f"  Estimated period: {Quantity(self.estimated_period,'s').render()}\n"
            f = 1/self.estimated_period # type: ignore
            s += f"  Estimated frequency: {Quantity(f,'Hz').render()}\n"
            s += f"  Correlation at estimated period: {self.correlation:.6f}\n"
            s += f"  Periods checked: {self.periods_checked}\n"
        return s



class SteadyState(Protocol):

    def steady_state(self, x: Signal, ctx: Context) -> SteadyStateResult:
        # first dimension is component
        # second dimension is time
        ...


class DCSteadyState(SteadyState):

    def __init__(self, *,
                 window: int = 100,
                 tol: float = 1e-2,
                 after: Optional[float] = None,
                 until: Optional[float] = None):
        self._window = window
        self._tol = tol
        self._after = after
        self._until = until

    def steady_state(self, x: Signal, ctx: Context) -> SteadyStateResult:
        if x.ndim != 2:
            raise ValueError("Expected a 2D array")

        result = SteadyStateResult(window=self._window,
                                   simulation_time=ctx.t,
                                   signals=x.shape[0])

        # Check if there is sufficient data
        # second dimension is time
        if x.shape[1] < self._window:
            # Insufficient data
            return result
        else:
            result.too_soon = False

        # Is it too late to consider steady state? If so, return False
        if self._until is not None and ctx.t > self._until:
            result.too_late = True
            return result

        tail = x[:,-self._window:]
        std = np.std(tail,axis=1)
        result.steady = np.all(std < self._tol) # pyright: ignore
        result.relative_error = np.max(std) # TODO: Is this correct?
        return result




class SteadyStateWithPeriodics(SteadyState):

    def __init__(self, *,
                 window: int = 100,
                 tol: float = 1e-2,
                 after: Optional[float] = None,
                 until: Optional[float] = None):
        self._window = window
        self._tol = tol
        self._after = after
        self._until = until

    def _determine_period(self, x: Signal) -> Tuple[int, float]:
        '''
        Determine the period of the signal using autocorrelation.
        Returns the period in samples and the correlation at that period.
        If no period is found, returns (0, 0.0).
        '''

        # Determine the period of the signal using autocorrelation
        # side-effect: x will be changed!

        # The unit of the period is samples, not seconds. To convert
        # to seconds, multiply by dt.

        # Remove the mean because the DC component otherwise
        # dominates the autocorrelation and can obscure the
        # periodic structure.
        x -= np.mean(x)

        corr = np.zeros(2*len(x[0])-1)

        # Calculate the autocorrelation for each relevant signal (each row of x)
        # and sum them up to get a combined autocorrelation
        for i in range(x.shape[0]):
            # Normalize the signal to have unit variance to avoid scaling issues
            y = x[i]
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

        # Find peaks
        peaks, _ = find_peaks(corr_pos)

        if peaks.size == 0:
            # No peaks found, treat as DC
            return 0, 0.0

        # Noise in the signal may cause peaks as well.
        # Find the larrgest non-zero peak, that will
        # give us the period
        best_peak = peaks[np.argmax(corr_pos[peaks])]
        period_samples = lags_pos[best_peak]

        # First peak corresponds to one period
        period_samples = lags_pos[peaks[0]]

        # Calculate the correlation at the detected period
        correlation = corr_pos[best_peak] / np.max(corr_pos)

        return period_samples, correlation # type: ignore



    def steady_state(self, x: Signal, ctx: Context) -> SteadyStateResult:
        if x.ndim != 2:
            raise ValueError("Expected a 2D array")

        result = SteadyStateResult(window=self._window,
                                   steady=False,
                                   simulation_time=ctx.t,
                                   signals=x.shape[0])

        # Check if there is sufficient data
        # second dimension is time
        if x.shape[1] < self._window:
            # Insufficient data
            return result
        else:
            result.too_soon = False

        # Is it too late to consider steady state? If so, return False
        if self._until is not None and ctx.t > self._until:
            result.too_late = True
            return result

        # Get the data to test for steady state
        tail = x[:,-self._window:]

        # Try to determine the period of the signal
        period, correlation = self._determine_period(tail) # period is in samples, not seconds

        if period == 0:
            # No period found, treat as DC
            std = np.std(tail,axis=1)
            result.steady = np.all(std < self._tol) # pyright: ignore
            result.relative_error = np.max(std)
            return result
        elif period > self._window // 2:
            # Period is too long, treat as DC
            std = np.std(tail,axis=1)
            result.steady = np.all(std < self._tol) # pyright: ignore
            result.relative_error = np.max(std)
            return result
        else:
            # Compare the last period with the previous period
            # If the difference is below tolerance, we are in
            # steady state
            last_period = tail[:,-period:]
            prev_period = tail[:,-2*period:-period]
            diff = np.abs(last_period - prev_period)
            result.steady = np.all(diff < self._tol) # pyright: ignore
            result.relative_error = np.max(diff)
            result.estimated_period = period * ctx.dt
            result.periods_checked = 2
            result.correlation = correlation
            return result


