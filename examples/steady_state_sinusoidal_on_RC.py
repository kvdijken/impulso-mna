import matplotlib.pyplot as plt
import numpy as np

from impulso import *
from impulso.transient import *

plt.rcParams['axes.xmargin'] = 0

_v = 1
_r1 = 100
_r2 = 1
_f = 31
_c = 1e-3
_vc = 10


V = SinusoidalVoltageSource(amplitude=_v, frequency=_f, id='V')
R1 = Resistor(resistance=_r1, id='R1')
R2 = Resistor(resistance=_r2, id='R2')
C = Capacitor(capacitance=_c, initial_voltage=_vc, id='C')

circuit = Circuit()
circuit.add(V, [0,1])
circuit.add(R1, [1,0])
circuit.add(R2, [1,2])
circuit.add(C, [0,2])

print(circuit)

@profile
def do_it():
    if False:
        t, v, i, transient_result = API_new_solve_transient_until_steady_state(circuit,
                                                                        dt=5e-5,
                                                                        show_output=True,
                                                                        window_time = 2.5/_f,  # 2.5 periods of the input signal
                                                                        detector_id=SUBSAMPLING_STEADY_STATE,
                                                                        until=None)
    else:
        t, v, i, transient_result = API_new_solve_transient_until_steady_state(circuit,
                                                                        dt=5e-5,
                                                                        show_output=True,
                                                                        window_time = 2.5/_f,  # 2.5 periods of the input signal
                                                                        detector_id=OSCILLATING_STEADY_STATE,
                                                                        until=None)
    return t,v,i,transient_result

t, v, i,transient_result = do_it()
print("\n" + str(transient_result))

plt.plot(t,v[2],'k')
plt.suptitle(title([('R', _r1, 'Ω'), ('C', _c, 'F'), ('V', _v, 'V'), ('frequency', _f, 'Hz')]))
plt.title('Transient simulation until steady state detected')
plt.xlabel('Time (s)')
plt.ylabel(f'$V_C$ (V)')
plt.grid()
plt.show()
