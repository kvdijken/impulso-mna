from __future__ import annotations
from typing import List, Protocol, Tuple, Optional, Callable, TYPE_CHECKING, Any, runtime_checkable
import uuid
import abc

import numpy as np
from numpy.typing import NDArray
from quantiphy import Quantity

from ..base import Analysis, Node

if TYPE_CHECKING:
    from ..circuit import Circuit


LARGE_CONDUCTANCE = 1e12


class Stamper(Protocol):
    def stamp(self,
              ctx: Context):
        ...



class HasAdmittance(Protocol):

    @abc.abstractmethod
    def admittance(self) -> complex:
        pass


class CircuitItem(abc.ABC):
    """Base class for items in the circuit (components and instructions)."""
    __value__: Any

    def __init__(self, id: Optional[str] = None):
        self.id = id or uuid.uuid4().hex

    def __str__(self) -> str:
        return self.id

    def __repr__(self) -> str:
        try:
            value = self.__value__()
            _type_name = self.__component_typename__()
            if value is None:
                return _type_name
            else:
                if not isinstance(value,str):
                    value = str(value)
                return _type_name + "=" + value
        except:
            return self.__str__()

    def __component_typename__(self) -> str:
        """
        Should return a short unambiguous name for the component type,
        e.g. "R" for resistor, "C" for capacitor, etc.
        """
        return self.__class__.__name__

    def init_state(self) -> None:
        """Initialize any internal state for transient analysis."""
        pass

    def initialize_transient_state(self, ctx: Context) -> None:
        """Initialize any internal state for transient analysis based on the context."""
        pass

    def update_state(self, ctx: Context) -> None:
        """Update internal state based on current solution for transient analysis."""
        pass

    def initial_state_from_solution(self, ctx: Context) -> None:
        """
        Transfers the current solution to the initial state.
        This can be used to simulate changes in simulation
        parameters between transient analyses.
        """
        pass


class Context():
    ground_node: Node
    analysis_type: Analysis
    x: NDArray[np.complex128] # previous solution vector (node voltages)
    Y: NDArray[np.complex128] # augmented admittance matrix
    z: NDArray[np.complex128] # RHS vector

    t: float # time
    dt: float # timestep
    s: Optional[complex] # complex frequency

    # query index into admittance matrix for a given circuit item
    idx_query_fn: Callable[[CircuitItem |      # query circuit item
                            Tuple[Node, ...]], # query list of nodes
                            Tuple[int |
                                  None, ...]]  # returns tuple of indices into admittance matrix
                                               # For every node which has no index into matrix
                                               # (eg. ground node) it returns None in the tuple

    # query augmentation index for a given circuit item (if it augments the system)
    augm_query_fn: Callable[[CircuitItem], int]

    # query nodes of a circuit item (e.g. component)
    nodes_query_fn: Callable[[CircuitItem],
                             Tuple[Node, ...]]

    # This dataclass can be extended with additional fields as needed.
    #
    # For transient analysis we can add time, dt, previous
    # voltages and currents etc.
    #
    # For AC analysis we can add the complex frequency, etc.


class Component(CircuitItem):
    """
    Base class for all circuit components.
    """

    def __repr__(self) -> str:
        _value = self.__value__()
        _type_name = self.__component_typename__()
        result = self.id + '(' + _type_name + ")"
        if _value is not None:
            if not isinstance(_value,str):
                _value = str(_value)
            result += '=' + _value
            if isinstance(self, EnergyStorageComponent):
                _initial = self.__initial__()
                if _initial is not None:
                    result += f" (initial={Quantity(_initial[0], _initial[1]).render(form='si',spacer='')})"
        return result

    @abc.abstractmethod
    def __value__(self) -> Tuple[float, str] | None:
        """
        Returns the value of the component as a human readable form.
        This is a plain str becuase some components may have more values
        (e.g. a SinusoidalVoltageSource has amplitude, frequency, phase, etc.).
        """
        ...

    def augments(self, ctx: Context) -> bool:
        return False

    def stamps(self) -> bool:
        """Whether this component stamps itself into the admittance matrix."""
        return True

    def returns_current(self) -> bool:
        """Whether this component can return a current when queried."""
        return True

    def linear(self) -> bool:
        return True

    @abc.abstractmethod
    def current(self, ctx: Context) -> complex | Tuple[complex, ...]:
        # Returns the current through the component (or tuple of currents for multi-terminal components).
        # The current is retrieved from the solution vector x in the context, using the augmentation index of the component.
        pass

    def before_add(self,
                   circuit: Circuit,
                   nodes: Tuple[Node, ...]
                   ) -> bool:
        """
        Hook called before adding to circuit. Can be used to modify the circuit.

        Returns:
            should_add_component: whether the component itself should be added to the circuit
            E.g. for a BJT, we do NOT add the BJT component itself, but its internal resistors,
            diodes and capacitors. These are added instead by the BJT itself.
        """
        return True


class CompoundComponent(Component):
    """
    A component that contains other components (e.g. subcircuit).
    """

    def current_component(self, terminal: int) -> Component:
        # Returns the current measuring component for the given terminal.
        # The terminal is an integer index (0, 1, 2, ...) corresponding
        # to the terminals of the compound component, same numbering
        # as used for connecting them to nodes in the circuit.
        raise NotImplementedError(
            "CompoundComponent.current_component must be implemented by subclasses."
        )



@runtime_checkable
class EnergyStorageComponent(Protocol):
    """
    Base class for energy storage components (capacitors and inductors).
    """

    def __initial__(self) -> Tuple[float, str] | None:
        """
        Returns the initial energy stored in the component
        - initial voltage for capacitors
        - initial current for inductors

        Returns None if no initial condition is specified.
        Returns a tuple of (value, unit) if an initial condition is specified.
        """
        ...

    def __initial_energy__(self) -> float | None:
        """
        Returns the initial energy stored in the component
        Returns None if no initial condition is specified.
        Unit is Joule
        """
        ...
