import matplotlib.pyplot as plt
import pickle
from datetime import datetime

from impulso import *
from impulso.transient import *

plt.rcParams['axes.xmargin'] = 0


f = 4000
c = 2.4e-9
r = 1 / (2 * np.pi * c * f * np.sqrt(6))
rc = 1000
rb = 60_000
re = 10

# Components
V1 = DCVoltageSource(voltage=9, id='V1')
Q1 = NPN(id='Q1')
R1 = Resistor(resistance=r, id='R1')
R2 = Resistor(resistance=r, id='R2')
R3 = Resistor(resistance=r, id='R3')
Rb = Resistor(resistance=rb, id='Rb')
Rc = Resistor(resistance=rc, id='Rc')
Re = Resistor(resistance=re, id='Re')
C1 = Capacitor(capacitance=c, id='C1')
C2 = Capacitor(capacitance=c, id='C2')
C3 = Capacitor(capacitance=c, id='C3')
C4 = Capacitor(capacitance=1e-12, id='C4', initial_voltage=1)


# Nodes
E = 'E'
B = 'B'
C = 'C'
GND = 'GND'
VCC = 'VCC'

# Circuit
circuit = Circuit(ground_node=GND)
circuit.add(V1, [GND,VCC])
circuit.add(C1, [C,2])
circuit.add(C2, [2,3])
circuit.add(C3, [3,B])
circuit.add(R1, [2,GND])
circuit.add(R2, [3,GND])
circuit.add(R3, [B,GND])
circuit.add(Rb, [VCC,B])
circuit.add(Rc, [VCC,C])
circuit.add(Q1, [E,B,C])
circuit.add(Re, [E,GND])
circuit.add(C4, [GND,B])

print(circuit)

abs_tol = 1e-5
rel_tol = 1e-3
dt = 1e-6

# Simulate
if True:
    t, v, i, result = API_new_solve_transient_until_steady_state(
                                                    circuit=circuit,
                                                    dt=dt,
                                                    window_time=5e-3,
                                                    detector_id=MEAN_ENVELOPE_STEADY_STATE,
                                                    abs_tol=abs_tol,
                                                    rel_tol=rel_tol,
                                                    show_output=True,
                                                    test_every_timestep=True)
else:
    t, v, i, result = API_new_solve_transient_until_steady_state(
                                                    circuit=circuit,
                                                    dt=1e-6,
                                                    window_time=1e-3,
                                                    detector_id=SUBSAMPLING_STEADY_STATE,
                                                    abs_tol=abs_tol,
                                                    rel_tol=rel_tol,
                                                    show_output=True)

print("\n"+str(result))

# Pickle
date_time = datetime.now().strftime("%m-%d-%Y, %H:%M:%S")
fname = f"phase_shift_oscillator_bjt.pickle {date_time}"
with open(fname, 'wb') as f:
    pickle.dump((t,v,i,result), f, pickle.HIGHEST_PROTOCOL)


# Plot
plt.plot(t,v[C],'k')
plt.suptitle('BJT Phase Shift Oscillator')
plt.title('Transient analysis until steady state detected')
plt.xlabel('Time (s)')
plt.ylabel('Collector voltage (V)')
plt.grid()
plt.show()




