import json
import logging
import threading

from worker import Worker

QOS = 2


class Halux():
    """Bridges configured states and scripts to MQTT / Home Assistant.

    MQTT callbacks only route messages; every shell command runs on a worker
    thread. Each state and each script has its own worker, so a slow command
    never blocks the MQTT network loop or other states, while commands for the
    same state still run strictly in order.
    """

    AVAILABLE = "online"
    UNAVAILABLE = "offline"
    PROBLEM = "ON"
    NO_PROBLEM = "OFF"

    def __init__(self, config, scripts, states):
        self._config = config
        self._scripts = scripts
        self._states = states
        self._script_workers = {name: Worker(f"script-{name}") for name in scripts}
        self._state_workers = {name: Worker(f"state-{name}") for name in states}
        self._script_failures = set()
        self._script_lock = threading.Lock()
        self._handlers = {}
        for name in scripts:
            self._handlers[self.script_command_topic(name)] = self._handler(self._script_workers[name], self._run_script, name)
        for name, state in states.items():
            self._handlers[self.state_command_topic(name)] = self._handler(self._state_workers[name], self._activate_option, state)

    # Topics

    def _topic(self, *parts):
        return "/".join((self._config.topic, self._config.name) + parts)

    def availability_topic(self):
        return self._topic("availability")

    def state_topic(self, state_name):
        return self._topic(state_name, "state")

    def state_command_topic(self, state_name):
        return self._topic(state_name, "activate")

    def state_status_topic(self, state_name):
        return self._topic(f"{state_name}-status", "state")

    def script_command_topic(self, script_name):
        return self._topic("scripts", script_name, "activate")

    def scripts_status_topic(self):
        return self._topic("scripts_status", "state")

    def _discovery_topic(self, component, object_id):
        config = self._config
        return f"{config.discovery_prefix}/{component}/{config.topic}/{config.id}-{config.name}-{object_id}/config"

    # MQTT callbacks (run on the paho network thread: must not block)

    def on_connect(self, client, userdata, flags, reason_code, properties=None):
        if reason_code.is_failure:
            logging.error(f"MQTT connection failed with [{reason_code}], will retry")
            return
        logging.info("MQTT connected")
        self._publish(client, self.availability_topic(), self.AVAILABLE)
        self._publish_discovery(client)
        with self._script_lock:
            self._publish_scripts_status(client)
        if self._handlers:
            topics = list(self._handlers)
            logging.info(f"Subscribing to {topics}")
            client.subscribe([(topic, QOS) for topic in topics])
        for name, state in self._states.items():
            self._state_workers[name].submit(self._refresh_state, client, state)

    def on_message(self, client, userdata, msg):
        handler = self._handlers.get(msg.topic)
        if handler is None:
            logging.warning(f"MQTT message received but not recognized [{msg.topic}] [{msg.payload}]")
            return
        handler(client, msg.payload.decode("utf-8", errors="replace").strip())

    def _handler(self, worker, job, target):
        return lambda client, payload: worker.submit(job, client, target, payload)

    # Lifecycle

    def wait_idle(self, timeout=None):
        """Wait for all queued commands to finish. Returns False on timeout."""
        return all(worker.wait_idle(timeout) for worker in self._workers())

    def stop(self, timeout=None):
        for worker in self._workers():
            worker.stop(timeout)

    def _workers(self):
        return list(self._script_workers.values()) + list(self._state_workers.values())

    # Jobs (run on worker threads)

    def _run_script(self, client, name, payload):
        ok = self._scripts[name].run()
        with self._script_lock:
            if ok:
                self._script_failures.discard(name)
            else:
                self._script_failures.add(name)
            self._publish_scripts_status(client)

    def _refresh_state(self, client, state):
        current = state.current_option()
        if current is None:
            self._publish_state_broken(client, state)
        else:
            self._publish_state_ok(client, state, current.name())

    def _activate_option(self, client, state, name):
        option = state.options().get(name)
        if option is None:
            logging.warning(f"Tried to activate unknown option [{name}] in {list(state.options())}")
            self._refresh_state(client, state)
            return
        current = state.current_option()
        if current is None:
            logging.warning(f"Cannot change [{state.name()}] to [{name}] because it is currently broken")
            self._publish_state_broken(client, state)
        elif current is option:
            logging.info(f"Current option of [{state.name()}] is already [{name}]")
            self._publish_state_ok(client, state, name)
        elif not current.deactivate():
            logging.warning(f"Failed to deactivate current option [{current.name()}] of [{state.name()}]")
            self._publish_state_broken(client, state)
        elif not option.activate():
            self._publish_state_broken(client, state)
        else:
            self._publish_state_ok(client, state, name)

    # Publishing

    def _publish(self, client, topic, payload):
        logging.info(f"Publishing [{payload}] to [{topic}]")
        client.publish(topic, payload, QOS, True)

    def _publish_state_ok(self, client, state, option_name):
        self._publish(client, self.state_topic(state.name()), option_name)
        self._publish(client, self.state_status_topic(state.name()), self.NO_PROBLEM)

    def _publish_state_broken(self, client, state):
        self._publish(client, self.state_status_topic(state.name()), self.PROBLEM)

    def _publish_scripts_status(self, client):
        if self._scripts:
            status = self.PROBLEM if self._script_failures else self.NO_PROBLEM
            self._publish(client, self.scripts_status_topic(), status)

    def _entity(self, name, unique_id, **fields):
        config = self._config
        return {
            "name": name,
            "unique_id": unique_id,
            "availability_topic": self.availability_topic(),
            "device": {
                "name": f"{config.name.title()} Halux",
                "manufacturer": config.topic.title(),
                "model": "Halux",
                "ids": config.id,
            },
            **fields,
        }

    def _publish_discovery(self, client):
        config = self._config
        display_name = config.name.title()
        for name, state in self._states.items():
            select = self._entity(
                f"{display_name} Halux {name.title()}",
                f"{config.id}-{name}",
                command_topic=self.state_command_topic(name),
                state_topic=self.state_topic(name),
                options=list(state.options()))
            self._publish(client, self._discovery_topic("select", name), json.dumps(select))
            status = self._entity(
                f"{display_name} Halux {name.title()} Status",
                f"{config.id}-{name}-status",
                state_topic=self.state_status_topic(name),
                device_class="problem")
            self._publish(client, self._discovery_topic("binary_sensor", f"{name}-status"), json.dumps(status))
        if self._scripts:
            for name in self._scripts:
                button = self._entity(
                    f"{name.replace('-', ' ').title()} Script",
                    f"{config.id}-{name}-script",
                    command_topic=self.script_command_topic(name))
                self._publish(client, self._discovery_topic("button", f"{name}-script"), json.dumps(button))
            status = self._entity(
                "Scripts Status",
                f"{config.id}-scripts-status",
                state_topic=self.scripts_status_topic(),
                device_class="problem")
            self._publish(client, self._discovery_topic("binary_sensor", "scripts-status"), json.dumps(status))
