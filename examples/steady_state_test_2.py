import numpy as np
import matplotlib.pyplot as plt

from impulso import *

plt.rcParams['axes.xmargin'] = 0

R = Resistor(resistance=10, id='R')
C = Capacitor(capacitance=1e-6, initial_voltage=1, id='C')
L = Inductor(inductance=1e-3, id='L')

circuit = Circuit()
circuit.add(C, [0,1])
circuit.add(R, [1,2])
circuit.add(L, [2,0])

print(circuit)

if False:
    t, v, i = solve_transient(circuit, t_stop=1,dt=1e-3, show_output=False)
else:
    t, v, i = solve_transient_until_steady_state(circuit, dt=1e-6, show_output=True)

plt.plot(t,v[1],'k')
plt.suptitle('R=100Ω, C=1mF, L=1uH, initial voltage=1V')
plt.title('Transient simulation until steady state detected')
plt.xlabel('Time (s)')
plt.ylabel(f'$V_c$ (V)')
plt.grid()
plt.show()
