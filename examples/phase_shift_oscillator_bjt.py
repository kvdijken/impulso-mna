import matplotlib.pyplot as plt
from impulso import *

plt.rcParams['axes.xmargin'] = 0


f = 4000
c = 2.4e-9
r = 1 / (2 * np.pi * c * f * np.sqrt(6))
rc = 1000
rb = r
re = rc/29 / 1.1

# Components
V1 = DCVoltageSource(voltage=9, id='V1')
Q1 = NPN(id='Q1')
R1 = Resistor(resistance=r, id='R1')
R2 = Resistor(resistance=r, id='R2')
Rb = Resistor(resistance=rb, id='Rb')
Rc = Resistor(resistance=rc, id='Rc')
Re = Resistor(resistance=re, id='Re')
C1 = Capacitor(capacitance=c, initial_voltage=1, id='C1')
C2 = Capacitor(capacitance=c, id='C2')
C3 = Capacitor(capacitance=c, id='C3')

# Nodes
E = 'E'
B = 'B'
C = 'C'
GND = 0
VCC = 'VCC'

# Circuit
circuit = Circuit(ground_node=GND)
circuit.add(V1, [GND,VCC])
circuit.add(C1, [C,2])
circuit.add(C2, [2,3])
circuit.add(C3, [3,B])
circuit.add(R1, [2,GND])
circuit.add(R2, [3,GND])
circuit.add(Rb, [VCC,B])
circuit.add(Rc, [VCC,C])
circuit.add(Q1,[E,B,C])
circuit.add(Re,[E,GND])

print(circuit)

# Simulate
t, v, i, result = API_solve_transient_fixed_time(circuit=circuit,
                                                 t_stop=5e-3,
                                                 dt=1e-5,
                                                 show_output=True)

# Plot
plt.plot(t,v[C],'k')
plt.grid()
plt.show()




