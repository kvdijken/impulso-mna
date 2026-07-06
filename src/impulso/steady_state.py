# Implements steady state detector
from enum import Enum

from dataclasses import dataclass
from abc import ABC, abstractmethod
from statistics import correlation
from typing import Protocol, Tuple, Optional, Dict, Type
import numpy as np
from numpy.typing import NDArray
from scipy.signal import correlate, correlation_lags, find_peaks

from quantiphy import Quantity

from .components.component import Context


type Signal = NDArray[np.float64] # Only 2D allowed


CONSTANT_STEADY_STATE = "constant"
PERIODIC_STEADY_STATE = "periodic"
AUTO_STEADY_STATE = "auto"


# Put it into a class for possible future functionality
class Registry():

    _registry: Dict[str, Type[SteadyState]]

    def __init__(self):
        self._registry = {}

    def register(self, cls: Type[SteadyState]) -> None:
        if self._registry.get(cls.__id__) is not None:
            raise ValueError(f"Class {cls} already registered as a steady state detector.")
        self._registry[cls.__id__] = cls

    def get(self, id: str) -> Type[SteadyState]:
        return self._registry[id]



class TransientResult(Protocol):
    '''
    Generic type for use during a transient simulation,
    and to store results after a simulation to return
    to the caller of the API function.
    '''

    def stop(self) -> bool:
        '''Return True if the simulation should stop, False otherwise.'''
        ...


class EndOfTimeResult(TransientResult):
    '''
    Result type for a transient simulation of a fixed
    time period
    '''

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
    too_soon: bool = False # is it too soon still to tell
    too_late: bool = False

    # Only relevant in case of steady state
    relative_error: float | str = "N\\A"
    absolute_error: float | str = "N\\A"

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
        s += f"  Absolute error: {self.absolute_error}\n"
        if self.estimated_period != "N\\A":
            s += f"  Estimated period: {Quantity(self.estimated_period,'s').render()}\n"
            f = 1/self.estimated_period # type: ignore
            s += f"  Estimated frequency: {Quantity(f,'Hz').render()}\n"
            s += f"  Correlation at estimated period: {self.correlation:.6f}\n"
            s += f"  Periods checked: {self.periods_checked}\n"
        return s



class SteadyState(ABC):

    __id__: str

    def __init__(self, *,
                 window: int = 100, # in samples
                 abs_tol: float = 1e-2, # absolute tolerance
                 rel_tol: float = 1e-2, # relative tolerance
                 after: float = 0, # in seconds
                 until: Optional[float] = None # in seconds
                 ):
        self._window = window
        self._rel_tol = rel_tol
        self._abs_tol = abs_tol
        self._after = after
        self._until = until

    def too_soon(self, ctx: Context) -> bool:
        # Is the current time before the "after" time? If so, return True
        return ctx.t < self._after

    def too_late(self, ctx: Context) -> bool:
        # Is the current time after the "until" time? If so, return True
        return self._until is not None and ctx.t > self._until

    def insufficient_data(self, ctx: Context, x: Signal) -> bool:
        # Check if there is sufficient data
        # second dimension is time
        return x.shape[1] < self._after / ctx.dt + self._window

    def prerequisites_met(self, ctx: Context, x: Signal) -> Tuple[bool, SteadyStateResult]:
        '''
        Checks if all prerequisites are met to check for steady state detection:
        - Has sufficient time passed to start (ctx.t >= self._after)?
        - Have there been sufficient samples sinces time self._after?
        - Isn't iut too late to check for steady state (ctx.t < self._until)?

        A prefilled SteadyStateResult is also returned
        - steady = False
        - window = # of samples at this moment
        - simulation_time = simulation time (in seconds)
        - signals = # of signals measured
        - too_soon = False, but True if it is too soon to detect (see above)
        - too_late = False, but True if it is too late (see above)
        '''
        if x.ndim != 2:
            raise ValueError("Expected a 2D array")

        # Check if the prerequisites for steady state detection are met
        if self.too_soon(ctx) or self.insufficient_data(ctx, x):
            return False, SteadyStateResult(window=self._window,
                                            simulation_time=ctx.t,
                                            signals=x.shape[0],
                                            too_soon=True)
        if self.too_late(ctx):
            return False, SteadyStateResult(window=self._window,
                                            simulation_time=ctx.t,
                                            signals=x.shape[0],
                                            too_late=True)
        return True, SteadyStateResult(window=self._window,
                                       simulation_time=ctx.t,
                                       signals=x.shape[0])

    @abstractmethod
    def steady_state(self,
                     x: Signal,
                     ctx: Context) -> SteadyStateResult:
        # first dimension is component
        # second dimension is time
        ...



class DCSteadyState(SteadyState):

    __id__: str = CONSTANT_STEADY_STATE

    def steady_state(self, x: Signal, ctx: Context) -> SteadyStateResult:
        met, result = self.prerequisites_met(ctx, x)
        if met:
            tail = x[:,-self._window:]
            std = np.std(tail,axis=1)
            result.steady = np.all(std < self._rel_tol) # pyright: ignore
            result.relative_error = np.max(std) # TODO: Is this correct?
        return result




class SteadyStateWithPeriodics(SteadyState):

    __id__: str = PERIODIC_STEADY_STATE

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

        # Find peaks in the correlation
        peaks, _ = find_peaks(corr_pos)

        if peaks.size == 0:
            # No peaks found, treat as DC
            return 0, 0.0

        # Noise in the signal may cause peaks as well.
        # Find the largest non-zero peak, that will
        # give us the period
        best_peak = peaks[np.argmax(corr_pos[peaks])]
        period_samples = lags_pos[best_peak]

        # Calculate the correlation at the detected period
        correlation = corr_pos[best_peak] / np.max(corr_pos)

        return period_samples, correlation # type: ignore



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
                last_period = tail[:,-period:]
                prev_period = tail[:,-2*period:-period]
                diff = np.abs(last_period - prev_period)
                result.steady = np.all(diff < self._rel_tol) # pyright: ignore


                result.relative_error = np.max(diff)
                result.estimated_period = period * ctx.dt
                result.periods_checked = 2
                result.correlation = correlation
        return result



registry = Registry()
registry.register(DCSteadyState)
registry.register(SteadyStateWithPeriodics)


