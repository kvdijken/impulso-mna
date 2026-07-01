import os
from collections import defaultdict
from typing import Dict, List, Tuple, Type
import time
import sys

import numpy as np
from numpy.typing import NDArray

from .components.component import *
from .components.capacitor import Capacitor
from .components.inductor import Inductor
from .sources.source import *
from .acdc import Solver_ACDC, Statistics, Statistics, Voltages, Currents, Time, Current
from .circuit import Circuit
from .pivot import transpose_dicts
from .steady_state import SteadyState, DCSteadyState, SteadyStateWithPeriodics


import sys
import time

import sys
import time

class ProgressReporter:
    def __init__(self, ctx, total: float | None = None, delay: float = 0):
        self.ctx = ctx
        self.total = total  # e.g. t_stop for transient, None for DC/AC
        self.delay = delay

        self._t0 = time.perf_counter()
        self._active = False
        self._last_len1 = 0
        self._last_len2 = 0

        # register into context (plug-and-play access)
        self.ctx.progress = self

    # ---------------- context manager ----------------
    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, tb):
        self.finish()
        self.ctx.progress = None
        return False  # don't suppress exceptions

    # ---------------- core update ----------------
    def update(self, t: float | None = None, label: str = ""):
        now = time.perf_counter()
        elapsed_wall = now - self._t0

        if elapsed_wall < self.delay:
            return

        # mode: time-based (transient) or iteration-based (DC/AC)
        if self.total is not None and t is not None:
            pct = 100.0 * t / self.total if self.total else 100.0
            sim_speed = t / elapsed_wall if elapsed_wall > 0 else 0.0

            line1 = (
                f"Simulation: {t:12.4e}s / "
                f"{self.total:12.4e}s "
                f"({int(pct)}%)"
            )

            line2 = (
                f"Speed: {sim_speed:.2e} sim_s/s"
            )

        else:
            # generic mode (DC / AC iterations)
            line1 = f"Simulation: {label}"
            line2 = f"Elapsed: {elapsed_wall:.2f}s"

        self._render(line1, line2)

    # ---------------- rendering ----------------
    def _render(self, line1: str, line2: str):
        if not self._active:
            print(line1)
            print(line2)
            self._active = True
        else:
            sys.stdout.write("\x1b[2F")
            sys.stdout.write(line1.ljust(self._last_len1) + "\n")
            sys.stdout.write(line2.ljust(self._last_len2) + "\n")
            sys.stdout.flush()

        self._last_len1 = len(line1)
        self._last_len2 = len(line2)

    # ---------------- finish ----------------
    def finish(self):
        if self._active:
            self._active = False



