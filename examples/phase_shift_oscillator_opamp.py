import numpy as np
import matplotlib.pyplot as plt

from impulso import *

plt.rcParams['axes.xmargin'] = 0

f = 4000
c = 2.4e-9
r = 1 / (2 * np.pi * c * f * np.sqrt(6))
rf = 29 * r


OA1 = Opamp(id='OA1')
R1 = Resistor(resistance=r, id='R1')
R2 = Resistor(resistance=r, id='R2')
R3 = Resistor(resistance=r, id='R3')
C1 = Capacitor(capacitance=c, initial_voltage=1, id='C1')
C2 = Capacitor(capacitance=c, id='C2')
C3 = Capacitor(capacitance=c, id='C3')
Rf = Resistor(resistance=rf, id='Rf')
D1 = Diode(id='D1')
D2 = Diode(id='D2')


circuit = Circuit()
circuit.add(C1, ['OUT',1])
circuit.add(C2, [1,2])
circuit.add(C3, [2,'NEG'])
circuit.add(R1, [1,0])
circuit.add(R2, [2,0])
circuit.add(R3, ['NEG',0])
circuit.add(OA1,[0,'NEG','OUT'])
circuit.add(Rf, ['OUT','NEG'])
circuit.add(D1, ['OUT',0])
circuit.add(D2, [0,'OUT'])


print(circuit)

t, v, i, result = API_solve_transient_fixed_time(circuit=circuit,
                                                 t_stop=1e-3,
                                                 dt=1e-6,
                                                 show_output=True)

plt.plot(t,v['OUT'],'k')
plt.grid()
plt.show()




