from __future__ import annotations
from typing import List, Optional, Type, TYPE_CHECKING, Tuple
import numpy as np

from quantiphy import Quantity

from .component import Component, Component, Context, EnergyStorageComponent
from ..base import Analysis
from ..helperregistry import registry, StampingHelper, Factory

if TYPE_CHECKING:
    from ..circuit import Circuit


LARGE_CONDUCTANCE = 1e12


class InductorGroup(StampingHelper):
    """
    A group of inductors that are mutually coupled.

    This is a helper class to manage the mutual
    coupling between multiple inductors.
    """
    _tol = 1e-6

    def __init__(self,
                 circuit: Circuit,
                 ctx: Context):
        self._circuit = circuit

        # Get the inductors and mutual inductances from the circuit
        self._inductors: dict[Inductor, int] = {} # map from Inductor to local _L index
        self._n = 0
        for comp in circuit.components:
            if isinstance(comp, Inductor):
                self._inductors[comp] = self._n
                self._n += 1
        self._mutuals: List[MutualInductance] = [c for c in circuit.components if isinstance(c, MutualInductance)]

        # node indices into MNA matrix for each inductor
        self._node_indices = {}
        for local_idx, ind in enumerate(self._inductors):
            self._node_indices[local_idx] = ctx.idx_query_fn(ind)

        self._n = len(self._inductors)

        # Create the mapping from local index in inductance matrix _L -> global index in admittance matrix
        self._local_to_global_idx: List[int] = []
        for i, ind in enumerate(self._inductors):
            self._local_to_global_idx.append(ctx.augm_query_fn(ind))

        # Calculate inductance matrix _L
        self._L = np.diag([ind.inductance for ind in self._inductors])
        for mutual in self._mutuals:
            M = mutual.mutual_M()
            L1 = mutual.L1
            L2 = mutual.L2
            i = self._inductors[L1] # map into local _L index
            j = self._inductors[L2] # map into local _L index

            if (self._L[i,j] != 0) or (self._L[j,i] != 0):
                raise ValueError("Multiple mutual inductances between the same pair of inductors is not supported")
            self._L[i,j] = M
            self._L[j,i] = M

        # Validation
        self._validate_L()

    def prepare(self, circuit: Circuit, ctx: Context):
        pass

    def __value__(self) -> str | None:
        return None

    def _validate_L(self):
        # Symmetry
        assert(np.allclose(self._L, self._L.T)) # L must be symmetric
        # Positive semidefinite
        eigvals = np.linalg.eigvalsh(self._L)
        if np.any(eigvals < -self._tol):
            raise ValueError("Non-physical inductance matrix")

    def returns_current(self) -> bool:
        return False

    def init_state(self):
        for ind in self._inductors.keys():
            ind.previous_current = ind.initial_current

    def _stamp_ac(self, ctx: Context):
        Z = ctx.s * self._L # pyright: ignore[reportAttributeAccessIssue]
        k = np.array(self._local_to_global_idx)
        ix_ = np.ix_(k, k)
        ctx.Y[ix_] -= Z

    def _stamp_transient(self, ctx: Context):
        z_eq = self._L / ctx.dt # pyright: ignore[reportAttributeAccessIssue]
        k = np.array(self._local_to_global_idx)
        ix_ = np.ix_(k, k)
        ctx.Y[ix_] -= z_eq
        i_prev = np.array([ind.previous_current for ind in self._inductors])
        ctx.z[k] -= z_eq @ i_prev

    def _stamp_initial_condition(self, ctx: Context):
        # Stamp as a current source corresponding to the initial current condition.
        for ind in self._inductors:
            if ind._has_initial_condition():
                i = ind.initial_current
                k = ctx.augm_query_fn(ind)
                ctx.z[k] -= i
                ctx.Y[k,k] = 1
            else:
                # No initial condition specified.
                # Treat as DC analysis.
                # Stamp as short
                # Assume (assert) the inductor has augmented the matrix
                k = ctx.augm_query_fn(ind)
                i, j = ctx.idx_query_fn(ind)
                if i is not None:
                    ctx.Y[i, k] += 1
                    ctx.Y[k, i] += 1
                if j is not None:
                    ctx.Y[j, k] -= 1
                    ctx.Y[k, j] -= 1


    def stamp(self, ctx: Context):
        if ctx.analysis_type == Analysis.IC:
            self._stamp_initial_condition(ctx)
        else:
            # Stamp topology
            for m in range(self._n):
                k = self._local_to_global_idx[m]
                i, j = self._node_indices[m]
                if i is not None:
                    ctx.Y[i, k] += 1
                    ctx.Y[k, i] += 1
                if j is not None:
                    ctx.Y[j, k] -= 1
                    ctx.Y[k, j] -= 1

            # Stamp constitutive
            if ctx.analysis_type == Analysis.DC:
                pass
            elif ctx.analysis_type == Analysis.AC:
                self._stamp_ac(ctx)
            elif ctx.analysis_type == Analysis.TRANSIENT:
                self._stamp_transient(ctx)


    def current(self, ctx: Context) -> complex:
        raise NotImplementedError("InductorGroup does not have a current, it's just a helper for managing inductors")



