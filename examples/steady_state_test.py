import numpy as np
import matplotlib.pyplot as plt

from impulso import *

plt.rcParams['axes.xmargin'] = 0

R = Resistor(resistance=100, id='R')
C = Capacitor(capacitance=1e-3, initial_voltage=1, id='C')

circuit = Circuit()
circuit.add(C, [0,1])
circuit.add(R, [1,0])

if False:
    t, v, i = solve_transient(circuit, t_stop=1, dt=1e-3, show_output=True)
else:
      t, v, i = solve_transient_until_steady_state(circuit, t_stop=1, dt=1e-3, show_output=False)

plt.plot(t,v[1],'k')
plt.title('R=100Ω, C=1mF, initial voltage=1V')
plt.xlabel('Time (s)')
plt.ylabel(f'$V_c$ (V)')
plt.grid()
plt.show()
