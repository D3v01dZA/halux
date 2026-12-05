import logging

import command
import util


class Script():
    def __init__(self, config, where):
        self._name = util.required_name(config, where)
        self._command = command.create_command(config, where)

    def name(self):
        return self._name

    def run(self):
        logging.info(f"Running script [{self._name}]")
        return self._command.run(self._name)


def create_scripts(config):
    scripts = {}
    items = config.get("scripts")
    if items is None:
        return scripts
    for index, item in enumerate(util.require_list(items, "scripts")):
        script = Script(item, f"scripts[{index}]")
        if script.name() in scripts:
            raise util.ConfigError(f"Duplicate script name [{script.name()}]")
        scripts[script.name()] = script
    return scripts
