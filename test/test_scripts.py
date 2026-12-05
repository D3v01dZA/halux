from conftest import shell


def test_connect_reports_scripts_healthy(make_harness):
    harness = make_harness(scripts=[{"name": "ok", **shell("true")}])
    harness.connect()
    assert harness.scripts_problem() == "OFF"


def test_no_scripts_publishes_no_status(make_harness):
    harness = make_harness()
    harness.connect()
    assert harness.scripts_problem() is None


def test_press_runs_script(make_harness, tmp_path):
    log = tmp_path / "log"
    harness = make_harness(scripts=[{"name": "hello", **shell(f"echo hi >> {log}")}])
    harness.connect()
    harness.press("hello")
    harness.press("hello")
    assert log.read_text() == "hi\nhi\n"
    assert harness.scripts_problem() == "OFF"


def test_failure_is_reported_and_clears_on_success(make_harness, tmp_path):
    flag = tmp_path / "flag"
    harness = make_harness(scripts=[{"name": "check", **shell(f"test -e {flag}")}])
    harness.connect()

    harness.press("check")
    assert harness.scripts_problem() == "ON"

    flag.touch()
    harness.press("check")
    assert harness.scripts_problem() == "OFF"


def test_status_stays_broken_while_any_script_is_failing(make_harness):
    harness = make_harness(scripts=[{"name": "good", **shell("true")}, {"name": "bad", **shell("false")}])
    harness.connect()
    harness.press("bad")
    harness.press("good")
    assert harness.scripts_problem() == "ON"


def test_return_value_mismatch_fails(make_harness):
    harness = make_harness(scripts=[{"name": "greet", **shell("echo hello", return_value="bye")}])
    harness.connect()
    harness.press("greet")
    assert harness.scripts_problem() == "ON"


def test_unknown_topic_is_ignored(make_harness, tmp_path):
    log = tmp_path / "log"
    harness = make_harness(scripts=[{"name": "hello", **shell(f"echo hi >> {log}")}])
    harness.connect()
    harness.client.clear()
    harness.send("halux/test/scripts/missing/activate", "PRESS")
    harness.send("something/else", "PRESS")
    assert not log.exists()
    assert harness.client.published == []
