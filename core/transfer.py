QUEUED, SENDING, WAITING, DOWNLOADING, DONE, FAILED = (
    "queued", "sending", "waiting", "downloading", "done", "failed")

TRANSITIONS = {
    QUEUED: {SENDING},
    SENDING: {WAITING, FAILED},
    WAITING: {DOWNLOADING, DONE},
    DOWNLOADING: {DOWNLOADING, DONE},
    DONE: {SENDING},
    FAILED: {SENDING},
}

PENDING = {QUEUED, FAILED}
SENDABLE = {state for state, nxt in TRANSITIONS.items() if SENDING in nxt}
REMOVABLE = set(TRANSITIONS) - {SENDING}
IN_FLIGHT = {WAITING, DOWNLOADING}
SERVED = {WAITING, DOWNLOADING, DONE}


def can_move(current, new):
    return new in TRANSITIONS[current]


class SpeedMeter:
    def __init__(self):
        self.reset()

    def reset(self):
        self.last_time = self.last_bytes = self.rate = None

    def update(self, total_bytes, now):
        if self.last_time is not None and now > self.last_time:
            current = (total_bytes - self.last_bytes) / (now - self.last_time)
            self.rate = current if self.rate is None else 0.7 * self.rate + 0.3 * current
        self.last_bytes, self.last_time = total_bytes, now
        return self.rate or 0
