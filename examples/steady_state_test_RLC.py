from math import sqrt

import matplotlib.pyplot as plt

from impulso import *
from impulso.helpers import set_axis_formatter
from impulso.transient import *

plt.rcParams['axes.xmargin'] = 0

_r = 1
_c = 1e-6
_l = 1e-3
_v = 1

# TODO: compare with the analytical solution for the RLC circuit, which is known to be:
# Vc(t) = V0 * exp(-R*t/(2*L)) *( cos(sqrt(1/(L*C) - (R/(2*L))**2

# TODO: compare with the LTSpice simulation

R = Resistor(resistance=_r, id='R')
C = Capacitor(capacitance=_c, initial_voltage=_v, id='C')
L = Inductor(inductance=_l, id='L')

circuit = Circuit()
circuit.add(C, [0,1])
circuit.add(R, [1,2]) # This resistor is required.
                      # If not present, the circuit
                      # is underdetermined and the
                      # simulation will fail with a
                      # singular matrix.
circuit.add(L, [2,0])

print(circuit)

crit = 2 * sqrt(_l * _c)
if _r > crit:
    print("Overdamped")
elif _r == crit:
    print("Critically damped")
else:
    print("Underdamped")

t, v, i, transient_result = API_new_solve_transient_until_steady_state(circuit,
                                                               dt=5e-6,
                                                               detector_id=DC_STEADY_STATE,
                                                               show_output=False,
                                                               rel_tol=1e-6,
                                                               window=100,
                                                               after=0)

# print("\n" + str(transient_result))

fig, ax = plt.subplots()

# Plot of simulation results
plt.plot(t,v[1],'k')

# Plot of analytical solution
t_ = np.linspace(0, t[-1], 1000)
v_ = _v * np.exp(-_r*t_/(2*_l)) * np.cos(np.sqrt(1/(_l*_c) - (_r/(2*_l))**2) * t_)

plt.plot(t_, v_, 'r--')

set_axis_formatter(ax)
set_axis_formatter(ax, axis="y", unit="V")
plt.suptitle(title([('R', _r, 'Ω'), ('C', _c, 'F'), ('L', _l, 'H'), ('capacitor initial voltage', _v, 'V')]))
plt.title('Transient simulation until steady state detected')
plt.xlabel('Time')
plt.ylabel(f'$V_c$')
plt.grid()
plt.show()
