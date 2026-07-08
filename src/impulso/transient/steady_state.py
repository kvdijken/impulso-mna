# Implements steady state detector
# Two detectors are implemented here
# - for DC
# - for oscillating circuit (may be on top of DC)

from enum import Enum
from dataclasses import dataclass
from abc import ABC, abstractmethod
from typing import Tuple, Optional, Dict, Type, List
import numpy as np
from numpy.typing import NDArray
from scipy.signal import correlate, correlation_lags, find_peaks

from quantiphy import Quantity

from ..components.component import Context, Component
from ..components.capacitor import Capacitor
from ..components.inductor import Inductor
from .base import TransientAnalysisStatus
from ..circuit import Circuit
from ..acdc import Statistics, Current, Node
from ..pivot import *
from ..helpers import print_function_parameters
from .until import API_solve_transient_until



type Signal = NDArray[np.float64] # Only 2D allowed


CONSTANT_STEADY_STATE = "constant"
OSCILLATING_STEADY_STATE = "oscillating"
AUTO_STEADY_STATE = "auto"


# Put it into a class for possible future functionality
class SteadyStateDetectorRegistry():

    _registry: Dict[str, Type[SteadyStateDetector]]

    def __init__(self):
        self._registry = {}

    def register(self, cls: Type[SteadyStateDetector]) -> None:
        if self._registry.get(cls.__id__) is not None:
            raise ValueError(f"Class {cls} already registered as a steady state detector.")
        self._registry[cls.__id__] = cls

    def get(self, id: str) -> Type[SteadyStateDetector]:
        return self._registry[id]



@dataclass
class SteadyStateAnalysisStatus(TransientAnalysisStatus):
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

    def should_stop(self) -> bool:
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



class SteadyStateDetector(ABC):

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

    def prerequisites_met(self, ctx: Context, x: Signal) -> Tuple[bool, SteadyStateAnalysisStatus]:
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
            return False, SteadyStateAnalysisStatus(window=self._window,
                                            simulation_time=ctx.t,
                                            signals=x.shape[0],
                                            too_soon=True)
        if self.too_late(ctx):
            return False, SteadyStateAnalysisStatus(window=self._window,
                                            simulation_time=ctx.t,
                                            signals=x.shape[0],
                                            too_late=True)
        return True, SteadyStateAnalysisStatus(window=self._window,
                                       simulation_time=ctx.t,
                                       signals=x.shape[0])

    @abstractmethod
    def steady_state(self,
                     x: Signal,
                     ctx: Context) -> SteadyStateAnalysisStatus:
        # first dimension is component
        # second dimension is time
        ...



class DCSteadyStateDetector(SteadyStateDetector):
    '''
    Implements a steady state detector to check for DC
    steady state. Oscillations are not allowed for this
    detector.
    '''

    __id__: str = CONSTANT_STEADY_STATE

    def steady_state(self, x: Signal, ctx: Context) -> SteadyStateAnalysisStatus:
        met, result = self.prerequisites_met(ctx, x)
        if met:
            tail = x[:,-self._window:]
            std = np.std(tail,axis=1)
            result.steady = np.all(std < self._rel_tol) # pyright: ignore
            result.relative_error = np.max(std) # TODO: Is this correct?
        return result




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
                last = tail[:,-period:]
                prev = tail[:,-2*period:-period]
                diff_abs = np.abs(last - prev)

                result.steady = np.all(diff_abs < self._abs_tol + self._rel_tol * rms_last) # type: ignore
                result.relative_error = np.max(diff_abs)
                result.estimated_period = period * ctx.dt
                result.periods_checked = 2
                result.correlation = correlation
        return result



