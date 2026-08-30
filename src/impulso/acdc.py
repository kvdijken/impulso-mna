import os

from typing import Dict, List, Tuple, Optional
import numpy as np
from numpy.typing import NDArray
from functools import cache

from quantiphy import Quantity

from .base import Analysis, TopologyError, Node
from .components.component import Component, Context
from .components.bjt import NPN
from .circuit import Circuit
from .sources.source import PowerSource
from .helperregistry import registry, StampingHelper


type Voltage = complex
type Current = Tuple[complex, ...] # One component can carry multiple currents
                                   # Though only compound components
type Voltages = Dict[Node, Voltage]
type Currents = Dict[str | Component, Current]
type SingleFrequencySolution = Tuple[Voltages, Currents]
type MultipleFrequencySolution = Dict[float, SingleFrequencySolution]
#                                     ^^^ frequency
#                                            ^^^ single frequency solution

type Time = float
type Times = List[Time]
type VoltagesSeries = Dict[Node, NDArray]
type CurrentsSeries = Dict[str | Component, NDArray]
type TimeSeriesSolution = Tuple[Times, VoltagesSeries, CurrentsSeries]


class Statistics():

    def __init__(self,
                 show: bool,
                 owner: Optional[Statistics] = None):
        self._show = show
        if owner:
            self._owner = owner
        else:
            self._owner = self
            self.zero()

    def zero(self):
        if self._owner != self:
            raise RuntimeError("Statistics: only the owner can zero the data")
        self.solves = 0
        self.additional_solves = 0
        self.max_resolves = 0
        self.not_converged = 0
        self.singulars = 0
        self.dc_analysis = 0
        self.ac_analysis = 0

    def print(self):
        # Can also print data when it is not the owner.
        print("\nStatistics:")
        print(f"  Linear system solves: {self._owner.solves}")
        print(f"  Additional solves due to non-convergence {self._owner.additional_solves}")
        print(f"  Max additional solves due to non-convergence {self._owner.max_resolves}")
        print(f"  Failed to converge {self._owner.not_converged}")
        print(f"  Singular matrices: {self._owner.singulars}")
        print(f"  DC analyses: {self._owner.dc_analysis}")
        print(f"  AC analyses: {self._owner.ac_analysis}")

    def __enter__(self):
        return self._owner

    def __exit__(self, exc_type, exc, tb):
        if self._show and (self._owner == self):
            self.print()
        return False


