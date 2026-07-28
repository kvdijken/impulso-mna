import numpy as np
import matplotlib.pyplot as plt
import pickle
import pandas as pd

plt.rcParams['axes.xmargin'] = 0

fname = f"phase_shift_oscillator_bjt.pickle"
with open(fname, 'rb') as f:
    t,v,i,result = pickle.load(f)

# Source - https://stackoverflow.com/a/3519314
# Posted by Andrew, modified by community. See post 'Timeline' for change history
# Retrieved 2026-07-28, License - CC BY-SA 4.0

from numpy import genfromtxt
fname = 'steady_state.csv'
my_data = genfromtxt(fname, delimiter=',')
t2 = my_data[:,0].T
err = my_data[:,2].T

#df = pd.read_csv(fname, sep=',', header=None)
#df.sort_values(by=0)
#t2 = df[0].to_numpy()
#err = df[2].to_numpy()

fig, axL = plt.subplots()
axR = axL.twinx()
axL.plot(t,v['C'],'k')
axL.grid()
axR.plot(t2,err)
plt.show()


