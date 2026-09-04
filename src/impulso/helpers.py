import inspect
import cProfile, pstats, io

import sys
import tty
import termios
import select

from typing import List, Tuple, Optional

import matplotlib.pyplot as plt
from quantiphy import Quantity



def print_function_parameters(stack_depth: int = 1) -> None:
    """Print the caller function name and its parameter values from the stack."""
    frame = inspect.currentframe()
    try:
        caller_frame = frame
        for _ in range(stack_depth):
            if caller_frame is None:
                break
            caller_frame = caller_frame.f_back
        if caller_frame is None:
            print("Function: <unknown>")
            return

        arg_info = inspect.getargvalues(caller_frame)
        print(f"Function: {caller_frame.f_code.co_name}")

        for name in arg_info.args:
            print(f"  {name} = {arg_info.locals.get(name, '<missing>')!r}")

        varargs_name = getattr(arg_info, "varargs", None)
        if varargs_name:
            varargs_value = caller_frame.f_locals.get(varargs_name, ())
            print(f"  *{varargs_name} = {varargs_value!r}")

        varkw_name = getattr(arg_info, "varkw", None)
        if varkw_name:
            varkw_value = caller_frame.f_locals.get(varkw_name, {})
            print(f"  **{varkw_name} = {varkw_value!r}")

        print()
    finally:
        del frame



def profile(fn):
    def inner(*args, **kwargs):
        pr = cProfile.Profile()
        pr.enable()
        result = fn(*args, **kwargs)
        pr.disable()
        s = io.StringIO()
        ps = pstats.Stats(pr, stream=s).sort_stats('cumulative')
        ps.print_stats(25)
        print(s.getvalue())
        return result
    return inner


import io
import select
import sys
import termios
import tty


class KeyboardPoller:
    def __enter__(self):
        self.enabled = False

        try:
            self.fd = sys.stdin.fileno()
        except (io.UnsupportedOperation, AttributeError):
            # stdin is being redirected (e.g. pytest)
            return self

        if not sys.stdin.isatty():
            return self

        self.old_settings = termios.tcgetattr(self.fd)
        tty.setcbreak(self.fd)
        self.enabled = True
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        if self.enabled:
            termios.tcsetattr(self.fd, termios.TCSADRAIN, self.old_settings)

    def get_key(self):
        if not self.enabled:
            return None

        if select.select([sys.stdin], [], [], 0)[0]:
            return sys.stdin.read(1)

        return None


def set_axis_formatter(ax, *, axis="x", unit="s"):

    def axis_formatter(x, pos):
        return Quantity(x, unit).render(form="si")

    if axis == "x":
        ax.xaxis.set_major_formatter(axis_formatter)
    elif axis == "y":
        ax.yaxis.set_major_formatter(axis_formatter)
    else:
        raise ValueError("Invalid axis. Use 'x' or 'y'.")


def set_plot_axes(x_label="Time", x_unit="s", y_label="Voltage", y_unit="V"):
    fig, ax = plt.subplots()
    plt.xlabel(x_label)
    plt.ylabel(y_label)
    set_axis_formatter(ax, axis="x", unit=x_unit)
    set_axis_formatter(ax, axis="y", unit=y_unit)
    return fig, ax


def title(x: List[Tuple[str, Optional[float], str]]) -> str:
    '''
    Generate a title string from a list of
    tuples containing name, value, and unit.
    '''
    result = ''
    for name, value, unit in x:
        result += f'{name}={Quantity(value,unit).render(spacer="")}, ' if value is not None else f'{name}=None, '
    return result[:-2]


