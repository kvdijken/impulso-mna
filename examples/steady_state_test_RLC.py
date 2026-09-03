from math import sqrt

import matplotlib.pyplot as plt
from quantiphy import Quantity

from impulso import *
from impulso.helpers import set_axis_formatter, title
from impulso.transient import *

plt.rcParams['axes.xmargin'] = 0

_r = 1 # Value for R
_c = 1e-6 # Value for C
_l = 1e-3 # Value for L
_v = 1 # Initial voltage for C
_i = 0 # Initial current for L, if None, it will be calculated from the initial voltage of C and the value of R.


R = Resistor(resistance=_r, id='R')
C = Capacitor(capacitance=_c, initial_voltage=_v, id='C')
L = Inductor(inductance=_l, id='L', initial_current=_i)

circuit = Circuit()
circuit.add(C, [0,1])
circuit.add(R, [1,2]) # This resistor is required.
                      # If not present, the circuit
                      # is underdetermined and the
                      # simulation will fail with a
                      # singular matrix.
circuit.add(L, [2,0])

print(circuit)

critical = 2 * sqrt(_l / _c)
if _r > critical:
    print("Overdamped")
elif _r == critical:
    print("Critically damped")
else:
    print("Underdamped")

f_expected = 1 / (2 * 3.141592653589793 * sqrt(_l * _c))
print(f"Expected frequency: {Quantity(f_expected, 'Hz').render(form='si')}")

period_expected = 1 / f_expected
print(f"Expected period: {Quantity(period_expected, 's').render(form='si')}")

print()

t, v, i, transient_result = API_new_solve_transient_until_steady_state(circuit,
                                                               dt=1e-7,
                                                               detector_id=DC_STEADY_STATE,
                                                               show_output=True,
                                                               abs_tol=1e-2, # REL_TOL is not used in the DC_STEADY_STATE detector.
                                                               window_time=2*period_expected, # Take care to set the window time to at least 2 periods of the expected oscillation,
                                                                                              # otherwise the steady state detection will fail.
                                                               after=0)

print("\n" + str(transient_result))

fig, ax = plt.subplots()

# Plot of analytical solution
t_ = np.linspace(0, t[-1], t.shape[0])
alpha = _r/(2*_l)
omega_0 = 1 / sqrt(_l * _c)
omega_d = sqrt(omega_0**2 - alpha**2)
i0 = i[L][0] # initial current through the inductor, get it from the solution
v_ = np.exp(-alpha*t_) * (_v * np.cos(omega_d * t_) + (-i0/_c+alpha*_v) / omega_d * np.sin(omega_d * t_))

plt.plot(t_,v_,'r--',label='Analytical solution')

# Plot of simulation results
plt.plot(t,v[1],'k-.',label='Simulation')

set_axis_formatter(ax)
set_axis_formatter(ax, axis="y", unit="V")
plt.suptitle(title([('R', _r, 'Ω'), ('C', _c, 'F'), ('L', _l, 'H'), ('capacitor initial voltage', _v, 'V'), ('inductor initial current', _i, 'A')]))
plt.title('Transient simulation until steady state detected')
plt.legend()
plt.xlabel('Time')
plt.ylabel(f'$V_c$')
plt.grid()
plt.show()