def API_solve_transient_until_steady_state(circuit: Circuit,
                                       dt: float,
                                       *,
                                       show_output: bool = False,
                                       stats: Optional[Statistics] = None,
                                       detector_id: str,
                                       window: Optional[int] = None, # number of timesteps to consider for steady state detection
                                       window_time: Optional[float] = None, # time (in seconds)to consider for steady state detection (use either window or window_time, not both)
                                       after: float = 0, # time (in seconds) to wait before starting steady state detection
                                       until: Optional[float] = None, # time (in seconds) to stop the simulation after (even if steady state is not reached)
                                       abs_tol: float = 1e-2,
                                       rel_tol: float = 1e-2
                                       ) -> Tuple[NDArray,          # time
                                                  Dict[Node,            # node
                                                          List[float]],   # voltage over time
                                                  Dict[str|Component, # component
                                                          List[Current]],    # current over time
                                                  TransientAnalysisStatus
                                                  ]:

    _detector: SteadyStateDetector
    _first_time: bool = True # flag for first time initialisation
    _capacitors: List[Capacitor] # all capacitors in the circuit
    _inductors: List[Inductor] # all inductors in the circuit
    _rows: int # sum of the number of capacitors and inductors, to build a history array
    _nodes: List[Tuple[Node,Node]] # capacitor nodes, used to calculate cap voltage history
    _current_history: List[int] # augmented index for the inductors

    def initialise(ctx: Context) -> None:
        ''' One time initialisation for the steady state detector.
        Collects all capacitors and inductors, and creates a
        nodes-list for all capacitor nodes.'''
        nonlocal _capacitors, _inductors, _rows, _nodes, _current_history

        # Collect all capacitors and inductors
        _capacitors = circuit.all_of_type(Capacitor) # pyright: ignore
        _inductors = circuit.all_of_type(Inductor) # pyright: ignore

        # Collect the inductor current history locations
        _current_history = []
        for ind in _inductors:
            k = ctx.augm_query_fn(ind)
            _current_history.append(k)

        # Collect the capcitor nodes. From these the voltages over
        # the capacitors can be calculated later. There is no
        # history recorded for the capcitor voltages, only for
        # the node voltages.
        _nodes = []
        for cap in _capacitors:
            i, j = ctx.nodes_query_fn(cap)
            _nodes.append((i,j))

        _rows = len(_inductors) + len(_capacitors)
        if _rows == 0:
            raise ValueError("No capacitors or inductors found in the circuit. Steady state detection requires at least one capacitor or inductor.")


    def steady_state(ctx: Context) -> SteadyStateAnalysisStatus:
        '''This is the function that checks if steady state has been reached.'''
        nonlocal _first_time, _detector, _rows

        if _first_time:
            # We cannot initialise earlier, because we must be sure
            # that all datastructure have been constructed.
            initialise(ctx)
            _first_time = False

        # Create history array
        _v_hist = transpose_dicts(ctx.voltage_history) # pyright: ignore[reportAttributeAccessIssue]
        _len = len(_v_hist[circuit.ground_node]) # pyright: ignore[reportAttributeAccessIssue]
        history = np.zeros((_rows,_len)) # holder current AND voltage history

        # Collect the capacitor voltage histories
        for i, nodes in enumerate(_nodes):
            v1 = np.array(_v_hist[nodes[1]]) # node 1 voltage history
            v0 = np.array(_v_hist[nodes[0]]) # node 2 voltage history
            history[i] = v1 - v0 # pyright: ignore[reportOperatorIssue]

        # Collect the inductor current histories
        j = len(_capacitors)
        _i_hist = transpose_dicts(ctx.current_history) # pyright: ignore[reportAttributeAccessIssue]
        for i, ind in enumerate(_inductors):
            history[i+j] = _i_hist[ind]

        return _detector.steady_state(x=history, ctx=ctx)

    if show_output:
        print("Starting transient solve until steady state detected")
        print("====================================================\n")
        print_function_parameters()

    if window is None and window_time is None:
        raise ValueError("Either 'window' or 'window_time' must be specified for steady state detection.")
    if window_time is not None:
        if window_time <= 0:
            raise ValueError("'window_time' must be positive.")
        window = int(window_time / dt)
        if window < 1:
            raise ValueError("'window_time' is too small for the given 'dt'. It must be at least one timestep.")

    _detector = registry.get(detector_id)(rel_tol=rel_tol,
                                          abs_tol=abs_tol,
                                          window=window, # type: ignore
                                          after=after,
                                          until=until)

    return API_solve_transient_until(circuit=circuit,
                                     dt=dt,
                                     cond_fn=steady_state,
                                     show_output=show_output,
                                     stats=stats)



registry = SteadyStateDetectorRegistry()
registry.register(DCSteadyStateDetector)
registry.register(OscillatingSteadyStateDetector)


