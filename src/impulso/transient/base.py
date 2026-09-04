from dataclasses import dataclass
from enum import Enum
import os
from collections import defaultdict
from typing import Dict, List, Tuple, Type, Literal
import time
import sys

import numpy as np
from numpy.typing import NDArray
from quantiphy import Quantity

from ..components.component import *
from ..components.capacitor import Capacitor
from ..components.inductor import Inductor
from ..sources.source import *
from ..acdc import Solver_ACDC, Statistics, Statistics, Voltages, Currents, Time, Current
from ..circuit import Circuit
from ..pivot import transpose_dicts
from ..helpers import print_function_parameters


type SingleTimestepSolution = Tuple[Voltages, Currents]


class TransientAnalysisStatus(Protocol):
    '''
    Generic type for use during a transient simulation.
    It has a should_stop() method to tell the transient
    analysis to stop its process.
    It can also store results after a simulation to return
    to the caller of the API function.
    '''

    def should_stop(self) -> bool:
        '''Return True if the simulation should stop, False otherwise.'''
        ...



class Stop(Protocol):

    def __call__(self, ctx: Context) -> TransientAnalysisStatus:
        ...


class ProgressReporter:
    def __init__(self,
                 ctx: Context,
                 total: float | None = None,
                 delay: float = 0):
        self.ctx = ctx
        self.total = total  # e.g. t_stop for transient, None for DC/AC/Transient until cond_fn
        self.delay = delay

        self._t0 = time.perf_counter()
        self._active = False
        self._last_len1 = 0
        self._last_len2 = 0

        # register into context (plug-and-play access)
        self.ctx.progress = self

    # ---------------- context manager ----------------
    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, tb):
        self.finish()
        self.ctx.progress = None
        return False  # don't suppress exceptions

    # ---------------- core update ----------------
    def update(self, t: float | None = None, label: str = ""):
        now = time.perf_counter()
        elapsed_wall = now - self._t0

        if elapsed_wall < self.delay:
            return

        # mode: time-based (transient) or iteration-based (DC/AC)
        if t is not None:
            pct = 100.0 * t / self.total if self.total else 100.0
            sim_speed = t / elapsed_wall if elapsed_wall > 0 else 0.0

            if self.total is not None:
                line1 = (
                    f"Simulation: {t:12.4e}s / "
                    f"{self.total:12.4e}s "
                    f"({int(pct)}%)"
                )
            else:
                line1 = f"Simulation: {t:12.4e}s / ???s (???%)"

            line2 = (
                f"Speed: {sim_speed:.2e} sim_s/s"
            )

        else:
            # generic mode (DC / AC iterations)
            line1 = f"Simulation: {label}"
            line2 = f"Elapsed: {elapsed_wall:.2f}s"

        self._render(line1, line2)

    # ---------------- rendering ----------------
    def _render(self, line1: str, line2: str):
        if not self._active:
            print(line1)
            print(line2)
            self._active = True
        else:
            sys.stdout.write("\x1b[2F")
            sys.stdout.write(line1.ljust(self._last_len1) + "\n")
            sys.stdout.write(line2.ljust(self._last_len2) + "\n")
            sys.stdout.flush()

        self._last_len1 = len(line1)
        self._last_len2 = len(line2)

    # ---------------- finish ----------------
    def finish(self):
        if self._active:
            self._active = False