class Solver_Transient(Solver_ACDC):

    all: Dict[Type[Component], List[Component]] = {} # sorted catalog of components by type

    def __init__(self,
                 circuit: Circuit,
                 dt: float):
        # augment context for transient analysis
        self.dt = dt
        super().__init__(circuit)


    def _create_context(self, freq: float | None) -> Context:
        ctx = super()._create_context(freq)
        ctx.dt = self.dt
        ctx.analysis_type = Analysis.TRANSIENT
        return ctx


    def _node_administration(self):
        # --- Separate components by their type ---
        self.all = defaultdict(list)
        for comp in self.components:
            self.all[type(comp)].append(comp)
        super()._node_administration()


    def solve_initial_condition(self, *,
                                show_output: bool = False
                                ) -> Tuple[Voltages, Currents]:
        self._reset_cache()
        self.ctx = self._create_context(freq=0)
        self.ctx.analysis_type = Analysis.IC
        ic_voltages = {}
        ic_currents = {}

        if show_output:
            print("\nSolving for initial conditions:")
        self._node_administration()
        for comp in self.components:
            comp.init_state()
        self.ctx.t = 0
        ic_voltages, ic_currents = self._solve_mna(return_real=True)

        return ic_voltages, ic_currents


    def solve_single_timestep(self) -> Tuple[Voltages, Currents]:
        '''
        Solves the circuit for a single timestep ctx.t

        For use in a transient simulation, the initial condition
        stage has to be done already.
        '''
        self.ctx.t += self.ctx.dt
        voltages, currents = self._solve_mna(return_real=True)
        return voltages, currents


    def solve_until(self, *,
                    cond_fn: Callable[[Context],bool],
                    show_output: bool = False,
                    dt: float,
                    save_state: bool = False
              ) -> Tuple[List[Time], List[Voltages], List[Currents]]:
        '''
        Keep solving successive timesteps until a condition is met.
        This condition is tested for with the supplied function
        'cond_fn'. It may test for the end of a time series, or
        test for a specific condition such as the circuit
        having reached a steady state.

        Returns lists for time, voltages and currents so results
        of succeeding timesteps cana be easily appended.

        The initial condition solve will be done by this method.
        '''
        self._show_output = show_output
        ic_voltages, ic_currents = self.solve_initial_condition(show_output=show_output)

        time_ = [0.]
        voltages_ = [ic_voltages]
        currents_ = [ic_currents]

        if show_output:
            print("\nTransferring state from initial conditions.")

        # Transfer state from Initial Conditions solve to the components,
        # so that they can use this state during the transient solve
        for comp in self.components:
            comp.initialize_transient_state(self.ctx)

        self._initialize()
        if show_output:
            print("\nStarting transient solve:")

        self.ctx.analysis_type = Analysis.TRANSIENT
        self._node_administration()
        self.ctx.t = 0.
        self.ctx.dt = dt

        # Prepare history with the initial voltages for all nodes
        # now at t=0
        # voltage_history and current_history are of type List[Dict[K,Any]]
        self.ctx.voltage_history = [ic_voltages.copy()] # pyright: ignore[reportAttributeAccessIssue]
        self.ctx.current_history = [ic_currents.copy()] # pyright: ignore[reportAttributeAccessIssue]

        self._reset_cache() # clear cache after initial conditions have been set and solved for,
                            # so that we don't accidentally use cached values from the IC solve
                            # during the transient solve

        # TODO: solve end condition for progress report
        with ProgressReporter(self.ctx, total=1) as progress:
            try:
                while not cond_fn(self.ctx):
                    v, i = self.solve_single_timestep()
                    time_.append(self.ctx.t)
                    voltages_.append(v)
                    currents_.append(i)
                    if show_output:
                        progress.update(self.ctx.t)
                    self.ctx.voltage_history.append(v.copy()) # pyright: ignore[reportAttributeAccessIssue]
                    self.ctx.current_history.append(i.copy()) # pyright: ignore[reportAttributeAccessIssue]
                    for comp in self.components:
                        comp.update_state(self.ctx)
                if save_state:
                    # Save the current solution for the next transient simulation
                    # as a new initial for all components (which carry state).
                    for comp in self.components:
                        comp.initial_state_from_solution(self.ctx)
            except np.linalg.LinAlgError as e:
                # Catch linear algebra errors that may occur during
                # the solve_mna calls, which may be due to numerical
                # issues or due to the circuit becoming unsolvable at
                # some point during the transient simulation. In this
                # case, we print an error message and return the
                # results up until the point where the error occurred.
                if show_output:
                    print(f"Linear algebra error at time {self.ctx.t}: {e}")
                time_ = time_[:len(self.ctx.voltage_history)] # pyright: ignore[reportAttributeAccessIssue]

        return time_, voltages_, currents_


    def solve(self,
              t_stop: float,
              dt: float,
              save_state: bool = False,
              show_output: bool = False,
              stats: Optional[Statistics] = None # if not None, this function will not own the stats and not print them
              ) -> Tuple[np.ndarray, List[Voltages], List[Currents]]:
        '''              ^time       ^node voltages  ^component currents
        '''
        self._show_output = show_output
        with Statistics(show_output,stats) as self._stats:
            self._reset_cache()

            self.ctx = self._create_context(freq=None) # create context with transient analysis type
            # Create time series
            times = np.arange(0, t_stop + dt / 2, dt)

            # Initial conditions
            self.ctx.analysis_type = Analysis.IC
            if show_output:
                print("\nSolving for initial conditions:")
            self._node_administration()
            for comp in self.components:
                comp.init_state()
            self.ctx.t = 0
            voltage, current = self._solve_mna(return_real=True)

            if show_output:
                print("\nTransferring state from initial conditions.")
            # Transfer state from Initicial Conditions solve to the components,
            # so that they can use this state during the transient solve
            for comp in self.components:
                comp.initialize_transient_state(self.ctx)

            self._initialize()
            if show_output:
                print("\nStarting transient solve:")
            self.ctx.analysis_type = Analysis.TRANSIENT
            self._node_administration()
            self.ctx.t = times[0]
            self.ctx.dt = dt

            # Prepare history with the initial voltages for all nodes
            # now at t=0
            self.ctx.voltage_history = [voltage.copy()] # pyright: ignore[reportAttributeAccessIssue]
            self.ctx.current_history = [current.copy()] # pyright: ignore[reportAttributeAccessIssue]

            self._reset_cache() # clear cache after initial conditions have been set and solved for,
                                # so that we don't accidentally use cached values from the IC solve
                                # during the transient solve

            with ProgressReporter(self.ctx, total=t_stop) as progress:
                try:
                    for t in times[1:]:
                        self.ctx.t = t
                        voltage, current = self._solve_mna(return_real=True)
                        if show_output:
                            progress.update(t)
                        if os.environ.get("IMPULSO_DEBUG", '0') == '1':
                            print(f"Time: {t} s\n")
                        self.ctx.voltage_history.append(voltage.copy()) # pyright: ignore[reportAttributeAccessIssue]
                        self.ctx.current_history.append(current.copy()) # pyright: ignore[reportAttributeAccessIssue]
                        for comp in self.components:
                            comp.update_state(self.ctx)
                    if save_state:
                        # Save the current solution for the next transient simulation
                        # as a new initial for all components (which carry state).
                        for comp in self.components:
                            comp.initial_state_from_solution(self.ctx)
                except np.linalg.LinAlgError as e:
                    # Catch linear algebra errors that may occur during
                    # the solve_mna calls, which may be due to numerical
                    # issues or due to the circuit becoming unsolvable at
                    # some point during the transient simulation. In this
                    # case, we print an error message and return the
                    # results up until the point where the error occurred.
                    if show_output:
                        print(f"Linear algebra error at time {self.ctx.t}: {e}")
                    times = times[:len(self.ctx.voltage_history)] # pyright: ignore[reportAttributeAccessIssue]
        return times, self.ctx.voltage_history, self.ctx.current_history # pyright: ignore[reportReturnType, reportAttributeAccessIssue]


