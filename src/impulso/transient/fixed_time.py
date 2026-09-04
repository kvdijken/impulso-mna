'''
This module provides a transient analysis status object type for
use in a fixed time transient analysis. Also a public API
function for doing a transient analysis is here.
'''


from enum import Enum
from typing import Protocol, Tuple, Optional, Dict, Type, List
import numpy as np
from numpy.typing import NDArray

from quantiphy import Quantity

from ..components.component import Context, Component
from ..components.capacitor import Capacitor
from ..components.inductor import Inductor
from .base import TransientAnalysisStatus, Stop
from ..circuit import Circuit
from ..acdc import Statistics, Current, Node
from ..pivot import *
from ..helpers import print_function_parameters
from .until import API_solve_transient_until



class FixedTimeAnalysisStatus(TransientAnalysisStatus):
    '''
    Status type for a transient simulation of a fixed
    time period
    '''
    _is_at_endoftime: bool = False

    def __init__(self, is_at_endoftime: bool):
        self._is_at_endoftime = is_at_endoftime

    def should_stop(self) -> bool:
        return self._is_at_endoftime



class FixedTimeStopCondition(Stop):
    '''
    Stop condition for a transient simulation of a fixed
    time period
    '''
    def __init__(self, t_stop: float):
        self.estimated_end_time = t_stop

    def __call__(self, ctx: Context) -> FixedTimeAnalysisStatus:
        return FixedTimeAnalysisStatus(ctx.t + ctx.dt > self.estimated_end_time)



def API_solve_transient_fixed_time(circuit: Circuit,
                    t_stop: float,
                    dt: float,
                    save_state: bool = False,
                    show_output: bool = False,
                    stats: Optional[Statistics] = None
                    ) -> Tuple[NDArray,             # time
                               Dict[Node,           # node
                                    NDArray],   # voltage over time
                               Dict[Component,  # component
                                    NDArray], # current over time
                               TransientAnalysisStatus
                               ]:

    if show_output:
        str = f"Starting transient solve until t={Quantity(t_stop,'s').render(form="si",spacer="")}:"
        print(str)
        print("=" * len(str) + "\n")
        print_function_parameters()
    return API_solve_transient_until(circuit=circuit,
                                 dt=dt,
                                 save_state=save_state,
                                 stop_condition=FixedTimeStopCondition(t_stop),
                                 show_output=show_output,
                                 stats=stats)

