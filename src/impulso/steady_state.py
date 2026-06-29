# Implements steady state detector

from typing import Protocol, Tuple
import numpy as np
from numpy.typing import NDArray


type Signal = NDArray[np.float64] # Only 2D allowed


class SteadyState(Protocol):

    def steady_state(self, x: Signal) -> bool:
        # first dimension is component
        # second dimension is time
        ...


class DCSteadyState(SteadyState):

    def __init__(self, *,
                 window: int = 100,
                 tol: float = 1e-6):
        self._window = window
        self._tol = tol

    def steady_state(self, x: Signal) -> bool:
        if x.ndim != 2:
            raise ValueError("Expected a 2D array")

        # Check if there is sufficient data
        # second dimension is time
        if x.shape[1] < self._window:
            # Insufficient data
            return False

        tail = x[:,-self._window:]
        std = np.std(tail,axis=1)
        return np.all(std < self._tol) # pyright: ignore




class SteadyStateWithPeriodics(SteadyState):

    def __init__(self, *,
                 tol: float = 1e-6):
        self._tol = tol

    def steady_state(self, x: Signal) -> bool:
        if x.ndim != 2:
            raise ValueError("Expected a 2D array")
        return True


