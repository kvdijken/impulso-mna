from ast import If

import numpy as np
import matplotlib.pyplot as plt

from impulso import *
from impulso.transient import *

plt.rcParams['axes.xmargin'] = 0

_r = 1
_c = 1e-6
_l = 1e-3
_v = 1

R = Resistor(resistance=_r, id='R')
C = Capacitor(capacitance=_c, initial_voltage=_v, id='C')
L = Inductor(inductance=_l, id='L')

circuit = Circuit()
circuit.add(C, [0,1])
circuit.add(R, [1,2]) # This resistor is required.
                      # If not present, the circuit
                      # is underdetermined and the
                      # simulation will fail with a
                      # singular matrix.
circuit.add(L, [2,0])

print(circuit)

t, v, i, transient_result = API_solve_transient_until_steady_state(circuit,
                                                               dt=5e-6,
                                                               detector_id=CONSTANT_STEADY_STATE,
                                                               show_output=True,
                                                               rel_tol=1e-6,
                                                               window=100,
                                                               after=0)

print("\n" + str(transient_result))

plt.plot(t,v[1],'k')
plt.suptitle(title([('R', _r, 'Ω'), ('C', _c, 'F'), ('L', _l, 'H'), ('capacitor initial voltage', _v, 'V')]))
plt.title('Transient simulation until steady state detected')
plt.xlabel('Time (s)')
plt.ylabel(f'$V_c$ (V)')
plt.grid()
plt.show()
