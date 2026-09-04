import numpy as np
import matplotlib.pyplot as plt

from impulso import Circuit, Resistor, Capacitor, DiracDeltaVoltageSource
from impulso.helpers import set_plot_axes
from impulso.transient import *


plt.rcParams['axes.xmargin'] = 0

dt = 1e-4
area = 1
r1 = 0.1
c1 = 1

circuit = Circuit()
V1 = DiracDeltaVoltageSource(dt=dt, delay=1, area=area, id='V1')
R1 = Resistor(resistance=r1, id='R1')
C1 = Capacitor(capacitance=c1, id='C1')
circuit.add(V1,[0,1])
circuit.add(R1,[1, 2])
circuit.add(C1,[2, 0])

print(circuit)

time, voltages, currents, _ = API_solve_transient_fixed_time(circuit, t_stop=2, dt=dt, show_output=True)

set_plot_axes()
plt.plot(time, np.real(voltages[2]),'k')
plt.suptitle('Voltage across capacitor')
plt.title(f'R={r1} Ohms, C={c1} F, Voltage pulse = {area}V Dirac Delta pulse')
plt.grid()
plt.show()

