import time

from conftest import shell, toggle_state


def test_message_handling_does_not_block_on_commands(make_harness, tmp_path):
    flag = tmp_path / "flag"
    state = toggle_state("slow", flag)
    state["options"][1]["activate"] = shell(f"sleep 1 && touch {flag}")
    harness = make_harness(states=[state])
    harness.connect()

    start = time.monotonic()
    harness.activate("slow", "on", wait=False)
    assert time.monotonic() - start < 0.2, "on_message must return without waiting for the command"

    harness.wait()
    assert harness.state("slow") == "on"


def test_slow_state_does_not_delay_other_states(make_harness, tmp_path):
    slow_flag, fast_flag = tmp_path / "slow", tmp_path / "fast"
    slow = toggle_state("slow", slow_flag)
    slow["options"][1]["activate"] = shell(f"sleep 2 && touch {slow_flag}")
    harness = make_harness(states=[slow, toggle_state("fast", fast_flag)])
    harness.connect()

    harness.activate("slow", "on", wait=False)
    harness.activate("fast", "on", wait=False)
    deadline = time.monotonic() + 1.5
    while harness.state("fast") != "on" and time.monotonic() < deadline:
        time.sleep(0.02)
    assert harness.state("fast") == "on"
    assert harness.state("slow") == "off", "slow state should still be running"

    harness.wait()
    assert harness.state("slow") == "on"


def test_slow_script_does_not_delay_states_or_other_scripts(make_harness, tmp_path):
    flag, log = tmp_path / "flag", tmp_path / "log"
    harness = make_harness(
        states=[toggle_state("power", flag)],
        scripts=[{"name": "slow", **shell("sleep 2")}, {"name": "quick", **shell(f"echo quick >> {log}")}])
    harness.connect()

    harness.press("slow", wait=False)
    harness.press("quick", wait=False)
    harness.activate("power", "on", wait=False)
    deadline = time.monotonic() + 1.5
    while not (log.exists() and harness.state("power") == "on") and time.monotonic() < deadline:
        time.sleep(0.02)
    assert log.exists()
    assert harness.state("power") == "on"
    harness.wait()


def test_commands_for_one_state_run_in_order(make_harness, tmp_path):
    flag = tmp_path / "flag"
    state = toggle_state("power", flag)
    state["options"][1]["activate"] = shell(f"sleep 0.3 && touch {flag}")
    harness = make_harness(states=[state])
    harness.connect()
    harness.client.clear()

    harness.activate("power", "on", wait=False)
    harness.activate("power", "off", wait=False)
    harness.activate("power", "on", wait=False)
    harness.wait()
    assert harness.client.payloads("halux/test/power/state") == ["on", "off", "on"]
    assert flag.exists()
