# Ebers-Moll approximation as in https://en.wikipedia.org/wiki/Bipolar_junction_transistor

from __future__ import annotations

import uuid
from typing import List, Tuple, Optional, Protocol, TYPE_CHECKING

if TYPE_CHECKING:
    from ..circuit import Circuit

import numpy as np

from ..base import Analysis, Node
from .diode import Diode
from .capacitor import Capacitor
from ..sources.cccs import CCCS
from .component import Component, CompoundComponent, Context
from ..sources.dcvoltagesource import DCVoltageSource


class BJTLike(Protocol):
    Va: float # Early voltage

    # internal nodes
    _b0: str # internal node between base and base-emitter diode
    _e0: str # internal node between emitter and base-emitter diode
    _c0: str # internal node between collector and base-collector diode

    # Zero volt voltage sources for current measurement
    v0b: DCVoltageSource # base
    v0e: DCVoltageSource # emitter
    v0c: DCVoltageSource # collector

    def get_id(self) -> str:
        ...

class Rout(Component):
    ''' Output resistance, which is a CCR. '''

    def __init__(self,
                 bjt: BJTLike,
                 ):
        self.bjt = bjt
        super().__init__(id=f"{bjt.get_id()}_Rout")

    def __value__(self) -> str | None:
        return None

    def linear(self):
        return False

    def stamp(self, ctx: Context):
        if ctx.analysis_type == Analysis.AC:
            g = self.admittance_ac
        else:
            # collector current
            ic = np.abs(self.bjt.v0c.current(ctx))

            # calculate rout
            g = max(ic, 1e-12) / self.bjt.Va

        # stamp
        i, j = ctx.idx_query_fn(self)
        assert i is not None # internal node, never ground
        assert j is not None # internal node, never ground
        ctx.Y[i, i] += g
        ctx.Y[j, j] += g
        ctx.Y[i, j] -= g
        ctx.Y[j, i] -= g

    def set_admittance_for_ac(self, i_dc: float):
        self.admittance_ac = i_dc / self.bjt.Va

    def current(self, ctx: Context) -> complex:
        i, j = ctx.idx_query_fn(self)
        if i is None:
            vi = 0
        else:
            vi = ctx.x[i]
        if j is None:
            vj = 0
        else:
            vj = ctx.x[j]
        vd = (vi - vj) # voltage over Rout
        ic = np.abs(self.bjt.v0c.current(ctx)) # collector current
        g = max(ic, 1e-12) / self.bjt.Va
        return vd * g


_NPN = 'NPN'
_PNP = 'PNP'

