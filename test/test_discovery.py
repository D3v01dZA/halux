from conftest import NOT_AUTHORIZED, shell, toggle_state

DEVICE = {"name": "Test Halux", "manufacturer": "Halux", "model": "Halux", "ids": "test-id"}


def make(make_harness, tmp_path):
    return make_harness(
        states=[toggle_state("power", tmp_path / "flag")],
        scripts=[{"name": "do-thing", **shell("true")}])


def test_state_discovery(make_harness, tmp_path):
    harness = make(make_harness, tmp_path)
    harness.connect()
    assert harness.client.discovery("homeassistant/select/halux/test-id-test-power/config") == {
        "name": "Test Halux Power",
        "unique_id": "test-id-power",
        "command_topic": "halux/test/power/activate",
        "state_topic": "halux/test/power/state",
        "options": ["off", "on"],
        "availability_topic": "halux/test/availability",
        "device": DEVICE,
    }
    assert harness.client.discovery("homeassistant/binary_sensor/halux/test-id-test-power-status/config") == {
        "name": "Test Halux Power Status",
        "unique_id": "test-id-power-status",
        "state_topic": "halux/test/power-status/state",
        "device_class": "problem",
        "availability_topic": "halux/test/availability",
        "device": DEVICE,
    }


def test_script_discovery(make_harness, tmp_path):
    harness = make(make_harness, tmp_path)
    harness.connect()
    assert harness.client.discovery("homeassistant/button/halux/test-id-test-do-thing-script/config") == {
        "name": "Do Thing Script",
        "unique_id": "test-id-do-thing-script",
        "command_topic": "halux/test/scripts/do-thing/activate",
        "availability_topic": "halux/test/availability",
        "device": DEVICE,
    }
    assert harness.client.discovery("homeassistant/binary_sensor/halux/test-id-test-scripts-status/config") == {
        "name": "Scripts Status",
        "unique_id": "test-id-scripts-status",
        "state_topic": "halux/test/scripts_status/state",
        "device_class": "problem",
        "availability_topic": "halux/test/availability",
        "device": DEVICE,
    }


def test_everything_is_retained_qos_2(make_harness, tmp_path):
    harness = make(make_harness, tmp_path)
    harness.connect()
    assert harness.client.published
    assert all(qos == 2 and retain for _, _, qos, retain in harness.client.published)


def test_connect_announces_availability_and_subscribes(make_harness, tmp_path):
    harness = make(make_harness, tmp_path)
    harness.connect()
    assert harness.client.last("halux/test/availability") == "online"
    assert sorted(harness.client.subscriptions) == [
        ("halux/test/power/activate", 2),
        ("halux/test/scripts/do-thing/activate", 2),
    ]


def test_custom_topic_and_discovery_prefix(make_harness, tmp_path):
    harness = make_harness(states=[toggle_state("power", tmp_path / "flag")], topic="home", discovery_prefix="ha")
    harness.connect()
    select = harness.client.discovery("ha/select/home/test-id-test-power/config")
    assert select["command_topic"] == "home/test/power/activate"
    assert select["device"]["manufacturer"] == "Home"


def test_failed_connect_publishes_nothing(make_harness, tmp_path):
    harness = make(make_harness, tmp_path)
    harness.app.on_connect(harness.client, None, {}, NOT_AUTHORIZED, None)
    harness.wait()
    assert harness.client.published == []
    assert harness.client.subscriptions == []


def test_reconnect_keeps_script_failure(make_harness, tmp_path):
    harness = make_harness(scripts=[{"name": "bad", **shell("false")}])
    harness.connect()
    harness.press("bad")
    harness.connect()
    assert harness.scripts_problem() == "ON"