def solve_transient_until(circuit: Circuit,
                          dt: float,
                          cond_fn: Callable,
                          show_output: bool = False,
                          stats: Optional[Statistics] = None
                          ) -> Tuple[NDArray,          # time
                                  Dict[Node,            # node
                                       List[float]],   # voltage over time
                                  Dict[str|Component, # component
                                       List[Current]     # current over time
                                  ]]:
    solver = Solver_Transient(circuit, dt=dt)
    with Statistics(show_output,stats) as _stats:
        _t, _v, _c = solver.solve_until(cond_fn=cond_fn, show_output=show_output,dt=dt)
        _v = transpose_dicts(_v)
        _c = transpose_dicts(_c)
    return np.array(_t), _v, _c


def solve_transient(circuit: Circuit,
                    t_stop: float,
                    dt: float,
                    show_output: bool = False,
                    stats: Optional[Statistics] = None
                    ) -> Tuple[NDArray,          # time
                               Dict[Node,            # node
                                    List[float]],   # voltage over time
                               Dict[str|Component, # component
                                    List[Current]     # current over time
                               ]]:

    def endoftime(ctx: Context) -> bool:
        return ctx.t + dt > t_stop

    return solve_transient_until(circuit=circuit,
                                 dt=dt,
                                 cond_fn=endoftime,
                                 show_output=show_output,
                                 stats=stats)


