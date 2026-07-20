import numpy as np
import matplotlib.pyplot as plt

from impulso import *
from impulso.transient import API_new_solve_transient_until_steady_state, OSCILLATING_STEADY_STATE, SUBSAMPLING_STEADY_STATE, MEAN_STEADY_STATE

plt.rcParams['axes.xmargin'] = 0


i1 = 1e-3 # stimulus current
l1 = 1e-6
l2 = 1.25e-6
l3 = 1.25e-6
cc = 10e-12
c2 = 44.7e-12
rc = 100e3
r3 = 680e3
r4 = 680e3
c3 = 60e-12
c4 = 60e-12

k = 0.15


def make(f: float) -> Circuit:
    I1 = SinusoidalCurrentSource(amplitude=i1, frequency=f, id='I1')
    L1 = Inductor(inductance=l1, id='L1')
    L2 = Inductor(inductance=l2, id='L2')
    L3 = Inductor(inductance=l3, id='L3')
    Cc = Capacitor(capacitance=cc, id='Cc')
    C2 = Capacitor(capacitance=c2, id='C2')
    D1 = Diode(id='D1')
    D2 = Diode(id='D2')
    C3 = Capacitor(capacitance=c3, id='C3')
    C4 = Capacitor(capacitance=c4, id='C4')
    R3 = Resistor(resistance=r3, id='R3')
    R4 = Resistor(resistance=r4, id='R4')
    Rc = Resistor(resistance=rc, id='Rc')
    K1 = MutualInductance(L1,L2,k,id='K1')
    K2 = MutualInductance(L1,L3,k,id='K2')
    K3 = MutualInductance(L2,L3,1,id='K3')

    circuit = Circuit()
    circuit.add(I1,[0,1])
    circuit.add(L1,[1,0])
    circuit.add(Cc,[1,2])
    circuit.add(L2,[3,2])
    circuit.add(L3,[2,4])
    circuit.add(C2,[3,4])
    circuit.add(D1,[3,5])
    circuit.add(D2,[4,0])
    circuit.add(R3,[5,7])
    circuit.add(C3,[5,7])
    circuit.add(R4,[0,7])
    circuit.add(C4,[0,7])
    circuit.add(Rc,[2,7])
    circuit.add_instruction(K1)
    circuit.add_instruction(K2)
    circuit.add_instruction(K3)

    return circuit


tol=5e-3
tol=1e-8

f = 10.7e6
circuit = make(f)
print(circuit)

@profile
def test():
    t, v, i, _ = API_new_solve_transient_until_steady_state(circuit,
                                                        detector_id=MEAN_STEADY_STATE,
                                                        dt=1e-8,
                                                        window_time=1e-5,
                                                        rel_tol=tol,
                                                        abs_tol=tol,
                                                        show_output=True)
    plt.plot(t,v[5],'k')
    plt.grid()
    plt.xlabel('Time (s)')
    plt.ylabel('Output voltage (V)')
    return t, v, i

t, v, i = test()
plt.show()