class Solver_ACDC():

    nodes: Dict[Component, Tuple[Node, ...]]  # component -> connected nodes
    components: list[Component]  # component_id -> Component instance
    node_index: Dict[Node, int] = {} # node -> index in MNA matrix
    ground_node: Node = 0
    augm_idx: Dict[Component, int] = {} # component -> index in MNA matrix for
                                        # augmented variables (currents through
                                        # voltage sources, etc.)

    def __init__(self,
                 circuit: Circuit):
        circuit.validate()
        self.circuit = circuit
        self._prev_analysis_type = None
        self._initialize()
        self._stats = None


    def _initialize(self):
        self._prepared = False
        self.nodes = self.circuit.nodes
        self.components = self.circuit.components
        self.ground_node = self.circuit.ground_node
        self._stamping_components = [] # components that need to be stamped in the MNA matrix (e.g. voltage sources, inductors, opamps, etc.)
        self._current_components = [] # components for which we want to extract currents after solving (e.g. voltage sources, inductors, opamps, etc.)
        self._reset_cache()

    def _create_context(self, freq: float | None) -> Context:
        ctx = Context()
        match freq:
            case None | 0.0 | 0:
                ctx.analysis_type = Analysis.DC
                ctx.s = 0
            case _:
                ctx.analysis_type = Analysis.AC
                ctx.s = 1j * 2 * np.pi * freq
        ctx.ground_node = self.ground_node
        ctx.idx_query_fn = self._get_node_indices
        ctx.augm_query_fn = self._get_augm_index
        ctx.nodes_query_fn = self._get_nodes
        return ctx


    @cache
    def _get_nodes(self, comp: Component) -> Tuple[Node, ...]:
        return self.nodes[comp]


    @cache
    def _get_augm_index(self, comp: Component) -> int:
        return self.augm_idx[comp]


    @cache
    def _get_node_indices(self,
                          item: Component | Tuple[Node,...]
                          ) -> Tuple[int | None, ...]:
        '''
        Return the indices of the nodes connected to the given component in the MNA matrix.
        If a node is the ground node, return None for its index since it does not have a corresponding row/column in the MNA matrix.
        '''
        if isinstance(item, Component):
            nodes = self._get_nodes(item)
            if nodes is None:
                return ()
            else:
                return tuple([self.node_index.get(n, None) for n in nodes])
        else:
            return tuple([self.node_index.get(n, None) for n in item])


    def _reset_cache(self):
        self._get_nodes.cache_clear()
        self._get_augm_index.cache_clear()
        self._get_node_indices.cache_clear()
        self._has_nonlinear_components.cache_clear()


    def solve(self,
              freq: float,
              show_output: bool = False,
              stats: Optional[Statistics] = None
              ) -> SingleFrequencySolution:
        """
        Solve the circuit for the given frequency and ground node.
        This is an API method.

        Returns:
            voltages: dict node -> complex voltage
            currents: dict comp_id | component -> complex current
        """
        self._show_output = show_output
        self._stats = stats
        self.ctx = self._create_context(freq)
        self._node_administration()
        return self._solve_mna(freq)


    def show_output(self) -> bool:
        return self._show_output


    def _node_administration(self):
        # Must be called after change of analysis type, since some components may be
        # included/excluded from the node administration for certain analysis types.
        self.N, self.node_index = self._assign_node_indices()
        self.N = self._assign_augmented_slots(self.N)

        # TODO: Better to separate its purpose from the printing.
        if (self.ctx.analysis_type != self._prev_analysis_type) and self.show_output():
            self._prev_analysis_type = self.ctx.analysis_type
            print(f"Node administration complete:")
            print(f"  Ground node: {self.ground_node}")
            print(f"  Components: {len(self.components)}")
            print(f"  Non-linear components: {self.number_of_non_linear_components()}")
            print(f"  Nodes (excluding ground): {len(self.node_index)}")
            print(f"  Size of MNA matrix: {self.N}")


    def number_of_non_linear_components(self):
        n = 0
        for comp in self.components:
            if not comp.linear():
                n += 1
        return n


    def _all_nodes(self) -> List[Node]:
        """Return a list of all nodes in the circuit."""
        return list(self.node_index.keys())


    def _prepare_for_solving(self) -> None:
        # Prepare the circuit for solving

        # Get all the stamping helpers
        for _, factory in registry.factories(cls=StampingHelper):
            stamping_helper = factory.create_helper(self.circuit, self.ctx)
            if stamping_helper is not None:
                self._stamping_components.append(stamping_helper)
                stamping_helper.prepare(self.circuit, self.ctx)


    def _estimate_solution(self):
        return np.zeros(self.N, dtype=complex)


    def _solve_mna(self,
                  freq: float = 0,
                  return_real: bool = False
                  ) -> SingleFrequencySolution:
        """
        AC & DC small-signal MNA solver.

        Returns:
            voltages: dict node -> complex voltage
            currents: dict comp_id | component -> complex current
        """
        if self._stats:
            if freq == 0:
                self._stats.dc_analysis += 1
            else:
                self._stats.ac_analysis += 1

        self.ctx.s = 1j * 2 * np.pi * freq
        if self.ctx.analysis_type is None:
            self.ctx.analysis_type = Analysis.AC if freq != 0 else Analysis.DC

        # Prepare the circuit for solving.
        # Do this at the very last moment just before solving, when everything  is ready,
        # since some components may need to know the node indices for preparation.
        if not self._prepared:
            self._prepare_for_solving()

            # Collect all stamping component instances and current-returning
            # components in the circuit, including those provided by helpers.
            for comp in self.components:
                if comp.stamps():
                    self._stamping_components.append(comp)
            for comp in list(self.components) + list(self.circuit.component_not_added.values()):
                if comp.returns_current():
                    self._current_components.append(comp)

            self._prepared = True

