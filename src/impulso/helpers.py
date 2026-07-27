import inspect
import cProfile, pstats, io

import sys
import tty
import termios
import select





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


class KeyboardPoller:
    def __enter__(self):
        self.fd = sys.stdin.fileno()
        self.old_settings = termios.tcgetattr(self.fd)
        tty.setcbreak(self.fd)
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        termios.tcsetattr(self.fd, termios.TCSADRAIN, self.old_settings)

    def get_key(self):
        """Return one key, or None if no key is waiting."""
        if select.select([sys.stdin], [], [], 0)[0]:
            return sys.stdin.read(1)
        return None
