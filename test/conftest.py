import json
import threading
from types import SimpleNamespace

import pytest
from paho.mqtt.reasoncodes import ReasonCode
from paho.mqtt.packettypes import PacketTypes

import run

SUCCESS = ReasonCode(PacketTypes.CONNACK, "Success")
NOT_AUTHORIZED = ReasonCode(PacketTypes.CONNACK, "Not authorized")


class FakeClient():
    """Records what Halux publishes and subscribes to. Thread safe like paho's client."""

    def __init__(self):
        self._lock = threading.Lock()
        self.published = []
        self.subscriptions = []

    def publish(self, topic, payload, qos=0, retain=False):
        with self._lock:
            self.published.append((topic, payload, qos, retain))

    def subscribe(self, topics):
        with self._lock:
            self.subscriptions.extend(topics)

    def payloads(self, topic):
        with self._lock:
            return [payload for t, payload, _, _ in self.published if t == topic]

    def last(self, topic):
        payloads = self.payloads(topic)
        return payloads[-1] if payloads else None

    def discovery(self, topic):
        return json.loads(self.last(topic))

    def clear(self):
        with self._lock:
            self.published.clear()


def shell(command, return_code=0, **extra):
    return {"type": "shell", "command": command, "return_code": return_code, **extra}


def toggle_state(name, flag):
    """A state with options on/off backed by whether `flag` exists."""
    return {
        "name": name,
        "options": [
            {"name": "off", "test": shell(f"test -e {flag}", 1)},
            {"name": "on", "test": shell(f"test -e {flag}"),
             "activate": shell(f"touch {flag}"), "deactivate": shell(f"rm {flag}")},
        ],
    }


class Harness():
    def __init__(self, config_file):
        self.config, self.app = run.create_app(config_file)
        self.client = FakeClient()

    def connect(self):
        self.app.on_connect(self.client, None, {}, SUCCESS, None)
        self.wait()

    def send(self, topic, payload, wait=True):
        self.app.on_message(self.client, None, SimpleNamespace(topic=topic, payload=payload.encode()))
        if wait:
            self.wait()

    def activate(self, state, option, wait=True):
        self.send(f"halux/test/{state}/activate", option, wait)

    def press(self, script, wait=True):
        self.send(f"halux/test/scripts/{script}/activate", "PRESS", wait)

    def state(self, name):
        return self.client.last(f"halux/test/{name}/state")

    def state_problem(self, name):
        return self.client.last(f"halux/test/{name}-status/state")

    def scripts_problem(self):
        return self.client.last("halux/test/scripts_status/state")

    def wait(self, timeout=10):
        assert self.app.wait_idle(timeout), "workers did not finish in time"


@pytest.fixture
def make_harness():
    harnesses = []

    def make(states=(), scripts=(), **mqtt):
        config_file = {"mqtt": {"name": "test", "id": "test-id", **mqtt}}
        if states:
            config_file["states"] = list(states)
        if scripts:
            config_file["scripts"] = list(scripts)
        harness = Harness(config_file)
        harnesses.append(harness)
        return harness

    yield make
    for harness in harnesses:
        harness.app.stop(timeout=1)
