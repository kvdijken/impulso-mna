import matplotlib.pyplot as plt
import numpy as np

from impulso import *

plt.rcParams['axes.xmargin'] = 0

_v = 1
_r1 = 100
_r2 = 1
_f = 189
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

if True:
    t, v, i, transient_result = solve_transient_until_steady_state(circuit,
                                                                dt=5e-5,
                                                                show_output=True,
                                                                tolerance=1e-2,
                                                                window_time = 2.5/_f,  # 2.5 periods of the input signal
    #                                                               detector=Detector.PERIODIC,
                                                                detector=Detector.SUBSAMPLING,
                                                                until=None)
else:
    t, v, i, transient_result = solve_transient_until_steady_state(circuit,
                                                                dt=1e-5,
                                                                show_output=True,
                                                                tolerance=1e-1,
                                                                window_time = 2/_f,
    #                                                               detector=Detector.PERIODIC,
                                                                detector=Detector.SUBSAMPLING,
                                                                until=None)


print("\n" + str(transient_result))

plt.plot(t,v[2],'k')
plt.suptitle(title([('R', _r1, 'Ω'), ('C', _c, 'F'), ('V', _v, 'V'), ('frequency', _f, 'Hz')]))
plt.title('Transient simulation until steady state detected')
plt.xlabel('Time (s)')
plt.ylabel(f'$V_C$ (V)')
plt.grid()
plt.show()

