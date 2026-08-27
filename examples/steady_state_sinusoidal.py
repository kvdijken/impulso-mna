import matplotlib.pyplot as plt
import numpy as np

from impulso import *
from impulso.transient import *

plt.rcParams['axes.xmargin'] = 0

_v = 1
_r = 1000
_f = 1000

V = SinusoidalVoltageSource(amplitude=_v, frequency=_f, id='V')
R = Resistor(resistance=_r, id='R')

circuit = Circuit()
circuit.add(V, [0,1])
circuit.add(R, [1,0])

print(circuit)

t, v, i, _ = API_new_solve_transient_until_steady_state(circuit,
                                                dt=1e-5,
                                                detector_id=PERIODIC_STEADY_STATE,
                                                show_output=True,
                                                rel_tol=1e-5,
                                                window=1000)

plt.plot(t,v[1],'k')
plt.suptitle(title([('R', _r, 'Ω'), ('V', _v, 'V'), ('frequency', _f, 'Hz')]))
plt.title('Transient simulation until steady state detected')
plt.xlabel('Time (s)')
plt.ylabel(f'$V_R$ (V)')
plt.grid()
plt.show()

