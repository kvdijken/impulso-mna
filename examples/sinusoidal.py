import matplotlib.pyplot as plt

from impulso import *
from impulso.transient import *


plt.rcParams['axes.xmargin'] = 0


V1 = SinusoidalVoltageSource(amplitude=1, frequency=1, phase=0, id='V1')
R1 = Resistor(resistance=1000, id='R1')

circuit = Circuit()
circuit.add(V1,[0,1])
circuit.add(R1,[1,0])

print(circuit)

time, voltages, currents, _ = API_solve_transient_fixed_time(circuit,2, 0.01, show_output=True)
plt.plot(time, voltages[1],'k')
plt.xlabel('Time (s)')
plt.ylabel('Voltage (V)')
plt.title('1 Hz Sinusoidal Voltage Source')
plt.grid()
plt.show()



