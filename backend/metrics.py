"""Request-scoped numeric counters. Never include text, cookies or case identifiers."""

from contextvars import ContextVar
from time import perf_counter

current = ContextVar("turn_metrics", default=None)


def add(name, value):
    metrics = current.get()
    if metrics is not None and value is not None:
        metrics[name] = metrics.get(name, 0) + value


def elapsed(start):
    return round(1000 * (perf_counter() - start), 3)