#        self.ctx.x = np.zeros(self.N, dtype=complex) # initial guess for solution vector,
#                                                     # used for nonlinear iteration
#        x_prev = np.zeros(self.N, dtype=complex)

        self.ctx.x = self._estimate_solution() # initial guess for solution vector,
                                               # used for nonlinear iteration

        converged = False
        attempts = 0
        check_for_convergence_after = 1 # number of iterations to perform before checking for convergence
        max_attempts = None
        fail = False
        while not converged and not fail:
            self.ctx.Y = self._zero_MNA_matrix(self.N)
            self.ctx.z = self._zero_RHS(self.N)
            self._stamp()
            x_prev = self.ctx.x # no deepcopy needed as in the next line ctx.x will get newly allocated array
            self.ctx.x = self._solve_matrix_equation()
            if self._has_nonlinear_components():
                attempts += 1
                if attempts >= check_for_convergence_after:
                    # Check for convergence
                    converged = self._check_convergence(x_prev)
                    if not converged:
                        # Check if we should stop trying to get convergence
                        if max_attempts and attempts > max_attempts:
                            # failed to converge
                            if self._stats:
                                fail = True
                                self._stats.not_converged += 1
                        elif self._stats:
                            # retry convergence
                            self._stats.additional_solves += 1
                            # Check if we have a new max for convergence attempts
                            if self._stats.max_resolves < attempts:
                                self._stats.max_resolves = attempts
            else:
                converged = True
        voltages = self._extract_node_voltages(return_real)
        currents = self._extract_currents(return_real)
        if os.environ.get("IMPULSO_DEBUG", '0') == '1':
            print("Y-matrix:\n", self.ctx.Y,"\n")
            print("x-vector:\n", self.ctx.x, "\n")
            print("z-vector:\n", self.ctx.z, "\n")
            self._print_voltages(voltages)
            self._print_currents(currents)
        return voltages, currents


    def _print_voltages(self, voltages: Dict[Node, complex]):
        print("Node voltages:")
        for node, voltage in voltages.items():
            print(f"Node {node}: {voltage} V")
        print()


    def _print_currents(self, currents: Dict[str | Component, complex]):
        print("Currents through components:")
        for comp, current in currents.items():
            if isinstance(comp, Component):
                print(f"Component {comp.id}: {current} A")
        print()


    @cache
    def _has_nonlinear_components(self) -> bool:
        """Check if the circuit contains any nonlinear components."""
        for comp in self.components:
            if not comp.linear():
                return True
        return False


    def _check_convergence(self, x_prev) -> bool:
        dx = self.ctx.x - x_prev
        tol = 1e-6
        err = np.max(np.abs(dx))
        return err < tol


    def _extract_currents(self,
                          return_real: bool
                          ) -> dict[str|Component, Tuple[complex, ...]]: # dict comp_id | component -> complex current
        currents = {}
        for comp in self._current_components:
            current = comp.current(self.ctx)
            if return_real:
