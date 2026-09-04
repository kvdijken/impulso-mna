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
from ..base import TransientAnalysisStatus, Stop
from ...circuit import Circuit
from ...acdc import Statistics, Current, Node
from ...pivot import *
from ...helpers import print_function_parameters
from ..until import API_solve_transient_until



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
    analyses_done: int = 0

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
        s += f"  Number of analyses done: {self.analyses_done}\n"
        s += f"  Steady state reached: {self.steady}\n"
        s += f"  Simulation time: {Quantity(self.simulation_time,'s').render()}\n"
        s += f"  Signals checked: {self.signals}\n"
        s += f"  Window size: {Quantity(self.window_time,units='s').render()} == {self.window} samples\n"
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
        - Isn't it too late to check for steady state (ctx.t < self._until)?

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


class SteadyStateStopCondition(Stop):

    '''
    Stop condition for a transient simulation until steady state is detected.
    '''
    def __init__(self,
                 circuit: Circuit,
                 detector: SteadyStateDetector,
                 window: int,
                 test_every_timestep: bool = False):
        self._first_time = True
        self._circuit = circuit
        self._detector = detector
        self._window = window
        self.test_every_timestep = test_every_timestep
        self._postpone_until = None
        self._analyses_done = 0


    def _initialise(self, ctx: Context) -> None:
        '''
        One time initialisation for the steady state detector.
        Collects all capacitors and inductors, and creates a
        nodes-list for all capacitor nodes.
        '''
        # Collect all capacitors and inductors
        self._capacitors = self._circuit.all_of_type(Capacitor) # pyright: ignore
        self._inductors = self._circuit.all_of_type(Inductor) # pyright: ignore

        # Create signal info for reporting purposes.
        # This is a one-time action.
        ctx.signal_info = defaultdict()
        for i, comp in enumerate(self._capacitors+self._inductors): # This creates a dependency with steady_state()
                                                                    # in the way of ordering the signals.
            ctx.signal_info[i] = comp

        # Collect the capcitor nodes. From these the voltages over
        # the capacitors can be calculated later. There is no
        # history recorded for the capcitor voltages, only for
        # the node voltages.
        self._capacitor_nodes = []
        for comp in self._capacitors:
            i, j = ctx.nodes_query_fn(comp)
            self._capacitor_nodes.append((i,j))

        self._rows = len(self._inductors) + len(self._capacitors)
        if self._rows == 0:
            raise ValueError("No capacitors or inductors found in the circuit. Steady state detection requires at least one capacitor or inductor.")


    def __call__(self, ctx: Context) -> SteadyStateAnalysisStatus:
        '''
        This is the function that checks if steady state has been reached.
        It creates the required history voltages and currents and then
        delegates the detection for steady state to the steady state
        detector. These can detect for different types of steady state
        and in different ways.
        '''
        # TODO: Move to SteadyStateStopCondition, as it is not the responsibility of the detector to check if prerequisites are met.
        # TODO: add after and until to __init__() of SteadyStateStopCondition, and check if prerequisites are
        met, ctx.result = self._detector.prerequisites_met(ctx, steps=ctx.steps)
        if not met:
            return ctx.result

        if self._first_time:
            # We cannot initialise earlier, because we must be sure
            # that all datastructure have been constructed.
            self._initialise(ctx)
            self._first_time = False

        ctx.result.signals = self._rows

        if self._postpone_until and not self.test_every_timestep:
            if ctx.steps < self._postpone_until:
                return ctx.result

        # Create history array
        history = np.empty((self._rows, self._window)) # holder for inductor current AND capcitor voltage history

        start = max(0, ctx.steps-self._window) # start index from which to construct the history
                                        # for the steady state detectors.
        part = slice(start, ctx.steps) # which part of the history to consider

        # Collect the capacitor voltage histories
        for i, nodes in enumerate(self._capacitor_nodes):
            # Get the voltage history for both terminals
            v0 = ctx.vc_[ctx.idx_[nodes[0]], part]
            v1 = ctx.vc_[ctx.idx_[nodes[1]], part]
            history[i] = v1 - v0 # pyright: ignore[reportOperatorIssue]

        # Collect the inductor current histories
        j = len(self._capacitors)
        for i, ind in enumerate(self._inductors):
            history[i+j] = ctx.vc_[ctx.idx_[ind], part]

        result = self._detector.steady_state(x=history, ctx=ctx)
        self._analyses_done += 1
        result.analyses_done = self._analyses_done
        if not result.steady:
            self._postpone_until = ctx.steps + self._window
        return result




def API_solve_transient_until_steady_state(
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
        rel_tol: float = 1e-2,
        test_every_timestep: bool = False # if False, on a failed steady state detection, next
                                          # steady state anlysis is done after 'window' timesteps;
                                          # if True, done after every timestep
            ) -> Tuple[NDArray,          # time
                       Dict[Node,            # node
                            NDArray],   # voltage over time
                       Dict[Component, # component
                            NDArray],    # current over time
                       TransientAnalysisStatus
                       ]:

    if show_output:
        print("Starting transient solve until steady state detected")
        print("====================================================\n")
        print_function_parameters()

    if window is None and window_time is None:
        raise ValueError("Either 'window' or 'window_time' must be specified for steady state detection, but not both.")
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
                                     stop_condition=SteadyStateStopCondition(circuit=circuit,
                                                                             detector=_detector,
                                                                             window=window,
                                                                             test_every_timestep=test_every_timestep),
                                     show_output=show_output,
                                     stats=stats)



registry = SteadyStateDetectorRegistry()


