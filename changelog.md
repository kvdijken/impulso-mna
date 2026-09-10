## [3.0.0] - 2026-09-10

- introduced steady state detection
- steady state detection documentation
- introduced helpers.py module with helper functions
- transient analysis changed, allows for user defined stop conditions
  like end of time period, steady state detected (DC or with periodics
  superimposed), or some other user defined condition
- rename the old DiracDeltaVoltageSource parameter voltage to area. This
  better reflects the semantics of the parameter.
- Gaussian white noise generator added
- Random voltage source added.
- prefixed API simulation functions with API_
- new example program phase_shift_oscillator_bjt,py which simulates a
  BJT phase shift oscillator and runs a transient analysis on it
  until steady state has been detected.
- BJT and subtypes NPN and PNP do not return terminal currents as
  a tuple anymore. This has been done to speed up steady state
  detection. BJT terminal currents can be obtained by first querying
  the BJT for its terminal current measuring component (which
  is a zero-volt voltage source), and then querying the
  current through that component. Note that all terminal
  currents are still defined positive going inward the
  device.
- functions emitter_current(), base_current() and collector_current()
  have been removed. Instead, query the BJT for its terminal
  current measurement component and then query the current
  for that component (see above).
- new function in impulso.helpers named set_axis_formatter which
  provides friendly human readable axis tickes for matplotlib plots.
  See steady_state_test_RLC.py for use of this function.
- new convenience function set_plot_axes() in impulso.helpers which sets x and y
  labels and pretty x and y ticks for matplotlib plots.
- class Circuit has a new method short_repr() which gives a string
  representation of all components in the circuit with their values.
- class CircuitItem has been discarded. It has been merged with class Component.






## [2.2.2] - 2026-06-25

- print single frequency or frequency range for AC analysis
- corrected bug in SinusoidalCurrentSource where only the amplitude was
  returned as the current, not the time-dependent part.


## [2.2.1] - 2026-06-14

- NPNLike renamed to BJTLike
- typing improvements



## [2.2.0] - 2026-06-12

- extensive output of statistics. Statistics are collected in a Statistics
  variable which in API methods can be given as a parameter, of if not, will
  be created within the API method. If show_output, the stats will be printed
  at the level where the Statistics variable is created. That is the method
  which owns the Statistics variable and is responsible for printing it.
- improved initial conditions handling
- in Solver_ACDC the names of all non-API methods have been preceeded by _
- Component, CircuitItem and Circuit have new __repr__() and __str__() now,
  wich allow for pretty printing.
- class Array implemented, to create an array of Components
- Circuit.add_array() and Circuit.shunt() added, to add an Array of Components
  to the circuit in one call (used in example w2aew_105.py for shunting
  all nodes to ground with a small conductance)
- Circuit.gshunt() added, to add shunt conductances between every node
  and ground.
- Circuit.cshunt() added, to add shunt capacitances between every node
  and ground.




## [2.1.0] - 2026-05-28

- better implementation for initial voltages for capacitors and
  initial currents for inductors. All test scipts pass the test
  and all example scripts run fine. There is definitely some more
  polishing to do, maybe even some large refactoring with API changes.
- new example script w2aew_105.py which implements a relaxation oscillator
  described as in https://youtu.be/2a1I1X3RV0g. This is a tough
  circuit to simulate, and takes more time to run than the other
  example scripts. It does run fine however.


## [2.0.1] - 2026-05-28

- implementation of a new diode soft limiter in diode.py. This work has been
  done for issue #1. The new diode soft limiter is enabled by default. To
  disable it, set _simple_limiter to True. Its behaviour (the moment at
  which the limiter kicks in) can be influenced by setting DIODE_LIMITER_NVT
  which defaults to 1. If the diode voltage as advised by solution of the
  previous MNA solver iteration is higher than DIODE_LIMITER_NVT * n * Vt,
  the soft limiter kicks in. Lower values of DIODE_LIMITER_NVT make the
  limiter more agressive, higher values make it more relaxed. This value
  may need to be adjusted per different Circuit. To make it fully
  automatic makes this project move into advanced territory and thus
  should be done in impulsox-mna instead of this project.
- make Opamp less hard for the solver. It is less stiff now.
- introduce realify, imagify and magify in pivot.py. These functions return
  the real parts, imaginary parts and magnitude respectively of simulation results
- refactor i_pivot and v_pivot functions in pivot.py. They relegate
  work to _pivot_generic() now.
- new example 'diode_soft_limit_test.py' which tests the diode soft limiter
- some tests have been improved

## [2.0.0] - 2026-05-21

- interface for Solver_ACDC.__init__() simplified
- stamping for Inductor and MutualInductance rewritten. Now these are all stamped by a single InductorGroup, which stamps them all at once.
- added example transformer.py
- return values of Component.before_add() have changed. Now it only returns a single bool, which tells if the component should be added to the circuit or not.
- Component now implement returns_current() and stamps(), which tell if the component returns a current value after solving the circuit, and if the component stamps itself in the circuit. An Inductor does not stamp itself into the admittance matrix (so returns False), although it is stamped into the admittance matrix. This is done by an InductorGroupo however (which itself is not stamped into the matrix). The preparation is only done once for an entire solve or series of solves for the current Circuit.
- Solve_ACDC.solve_mna() now has a preparation stage (prepare_for_solving()) before the actual solving is done. This allows for helper objects to be created before the actual solving starts. Currently a InductorGroup is introduced in this preparation stage, which stamps all Inductors and MutualInductances, which do not stamp themselves anymore.
- Before solving, the Components are asked whether they stamp themselves into the admittance matrix by calling Component.stamps(). This should return True if the component stamps itself.
- Before solving, the Components are asked whether they return a current after the solve by calling Component.returns_current(). This should return True if the Component returns a current.
- two pytest tests added: TestAC.test_6() and TestAC.test_7() which test a transformer with coupling of 1 and dots opoosite (test_7) or not opposite (test_6).
- new testscript named test_examples.py tests all example scripts in the .examples folder.
- Circuit has a new attribute 'components_not_added' which contains all not-added components (mainly used for compound components such as BJT's).
- Circuit.component has changed from a dict[str:Component] to a list[Component]. The lookup from comp.id to Component was never used and a list is easier. Also renamed from component to components. Similar for Solver_ACDC.component.
- finished stamping docs




## [1.1.0] - 2026-05-10

- SinusoidalVoltageSource now can use ampitudes other than 1 for AC analysis
- solve_ac now performs operating point analysis prior to AC analysis
- solve_ac now accepts list of frequencies to perform AC analysis on. This effectively replaces ac_sweep
- optional parameters for sources are named now, unnamed not allowed anymore for clearer API design
- bug in diode current solved
- bug in ACVoltageSource and ACCurrentSource with DC offset in AC analysis solved
- stamping bug in R, C and D solved
- solve_ac operating point bug solved
- started docs for stamping
- CCCS stamping bug solved
- more parameter checks on API, can raise TopologyError, TypeError and ValueError now
- solver reads environment variable IMPULSO_DEBUG, if '1' prints debug info while solving


## [1.0] - 2026-05-05

Initial release


