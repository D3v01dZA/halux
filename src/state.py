import logging

import command
import util


class Option():
    def __init__(self, config, where):
        util.require_mapping(config, where)
        self._name = str(util.required_key(config, "name", where))
        self._test = command.create_command(util.required_key(config, "test", where), f"{where}.test")
        self._activate = command.create_command(config.get("activate"), f"{where}.activate")
        self._deactivate = command.create_command(config.get("deactivate"), f"{where}.deactivate")

    def name(self):
        return self._name

    def test(self):
        logging.info(f"Running test for [{self._name}]")
        return self._test.run(self._name)

    def activate(self):
        logging.info(f"Running activate for [{self._name}]")
        if self._activate is None:
            logging.info(f"Running nothing to activate for [{self._name}]")
            return True
        if not self._activate.run(self._name):
            logging.error(f"Running activate for [{self._name}] failed")
            return False
        if not self.test():
            logging.error(f"Running activate for [{self._name}] succeeded but test failed immediately afterwards")
            return False
        logging.info(f"Running activate for [{self._name}] succeeded")
        return True

    def deactivate(self):
        logging.info(f"Running deactivate for [{self._name}]")
        if self._deactivate is None:
            logging.info(f"Running nothing to deactivate for [{self._name}]")
            return True
        if not self._deactivate.run(self._name):
            logging.error(f"Running deactivate for [{self._name}] failed")
            return False
        if self.test():
            logging.error(f"Running deactivate for [{self._name}] succeeded but test succeeded immediately afterwards")
            return False
        logging.info(f"Running deactivate for [{self._name}] succeeded")
        return True


def create_options(config, where):
    options = {}
    for index, item in enumerate(util.require_list(config, where)):
        option = Option(item, f"{where}[{index}]")
        if option.name() in options:
            raise util.ConfigError(f"Duplicate option name [{option.name()}] in [{where}]")
        options[option.name()] = option
    if not options:
        raise util.ConfigError(f"[{where}] must contain at least one option")
    return options


class State():
    def __init__(self, config, where):
        self._name = util.required_name(config, where)
        self._options = create_options(util.required_key(config, "options", where), f"{where}.options")

    def name(self):
        return self._name

    def options(self):
        return self._options

    def current_option(self):
        """The single option whose test passes, or None if zero or several pass (broken)."""
        logging.info(f"Determining current option for state [{self._name}]")
        matches = [option for option in self._options.values() if option.test()]
        if len(matches) == 1:
            logging.info(f"Determined current option as [{matches[0].name()}] for state [{self._name}]")
            return matches[0]
        if matches:
            names = [option.name() for option in matches]
            logging.error(f"Several options {names} passed their test for state [{self._name}]")
        else:
            logging.error(f"No option passed its test for state [{self._name}]")
        return None


def create_states(config):
    states = {}
    items = config.get("states")
    if items is None:
        return states
    for index, item in enumerate(util.require_list(items, "states")):
        state = State(item, f"states[{index}]")
        if state.name() in states:
            raise util.ConfigError(f"Duplicate state name [{state.name()}]")
        states[state.name()] = state
    return states
