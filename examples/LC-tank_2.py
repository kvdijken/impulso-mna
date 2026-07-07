# This demonstrates a simple LC tank circuit with an initial voltage on the capacitor.
# The inductor does not have an set initial current, it is left open to the initial
# condition solver.

# The circuit is solved using the `solve_transient` function from the `impulso` library,
# and the results are plotted using Matplotlib.


import numpy as np
import matplotlib.pyplot as plt

from quantiphy import Quantity

from impulso import Circuit, Capacitor, Inductor, Resistor
from impulso.transient import *

plt.rcParams['axes.xmargin'] = 0

l1 = 1e-3
c1 = 1e-6
r1 = 10

L1 = Inductor(inductance=l1, id='L1')
C1 = Capacitor(capacitance=c1, id='C1', initial_voltage=1.0)
R1 = Resistor(resistance=r1, id='R1')

circuit = Circuit()
circuit.add(C1, [1, 0])
circuit.add(R1, [1, 2])
circuit.add(L1, [0, 2])

print(circuit)

t_stop = .001
t, v, i,_ = API_solve_transient_fixed_time(circuit,t_stop=t_stop, dt=t_stop/5000, show_output=True)

plt.plot(t, np.real(v[1]),'k',label='Voltage at node 1')
plt.xlabel('Time (s)')
plt.ylabel('Voltage (V)')
plt.suptitle('Resonating LC Tank Circuit')
plt.title(f'L={Quantity(l1,"H").render(spacer='')}, C={Quantity(c1,"F").render(spacer='')}, R={Quantity(R1.resistance,"Ω").render(spacer='')}, Initial voltage={Quantity(C1.initial_voltage,"V").render(spacer='')}') # type: ignore
plt.grid()
plt.show()
