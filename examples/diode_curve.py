import matplotlib.pyplot as plt
import numpy as np

from impulso import *
from impulso.helpers import set_plot_axes

plt.rcParams['axes.xmargin'] = 0

V1 = DCVoltageSource(voltage=1, id='V1')
R1 = Resistor(resistance=0.568, id='R1')
D1 = Diode(id='D1')
D1.set_diode_limiter(10)
circuit = Circuit()
circuit.add(V1, [0, 1])
circuit.add(R1, [1, 2])
circuit.add(D1, [2, 0])

print(circuit)

v_ = np.linspace(-.1, 1, 100)
v, i = API_dc_sweep(circuit, V1, v_, show_output=True)

vd_ = magify(v_pivot(v)[2])
id_ = magify(i_pivot(i)[D1])

set_plot_axes(x_label='Vd', x_unit='V', y_label='Id', y_unit='A')

plt.plot(np.abs(vd_),np.abs(id_),'k') # type: ignore
plt.title('Diode I-V Curve')
plt.grid()
plt.show()
