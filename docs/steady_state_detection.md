# 1. Steady-State Detection

## 1.1. Introduction

Many electronic circuits exhibit a transient response before reaching their final operating condition. A resistor network may immediately converge to a constant DC voltage, while a filter slowly charges its capacitors. Oscillators require time to build up their amplitude, switched-mode circuits need several switching cycles before becoming repetitive, and nonlinear circuits may take a considerable amount of time before settling.

Traditionally, transient simulations are executed for a fixed amount of simulated time. Choosing this duration is often difficult:

* If it is chosen too short, the circuit has not yet reached its final operating condition and the simulation results are incorrect.
* If it is chosen too long, computational time is wasted because the circuit has already settled.

Steady-state detection solves this problem by monitoring the simulation while it is running. Once the circuit is judged to have reached steady state, the transient analysis can terminate automatically.

This approach has several advantages:

* Faster simulations by avoiding unnecessary computation.
* Automatic adaptation to different circuit time constants.
* Reliable convergence for parameter sweeps where the settling time depends on the parameter being swept.
* A uniform mechanism that works for both DC and periodically operating circuits.

Since different classes of circuits exhibit different forms of steady-state behaviour, no single detection method is suitable for every application. Impulso therefore provides several detector types, each intended for a specific category of signals.

The steady-state detection framework in Impulso was originally developed to support transient parameter sweeps of circuits whose settling time depends on the swept parameter. A motivating example is the simulation of an FM demodulator based on a Foster–Seeley detector. During a carrier-frequency sweep, each simulation converges to a different steady-state output voltage, while the required settling time varies across the sweep. Rather than requiring the user to estimate a suitable simulation time for every operating point, the simulation can terminate automatically once the desired steady state has been reached.

---

## 1.2. What is Steady State?

The definition of *steady state* depends on the circuit.

For a purely DC circuit, steady state means every signal has become constant.

For a circuit that oscillates, the signals never become constant. Instead, they become periodic:

$$
x(t+T)=x(t)
$$

where (T) is the oscillation period.

Some circuits exhibit damped oscillations before settling to a constant value. Others, such as oscillators, converge to a periodic waveform whose mean value, amplitude and frequency become constant over time.

Because of these fundamentally different behaviours, multiple detector types are provided.

---

# 3. Steady-State Detection Strategies

## 3.1. Constant-signal detection

The constant signal steady-state detector is intended for signals that should become constant.

It computes the standard deviation of every monitored signal over a recent time window:

$$
\sigma=\sqrt{\frac1N\sum_{i=1}^{N}(x_i-\bar x)^2}
$$

If every standard deviation is smaller than the absolute tolerance,

$$
\sigma < \mathrm{abs\_tol}
$$

the detector considers the circuit to be in steady state.

This detector is extremely robust and computationally inexpensive. It is therefore the preferred detector whenever the expected steady state is constant.

Typical applications include:

* DC operating point settling
* RC and RL charging circuits
* Linear power supplies
* Bias networks

Because the detector measures signal variation rather than signal value, it is insensitive to the actual voltage or current level.

Its major limitation is that any periodic signal has a non-zero standard deviation and therefore will never be considered settled.

---

## 3.2. Mean-value detection

Some circuits exhibit ripple or oscillations while their average value converges slowly.

Instead of comparing individual samples, the mean detector compares the average value over consecutive windows.

If

$$
\mu_1
$$

is the mean of one window and

$$
\mu_2
$$

the mean of the next, the detector evaluates

$$
|\mu_2-\mu_1|
$$

When this difference becomes sufficiently small, the mean is considered stable.

This detector is useful for:

* slowly charging converters
* rectifier output voltages
* circuits with switching ripple
* average current regulation

A limitation is that the mean may converge long before the waveform itself has settled. For example, an oscillator can reach its final DC offset while its amplitude is still increasing.

---

## 3.3. Mean and amplitude detection

Many oscillatory circuits converge in two stages. First, the average (DC) value settles, while the oscillation amplitude continues to change. Only later does the amplitude itself become constant.

The mean and amplitude detection method therefore evaluates both the signal mean and the oscillation envelope.

### 3.3.1. Mean convergence

The detector first divides the analysis window into two equal halves.

