# halux
Control a system through MQTT and Home Assistant.

Halux runs shell commands on the machine it is installed on and exposes them to
Home Assistant through MQTT discovery:

- **States** become a `select` entity. Each option has a `test` command that
  says whether the option is currently active, and optional `activate` /
  `deactivate` commands to switch to and from it. Exactly one option's test
  must pass; otherwise the state is reported as broken.
- **Scripts** become a `button` entity that runs a command.
- Each state, and the scripts as a group, get a `problem` binary sensor that
  turns on when something fails and back off once it succeeds again.

Commands run on background threads: one per state and one per script. A slow
command never blocks MQTT or other states, and commands for the same state
always run one at a time, in the order they were requested.

# config
```yaml
mqtt:
  name: server            # required, used in topics and entity names
  id: server-1            # required, unique id for Home Assistant
  host: mqtt              # default mqtt
  port: 1883              # default 1883
  username: user          # optional
  password: secret        # optional
  topic: halux            # default halux, topic prefix
  discovery_prefix: homeassistant  # default homeassistant
  keepalive: 60           # default 60
  tls: true               # optional: true, or {ca_certs, certfile, keyfile, insecure}

scripts:
  - name: reboot          # letters, digits, '_' and '-' only
    type: shell
    command: systemctl reboot
    return_code: 0

states:
  - name: vpn
    options:
      - name: "off"
        test: {type: shell, command: "systemctl is-active wg-quick@wg0", return_code: 3}
      - name: "on"
        test: {type: shell, command: "systemctl is-active wg-quick@wg0", return_code: 0}
        activate: {type: shell, command: "systemctl start wg-quick@wg0", return_code: 0}
        deactivate: {type: shell, command: "systemctl stop wg-quick@wg0", return_code: 0}
```

A `shell` command succeeds when it exits with `return_code` and, if
`return_value` is set, its trimmed stdout equals `return_value`. Commands are
killed and count as failed after `timeout` seconds (default 1200).

# topics
With the defaults above (`<p>` is `halux/<name>`):

| Topic | Payload |
| --- | --- |
| `<p>/availability` | `online` / `offline` (last will) |
| `<p>/<state>/activate` | option name to switch to |
| `<p>/<state>/state` | current option |
| `<p>/<state>-status/state` | `ON` when broken, `OFF` when healthy |
| `<p>/scripts/<script>/activate` | any payload runs the script |
| `<p>/scripts_status/state` | `ON` while any script's last run failed |

# install
```
apt-get install -y python3 python3-pip python3-venv
python3 -m venv ./venv
./venv/bin/pip install -r requirements.txt
```

Modify halux.service as needed and copy it to /etc/systemd/system/

# development
```
python3 -m venv .venv
.venv/bin/pip install -r requirements-dev.txt
.venv/bin/python -m pytest
```

`test/config.yml` is a working example config. It expects a broker on
localhost and toggles files under /tmp.
