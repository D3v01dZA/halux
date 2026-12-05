import re

_NAME_PATTERN = re.compile(r"^[A-Za-z0-9_-]+$")


class ConfigError(Exception):
    pass


def require_mapping(value, where):
    if not isinstance(value, dict):
        raise ConfigError(f"[{where}] must be a mapping")
    return value


def require_list(value, where):
    if not isinstance(value, list):
        raise ConfigError(f"[{where}] must be a list")
    return value


def required_key(config, key, where="config"):
    # Never include values in the error: the mapping may hold credentials.
    require_mapping(config, where)
    value = config.get(key)
    if value is None:
        raise ConfigError(f"Key [{key}] is required in [{where}]")
    return value


def required_name(config, where, key="name"):
    """A required key whose value is used in MQTT topics and Home Assistant ids."""
    value = str(required_key(config, key, where))
    if not _NAME_PATTERN.match(value):
        raise ConfigError(f"[{where}.{key}] must only contain letters, digits, '_' and '-', got [{value}]")
    return value
