# Implements steady state detector
# Two detectors are implemented here
# - for DC
# - for oscillating circuit (may be on top of DC)
#
# API function: API_solve_transient_until_steady_state

from dataclasses import dataclass
from abc import ABC, abstractmethod
from typing import Tuple, Optional, Dict, Type, List, Set
import numpy as np
from numpy.typing import NDArray

from quantiphy import Quantity

from ...components.component import Context, Component
from ...components.capacitor import Capacitor
from ...components.inductor import Inductor
from ..base import TransientAnalysisStatus
from ...circuit import Circuit
from ...acdc import Statistics, Current, Node
from ...pivot import *
from ...helpers import print_function_parameters
from ..until import API_solve_transient_until, API_new_solve_transient_until



type Signals = NDArray[np.float64] # This is th estructure which contains the history
                                   # of the signals to be checked for steady state
                                   # detection. Only 2D allowed, first dimension is
                                   # the signal, second dimension is time.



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


# One place test for metric against tolerance.
# Tolerance is a system wide system (strategy) of
# relative and absolute tolerances, be it either
# user exposed or internaly calculated.
# Returns array of maximum errors for each channel
# Another function has to test for steady state decision.
def test(metric: NDArray) -> NDArray:
    return


@dataclass
class SteadyStateAnalysisStatus(TransientAnalysisStatus):
    detector: str
    rel_tol: float
    abs_tol: float
    window: int # samples
    window_time: float # window time in seconds
                       # This is stored separate of 'window', which
                       # is in samples, as in the future the time
                       # stepsize may be variable.
    simulation_time: float # seconds
    signals: int # number of signals (components) in the steady-state detection

    steady: bool = False # reached steady state or not
    too_soon: bool = False # is it too soon still to tell
    too_late: bool = False

    # Only relevant in case of steady state
    max_relative_error: float | str = "N\\A"
    max_relative_error_component: Optional[Component] = None
    idx_max_rel: Optional[int] = None
    rms_max_rel_err_component: Optional[float] = None

    max_absolute_error: float | str = "N\\A"
    max_absolute_error_component: Optional[Component] = None
    idx_max_abs: Optional[int] = None
    rms_max_abs_err_component: Optional[float] = None

    critical: Optional[Component] = None # The component with its values closest to the limit of steady state
    idx_critical: Optional[int] = None # Index of the above component into abs_diff and rms_last
    margin: float = 0

    abs_diff: float | str = "N\\A"
    rms_last: Optional[NDArray] = None


    def should_stop(self) -> bool:
        return self.steady or self.too_late

    def _units(self, component: Component) -> str:
        if isinstance(component, Capacitor):
            return "V"
        elif isinstance(component, Inductor):
            return "A"
        return ""

    def voltage_current(self, component: Component) -> str:
        s = component.id
        if isinstance(component, Capacitor):
            s += ".voltage"
        elif isinstance(component, Inductor):
            s += ".current"
        return s

    def __str__(self) -> str:

        s = f"Steady state detection result:\n"
        s += f"  Detector: {self.detector}\n"
        s += f"  Relative tolerance {self.rel_tol}\n"
        s += f"  Absolute tolerance {self.abs_tol}\n"
        s += f"  Too soon: {self.too_soon}\n"
        s += f"  Too late: {self.too_late}\n"
        s += f"  Steady state reached: {self.steady}\n"
        s += f"  Simulation time: {Quantity(self.simulation_time,'s').render()}\n"
        s += f"  Signals checked: {self.signals}\n"
        s += f"  Window size: {Quantity(self.window_time,units='s').render()} \\ {self.window} samples\n"
        if self.max_relative_error_component and False:
            s += f"  Signal with highest relative error: {self.voltage_current(self.max_relative_error_component)}\n"
            u = self._units(self.max_relative_error_component)
            s += f"    Relative error: {self.max_relative_error}\n"
            x = self.rms_max_rel_err_component * self.max_relative_error
            s += f"    Absolute error: {Quantity(x,units=u).render()}\n"
            s += f"    RMS: {Quantity(self.rms_max_rel_err_component,units=u).render()}\n"
        if self.max_absolute_error_component and False:
            s += f"  Signal with highest absolute error: {self.voltage_current(self.max_absolute_error_component)}\n"
            u = self._units(self.max_absolute_error_component)
            s += f"    Absolute error: {Quantity(self.max_absolute_error,units=u).render()}\n"
            x = self.max_absolute_error / self.rms_max_abs_err_component
            s += f"    Relative error: {x}\n"
            s += f"    RMS: {Quantity(self.rms_max_abs_err_component,units=u).render()}\n"
        if self.critical and False:
            s += f"  Critical component (smallest tolerance margin): {self.critical.id}\n"
            u = self._units(self.critical)
            s += f"    Absolute error: {Quantity(self.abs_diff[self.idx_critical],units=u).render()}\n"
            s += f"    RMS: {Quantity(self.rms_last[self.idx_critical],units=u).render()}\n"
            s += f"    Relative error: {self.abs_diff[self.idx_critical] / self.rms_last[self.idx_critical]}\n"
            s += f"    Remaining margin: {Quantity(self.margin,units=u).render()}\n"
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

    def insufficient_data(self, ctx: Context, steps: int) -> bool:
        # Check if there is sufficient data
        # second dimension is time
        return steps < self._after / ctx.dt + self._window

    status_class: Type[SteadyStateAnalysisStatus] = SteadyStateAnalysisStatus

    def prerequisites_met(self,
                          ctx: Context,
                          steps: int,
                          signals: Optional[int] = None, # number of signals on which this analysis is based
                          ) -> Tuple[bool, SteadyStateAnalysisStatus]:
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
#        if x.ndim != 2:
#            raise ValueError("Expected a 2D array")

        # Check if the prerequisites for steady state detection are met
        if self.too_soon(ctx) or self.insufficient_data(ctx,steps):
            return False, self.status_class(detector=self.__id__,
                                            rel_tol=self._rel_tol,
                                            abs_tol=self._abs_tol,
                                            window=self._window,
                                            window_time=self._window * ctx.dt,
                                            simulation_time=ctx.t,
                                            signals=signals,
                                            too_soon=True)
        if self.too_late(ctx):
            return False, self.status_class(detector=self.__id__,
                                            rel_tol=self._rel_tol,
                                            abs_tol=self._abs_tol,
                                            window=self._window,
                                            window_time=self._window * ctx.dt,
                                            simulation_time=ctx.t,
                                            signals=signals,
                                            too_late=True)
        return True, self.status_class(detector=self.__id__,
                                            rel_tol=self._rel_tol,
                                            abs_tol=self._abs_tol,
                                            window=self._window,
                                            window_time=self._window * ctx.dt,
                                            simulation_time=ctx.t,
                                            signals=signals)

    @abstractmethod
    def steady_state(self,
                     x: Signals,
                     ctx: Context) -> SteadyStateAnalysisStatus:
        '''
        Checks if steady state has been reached, following
        its own strategy.

        Returns a SteadyStateAnalysisStatus (according to
        its status_class attribute) object which contains
        the results of it sanalysis.

        The signals in x should already have been trimmed
        to size according to self._window. Indexing is as
        follows:

        - first dimension is signal
        - second dimension is time
        '''
        ...





