"""The kernel's core: a named list of parts and one way to run them."""


class Kernel:
    """Holds every plugged-in part.

    Why: the web layer only needs to know the kernel. Parts can be added,
    removed or tested alone because no plugged-in part calls another.
    """

    def __init__(self):
        """Start with no parts, so what gets plugged in is always explicit."""
        self.parts = {}

    def plug_in(self, name, function):
        """Add a part under a name, e.g. plug_in("sigma", predict).

        Why it rejects repeats: silently replacing a part would be a hard bug
        to spot.
        """
        if name in self.parts:
            raise ValueError(f"A part called '{name}' is already plugged in.")
        self.parts[name] = function

    def run(self, name, **inputs):
        """Run one part with the given inputs and return its result.

        Why: every feature is called the same way, with one clear error if the
        part does not exist.
        """
        if name not in self.parts:
            raise KeyError(f"No part called '{name}' is plugged in.")
        return self.parts[name](**inputs)
