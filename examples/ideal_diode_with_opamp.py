import numpy as np
import matplotlib.pyplot as plt

from impulso import Circuit, Diode, Resistor, SinusoidalVoltageSource, Opamp
from impulso.transient import *


plt.rcParams['axes.xmargin'] = 0

R1 = Resistor(resistance=1e3,id='R1')
V1 = SinusoidalVoltageSource(amplitude=1, frequency=1000, id='V1')
OA1 = Opamp(id='OA1')
D1 = Diode(id='D1')
D1.DIODE_LIMITER_NVT = 100  # Use a less aggressive limiter for better convergence in this test

gnd = 0
pos = 1
neg = 2
out = 3

circuit = Circuit(ground_node=gnd)
circuit.add(V1, [gnd, pos])
circuit.add(OA1, [pos, neg, out])
circuit.add(D1, [out, neg])
circuit.add(R1, [neg, gnd])

print(circuit)

stop = 0.005
t = np.linspace(0, stop, 1000)
t,v,c,_ = API_solve_transient_fixed_time(circuit,
                         t_stop=stop,
                         dt=stop/1000,
                         show_output=True)

plt.plot(t, v[pos], label="Input voltage")
plt.plot(t, v[neg], label="Output voltage")
plt.grid()
plt.xlabel("Time (s)")
plt.ylabel("Voltage (V)")
plt.title("Ideal Diode with opamp and diode")
plt.legend()
plt.show()
