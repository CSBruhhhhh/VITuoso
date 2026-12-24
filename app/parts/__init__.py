"""The parts: one file per feature. This file plugs them all into the kernel.

marking.py is not plugged in, because it is not a feature of its own. It is a small
helper that only Sigma uses.
"""

from app.kernel.core import Kernel
from app.parts import difficulty, gpa, sigma, standing


def build_kernel():
    """Return a kernel with every VITuoso feature plugged in.

    Why: this is the one place that lists the features, so adding a new one
    means writing its file and adding one line here.
    """
    kernel = Kernel()
    kernel.plug_in("sigma", sigma.predict)
    kernel.plug_in("standing", standing.where_do_i_stand)
    kernel.plug_in("difficulty", difficulty.summarise)
    kernel.plug_in("gpa", gpa.predict)
    return kernel