def solve_transient_until_steady_state(circuit: Circuit,
                    dt: float,
                    show_output: bool = False,
                    stats: Optional[Statistics] = None
                    ) -> Tuple[NDArray,          # time
                               Dict[Node,            # node
                                    List[float]],   # voltage over time
                               Dict[str|Component, # component
                                    List[Current]     # current over time
                               ]]:

    _allow_periodic: bool # Oscillations around DC value allowed in steady state
    _tolerance: float

    # Specific for periodics allowed:
    _window: int # length of sample window
    _frequency: float # detected frequency

    ss: SteadyState
    _first: bool = True
    _capacitors: List[Capacitor]
    _inductors: List[Inductor]
    _rows: int
    _nodes: List[Tuple[Node,Node]]
    _current_history: List[int] # augmented index for the inductors

    def initialise(ctx: Context) -> None:
        nonlocal ss, _capacitors, _inductors, _rows, _nodes, _current_history

        ss = DCSteadyState()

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



    def steady_state(ctx: Context) -> bool:
        nonlocal _first, ss, _rows
        if _first:
            initialise(ctx)
            _first = False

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

        return ss.steady_state(x=history)

    # We define steady state as the situation
    # in which voltages over capacitors and
    # currents through inductors do not change
    # anymore over time. Oscillations in these
    # values are allowed however (if _allow_periodic==True).

    # If there are no capacitors nor
    # inductors, steady state is reached after
    # the initial conditioning phase.

    # Note that damped oscillations may oscillate
    # around a fixed DC value. Taking the
    # average AC value over a period will
    # always give the DC value, even though
    # the circuit may not be considered
    # in steady state yet.

    # Idea: compare oscillation amplitudes
    # to DC value.

    # Idea: check ratio of signal amplitude
    # to its mean value over the time window.
    # This may be problematic  for damped
    # oscillations around a DC value of 0.
    # Or maybe compare it to the order of
    # magnitude for other voltages and
    # currents in the circuit (for this
    # check the sources)


    # Create references for all inductor current history
    # in i_hist. Current and voltage histories are not
    # known at this time yet.


    # Create pairs of nodes over all capacitors.
    # For every steady_state check the entire
    # capacitor history for every capacitor
    # needs to be recalculated because at this
    # level in the call hierarchy we ar enot sure
    # at which moment the steady_state function
    # will be called to add to a history list.
    # This can be easy, because after transpose_dict
    # we can subtract the two appropriate voltage_history
    # arrays. Even for the ground node there is
    # such a voltage history, so no special case
    # for ground.


    #     #
    return solve_transient_until(circuit=circuit,
                                 dt=dt,
                                 cond_fn=steady_state,
                                 show_output=show_output,
                                 stats=stats)


def _solve_transient(circuit: Circuit,
                    t_stop: float,
                    dt: float,
                    show_output: bool = False,
                    stats: Optional[Statistics] = None
                    ) -> Tuple[NDArray,          # time
                               Dict[Node,            # node
                                    List[float]],   # voltage over time
                               Dict[str|Component, # component
                                    List[float]     # current over time
                               ]]:
    solver = Solver_Transient(circuit, dt=dt)
    with Statistics(show_output,stats) as _stats:
        time, _v, _c = solver.solve(t_stop, dt, show_output=show_output, stats=_stats, save_state=True)
        _v = transpose_dicts(_v)
        _c = transpose_dicts(_c)
    return time, _v, _c # type: ignore


def save_state(circuit: Circuit,
               ctx: Context
               ) -> None:
    '''
    Save solution to initial conditions for next
    transient simulation.
    '''
    for comp in circuit.components:
        comp.initial_state_from_solution(ctx)
