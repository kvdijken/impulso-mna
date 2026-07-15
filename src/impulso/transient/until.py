'''
This module provides a public API method for doing a
transient analysis with stop condition provided by
the user given function. This stop condition can
be anything.
'''

from typing import Callable, Dict, List

from .base import TransientAnalysisStatus
from .engine import Solver_Transient
from ..circuit import Circuit
from ..components.component import Context, Component
from ..acdc import Statistics, Statistics, Current
from ..pivot import *
from ..helpers import print_function_parameters


def API_solve_transient_until(circuit: Circuit,
                              dt: float,
                              cond_fn: Callable[[Context], TransientAnalysisStatus],
                              save_state: bool = False,
                              show_output: bool = False,
                              stats: Optional[Statistics] = None
                              ) -> Tuple[NDArray,             # time
                                          Dict[Node,           # node
                                              List[float]],   # voltage over time
                                          Dict[str|Component,  # component
                                              List[Current]], # current over time
                                          TransientAnalysisStatus
                                          ]:
    if show_output:
        print("Starting transient solve until user defined stop criterium")
        print("==========================================================\n")
        print_function_parameters()
    solver = Solver_Transient(circuit, dt=dt)
    with Statistics(show=show_output,owner=stats) as _stats:
        _t, _v, _c, result = solver.solve_until(cond_fn=cond_fn,
                                                show_output=show_output,
                                                dt=dt,
                                                save_state=save_state,
                                                stats=_stats)
        _v = transpose_dicts(_v)
        _c = transpose_dicts(_c)
    return np.array(_t), _v, _c, result