For each monitored signal it computes the mean of both halves of the observation window $μ_{prev}$ and $μ_{last}$, and then evaluates their difference,

$$
Δμ=∣μ_{last}−μ_{prev}∣
$$

This quantity is tested against both an absolute and a relative tolerance,

$$
Δμ<\mathrm{abs\_tol}+\mathrm{rel\_tol}⋅RMS,
$$

where the RMS value is computed over the most recent half-window.

Using both tolerances allows reliable detection for signals whose average value may be close to zero while remaining scalable to larger signal amplitudes.

### 3.3.2. Envelope convergence

The detector then computes the signal envelope over each half-window,

$$
E=max(x)−min(x)
$$

and evaluates the envelope change, the envelope difference between the two half-windows

$$
ΔE=∣E_{last}−E_{prev}∣
$$

Since an envelope is inherently a positive amplitude quantity, only a relative tolerance is used,

$$
ΔE<\mathrm{rel\_tol}⋅E_{last}
$$

An absolute tolerance is generally unnecessary because the envelope naturally scales with the oscillation amplitude.

### 3.3.3. Final decision

For the mean and envelope detection method a circuit is considered to have reached steady state only if both conditions are satisfied:

- the mean has converged
- the oscillation envelope has converged

This prevents declaring steady state when the average value has stabilized but the oscillation amplitude is still growing or decaying.

Typical applications include oscillator startup, resonant circuits filters exhibiting ringing, systems whose oscillation amplitude changes slowly during startup.

---

## 3.4. Periodic detection

Many circuits eventually become periodic.

Instead of looking for constant signals, the periodic detector compares one complete period of the waveform with the previous period.

If
$$
x(t)
$$

and

$$
x(t-T)
$$

match within the specified tolerances, the detector declares steady state.

This directly measures whether the waveform itself has stopped changing.

It is therefore appropriate for:

* oscillators
* switching converters
* PWM systems
* periodic nonlinear circuits

