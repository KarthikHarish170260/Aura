"""Unit tests for timer and scheduler classes."""

from __future__ import annotations

import threading
import time

import pytest

from aura.core.scheduler import RepeatTimer, SchedulerManager


def test_repeat_timer_fires() -> None:
    """Verify RepeatTimer executes its callback."""
    fired = threading.Event()
    counter = []

    def callback() -> None:
        counter.append(1)
        fired.set()

    timer = RepeatTimer(0.1, callback)
    timer.start()
    assert fired.wait(timeout=1.0)
    timer.stop()
    assert len(counter) >= 1
    assert not timer.running


def test_one_shot_timer() -> None:
    """Verify one-shot timer fires once and terminates automatically."""
    counter = []
    fired = threading.Event()

    def callback() -> None:
        counter.append(1)
        fired.set()

    timer = RepeatTimer(0.1, callback, one_shot=True)
    timer.start()
    assert fired.wait(timeout=1.0)
    time.sleep(0.3)  # wait to ensure it doesn't fire again
    timer.stop()
    assert len(counter) == 1


def test_scheduler_manager_add_and_stop_all() -> None:
    """Verify SchedulerManager manages named timers correctly."""
    mgr = SchedulerManager()
    fired1 = threading.Event()
    fired2 = threading.Event()

    t1 = mgr.add("timer1", 0.1, fired1.set)
    t2 = mgr.add("timer2", 0.1, fired2.set)

    assert "timer1" in mgr.list_timers()
    assert "timer2" in mgr.list_timers()

    assert fired1.wait(timeout=1.0)
    assert fired2.wait(timeout=1.0)

    mgr.stop_all()
    assert not t1.running
    assert not t2.running
