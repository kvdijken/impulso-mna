import numpy as np
import matplotlib.pyplot as plt

plt.rcParams['axes.xmargin'] = 0

from impulso import *
from impulso.transient import *
from impulso.helpers import title, set_plot_axes

I1 = SinusoidalCurrentSource(amplitude=1, frequency=10.7e6, id='I1')
R1 = Resistor(resistance=1000, id='R1')

circuit = Circuit()
circuit.add(I1, [0,1])
circuit.add(R1, [1,0])

print(circuit)

t,v,i,_ = API_solve_transient_fixed_time(circuit, t_stop=1e-6, dt=1e-9, show_output=True)
v1 = np.real(v[1])

set_plot_axes(y_label=f'$I_{R1}$', y_unit='A')
plt.plot(t,i[R1],'k')
plt.grid()
plt.show()