class Inductor(Component, EnergyStorageComponent):

    def __init__(
        self,
        inductance: float,
        dot_at_node1: bool = True,
        initial_current: float | None = None, # initial current through the inductor
                                              #
                                              # if None, don't care; let the IC solve
                                              # determine the inductor current. This
                                              # inductor will be treated as a regular
                                              # inductor with no initial condition for
                                              # the IC analysis, and will be initialized
                                              # to the current obtained from IC analysis
                                              # at t=0 for transient analysis.
                                              #
                                              # if not None, this will be the initial
                                              # current through the inductor for the
                                              # initial condition analysis (IC). For
                                              # transient analysis, the inductor will
                                              # be initialized to this current at t=0.
        id: Optional[str] = None,
    ):
        if inductance < 0:
            raise ValueError(f"Inductance must be non-negative, got {inductance}")
        super().__init__(id)
        self.dot_at_node1 = dot_at_node1
        self.inductance = inductance
        self.initial_current = initial_current

    def __component_typename__(self) -> str:
        return "L"

    def __value__(self) -> str | None:
        return Quantity(self.inductance,"H").render(form="si",spacer="")

    def __initial__(self) -> Tuple[float, str] | None:
        if self.initial_current is None:
            return None
        else:
            return (self.initial_current, "A")

    def __initial_energy__(self) -> float | None:
        """
        Returns the initial energy stored in the component
        Returns None if no initial condition is specified.
        Unit is Joule
        """
        if self.initial_current is None:
            return None
        else:
            return 0.5 * self.inductance * self.initial_current**2

    def _has_initial_condition(self) -> bool:
        return self.initial_current is not None

    def initialize_transient_state(self, ctx: Context):
        if self._has_initial_condition():
            self.previous_current = self.initial_current
        else:
            # No initial current specified for this inductor.
            # Treat as DC analysis, so we will initialize it to the current obtained from the IC analysis at t=0.
            augm = ctx.augm_query_fn(self)
            self.previous_current = ctx.x[augm]

    def update_state(self, ctx: Context):
        augm = ctx.augm_query_fn(self)
        self.previous_current = ctx.x[augm]

    def initial_state_from_solution(self, ctx: Context) -> None:
        augm = ctx.augm_query_fn(self)
        self.initial_current = ctx.x[augm]

    def stamps(self) -> bool:
        # Let the stamping helper handle the stamping of the inductor.
        return False

    def augments(self, ctx: Context) -> bool:
        if ctx.analysis_type != Analysis.IC:
            return True
        else:
            return True

    def current(self, ctx: Context) -> complex:
        augm = ctx.augm_query_fn(self)
        return ctx.x[augm]


class MutualInductance(Component):
    """
    Coupling between two inductors.

    M = k * sqrt(L1 * L2)
    """

    def __init__(self,
                 L1: Inductor,
                 L2: Inductor,
                 coupling: float,
                 id: Optional[str] = None):

        if not (0 <= coupling <= 1):
            raise ValueError(f"Coupling coefficient must be between 0 and 1, got {coupling}")
        if L1 == L2:
            raise ValueError("Mutual inductance cannot be defined between the same inductor")
        super().__init__(id)
        self.L1 = L1
        self.L2 = L2
        self.k = coupling

    def __component_typename__(self) -> str:
        return "K"

    def __value__(self) -> Tuple[float, str] | None:
        return (self.k, self.L1.id + "," + self.L2.id)

    def stamps(self) -> bool:
        return False

    def returns_current(self) -> bool:
        return False

    def current(self, ctx: Context) -> complex | Tuple[complex, ...]:
        raise NotImplementedError("MutualInductance does not have a current, it's just a helper for managing inductors")

    def mutual_M(self):
        M = self.k * np.sqrt(self.L1.inductance * self.L2.inductance)
        sign = 1.0
        if self.L1.dot_at_node1 != self.L2.dot_at_node1:
            sign = -1.0
        return sign * M

    def augments(self, ctx: Context):
        return False

    def is_directive(self):
        return True

    def linear(self) -> bool:
        return True



class InductorGroupFactory(Factory):
    _groups: dict[Circuit, InductorGroup] = {}

    def creates(self) -> Type[StampingHelper]:
        return StampingHelper

    def create_helper(self,
                      circuit: Circuit,
                      ctx: Context) -> Optional[StampingHelper]:
        inductors = [c for c in circuit.components if isinstance(c, Inductor)]
        if len(inductors) == 0:
            return None
        # In principle there is one InductorGroup per Circuit,
        # but since for one Circuit we may decide to solve
        # for different type of analysis (IC, TRANSIENT) which
        # need different initialisation for InductorGroup,
        # we let the responsibility of creating a Inductorgroup
        # or not to the caller.
        group = InductorGroup(circuit, ctx)
        self._groups[circuit] = group
        return group


registry.register_factory("InductorGroup", InductorGroupFactory())


