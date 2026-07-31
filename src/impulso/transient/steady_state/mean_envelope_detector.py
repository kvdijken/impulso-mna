'''
Detects steady state by comparing the mean and
the envelope of two windows of length self._window/2.

This may be useful for noisy signals on top
of a slowly changing signal. Even an oscillating
signal may be steady state detected.
'''
from typing import Type, Optional
from dataclasses import dataclass
import csv

import numpy as np
from numpy.typing import NDArray
from quantiphy import Quantity

from ...components.component import Context, Component
from .steady_state_detector import SteadyStateDetector, SteadyStateAnalysisStatus, Signals, registry


MEAN_ENVELOPE_STEADY_STATE: str = "mean_envelope_detector"

@dataclass
class MeanEnvelopeSteadyStateAnalysisStatus(SteadyStateAnalysisStatus):
    rms_2nd: Optional[NDArray] = None # 1D, per signal, RMS of 2nd half of observation window
    mean_diff: Optional[NDArray] = None # Difference between the mean value of the
                                      # first and the second halve of the observation
                                      # window.
    mean: Optional[NDArray] = None # 1D, per signal, mean value of 2nd half of observation window
    env: Optional[NDArray] = None # 1D, per signal
    env_diff: Optional[NDArray] = None # 1D, per signal
    critical_env: Optional[Component] = None # The component with its values closest to the limit of steady state
    idx_critical_env: Optional[int] = None # Index of the above component into abs_diff and rms_last
    margin_env: float = 0


    def __str__(self):
        s = super().__str__()
        if self.max_relative_error_component and False: # Too much info, needs to be split as well for mean and envelope
            s += f"  Signal with highest relative error: {self.voltage_current(self.max_relative_error_component)}\n"
            u = self._units(self.max_relative_error_component)
            s += f"    Mean value: {Quantity(self.mean[self.idx_max_rel],units=u).render()}\n"
            x = self.rms_max_rel_err_component * self.max_relative_error
            s += f"    Absolute error: {Quantity(x,units=u).render()}\n"
            s += f"    RMS: {Quantity(self.rms_max_rel_err_component,units=u).render()}\n"
        if self.max_absolute_error_component and False: # Too much info, needs to be split as well for mean and envelope
            s += f"  Signal with highest absolute error: {self.voltage_current(self.max_absolute_error_component)}\n"
            u = self._units(self.max_absolute_error_component)
            s += f"    Mean value: {Quantity(self.mean[self.idx_max_abs],units=u).render()}\n"
            s += f"    Absolute error: {Quantity(self.max_absolute_error,units=u).render()}\n"
            x = self.max_absolute_error / self.rms_max_abs_err_component
            s += f"    Relative error: {x}\n"
            s += f"    RMS: {Quantity(self.rms_max_abs_err_component,units=u).render()}\n"
        s +=  "  Mean calculations:\n"
        if self.critical:
            s += f"    Critical component (smallest tolerance margin): {self.critical.id}\n"
            u = self._units(self.critical)
            max_allowed = self.abs_tol + self.rel_tol * self.rms_2nd[self.idx_critical]
            s += f"      Maximum allowed error: {Quantity(max_allowed,units=u).render()}\n"
            s += f"      Absolute error (Δ_mean) 1st and 2nd window: {Quantity(self.mean_diff[self.idx_critical],units=u).render()}\n"
            s += f"      Remaining margin: {Quantity(self.margin,units=u).render()}\n"
            s += f"      Mean value: {Quantity(self.mean[self.idx_critical],units=u).render()}\n"
            s += f"      RMS: {Quantity(self.rms_2nd[self.idx_critical],units=u).render()}\n"
            s += f"      Relative error: {self.mean_diff[self.idx_critical] / self.rms_2nd[self.idx_critical]}\n"
        s += "  Envelope calculations:\n"
        if self.critical_env:
            s += f"    Critical component (smallest tolerance margin): {self.critical_env.id}\n"
            u = self._units(self.critical_env)
            max_allowed = self.rel_tol * self.env[self.idx_critical_env]
            s += f"      Maximum allowed error: {Quantity(max_allowed,units=u).render()}\n"
            s += f"      Absolute error (Δ_env) 1st and 2nd window: {Quantity(self.env_diff[self.idx_critical_env],units=u).render()}\n"
            s += f"      Remaining margin: {Quantity(self.margin_env,units=u).render()}\n"
            s += f"      Envelope: {Quantity(self.env[self.idx_critical_env],units=u).render()}\n"
            s += f"      Relative error: {self.env_diff[self.idx_critical_env] / self.env[self.idx_critical_env]}\n"
        return s


