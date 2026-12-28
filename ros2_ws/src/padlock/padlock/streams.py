"""Check that independent streams advance without comparing different clock epochs."""

from math import isfinite

STREAM_FRESHNESS_WALL_S = 1.0


def valid_position(msg):
    return (
        msg.xy_valid and msg.z_valid and all(isfinite(v) for v in (msg.x, msg.y, msg.z))
    )


def valid_image(msg):
    bpp = {"rgb8": 3, "bgr8": 3, "rgba8": 4, "bgra8": 4, "mono8": 1}.get(msg.encoding)
    return bool(
        bpp
        and msg.width > 0
        and msg.height > 0
        and msg.step >= bpp * msg.width
        and len(msg.data) == msg.step * msg.height
    )


class StreamCheck:
    """Require consecutive good samples and recent receipt on the wall clock."""

    def __init__(self):
        self.last = {}
        self.intervals = {}
        self.count = dict.fromkeys(("status", "position", "image", "intrinsics"), 0)

    def observe(self, name, stamp, valid, now):
        previous, arrival = self.last.get(name, (0, now))
        if not valid or stamp <= 0 or stamp < previous:
            self.count[name] = 0
            # Never let an invalid/regressed message lower the high-water mark
            # or extend the arrival deadline.
            self.last[name] = max(previous, stamp), arrival
            return
        if stamp == previous:
            # Repeated valid publications are not independent samples. They
            # neither add to the advancing-sample count nor refresh freshness.
            return
        if previous > 0:
            self.intervals[name] = now - arrival
        if now - arrival > STREAM_FRESHNESS_WALL_S:
            self.count[name] = 1
        else:
            self.count[name] += 1
        self.last[name] = stamp, now

    def missing(self, now):
        return [
            key
            for key, count in self.count.items()
            if count < 3 or now - self.last[key][1] > STREAM_FRESHNESS_WALL_S
        ]

    def diagnostics(self, now):
        """Report advancing sample counts and wall intervals without changing gates."""
        return {
            key: {
                "consecutive": count,
                "last_interval_s": self.intervals.get(key),
                "age_s": now - self.last[key][1] if key in self.last else None,
            }
            for key, count in self.count.items()
        }


def missing_camera_only(missing, dimensions, armed_seen):
    """Negative readiness evidence: PX4 streams healthy, no camera and never armed."""
    return set(missing) == {"image", "intrinsics"} and not dimensions and not armed_seen
