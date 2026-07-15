from typing import Callable, Dict, List, Type

from .base import TransientAnalysisStatus, ProgressReporter, SingleTimestepSolution
from ..base import Analysis
from ..circuit import Circuit
from ..components.component import Context, Component
from ..acdc import Statistics, Statistics, Solver_ACDC, Time
from ..pivot import *


class Solver_Transient(Solver_ACDC):

    all: Dict[Type[Component], List[Component]] = {} # sorted catalog of components by type

    def __init__(self,
                 circuit: Circuit,
                 dt: float):
        self.dt = dt
        super().__init__(circuit)


    def _create_context(self, freq: float | None) -> Context:
        ctx = super()._create_context(freq)
        # augment context for transient analysis
        ctx.dt = self.dt
        ctx.analysis_type = Analysis.TRANSIENT
        return ctx


    def _node_administration(self):
        # --- Separate components by their type ---
        # TODO: test if this is still used.
        self.all = defaultdict(list)
        for comp in self.components:
            self.all[type(comp)].append(comp)
        super()._node_administration()


    def solve_initial_condition(self, *,
                                show_output: bool = False,
                                stats: Optional[Statistics] = None
                                ) -> Tuple[Voltages, Currents]:
        self._reset_cache()
        self._stats = stats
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


    def solve_single_timestep(self, stats: Optional[Statistics] = None) -> SingleTimestepSolution:
        '''
        Solves the circuit for a single timestep ctx.t

        For use in a transient simulation, the initial condition
        stage has to be done already.
        '''
        self._stats = stats
        self.ctx.t += self.ctx.dt
        voltages, currents = self._solve_mna(return_real=True)
        return voltages, currents


    INITIAL_SIZE = 1000

    def new_solve_until(self, *,
                    cond_fn: Callable[[Context],TransientAnalysisStatus],
                    show_output: bool = False,
                    dt: float,
                    save_state: bool = False,
                    stats: Optional[Statistics] = None
              ) -> Tuple[NDArray, # time
                         Dict[Node|Component, int], # index into voltages and currents by Node or Component
                         NDArray, # 2D array of voltages and currents
                                  # #rows == #voltages + #currents
                                  # #columns == #timesteps
                                  # first index: node/component index
                                  # second index: time index
                         TransientAnalysisStatus]:
        # ctx.voltage_history and ctx.current_history need to be reritten
        # These should be a single 2D NDarray 'hist' (same shape as
        # the returned result voltages and currents), which should be resized
        # when it is filled but transient analysis is not finished yet.
        # Start with a large size, of about 1000 timesteps.
        # Then double each time it is full. Use np.pad(hist, [0,2*steps])
        # Extend the context variable to include an index
        # to the last valid timestep in the voltage and current history.
        self._show_output = show_output
        with Statistics(show=show_output,owner=stats) as _stats:
            # Solve initial condition
            ic_voltages, ic_currents = self.solve_initial_condition(show_output=show_output, stats=_stats)

            # Prepare result variables
            # Time
            time_ = np.zeros(self.INITIAL_SIZE)

            # Index of nodes and components into the voltage current array
            idx_: Dict[Node|Component,int] = {}
            # nodes
            idx = 0
            idx_[self.ground_node] = idx
            idx += 1
            for n in self._all_nodes():
                idx_[n] = idx
                idx += 1
            # components
            for c in self.components:
                idx_[c] = idx
                idx += 1

            # voltage / current
            vc_ = np.zeros((idx,self.INITIAL_SIZE))

            # Transfer initial condition results to the result variables
            # voltages
            for n in self._all_nodes():
                vc_[idx_[n]] = ic_voltages[n]
            # currents
            for c in self.components:
                vc_[idx_[c]] = np.abs(ic_currents[c])

            size_steps = self.INITIAL_SIZE # current size of the vc_ array
            steps_done = 1 # number of timesteps done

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

            self.ctx.idx_ = idx_ # type: ignore
            self.ctx.t = 0.
            self.ctx.dt = dt

            # Prepare history with the initial voltages for all nodes
            # now at t=0
            # voltage_history and current_history are of type List[Dict[K,Any]]
#            self.ctx.voltage_history = [ic_voltages.copy()] # pyright: ignore[reportAttributeAccessIssue]
#            self.ctx.current_history = [ic_currents.copy()] # pyright: ignore[reportAttributeAccessIssue]

            self._reset_cache() # clear cache after initial conditions have been set and solved for,
                                # so that we don't accidentally use cached values from the IC solve
                                # during the transient solve

            # TODO: solve end condition for progress report
            with ProgressReporter(self.ctx, total=1) as progress:
                try:
                    stop = False
                    while not stop:
                        v, i = self.solve_single_timestep(stats=_stats)
                        if steps_done == size_steps:
                            # Enlarge the vc_ array
                            new_size = 2 * steps_done
                            plus_size = new_size - steps_done
                            vc_ = np.pad(vc_,((0,0),(0,plus_size)))
                            time_ = np.pad(time_,(0,plus_size))
                            size_steps = new_size

                        steps_done += 1
                        time_[steps_done-1] = self.ctx.t
#                        time_.append(self.ctx.t)

                        for n in self._all_nodes():
                            vc_[idx_[n],steps_done-1] = v[n]
                        for c in self.components:
                            vc_[idx_[c],steps_done-1] = i[c]
#                        voltages_.append(v)
#                        currents_.append(i)

                        self.ctx.steps = steps_done # type: ignore
                        self.ctx.vc_ = vc_ # type: ignore

                        if show_output:
                            progress.update(self.ctx.t)
#                        self.ctx.voltage_history.append(v.copy()) # pyright: ignore[reportAttributeAccessIssue]
#                        self.ctx.current_history.append(i.copy()) # pyright: ignore[reportAttributeAccessIssue]
                        for comp in self.components:
                            comp.update_state(self.ctx)
                        transient_result = cond_fn(self.ctx)
                        stop = transient_result.should_stop()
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
                    # TODO: change to new system
                    time_ = time_[:len(self.ctx.voltage_history)] # pyright: ignore[reportAttributeAccessIssue]

        time_ = time_[:steps_done]
        vc_ = vc_[:,:steps_done]
        return time_, idx_, vc_, transient_result # type: ignore


    def solve_until(self, *,
                    cond_fn: Callable[[Context],TransientAnalysisStatus],
                    show_output: bool = False,
                    dt: float,
                    save_state: bool = False,
                    stats: Optional[Statistics] = None
              ) -> Tuple[List[Time],
                         List[Voltages],
                         List[Currents],
                         TransientAnalysisStatus]:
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
        with Statistics(show=show_output,owner=stats) as _stats:
            ic_voltages, ic_currents = self.solve_initial_condition(show_output=show_output, stats=_stats)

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
                    stop = False
                    while not stop:
                        v, i = self.solve_single_timestep(stats=_stats)
                        time_.append(self.ctx.t)
                        voltages_.append(v)
                        currents_.append(i)
                        if show_output:
                            progress.update(self.ctx.t)
                        self.ctx.voltage_history.append(v.copy()) # pyright: ignore[reportAttributeAccessIssue]
                        self.ctx.current_history.append(i.copy()) # pyright: ignore[reportAttributeAccessIssue]
                        for comp in self.components:
                            comp.update_state(self.ctx)
                        transient_result = cond_fn(self.ctx)
                        stop = transient_result.should_stop()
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

        return time_, voltages_, currents_, transient_result # type: ignore



def API_copy_state(circuit: Circuit) -> None:
    pass