#                if isinstance(current, tuple):
#                    current = tuple([c.real for c in current])
#                else:
#                    current = current.real
                current = current.real
            # TODO: Decide if we want to return currents by component id or by Component instance.
            # Several functions define a return type of only Component, not str
            currents[comp.id] = current # by id
            currents[comp] = current # by Component
        return currents


    def _extract_node_voltages(self,
                               return_real: bool
                               ) -> Dict[Node, complex]: # dict node id -> voltage
        '''
        '''
        voltages = {node: self.ctx.x[i].real if return_real else self.ctx.x[i] for node, i in self.node_index.items()}
        voltages[self.ground_node] = 0.0
        return voltages


    def _solve_matrix_equation(self) -> NDArray[np.complex128] :
        '''
        '''
        if self._stats:
            self._stats.solves += 1
        try:
            return np.linalg.solve(self.ctx.Y, self.ctx.z) # type: ignore
        except np.linalg.LinAlgError as e:
            if self._stats:
                self._stats.singulars += 1
            raise e



    def _zero_RHS(self, N):
        '''
        '''
        return np.zeros(N, dtype=complex)


    def _zero_MNA_matrix(self, N):
        '''
        '''
        return np.zeros((N,N), dtype=complex)


    def _assign_node_indices(self) -> Tuple[int, Dict[Node,int]]:

        def node_key(x: str | int) -> str:
            if isinstance(x, int):
                return str(x)
            else:
                return x

        '''
        '''
        # --- Collect nodes ---
        all_nodes = set()
        for comp in self.components:
            # Check if this is only a simulation directve,
            # without nodes, that should not be included
            # in the node administration
            try:
                directive = comp.is_directive() # pyright: ignore[reportAttributeAccessIssue]
            except AttributeError:
                directive = False
            if not directive:
                all_nodes.update(self.nodes.get(comp,[]))
        if None in all_nodes:
            all_nodes.remove(None)
        # Node administration for the MNA matrix:
        node_list = list(all_nodes - {self.ground_node})
        node_list.sort(key=lambda x: str(x)) # Sort the mode_list to remove randomness from the systenm.
                                             # node_list was created from a set, which is unordered,
                                             # and whose traversal changes on every run of Python.
                                             # When not sorted reproducibility suffers in
                                             # difficult simulations.
        node_index = {n: i for i, n in enumerate(node_list)} # index from node number into its location in the MNA matrix
        num_nodes = len(node_list)
        return num_nodes, node_index


    def _assign_augmented_slots(self, N) -> int:
        '''
        Assign a slot to all components that require one in the
        MNA matrix (voltage sources, VCVS, CCVS, Wires, Inductors, Opamps)
        '''
        self.augm_idx = {}
        for comp in self.components:
            if comp.augments(self.ctx):
                self.augm_idx[comp] = N
                N = N + 1
        return N


    def _stamp(self):
        for comp in self._stamping_components:
            comp.stamp(self.ctx)




def API_solve_dc(circuit: Circuit,
                 show_output: bool = False,
                 stats: Optional[Statistics] = None
                 ) -> SingleFrequencySolution | MultipleFrequencySolution:
    '''
    Convenience function to solve a circuit for DC analysis.
    '''
    solver = Solver_ACDC(circuit)
    with Statistics(show_output,stats) as _stats:
        return solver.solve(freq=0, show_output=show_output, stats=_stats)


def API_solve_ac(circuit: Circuit,
                 freq: float | List[float],
                 show_output: bool = False,
                 stats: Optional[Statistics] = None
                ) -> SingleFrequencySolution | MultipleFrequencySolution:
    '''
    Convenience function to solve a circuit for AC analysis.
    '''
    all_sources = circuit.all_of_type(PowerSource)
    ac_sources = [src for src in all_sources if src.is_ac()] # type: ignore
    if not ac_sources:
        raise TopologyError("No AC sources found in the circuit. The results may be meaningless.")

    non_linears = set() # all nonlinear components in the circuit
    for comp in circuit.components:
        if not comp.linear():
            non_linears.add(comp)

    solver = Solver_ACDC(circuit)
    with Statistics(show=show_output, owner=stats) as _stats:
        if show_output:
            print("\nPerforming DC operating point analysis:")
        if len(non_linears) > 0:
            # First do a operating point analysis
            solution: SingleFrequencySolution = solver.solve(freq=0, show_output=show_output, stats=_stats) # type: ignore
            _, idc = solution
            for comp in non_linears:
                comp.set_admittance_for_ac(idc[comp])

        if isinstance(freq, float):
            # single frequency AC analysis
            if show_output:
                print("\nPerforming single frequency AC analysis:")
                print(f'Frequency: {Quantity(freq,"Hz").render(form='si',spacer='')}')
            results = solver.solve(freq=freq, show_output=show_output, stats=_stats)
        else:
            # AC sweep over multiple frequencies
            results = {}
            if show_output:
                print("\nPerforming frequency range AC analysis:")
                f0 = Quantity(freq[0],"Hz").render(form='si',spacer='') # type: ignore
                f1 = Quantity(freq[-1],"Hz").render(form='si',spacer='') # type: ignore
                print(f'Frequency range: {f0}..{f1}')
            first = True
            for f in freq: # type: ignore
                results[f] = solver.solve(freq=f, show_output=show_output and first, stats=_stats)
                first = False

    return results


