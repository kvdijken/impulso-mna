import matplotlib.pyplot as plt

from impulso import *
from impulso.transient import *
from impulso.helpers import title, set_plot_axes

plt.rcParams['axes.xmargin'] = 0

_c = 1e-3
_r = 100
_v = 1

R = Resistor(resistance=_r, id='R')
C = Capacitor(capacitance=_c, initial_voltage=_v, id='C')

circuit = Circuit()
circuit.add(C, [0,1])
circuit.add(R, [1,0])

print(circuit)

t, v, i, result = API_solve_transient_until_steady_state(circuit,
                                                             dt=1e-3,
                                                             detector_id=DC_STEADY_STATE,
                                                             show_output=True,
                                                             rel_tol=1e-5,
                                                             window=1000)

print("\n"+str(result))

fig, ax = set_plot_axes(y_label=f'$V_c$')
ax.plot(t, v[1], 'k')
title = title([('R', _r, 'Ω'), ('C', _c, 'F'), ('capacitor initial voltage', _v, 'V')])
plt.suptitle(title)
plt.title('Transient simulation until steady state detected')
plt.grid()
plt.show()
