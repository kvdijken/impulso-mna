import matplotlib.pyplot as plt
import numpy as np

#from labellines import labelLines

from impulso import profile, NPN, Circuit, DCVoltageSource, DCCurrentSource, API_solve_dc, Statistics

plt.rcParams['axes.xmargin'] = 0


GROUND = 0

emitter = GROUND
base = 1
collector = 2


def circuit(ib:float, vce: float) -> Circuit:
    npn = NPN(id='Q1')
    is_b = DCCurrentSource(current=ib, id='Ib')
    vs_ce = DCVoltageSource(voltage=vce, id='Vce')

    c = Circuit(ground_node=GROUND)
    c.add(npn, [emitter, base, collector])
    c.add(is_b, [GROUND,base])
    c.add(vs_ce, [GROUND,collector])
    return c


@profile
def main():
    ib_ = np.linspace(0, 0.1, 10) # base current in mA
    vce_ = np.linspace(0, 4.5, 100) # collector-emitter voltage in V

    with Statistics(show=True) as stats:
        for ib in ib_:
            ic = []
            for vce in vce_:
                c = circuit(ib/1000,vce)
                v, i = API_solve_dc(c,stats=stats)
                ic.append(-np.real(i['Q1'][collector])*1000) # type: ignore
                # TODO: This is wrong, but happens to work by coincidence. 'collector' is the node number
                # to which the collector is connected. The NPN (any BJT) returns a tuple of currents
                # of which the collector current happens to be on the same index as the node number.
                # This is not guaranteed to be true for any other circuit.
            plt.plot(vce_, ic, 'k', lw=0.75, label=f"Ib={ib:.2f}mA")

    plt.grid()
    plt.title('NPN Transistor Output Characteristics')
    plt.xlabel(f'Vce (V)')
    plt.ylabel(f'Ic (mA)')
#    labelLines(plt.gca().get_lines())

if __name__ == "__main__":
    main()
    plt.show()
