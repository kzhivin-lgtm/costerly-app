"""Boundary samples for Render and local OCR. Values for the cgroup cover all workers."""

from pathlib import Path
import time


def sample():
    """Use a shared monotonic clock across processes. Missing host counters are unknown."""
    row = {"wall": time.monotonic(), "thread": time.thread_time()}
    try:
        quota, period = Path("/sys/fs/cgroup/cpu.max").read_text().split()
        row["cpu_limit"] = "max" if quota == "max" else round(int(quota) / int(period), 3)
    except (OSError, ValueError, ZeroDivisionError):
        pass
    try:
        stat = dict(line.split() for line in Path("/sys/fs/cgroup/cpu.stat").read_text().splitlines())
        for key in ("throttled_usec", "nr_throttled", "usage_usec"):
            if key in stat:
                row[key] = int(stat[key])
    except (OSError, ValueError):
        pass
    try:
        # The host run queue is only a contention hint, not container utilization.
        row["host_runnable"] = int(Path("/proc/loadavg").read_text().split()[3].split("/")[0])
    except (OSError, ValueError, IndexError):
        pass
    return row


def interval(before):
    after = sample()
    row = dict(
        start_monotonic=round(before["wall"], 6),
        end_monotonic=round(after["wall"], 6),
        thread_cpu_seconds=round(after["thread"] - before["thread"], 6),
    )
    if "cpu_limit" in before:
        row["cpu_limit"] = before["cpu_limit"]
    if "host_runnable" in before and "host_runnable" in after:
        row["host_runnable"] = [before["host_runnable"], after["host_runnable"]]
    for key in ("usage_usec", "nr_throttled", "throttled_usec"):
        if key in before and key in after and after[key] >= before[key]:
            row["cgroup_" + key] = after[key] - before[key]
    return row


def overlap_seconds(render_metrics, coordinate_audit):
    """Union the actual simultaneous work, including retries but excluding queue time."""
    rapid = [
        item["cpu"]
        for attempts in coordinate_audit.get("page_timings", {}).values()
        for item in attempts
        if "cpu" in item
    ]
    render = [r["cpu"] for r in render_metrics.values() if "cpu" in r]
    if not rapid or not render:
        return None
    events = sorted(
        (r[key], lane, step)
        for lane, rows in enumerate((render, rapid))
        for r in rows
        for key, step in (("start_monotonic", 1), ("end_monotonic", -1))
    )
    active = [0, 0]
    total = last = 0.0
    for stamp, lane, step in events:
        if all(active):
            total += stamp - last
        last = stamp
        active[lane] += step
    return round(total, 5)
