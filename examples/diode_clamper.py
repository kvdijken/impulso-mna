import numpy as np
import matplotlib.pyplot as plt

from impulso import *

plt.rcParams['axes.xmargin'] = 0

V1 = SinusoidalVoltageSource(amplitude=1, frequency=10, id='V1')
R1 = Resistor(1000, id='R1')
D1 = Diode(id='D1')
D2 = Diode(id='D2')

circuit = Circuit()
circuit.add(V1, [0,1])
circuit.add(R1, [1,2])
circuit.add(D1, [2,0])
circuit.add(D2, [0,2])

t, v, i, _ = API_solve_transient_fixed_time(circuit=circuit, t_stop=0.25, dt=0.0001, show_output=True)

plt.plot(t, v[2], 'k', label='V(2)')
plt.xlabel('Time (s)')
plt.ylabel('Voltage (V)')
plt.grid()
plt.legend()
plt.show()
