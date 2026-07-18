'''
This module provides a public API method for doing a
transient analysis with stop condition provided by
the user given function. This stop condition can
be anything.
'''

from typing import Callable, Dict, List

from numpy.typing import NDArray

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



def API_new_solve_transient_until(circuit: Circuit,
                                  dt: float,
                                  cond_fn: Callable[[Context], TransientAnalysisStatus],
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

    # TODO: Maybe split into extract_voltages and extract_currents?
    def extract(vc: NDArray, # 2D array of voltages and currents over time
                            # 1st index = node or component
                            # 2nd index = time
                idx: Dict[Node|Component, int], # index into vc by either
                                                # node (for voltage)
                                                # component (for current)
                what: Literal['voltage'] | Literal['current'] # return either voltages or currents
                ) -> Dict[K,List[Any]]:
        result: Dict[K,List[Any]] = defaultdict()
        for k in idx.keys():
            if isinstance(k,Component):
                if what == 'current':
                    result[k] = vc[idx[k]]
            elif what == 'voltage':
                # k is not a Component, so k must be a Node
                result[k] = vc[idx[k]]
        return dict(result)

    if show_output:
        print("Starting transient solve until user defined stop criterium")
        print("==========================================================\n")
        print_function_parameters()
    solver = Solver_Transient(circuit, dt=dt)
    with Statistics(show=show_output,owner=stats) as _stats:
        _t, _dict, _vc, result = solver.new_solve_until(cond_fn=cond_fn,
                                                    show_output=show_output,
                                                    dt=dt,
                                                    save_state=save_state,
                                                    stats=_stats)
        _v = extract(_vc,_dict,'voltage')
        _c = extract(_vc,_dict,'current')
    return np.array(_t), _v, _c, result


