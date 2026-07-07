import numpy as np
import matplotlib.pyplot as plt

from quantiphy import Quantity

from impulso import Circuit, Capacitor, Inductor
from impulso.transient import *

plt.rcParams['axes.xmargin'] = 0


l1 = 1e-3
c1 = 1e-6

L1 = Inductor(inductance=l1, id='L1', initial_current=1e-3)
C1 = Capacitor(capacitance=c1, id='C1', initial_voltage=0.0)

circuit = Circuit()
circuit.add(C1, [1, 0])
circuit.add(L1, [0, 1])

print(circuit)

t_stop = .001
t, v, i, _ = API_solve_transient_fixed_time(circuit,t_stop=t_stop, dt=t_stop/5000, show_output=True)

plt.plot(t, np.real(v[1]),'k',label='Voltage at node 1')
plt.xlabel('Time (s)')
plt.ylabel('Voltage (V)')
plt.suptitle('Resonating LC Tank Circuit')
plt.title(f'L={Quantity(l1,"H").render()}, C={Quantity(c1,"F").render()}, Initial current={Quantity(L1.initial_current,"A").render()}') # type: ignore
plt.grid()
plt.show()