See [Period Estimation](#period_estimation) for methods to find the period $T$.


---

## 3.5. Subsampled periodic detection

The subsampling periodic detection extends the previous approach.

Rather than assuming that the oscillation period aligns with the simulation timestep, it estimates the waveform at fractional sample positions using interpolation.

This greatly improves accuracy when

* the oscillation frequency is unknown,
* the timestep is relatively large,
* or the period is not an integer multiple of the sampling interval.

Although computationally more expensive, it is considerably more accurate for many practical simulations.

---

### 3.5.1. Why Simple Periodic Detection is Sometimes Insufficient

Suppose the simulation timestep is $\Delta t$
and the oscillation period is $T$, if
 $\frac{T}{\Delta t}$
 is not an integer, each successive period is sampled at slightly different phases.

Consequently, comparing samples directly introduces an artificial error.

Even if the underlying waveform has become perfectly periodic, corresponding samples are taken at different locations along the waveform.

The detector therefore measures interpolation error rather than actual waveform change.

This effect becomes increasingly severe for:

* coarse timesteps
* high frequencies
* sharp waveform edges
* ...


---

### 3.5.2. Why Subsampling Helps

Subsampling solves this problem by reconstructing the previous waveform at arbitrary time positions.

Instead of comparing

$$
x[n]
$$

with

$$
x[n-N]
$$

where $N$ is rounded to an integer number of samples, interpolation estimates

$$
x(t-T)
$$

at the exact desired time, where $T$ is the exact period.

The comparison is therefore performed between corresponding waveform points rather than between neighbouring samples.

As a result:

* timing error is eliminated
* convergence becomes much smoother
* false steady-state failures are reduced
* accuracy improves without reducing the simulation timestep

See [Peak Detection](#peak_detection) for more detailed information.

---

## 3.6. Detector implementations in Impulso

Impulso provides the following implementations of these steady-state detection strategies:

| Detection strategy | Implementation |
|---|---|
| Constant-signal detection | `DCSteadyStateDetector` |
| Mean-value detection | `MeanSteadyStateDetector` |
| Mean and amplitude detection | `MeanEnvelopeSteadyStateDetector` |
| Periodic detection | `PeriodicDetector` |
| Subsampled periodic detection | `SubSamplingPeriodicDetector` |


---

# 4. Choosing an Appropriate Window Size

The choice of window size is one of the most important parameters in periodic steady-state detection.

A window should contain enough samples to represent at least one complete oscillation.

If the window is too short:

* period estimation becomes unreliable,
* autocorrelation peaks become poorly defined,
* oscillation amplitude may be underestimated.

If the window is excessively large:

* memory usage increases,
* correlation becomes more expensive,
* startup behaviour influences the result for longer.

A practical guideline is that the window should contain multiple oscillation periods with sufficient samples per period.

Higher sampling rates generally produce more reliable period estimates because the waveform shape is represented more accurately.

---

# 5. Absolute and Relative Tolerances

Most detectors compare a measured error against both an absolute and a relative tolerance.

The general acceptance criterion is

$$
|e|
<
\mathrm{abs\_tol}
+
\mathrm{rel\_tol}\cdot S
$$

where

* $e$ is the measured error
* $S$ is a representative signal magnitude

Using only a relative tolerance causes difficulties near zero because even tiny numerical noise produces very large relative errors.

Using only an absolute tolerance makes the acceptable error independent of signal magnitude, which is often undesirable.

Combining both provides robust behaviour over a wide dynamic range.

Different detectors produce different error metrics:

* DC detector: standard deviation
* Mean detector: change in window mean
* Envelope detector: change in envelope amplitude
* Periodic detectors: maximum deviation between corresponding waveform samples

Each metric is evaluated against the same tolerance philosophy.

---

# 6. Detector Metric

Each detector evaluates a different property of the monitored signals.

For example,

| Detector                        | Metric                                                    | Measured against |
| ------------------------------- | --------------------------------------------------------- |---------------|
| Constant-signal           | Standard deviation within the window                      | ABS_TOL       |
| Mean-value         | Difference between consecutive window means               | ABS_TOL + REL_TOL * RMS_2ND |
| Mean and amplitude | Difference between consecutive means and <br> difference between consecutive envelope amplitudes        | mean: ABS_TOL + REL_TOL * RMS_2ND <br> env: REL_TOL * ENV_2ND |
| Periodic                | Maximum deviation between two successive periods          | ABS_TOL + REL_TOL * RMS_2ND |
| Subsampled periodic     | Maximum interpolated deviation between successive periods | ABS_TOL + REL_TOL * RMS_2ND |

Here, RMS_2ND denotes the RMS value calculated over the most recent half of the analysis window. ENV_2ND denotes the envelope amplitude calculated over the same half-window. These quantities provide a scale relative to which the measured error is evaluated.

Although these metrics have different physical meanings, they all represent a measure of *how far the circuit is from steady state*.

The detector itself determines how this quantity is computed. The simulation framework simply compares the resulting metric against the specified tolerances.

---

# 7. Selecting Signals for Steady-State Detection

Not every simulated quantity should necessarily participate in steady-state detection.

Including irrelevant signals may unnecessarily delay convergence.

Signals that typically should be monitored include:

* capacitor voltages,
* inductor currents,
* oscillator outputs,
* important node voltages,
* regulated output quantities.

Signals that are often less useful include:

* ideal source currents,
* auxiliary internal variables,
* rapidly switching control signals whose exact waveform is unimportant.

In general, only quantities whose convergence is meaningful for the intended analysis should be included.

In Impulso only capacitor voltages and inductor currents are monitored in steady state detection

---

# <a name="period_estimation"></a>8. Period Estimation

The periodic detection method and subsampled periodic detection methods both require an estimate of the oscillation period.

Rather than requiring the user to specify this period, it is estimated automatically from the simulated signals.

## 8.1. Autocorrelation

The detector computes the autocorrelation of the signal.

For a continuous signal

$$
R(\tau)=\int x(t)x(t+\tau)\mathrm{d}t
$$

where $\tau$ is the lag, or time shift, between the signal and the delayed (or advanced) copy with which it is being compared.

For sampled data

$$
R[k]=\sum_n x[n]x[n+k]
$$

Here, $k$ is the lag expressed as an integer number of samples. If the sampling interval is $\Delta t$, the corresponding time lag is

$$
\tau=k\Delta t
$$

Thus, $\tau$ in the continuous formulation and $k$ in the sampled formulation represent the same concept: the amount by which one copy of the signal is shifted relative to the other.

Autocorrelation measures the similarity between a signal and a delayed copy of itself.

The largest peak always occurs at zero lag.

For periodic signals, additional peaks occur at lags corresponding to integer multiples of the period,

$$
T,\;2T,\;3T,\;\ldots
$$

because the waveform matches itself after each period.

To improve robustness, the mean value is typically removed before correlation so that the DC component does not dominate the result.

When several signals are monitored simultaneously, their autocorrelations may be combined to produce a single correlation curve, making the period estimate more robust than relying on a single waveform.

## <a name="peak_detection"></a>8.2. Peak Detection

After computing the autocorrelation, peaks are detected. The first significant peak after zero lag corresponds to one oscillation period.

For sampled data, the autocorrelation is available only at discrete lag positions. If the sampling interval is $\Delta t$, the autocorrelation is evaluated at

$$
\tau_k=k\Delta t
$$

where $k$ is an integer sample lag.

If the peak occurs at sample lag $k$, a simple period estimate is therefore

$$
T=k\Delta t
$$

This estimate is limited by the sampling interval. The actual maximum of the autocorrelation may lie between two sampled lag positions. In that case, restricting the estimate to an integer value of $k$ introduces a quantization error of up to approximately half a sample interval. That is improved by the subsampled peak detection method.
### 8.2.1. Subsampled Peak Detection

The subsampling periodic detector improves the period estimate by locating the autocorrelation peak between the sampled lag positions.

Suppose the largest autocorrelation peak is found at sample lag $k$. Rather than assuming that the true peak is exactly at $k$, the detector considers the three samples surrounding the peak:

$$
(k-1,R[k-1]),\qquad
(k,R[k]),\qquad
(k+1,R[k+1])
$$

A second-order polynomial is fitted through these three points. Writing the polynomial relative to the central sample as

$$
p(x)=ax^2+bx+c
$$

the three points correspond to

$$
p(-1)=R[k-1]
$$

$$
p(0)=R[k]
$$

$$
p(1)=R[k+1]
$$

From the middle point
($x=0$)
$$
c=R[k]
$$

Using the other two equations gives

$$
a-b=R[k-1]-R[k]
$$

and

$$
a+b=R[k+1]-R[k]
$$

Adding and subtracting these equations gives

$$
a=
\frac{R[k-1]-2R[k]+R[k+1]}{2}
$$

and

$$
b=
\frac{R[k+1]-R[k-1]}{2}
$$

The maximum of the fitted parabola occurs where its derivative is zero:

$$
p'(x)=2ax+b=0
$$

Consequently, the estimated position of the peak relative to sample $k$ is

$$
x_\mathrm{peak}
=
-\frac{b}{2a}
$$

Substituting the expressions for \(a\) and \(b\) gives

$$
x_\mathrm{peak}
=
\frac{R[k-1]-R[k+1]}
{2\left(R[k-1]-2R[k]+R[k+1]\right)}
$$

The estimated peak location is therefore

$$
k_\mathrm{peak}=k+x_\mathrm{peak}.
$$

This value is no longer restricted to an integer number of samples. For example, a result of

$$
k_\mathrm{peak}=125.37
$$

means that the autocorrelation maximum is estimated to occur 125.37 samples after zero lag.

The corresponding period estimate is

$$
T=k_\mathrm{peak}\Delta t
$$

Thus, the detector obtains a **fractional-sample estimate of the period** without requiring a smaller simulation timestep.

### 8.2.2. Why Fractional-Sample Periods Matter

Consider a signal whose actual period is

$$
T=125.37\Delta t
$$

The autocorrelation can only be sampled at integer lags:

$$
125\Delta t,\quad126\Delta t,\quad\ldots
$$

A simple peak detector must therefore choose either 125 or 126 samples as the period. The resulting error is significant compared with the precision available from the simulation itself.

By fitting a parabola around the peak, the detector can estimate the peak at approximately 125.37 samples and therefore obtain a much more accurate period.

This is particularly useful because the estimated period is subsequently used to compare successive periods of the waveform. An error in the period estimate causes corresponding points in successive periods to be compared at slightly different phases. Even when the underlying waveform is already perfectly periodic, this phase error can then appear as a false difference between periods.

### 8.2.3. From Fractional-Sample Period to Waveform Comparison

The same principle is used when the estimated period is applied to the waveform itself.

With an integer-sample period, corresponding points in successive periods can be selected directly from the sampled data. With a fractional-sample period, the desired comparison positions generally fall between samples.

Interpolation is therefore used to estimate the signal value at these **fractional sample positions**.

For example, if the estimated period is

$$
T=125.37\Delta t
$$

then a sample at index $n$ in one period corresponds to a position approximately

$$
n-125.37
$$

samples earlier in the preceding period. That position does not generally coincide with an actual simulation sample. Interpolation provides an estimate of the signal value at that location.

The comparison can consequently be made at the same phase of the waveform rather than at the nearest available sample.

This distinction is important: **subsampling is used both to obtain a more accurate period estimate and to compare successive periods at fractional-sample positions.** The result is a more accurate measure of whether the waveform itself has become periodic.

---

# 9. Summary

Steady-state detection enables transient simulations to terminate automatically once the circuit has reached its final operating behaviour.

Different classes of circuits require different detection strategies. Constant signals are best handled by the DC detector, slowly converging averages by the Mean detector, oscillation amplitude by the MeanEnvelope detector, and periodic systems by the Periodic and SubSamplingPeriodic detectors.

Accurate period estimation, appropriate window sizes, sensible signal selection, and a balanced use of absolute and relative tolerances are all essential for reliable operation across the wide variety of circuits supported by Impulso.


# 10. Interpreting Steady-State Analysis

When a transient simulation terminates because steady state has been detected, Impulso reports a summary of the analysis. The purpose of this report is twofold:

* to confirm *why* the simulation stopped,
* and to help diagnose situations where steady state was not reached.

A typical report contains information such as:

* the detector that was used,
* the simulation time at which steady state was reached,
* the number of monitored signals,
* the analysis window size,
* the detected oscillation period (for periodic detectors),
* the largest absolute error,
* the largest relative error,
* the signal responsible for the largest error,
* whether steady state was reached,
* whether the simulation stopped too early or reached the maximum simulation time.

## 10.1. Absolute and Relative Errors

For each monitored signal, the detector computes an error metric.

The largest of these values determines the overall convergence status.

To aid interpretation, the report includes both an absolute and a relative error.

The absolute error is the detector metric itself.

The relative error is obtained by normalizing this metric with an appropriate characteristic magnitude of the same signal.

This allows meaningful comparison between signals whose amplitudes differ by several orders of magnitude.

For example, an absolute deviation of 1 mV may be insignificant for a 10 V waveform but unacceptable for a 5 mV sensor output.

## 10.2. Critical Signal

Often only one signal prevents the simulation from reaching steady state.

The report therefore identifies the signal with the largest relative error.

This is frequently the most useful diagnostic information because it immediately indicates which part of the circuit is still evolving.

Examples include:

* an inductor current that is still increasing,
* a capacitor voltage that has not fully charged,
* an oscillator whose amplitude is still growing,
* a resonant circuit that is still decaying.

Knowing the critical signal greatly simplifies selecting larger simulation times, adjusting tolerances, or identifying unexpected circuit behaviour.

## 10.3. Period Information

The periodic detector and subsampling periodic detector additionally report the detected oscillation period.

This serves several purposes.

First, it confirms that the detector has correctly identified the dominant oscillation.

Second, it allows users to verify that the detected frequency agrees with theoretical expectations.

Finally, an incorrect detected period is often an indication that one of the following has occurred:

* the simulation window is too short,
* the waveform has not yet become periodic,
* multiple oscillation frequencies are present,
* the sampling interval is too coarse.

Period reporting therefore provides valuable diagnostic information even when steady state has not yet been reached.

## 10.4. Successful and Unsuccessful Detection

A successful analysis indicates that every monitored signal satisfies the convergence criterion.

When steady state is not reached before the maximum simulation time, the report still contains the measured errors.

These values provide direct insight into *how close* the circuit came to convergence and which signals remain responsible for the remaining error.

Rather than merely reporting that convergence failed, the steady-state analysis is therefore intended as a diagnostic tool that helps understand and improve the simulation.
