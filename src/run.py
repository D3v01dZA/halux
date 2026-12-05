import argparse
import logging
import signal
import sys
import threading

import yaml

import mqtt
import script
import state
import util
from halux import Halux


def load_config(path):
    try:
        with open(path, "r") as file:
            config_file = yaml.safe_load(file)
    except OSError as ex:
        raise util.ConfigError(f"Cannot read config file [{path}]: {ex.strerror}")
    except yaml.YAMLError as ex:
        raise util.ConfigError(f"Invalid YAML in [{path}]: {ex}")
    return util.require_mapping(config_file, "config")


def create_app(config_file):
    config = mqtt.create_config(config_file)
    scripts = script.create_scripts(config_file)
    states = state.create_states(config_file)
    return config, Halux(config, scripts, states)


def main(argv=None):
    logging.basicConfig(format="%(asctime)s - %(threadName)s - %(message)s", level=logging.INFO)
    parser = argparse.ArgumentParser(prog="Halux", description="Control a system through MQTT and Home Assistant")
    parser.add_argument("--config", required=True, help="location of the config file")
    args = parser.parse_args(argv)

    try:
        config, app = create_app(load_config(args.config))
    except util.ConfigError as ex:
        logging.error(f"Invalid config: {ex}")
        return 1

    client = mqtt.create_client(config, app)
    stopping = threading.Event()
    for signum in (signal.SIGTERM, signal.SIGINT):
        signal.signal(signum, lambda *_: stopping.set())

    logging.info(f"MQTT connecting to [{config.host}:{config.port}]")
    client.connect_async(config.host, config.port, config.keepalive)
    client.loop_start()
    stopping.wait()

    logging.info("Shutting down")
    if client.is_connected():
        # A clean disconnect does not trigger the last will, so say goodbye explicitly.
        client.publish(app.availability_topic(), app.UNAVAILABLE, 1, True).wait_for_publish(5)
    client.disconnect()
    client.loop_stop()
    app.stop(timeout=5)
    return 0


if __name__ == "__main__":
    sys.exit(main())
