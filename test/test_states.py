from conftest import shell, toggle_state


def test_connect_publishes_current_option(make_harness, tmp_path):
    flag = tmp_path / "flag"
    flag.touch()
    harness = make_harness(states=[toggle_state("power", flag)])
    harness.connect()
    assert harness.state("power") == "on"
    assert harness.state_problem("power") == "OFF"


def test_activate_switches_option(make_harness, tmp_path):
    flag = tmp_path / "flag"
    harness = make_harness(states=[toggle_state("power", flag)])
    harness.connect()
    assert harness.state("power") == "off"

    harness.activate("power", "on")
    assert flag.exists()
    assert harness.state("power") == "on"
    assert harness.state_problem("power") == "OFF"

    harness.activate("power", "off")
    assert not flag.exists()
    assert harness.state("power") == "off"


def test_activate_current_option_runs_no_commands(make_harness, tmp_path):
    log = tmp_path / "log"
    harness = make_harness(states=[{
        "name": "mode",
        "options": [
            {"name": "a", "test": shell("true"), "activate": shell(f"echo a >> {log}"),
             "deactivate": shell(f"echo deactivate >> {log}")},
            {"name": "b", "test": shell("false")},
        ],
    }])
    harness.connect()
    harness.client.clear()
    harness.activate("mode", "a")
    assert not log.exists()
    assert harness.state("mode") == "a"


def test_unknown_option_republishes_current(make_harness, tmp_path):
    flag = tmp_path / "flag"
    harness = make_harness(states=[toggle_state("power", flag)])
    harness.connect()
    harness.client.clear()
    harness.activate("power", "sideways")
    assert not flag.exists()
    assert harness.state("power") == "off"
    assert harness.state_problem("power") == "OFF"


def test_no_option_matching_is_broken(make_harness):
    harness = make_harness(states=[{
        "name": "mode",
        "options": [{"name": "a", "test": shell("false")}, {"name": "b", "test": shell("false")}],
    }])
    harness.connect()
    assert harness.state("mode") is None
    assert harness.state_problem("mode") == "ON"


def test_several_options_matching_is_broken(make_harness):
    harness = make_harness(states=[{
        "name": "mode",
        "options": [{"name": "a", "test": shell("true")}, {"name": "b", "test": shell("true")}],
    }])
    harness.connect()
    assert harness.state("mode") is None
    assert harness.state_problem("mode") == "ON"


def test_activate_while_broken_changes_nothing(make_harness, tmp_path):
    log = tmp_path / "log"
    harness = make_harness(states=[{
        "name": "mode",
        "options": [
            {"name": "a", "test": shell("false"), "activate": shell(f"echo a >> {log}")},
            {"name": "b", "test": shell("false"), "activate": shell(f"echo b >> {log}")},
        ],
    }])
    harness.connect()
    harness.activate("mode", "a")
    assert not log.exists()
    assert harness.state_problem("mode") == "ON"


def test_payload_broken_while_broken_does_not_crash(make_harness):
    # Regression: this used to raise AttributeError on the network thread and kill the process.
    harness = make_harness(states=[{
        "name": "mode",
        "options": [{"name": "a", "test": shell("false")}, {"name": "b", "test": shell("false")}],
    }])
    harness.connect()
    harness.activate("mode", "broken")
    assert harness.state_problem("mode") == "ON"


def test_failed_deactivate_is_broken(make_harness, tmp_path):
    flag = tmp_path / "flag"
    flag.touch()
    state = toggle_state("power", flag)
    state["options"][1]["deactivate"] = shell("false")
    harness = make_harness(states=[state])
    harness.connect()
    harness.activate("power", "off")
    assert flag.exists()
    assert harness.state_problem("power") == "ON"


def test_failed_activate_is_broken(make_harness, tmp_path):
    flag = tmp_path / "flag"
    state = toggle_state("power", flag)
    state["options"][1]["activate"] = shell("false")
    harness = make_harness(states=[state])
    harness.connect()
    harness.activate("power", "on")
    assert harness.state("power") == "off"
    assert harness.state_problem("power") == "ON"


def test_activate_that_does_not_stick_is_broken(make_harness, tmp_path):
    flag = tmp_path / "flag"
    state = toggle_state("power", flag)
    state["options"][1]["activate"] = shell("true")  # claims success but never creates the flag
    harness = make_harness(states=[state])
    harness.connect()
    harness.activate("power", "on")
    assert harness.state_problem("power") == "ON"


def test_status_recovers_after_being_broken(make_harness, tmp_path):
    flag = tmp_path / "flag"
    state = toggle_state("power", flag)
    state["options"][0]["test"] = shell(f"test -e {tmp_path / 'off'}")  # nothing matches yet
    harness = make_harness(states=[state])
    harness.connect()
    assert harness.state_problem("power") == "ON"

    flag.touch()  # fixed outside of halux
    harness.activate("power", "on")
    assert harness.state("power") == "on"
    assert harness.state_problem("power") == "OFF"


def test_return_value_must_match(make_harness):
    harness = make_harness(states=[{
        "name": "mode",
        "options": [
            {"name": "a", "test": shell("echo a", return_value="a")},
            {"name": "b", "test": shell("echo a", return_value="b")},
        ],
    }])
    harness.connect()
    assert harness.state("mode") == "a"


def test_command_timeout_counts_as_failure(make_harness):
    harness = make_harness(states=[{
        "name": "mode",
        "options": [
            {"name": "a", "test": shell("sleep 5", timeout=0.2)},
            {"name": "b", "test": shell("true")},
        ],
    }])
    harness.connect()
    assert harness.state("mode") == "b"
