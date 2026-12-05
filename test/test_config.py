from pathlib import Path
from unittest import mock

import pytest

import mqtt
import run
from conftest import shell, toggle_state
from util import ConfigError


def base(**extra):
    return {"mqtt": {"name": "test", "id": "test-id"}, **extra}


@pytest.mark.parametrize("config_file, message", [
    ({}, "Key [mqtt] is required"),
    ({"mqtt": {"id": "x"}}, "Key [name] is required in [mqtt]"),
    ({"mqtt": {"name": "x"}}, "Key [id] is required in [mqtt]"),
    ({"mqtt": {"name": "has space", "id": "x"}}, "[mqtt.name] must only contain"),
    ({"mqtt": {"name": "x", "id": "x", "topic": "a/b"}}, "[mqtt.topic] must only contain"),
    ({"mqtt": {"name": "x", "id": "x", "tls": {"bogus": 1}}}, "Unknown keys ['bogus']"),
    (base(states={"name": "x"}), "[states] must be a list"),
    (base(states=[{"name": "x"}]), "Key [options] is required in [states[0]]"),
    (base(states=[{"name": "x", "options": []}]), "must contain at least one option"),
    (base(states=[{"name": "x", "options": [{"name": "a"}]}]), "Key [test] is required in [states[0].options[0]]"),
    (base(states=[{"name": "x", "options": [{"name": "a", "test": {"type": "ssh"}}]}]), "Command type [ssh]"),
    (base(states=[{"name": "x", "options": [{"name": "a", "test": {"type": "shell"}}]}]), "Key [command] is required"),
    (base(states=[toggle_state("x", "/f"), toggle_state("x", "/g")]), "Duplicate state name [x]"),
    (base(scripts=[{"name": "s", **shell("true")}, {"name": "s", **shell("true")}]), "Duplicate script name [s]"),
    (base(scripts=[{"name": "a/b", **shell("true")}]), "[scripts[0].name] must only contain"),
])
def test_invalid_config(config_file, message):
    with pytest.raises(ConfigError) as error:
        run.create_app(config_file)
    assert message in str(error.value)


def test_config_errors_do_not_leak_password():
    with pytest.raises(ConfigError) as error:
        run.create_app({"mqtt": {"name": "x", "username": "u", "password": "hunter2"}})
    assert "hunter2" not in str(error.value)


def test_main_rejects_missing_file(tmp_path, caplog):
    assert run.main(["--config", str(tmp_path / "missing.yml")]) == 1
    assert "Cannot read config file" in caplog.text


def test_main_rejects_invalid_yaml(tmp_path, caplog):
    path = tmp_path / "config.yml"
    path.write_text("mqtt: [unclosed")
    assert run.main(["--config", str(path)]) == 1
    assert "Invalid YAML" in caplog.text


def test_main_rejects_non_mapping(tmp_path, caplog):
    path = tmp_path / "config.yml"
    path.write_text("- a list\n")
    assert run.main(["--config", str(path)]) == 1
    assert "[config] must be a mapping" in caplog.text


def test_example_config_is_valid():
    config, app = run.create_app(run.load_config(Path(__file__).parent / "config.yml"))
    app.stop()
    assert config.name == "test"


def create_client(**mqtt_config):
    config, app = run.create_app({"mqtt": {"name": "test", "id": "test-id", **mqtt_config}})
    with mock.patch("mqtt.paho.Client") as client_class:
        client = mqtt.create_client(config, app)
    app.stop()
    client_class.assert_called_once_with(mqtt.paho.CallbackAPIVersion.VERSION2)
    return client


def test_client_sets_last_will():
    client = create_client()
    client.will_set.assert_called_once_with("halux/test/availability", "offline", qos=1, retain=True)
    client.username_pw_set.assert_not_called()
    client.tls_set.assert_not_called()


def test_client_credentials_and_tls():
    client = create_client(username="user", password="pass", tls={"ca_certs": "/ca.pem", "insecure": True})
    client.username_pw_set.assert_called_once_with("user", "pass")
    client.tls_set.assert_called_once_with(ca_certs="/ca.pem", certfile=None, keyfile=None)
    client.tls_insecure_set.assert_called_once_with(True)


def test_client_tls_true_uses_system_certs():
    client = create_client(tls=True)
    client.tls_set.assert_called_once_with(ca_certs=None, certfile=None, keyfile=None)
    client.tls_insecure_set.assert_not_called()