def API_new_solve_transient_until_steady_state(
        circuit: Circuit,
        dt: float,
        *,
        save_state: bool = False,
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
    _capacitor_nodes: List[Tuple[Node,Node]] # capacitor nodes, used to calculate cap voltage history

    def initialise(ctx: Context) -> None:
        '''
        One time initialisation for the steady state detector.
        Collects all capacitors and inductors, and creates a
        nodes-list for all capacitor nodes.
        '''
        nonlocal _capacitors, _inductors, _rows, _capacitor_nodes

        # Collect all capacitors and inductors
        _capacitors = circuit.all_of_type(Capacitor) # pyright: ignore
        _inductors = circuit.all_of_type(Inductor) # pyright: ignore

        # Create signal info for reporting purposes.
        # This is a one-time action.
        ctx.signal_info = defaultdict()
        for i, comp in enumerate(_capacitors+_inductors): # This creates a dependency with steady_state()
                                                          # in the way of ordering the signals.
            ctx.signal_info[i] = comp

        # Collect the capcitor nodes. From these the voltages over
        # the capacitors can be calculated later. There is no
        # history recorded for the capcitor voltages, only for
        # the node voltages.
        _capacitor_nodes = []
        for comp in _capacitors:
            i, j = ctx.nodes_query_fn(comp)
            _capacitor_nodes.append((i,j))

        _rows = len(_inductors) + len(_capacitors)
        if _rows == 0:
            raise ValueError("No capacitors or inductors found in the circuit. Steady state detection requires at least one capacitor or inductor.")


    def steady_state(ctx: Context) -> SteadyStateAnalysisStatus:
        '''
        This is the function that checks if steady state has been reached.
        It creates the required history voltages and currents and then
        delegates the detection for steady state to the steady state
        detector. These can detect for different types of steady state
        and in different ways.
        '''
        nonlocal _first_time

        met, ctx.result = _detector.prerequisites_met(ctx, steps=ctx.steps)
        if not met:
            return ctx.result

        if _first_time:
            # We cannot initialise earlier, because we must be sure
            # that all datastructure have been constructed.
            initialise(ctx)
            _first_time = False

        ctx.result.signals = _rows

        # TODO: filling the history array can be optimised.
        # If there is no gain by using the vectorized version
        # of the detector (no loops in the detector), we might
        # as well just pass a list of voltage and current signals
        # signals to the detector, which loops over the signals.
        # In that case no copying of data needs to be performed.
        # The amount of code will be more or less the same,
        # For capacitors we need to calculate the entire history
        # anyway, because of the difference between the two
        # terminal voltages which we do not store anywhere else.

        # Create history array
        history = np.empty((_rows, window)) # holder for inductor current AND capcitor voltage history

        start = max(0, ctx.steps-window) # start index from which to construct the history
                                        # for the steady state detectors.
        part = slice(start, ctx.steps) # which part of the history to consider

        # Collect the capacitor voltage histories
        for i, nodes in enumerate(_capacitor_nodes):
            # Get the voltage history for both terminals
            v0 = ctx.vc_[ctx.idx_[nodes[0]], part]
            v1 = ctx.vc_[ctx.idx_[nodes[1]], part]
            history[i] = v1 - v0 # pyright: ignore[reportOperatorIssue]

        # Collect the inductor current histories
        j = len(_capacitors)
        for i, ind in enumerate(_inductors):
            history[i+j] = ctx.vc_[ctx.idx_[ind], part]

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

    return API_new_solve_transient_until(circuit=circuit,
                                     dt=dt,
                                     save_state=save_state,
                                     cond_fn=steady_state,
                                     show_output=show_output,
                                     stats=stats)


def API_solve_transient_until_steady_state(circuit: Circuit,
                                       dt: float,
                                       *,
                                       save_state: bool = False,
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
    _flattened_nodes: Set[Node]

    def initialise(ctx: Context) -> None:
        ''' One time initialisation for the steady state detector.
        Collects all capacitors and inductors, and creates a
        nodes-list for all capacitor nodes.'''
        nonlocal _capacitors, _inductors, _rows, _nodes, _current_history, _flattened_nodes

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

        _flattened_nodes = set([item for sublist in _nodes for item in sublist])

        _rows = len(_inductors) + len(_capacitors)
        if _rows == 0:
            raise ValueError("No capacitors or inductors found in the circuit. Steady state detection requires at least one capacitor or inductor.")


    def steady_state(ctx: Context) -> SteadyStateAnalysisStatus:
        '''This is the function that checks if steady state has been reached.'''
        nonlocal _first_time, _detector, _rows, _flattened_nodes

        # TODO: do not do anything if prerequisites are not met. What to return?

        if _first_time:
            # We cannot initialise earlier, because we must be sure
            # that all datastructure have been constructed.
            initialise(ctx)
            _first_time = False

        # Create history array
        _v_hist = transpose_dicts(ctx.voltage_history, _flattened_nodes, window) # pyright: ignore[reportAttributeAccessIssue]
        _len = len(_v_hist[circuit.ground_node]) # pyright: ignore[reportAttributeAccessIssue]
        history = np.zeros((_rows,_len)) # holder current AND voltage history

        # Collect the capacitor voltage histories
        for i, nodes in enumerate(_nodes):
            v1 = np.array(_v_hist[nodes[1]]) # node 1 voltage history
            v0 = np.array(_v_hist[nodes[0]]) # node 2 voltage history
            history[i] = v1 - v0 # pyright: ignore[reportOperatorIssue]

        # Collect the inductor current histories
        j = len(_capacitors)
        _i_hist = transpose_dicts(ctx.current_history, set(_inductors), window) # pyright: ignore[reportAttributeAccessIssue]##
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
                                     save_state=save_state,
                                     cond_fn=steady_state,
                                     show_output=show_output,
                                     stats=stats)



registry = SteadyStateDetectorRegistry()


