"""Unit tests for EventBus."""

from __future__ import annotations

import threading
import time

from aura.core.events import Event, EventBus, EventType


def test_subscribe_publish(event_bus: EventBus) -> None:
    """Verify subscriber callback is called when event is published."""
    received = []
    event_signaled = threading.Event()

    def on_water(event: Event) -> None:
        received.append(event)
        event_signaled.set()

    event_bus.subscribe(EventType.HYDRATION_LOGGED, on_water)
    event_bus.publish(EventType.HYDRATION_LOGGED, glasses=2, total=5)

    assert event_signaled.wait(timeout=2.0)
    assert len(received) == 1
    assert received[0].type == EventType.HYDRATION_LOGGED
    assert received[0].data["glasses"] == 2
    assert received[0].data["total"] == 5


def test_multiple_subscribers(event_bus: EventBus) -> None:
    """Verify multiple subscribers to the same event all receive it."""
    results = []
    lock = threading.Lock()
    done = threading.Event()

    def sub1(event: Event) -> None:
        with lock:
            results.append("sub1")
            if len(results) == 2:
                done.set()

    def sub2(event: Event) -> None:
        with lock:
            results.append("sub2")
            if len(results) == 2:
                done.set()

    event_bus.subscribe(EventType.POSTURE_ALERT, sub1)
    event_bus.subscribe(EventType.POSTURE_ALERT, sub2)

    event_bus.publish(EventType.POSTURE_ALERT, angle=25.0)
    assert done.wait(timeout=2.0)
    assert "sub1" in results
    assert "sub2" in results


def test_unsubscribe(event_bus: EventBus) -> None:
    """Verify unsubscribed callback is no longer invoked."""
    received = []

    def callback(event: Event) -> None:
        received.append(event)

    event_bus.subscribe(EventType.BREAK_REMINDER, callback)
    event_bus.unsubscribe(EventType.BREAK_REMINDER, callback)
    event_bus.publish(EventType.BREAK_REMINDER, duration=20)

    time.sleep(0.2)
    assert len(received) == 0


def test_publish_no_subscribers_does_not_crash(event_bus: EventBus) -> None:
    """Verify publishing to an event with no listeners succeeds safely."""
    event_bus.publish(EventType.CONFIG_CHANGED)
