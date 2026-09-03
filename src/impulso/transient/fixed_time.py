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
from .base import TransientAnalysisStatus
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

    def endoftime(ctx: Context) -> TransientAnalysisStatus:
        return FixedTimeAnalysisStatus(ctx.t + dt > t_stop)

    if show_output:
        print(f"Starting transient solve until t={t_stop}s:")
        print("===========================================\n")
        print_function_parameters()
    # Decorate the endoftime function with an estimated_end_time attribute for progress reporting
    endoftime.estimated_end_time = t_stop
    return API_solve_transient_until(circuit=circuit,
                                 dt=dt,
                                 save_state=save_state,
                                 cond_fn=endoftime,
                                 show_output=show_output,
                                 stats=stats)

