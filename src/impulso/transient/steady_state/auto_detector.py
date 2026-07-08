from dataclasses import dataclass

import numpy as np

from ...components.component import Context
from .steady_state_detector import SteadyStateDetector, SteadyStateAnalysisStatus, Signal, registry

AUTO_STEADY_STATE = "auto_detector"


class AutoSteadyStateDetector(SteadyStateDetector):

    __id__ = AUTO_STEADY_STATE

    # TODO to be implemented
    
    pass


registry.register(AutoSteadyStateDetector)
