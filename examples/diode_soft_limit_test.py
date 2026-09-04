# Test current as function of voltage over a diode
# Testing thew soft limiter of the diode


import numpy as np
import matplotlib.pyplot as plt

plt.rcParams['axes.xmargin'] = 0

from impulso import API_dc_sweep, DCVoltageSource, Diode, Circuit
from impulso.pivot import i_pivot, magify
from impulso.helpers import set_plot_axes


# Create a simple circuit with a voltage source and a diode
circuit = Circuit(ground_node='GND')
V1 = DCVoltageSource(voltage=1, id='V1')  # 1V source
D1 = Diode(id='D1')
D1._simple_limiter = False

circuit.add(V1, ['GND', 'N1'])
circuit.add(D1, ['N1', 'GND'])

print(circuit)

# Perform a DC sweep from 0V to 1V
v1_ = np.linspace(0, 1, 1000)
voltages, currents = API_dc_sweep(circuit, V1, v1_, show_output=True)
id_ = magify(i_pivot(currents)['D1']) # type: ignore
iv1_ = magify(i_pivot(currents)['V1']) # type: ignore

# Plot the I-V curve
fig, ax = set_plot_axes(x_label='Voltage', y_label='Current', x_unit='V', y_unit='A')
plt.plot(v1_, id_,'k', label='Diode Current') # type: ignore
plt.plot(v1_, iv1_,'r--', label='Voltage Source Current') # type: ignore
plt.title('Diode I-V Curve')
plt.grid()
plt.legend()
plt.show()