class BJT(CompoundComponent, BJTLike):
    # Ebers-Moll approximation for a BJT

    # Should be connected as [emitter, base, collector]
    # external nodes
    __emitter = 0
    __base = 1
    __collector = 2

    # internal nodes
    _b0: str # internal node between base and base-emitter diode
    _e0: str # internal node between emitter and base-emitter diode
    _c0: str # internal node between collector and base-collector diode

    def __init__(self,
                 bjttype: str,
                 alpha_f: float,
                 alpha_r: float,
                 ro: float,
                 Va: float,
                 cbc: float,
                 cbe: float,
                 id=None,
                 ):
        assert(bjttype in [_NPN, _PNP]), f"Invalid BJT type {type}. Must be 'NPN' or 'PNP'."
        self.bjttype = bjttype
        self.alpha_f = alpha_f
        self.alpha_r = alpha_r
        self.ro = ro
        self.Va = Va
        super().__init__(id=id)
        self._b0 = f"{self.id}_b0"
        self._e0 = f"{self.id}_e0"
        self._e02 = f"{self.id}_e02"
        self._c0 = f"{self.id}_c0"
        self._c02 = f"{self.id}_c02"
        self.cbc = cbc
        self.cbe = cbe

    def get_id(self) -> str:
        return self.id

    def __value__(self) -> str | None:
        return None

    def stamps(self) -> bool:
        return False

    def before_add(self,
                   circuit: Circuit,
                   nodes: Tuple[Node, ...]
                   ) -> bool:
        e = nodes[self.__emitter]
        b = nodes[self.__base]
        c = nodes[self.__collector]

        # All terminal zero volt voltage source point outwards to measure currents

        # internal zero volt voltage source to measure base current
        self.v0b = DCVoltageSource(voltage=0, id=f"{self.id}_V0b")
        circuit.add(self.v0b, [self._b0,b])

        # internal zero volt voltage source to measure emitter current
        self.v0e = DCVoltageSource(voltage=0, id=f"{self.id}_V0e")
        circuit.add(self.v0e, [self._e0,e])

        # internal zero volt voltage source to measure base-emitter diode current
        self.v0e2 = DCVoltageSource(voltage=0, id=f"{self.id}_V0e2")
        circuit.add(self.v0e2, [self._e02,self._e0])

        # base-emitter diode
        self.be_diode = Diode(id=f"{self.id}_Dbe")
        if self.bjttype == _NPN:
            circuit.add(self.be_diode, [self._b0,self._e02])
        else:
            circuit.add(self.be_diode, [self._e02,self._b0])

        # base-collector diode
        self.bc_diode = Diode(id=f"{self.id}_Dbc")
        if self.bjttype == _NPN:
            circuit.add(self.bc_diode, [self._b0,self._c02])
        else:
            circuit.add(self.bc_diode, [self._c02,self._b0])

        # internal zero volt voltage source to measure base-collector diode current
        self.v0c2 = DCVoltageSource(voltage=0, id=f"{self.id}_V0c2")
        circuit.add(self.v0c2, [self._c02,self._c0])

        # internal zero volt voltage source to measure collector current
        self.v0c = DCVoltageSource(voltage=0, id=f"{self.id}_V0c")
        circuit.add(self.v0c, [self._c0,c])

        # forward current amplification
        if self.bjttype == _NPN:
            _a = self.alpha_f
        else:
            _a = -self.alpha_f
        self.cccs_f = CCCS(A=_a, id=f"{self.id}_CCCSf")
        if self.bjttype == _NPN:
            circuit.add(self.cccs_f, [self._c0,self._b0])
        else:
            circuit.add(self.cccs_f, [self._b0,self._c0])
        self.cccs_f.connect(self.v0e2)

        # reverse current amplification
        if self.bjttype == _NPN:
            _a = self.alpha_r
        else:
            _a = -self.alpha_r
        self.cccs_r = CCCS(A=_a, id=f"{self.id}_CCCSr")
        if self.bjttype == _NPN:
            circuit.add(self.cccs_r, [self._e0,self._b0])
        else:
            circuit.add(self.cccs_r, [self._b0,self._e0])
        self.cccs_r.connect(self.v0c2)

        # output resistance
        self.rout = Rout(self)
        circuit.add(self.rout, [self._e0,self._c0])

        # base-collector capacitance
        self.cbc_cap = Capacitor(self.cbc, id=f"{self.id}_Cbc")
        circuit.add(self.cbc_cap, [self._b0,self._c0])

        # base emitter capacitance
        self.cbe_cap = Capacitor(self.cbe, id=f"{self.id}_Cbe")
        circuit.add(self.cbe_cap, [self._b0,self._e0])

        return False # False: do not add this BJT itself

    # TODO: Can be removed
    def current(self, ctx: Context) -> Tuple[complex,complex,complex]:
        # All currents positive going out of the terminal
        # Returned as (Ie, Ib, Ic)
        ie = self.v0e.current(ctx)
        ib = self.v0b.current(ctx)
        ic = self.v0c.current(ctx)
        return (ie, ib, ic)

    def stamp(self, ctx: Context):
        # All stamping is done by the internal components, so we do not stamp anything here.
        pass

    def returns_current(self) -> bool:
        """
        Whether this component can return a current when queried.
        For a BJT, we can return the currents through the terminals.
        Querying the current through the BJT itself is not meaningful, as it is a compound component.
        Query cels.current_component(terminal) to get the current measuring component for a given terminal.
        """
        return False

    def current_component(self, terminal: int) -> Component:
        # Returns the current measuring component for the given terminal (0=emitter, 1=base, 2=collector)
        # Remember that the current measuring components are zero volt voltage sources, which are connected
        # outwards from the BJT terminals. Current is positive going out of the terminal.
        if terminal == self.__emitter:
            return self.v0e
        elif terminal == self.__base:
            return self.v0b
        elif terminal == self.__collector:
            return self.v0c
        else:
            raise ValueError(f"Invalid terminal {terminal}. Must be 0 (emitter), 1 (base) or 2 (collector).")


class NPN(BJT):
    ''' NPN transistor modeled using the Ebers-Moll approximation.'''

    def __init__(self,
                 alpha_f=0.997,
                 alpha_r=1e-3,
                 ro=1e4,
                 Va=50,
                 cbc=4e-12,
                 cbe=12e-12,
                 id=None):

        super().__init__(bjttype=_NPN,
                         id=id,
                         alpha_f=alpha_f,
                         alpha_r=alpha_r,
                         ro=ro,
                         cbc=cbc,
                         cbe=cbe,
                         Va=Va)



class PNP(BJT):
    ''' PNP transistor modeled using the Ebers-Moll approximation.'''

    def __init__(self,
                 alpha_f=0.997,
                 alpha_r=1e-3,
                 ro=1e4,
                 Va=50,
                 cbc=4e-12,
                 cbe=10e-12,
                 id=None):

        super().__init__(bjttype=_PNP,
                         id=id,
                         alpha_f=alpha_f,
                         alpha_r=alpha_r,
                         ro=ro,
                         cbc=cbc,
                         cbe=cbe,
                         Va=Va)


# Utility functions to retrive emitter, base and collector currents
# from a list of currents returned by BJT.current()
def emitter_current(i: list[Tuple[complex,complex,complex]]) -> list[complex]:
    return [i[0] for i in i]

def base_current(i: list[Tuple[complex,complex,complex]]) -> list[complex]:
    return [i[1] for i in i]

def collector_current(i: list[Tuple[complex,complex,complex]]) -> list[complex]:
    return [i[2] for i in i]

