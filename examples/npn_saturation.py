import matplotlib.pyplot as plt
import numpy as np

from impulso import Circuit, NPN, Resistor, Capacitor, DCVoltageSource, SinusoidalVoltageSource
from impulso.transient import *


plt.rcParams['axes.xmargin'] = 0


Q1 = NPN(id='Q1')
R1 = Resistor(resistance=9000, id='R1')
R2 = Resistor(resistance=1000, id='R2')
Rc = Resistor(resistance=3000, id='Rc')
Re = Resistor(resistance=100, id = 'Re')
C1 = Capacitor(capacitance=1e-6, id='C1')
Vcc = DCVoltageSource(voltage=10, id='Vcc')
Vin = SinusoidalVoltageSource(amplitude=.1, frequency=1000, id='Vin')

circuit = Circuit()
circuit.add(Q1, [5,3,4])
circuit.add(R1, [1,3])
circuit.add(R2, [3,0])
circuit.add(Rc, [1,4])
circuit.add(Re, [5,0])
circuit.add(Vcc, [0,1])
circuit.add(Vin, [0,2])
circuit.add(C1, [2,3])

print(circuit)

t, v, c, _ = API_solve_transient_fixed_time(circuit, t_stop=0.005, dt=0.000005, show_output=True)

fig, ax = plt.subplots()
ax2 = ax.twinx()

v3 = np.array(v[3])
v4 = np.array(v[4])
if False:
    i = np.array(c[Q1]) # emitter-base-collector currents
    ic = -i[:,2] # # only collector current
else:
    comp = Q1.current_component(2)
    ic = -c[comp]

ax.plot(t, v4, 'k', label='Vc')
ax.plot(t, v3, 'k--', label='Vb')
ax2.plot(t, ic, 'k--', label='Ic')
ax.grid()
ax.legend()
plt.show()