class MeanEnvelopeSteadyStateDetector(SteadyStateDetector):
    '''
    Implements a steady state detector which checks
    if the mean values  and the envelopes for the
    two halves of the detection window have changed
    within tolerances.

    This may allow for a periodic signal to be
    classified as steady state.

    This differs from the DCSteadyStateDetector
    which checks if the standard deviation of the
    signals within the detection period is within
    tolerance. This may a periodic signal never
    to be classified as steady state if its amplitude
    is above threshold.

    For mean steady state detection abs_tol and rel_tol
    are used. rel_tol is checked against the rms
    of the latest half of the observation window.

    For envelope steady state detection abs_tol is
    not used. rel_tol is checked against the envelope
    of the latest half of the observation window.
    '''

    __id__: str = MEAN_ENVELOPE_STEADY_STATE
    status_class: Type[SteadyStateAnalysisStatus] = MeanEnvelopeSteadyStateAnalysisStatus

    def _log(self,
             ctx: Context,
             result: MeanEnvelopeSteadyStateAnalysisStatus) -> None:
        with open('steady_state.csv', 'a', newline='') as csvfile:
            writer = csv.writer(csvfile, delimiter=',')
            writer.writerow([ctx.t, result.steady, result.mean_diff[result.idx_critical]])

    def steady_state(self, x: Signals, ctx: Context) -> MeanEnvelopeSteadyStateAnalysisStatus:
        # Calculate metrics
        half = self._window // 2
        x_last = x[:,-half:]
        x_prev = x[:,-2*half:-half]

        # Mean calculations:
        # ==================
        mean_last = np.mean(x_last,axis=1) # 1D, mean of 2nd halve per signal
        mean_prev = np.mean(x_prev,axis=1) # 1D, mean of 1st halve per signal
        mean_diff = np.abs(mean_last - mean_prev) # 1D, difference between means of 1st and 2nd halves, per signal

        # Calculate RMS
        rms_2nd = np.sqrt(np.mean(x[:,-half:]**2, axis=1, keepdims=False)) # 1D, per signal
        rms_2nd = np.maximum(rms_2nd, 1e-12) # protect against divbyzero, 1D, per signal

        # Compute final result of this analysis
        relative_error = mean_diff / rms_2nd # 1D, one value per signal

        # Calculate the margin between the absolute difference between the periods
        # and the maximum error per signal. This is later used for reporting on
        # the worst performing signal.
        max_error = self._abs_tol + self._rel_tol * rms_2nd # 1D, one value per signal
        margin = max_error - mean_diff # 1D, one value per signal

        result: MeanEnvelopeSteadyStateAnalysisStatus = ctx.result

        # Find the signal with the largest relative error
        result.idx_max_rel = (idx := np.argmax(relative_error))
        result.max_relative_error_component = ctx.signal_info[idx]
        result.max_relative_error = relative_error[idx] # 0D, max relative error over all signals
        result.rms_max_rel_err_component = rms_2nd[idx]

        # Find the signal with the largest absolute error
        result.idx_max_abs = (idx := np.argmax(mean_diff))
        result.max_absolute_error_component = ctx.signal_info[idx]
        result.max_absolute_error = mean_diff[idx]
        result.rms_max_abs_err_component = rms_2nd[idx]

        result.steady = np.all(margin > 0) # type: ignore

        result.mean_diff = mean_diff
        result.rms_2nd = rms_2nd

        # Find the critical signal, the signal with the smallest margin
        result.idx_critical = (idx_critical := np.argmin(margin)) # index of the smallest nmargin
        result.critical = ctx.signal_info[idx_critical]
        result.margin = margin[idx_critical]

        result.mean = mean_last # type: ignore

        # Envelope calculations:
        # ======================
        env_last = np.max(x_last,axis=1,keepdims=False) - np.min(x_last,axis=1,keepdims=False)
        env_prev = np.max(x_prev,axis=1,keepdims=False) - np.min(x_prev,axis=1,keepdims=False)
        env_diff = np.abs(env_last - env_prev)
        max_error = self._rel_tol * env_last # Envelopes will only be checked
                                             # for relative tolerance.
        margin = max_error - env_diff
        result.env = env_last
        result.env_diff = env_diff

        result.idx_critical_env = (idx_critical_env := np.argmin(margin)) # index of the smallest nmargin
        result.critical_env = ctx.signal_info[idx_critical_env]
        result.margin_env = margin[idx_critical_env]

        # Both mean and envelope must be within tolerance
        if result.steady:
            result.steady = np.all(margin > 0)

        self._log(ctx, result)

        return result # type: ignore


registry.register(MeanEnvelopeSteadyStateDetector)
