'''
This module provides a public API method for doing a
transient analysis with stop condition provided by
the user given function. This stop condition can
be anything.
'''

from typing import Callable, Dict, List

from numpy.typing import NDArray

from .base import TransientAnalysisStatus, Stop
from .engine import Solver_Transient
from ..circuit import Circuit
from ..components.component import Context, Component
from ..components.bjt import NPN
from ..acdc import Statistics, Statistics, Current
from ..pivot import *
from ..helpers import print_function_parameters


def API_solve_transient_until(circuit: Circuit,
                                  dt: float,
                                  stop_condition: Stop,
                                        # If cond_fn exposes an 'estimated_end_time' (float) attribute,
                                        # it will be used to show progress
                                  save_state: bool = False,
                                  show_output: bool = False,
                                  stats: Optional[Statistics] = None
                                  ) -> Tuple[NDArray,         # time
                                             Dict[Node,       # node
                                                  NDArray],   # voltage over time
                                             Dict[Component,  # component
                                                  NDArray],   # current over time
                                             TransientAnalysisStatus
                                            ]:

    def extract_voltages(vc: NDArray, # 2D array of voltages and currents over time
                            # 1st index = node or component
                            # 2nd index = time
                idx: Dict[Node|Component, int], # index into vc by either
                                                # node (for voltage)
                                                # component (for current)
                ) -> Dict[K,List[Any]]:
        result: Dict[K,List[Any]] = defaultdict()
        for k in idx.keys():
            if not isinstance(k,Component):
                # k is not a Component, so k must be a Node
                result[k] = vc[idx[k]]
        return dict(result)

    def extract_currents(vc: NDArray, # 2D array of voltages and currents over time
                            # 1st index = node or component
                            # 2nd index = time
                         idx: Dict[Node|Component, int], # index into vc by either
                                                         # node (for voltage)
                                                         # component (for current)
                ) -> Dict[Component,List[Current]]:
        result = CurrentDict()
        for k in idx.keys():
            if isinstance(k,Component):
                result[k] = vc[idx[k]]
        return result

    if show_output:
        print("Starting transient solve until userdefined stop criterium")
        print("=========================================================\n")
        print_function_parameters()
    solver = Solver_Transient(circuit, dt=dt)
    with Statistics(show=show_output,owner=stats) as _stats:
        _t, _dict, _vc, result = solver.solve_until(stop_condition=stop_condition,
                                                    show_output=show_output,
                                                    dt=dt,
                                                    save_state=save_state,
                                                    stats=_stats)
        _v = extract_voltages(_vc,_dict)
        _c = extract_currents(_vc,_dict)
    return np.array(_t), _v, _c, result


