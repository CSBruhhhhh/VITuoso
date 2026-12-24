"""Stops one person from flooding the app with reviews or class stats.

IP addresses are only kept in this program's memory, never in the database, so what
someone sent cannot be traced to them. They count for an hour, and are forgotten when
the next one after that arrives.
"""

import time
from threading import Lock

MAX_PER_HOUR = 5    # per IP address and form, enough to review one whole course
WINDOW = 60 * 60    # one hour, in seconds

recent = []         # (time, ip, item) for everything accepted in the last hour
lock = Lock()


def spam_problem(ip, item, now=None):
    """Return why this item looks like spam, or None after noting it as accepted.

    item: what was sent, for example a ReviewIn. Each kind has its own limit, so sending
    reviews does not use up the class stats.
    now: the time in seconds. Only tests pass it, so they do not have to wait an hour.
    Why the lock: FastAPI can handle two requests at the same moment, and both could
    see "4 so far" and be let in. The lock makes the second one wait.
    """
    if now is None:
        now = time.time()
    with lock:
        # Forget everything older than an hour. This also keeps the list short.
        recent[:] = [entry for entry in recent if now - entry[0] < WINDOW]
        sent = [old for _, sender, old in recent if sender == ip and type(old) is type(item)]
        if item in sent:
            return "You have already sent exactly this."
        if len(sent) >= MAX_PER_HOUR:
            return f"You have reached the limit of {MAX_PER_HOUR} an hour. Please try again later."
        recent.append((now, ip, item))
    return None
