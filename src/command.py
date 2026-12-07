import logging
import subprocess

import util

DEFAULT_TIMEOUT = 1200


class Shell():
    def __init__(self, config, where):
        self._command = util.required_key(config, "command", where)
        self._return_code = util.required_key(config, "return_code", where)
        self._return_value = config.get("return_value")
        self._timeout = config.get("timeout", DEFAULT_TIMEOUT)

    def run(self, parent_name):
        logging.info(f"Running [{self._command}] for [{parent_name}]")
        try:
            result = subprocess.run(self._command, shell=True, capture_output=True, timeout=self._timeout)
        except subprocess.TimeoutExpired:
            logging.error(f"Running [{self._command}] for [{parent_name}] timed out after [{self._timeout}]s")
            return False
        except OSError as ex:
            logging.error(f"Running [{self._command}] for [{parent_name}] failed to start: {ex}")
            return False
        stdout = result.stdout.decode("utf-8", errors="replace").strip()
        logging.info(f"Running [{self._command}] for [{parent_name}] returned [{result.returncode}]")
        if self._return_code != result.returncode:
            stderr = result.stderr.decode("utf-8", errors="replace").strip()
            logging.info(f"Shell expected return code [{self._return_code}] but got [{result.returncode}] stderr [{stderr}]")
            return False
        if self._return_value is not None and self._return_value != stdout:
            logging.info(f"Shell expected output [{self._return_value}] but got [{stdout}]")
            return False
        return True


def create_command(config, where):
    if config is None:
        return None
    command_type = util.required_key(config, "type", where)
    if command_type == "shell":
        return Shell(config, where)
    raise util.ConfigError(f"Command type [{command_type}] in [{where}] not recognized")
