import paho.mqtt.client as paho

import util


class Config():
    def __init__(self, config_file):
        util.require_mapping(config_file, "config")
        mqtt_config = util.require_mapping(util.required_key(config_file, "mqtt"), "mqtt")
        self.name = util.required_name(mqtt_config, "mqtt")
        self.id = util.required_name(mqtt_config, "mqtt", key="id")
        if "topic" in mqtt_config:
            self.topic = util.required_name(mqtt_config, "mqtt", key="topic")
        else:
            self.topic = "halux"
        self.discovery_prefix = mqtt_config.get("discovery_prefix", "homeassistant")
        self.host = mqtt_config.get("host", "mqtt")
        self.port = mqtt_config.get("port", 1883)
        self.keepalive = mqtt_config.get("keepalive", 60)
        self.username = mqtt_config.get("username")
        self.password = mqtt_config.get("password")
        self.tls = _tls_config(mqtt_config.get("tls"))


def _tls_config(value):
    if value is None or value is False:
        return None
    if value is True:
        return {}
    util.require_mapping(value, "mqtt.tls")
    unknown = set(value) - {"ca_certs", "certfile", "keyfile", "insecure"}
    if unknown:
        raise util.ConfigError(f"Unknown keys {sorted(unknown)} in [mqtt.tls]")
    return value


def create_config(config_file):
    return Config(config_file)


def create_client(config, app):
    client = paho.Client(paho.CallbackAPIVersion.VERSION2)
    if config.username is not None:
        client.username_pw_set(config.username, config.password)
    if config.tls is not None:
        client.tls_set(
            ca_certs=config.tls.get("ca_certs"),
            certfile=config.tls.get("certfile"),
            keyfile=config.tls.get("keyfile"))
        if config.tls.get("insecure"):
            client.tls_insecure_set(True)
    client.will_set(app.availability_topic(), app.UNAVAILABLE, qos=1, retain=True)
    client.reconnect_delay_set(min_delay=1, max_delay=60)
    client.on_connect = app.on_connect
    client.on_message = app.on_message
    return client
