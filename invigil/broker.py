"""Find Mosquitto, and check the ports and the Windows Mosquitto service."""

from __future__ import annotations

import os
import shutil
import socket
import subprocess
import sys
from pathlib import Path

from invigil import ROOT, STATE_DIR

CONF = ROOT / "server" / "mosquitto.conf"
# The config Mosquitto runs with when the cloud bridge is on: server/mosquitto.conf
# plus the bridge. It holds the cloud password, so it lives in the gitignored .invigil/.
RUN_CONF = STATE_DIR / "mosquitto-run.conf"
# The only topic that leaves the laptop: the alerts (docs/contract.md, Detections).
BRIDGE_TOPIC = "invigil/node/+/detection"
BRIDGE_NAME = "invigil-cloud"
PASSWD = ROOT / "server" / "mosquitto.passwd"
MQTT_PORT = 1883
# The WebSockets listener in server/mosquitto.conf, for the dashboard.
WS_PORT = 9001
SERVICE = "mosquitto"

STOP_SERVICE_HELP = (
    "The Windows Mosquitto service is holding {port}. It only listens on localhost\n"
    "and has no WebSockets listener, so the unit and the dashboard cannot use it.\n"
    "Stop it from a terminal run as administrator:\n"
    "    net stop mosquitto\n"
    "To keep it from starting again at boot:\n"
    "    sc config mosquitto start= demand"
)
PORT_BUSY_HELP = (
    "Something else is already listening on {port}. If it is a Mosquitto you\n"
    "started by hand, stop it (Ctrl+C in its window), then run start again."
)


def find_mosquitto() -> Path | None:
    found = shutil.which("mosquitto")
    if found:
        return Path(found)
    for var in ("ProgramFiles", "ProgramFiles(x86)"):
        base = os.environ.get(var)
        if base and (Path(base) / "mosquitto" / "mosquitto.exe").exists():
            return Path(base) / "mosquitto" / "mosquitto.exe"
    return None


def port_open(port: int, host: str = "127.0.0.1", timeout: float = 0.5) -> bool:
    """True if something accepts connections on host:port."""
    try:
        with socket.create_connection((host, port), timeout=timeout):
            return True
    except OSError:
        return False


def parse_sc_query(output: str) -> str | None:
    """The STATE from `sc query` output, for example "RUNNING". None if absent."""
    for line in output.splitlines():
        key, _, value = line.partition(":")
        if key.strip() == "STATE":
            parts = value.split()
            return parts[1] if len(parts) > 1 else None
    return None


def service_state(name: str = SERVICE) -> str | None:
    """State of a Windows service, or None if there is no such service (or not Windows)."""
    if sys.platform != "win32":
        return None
    out = subprocess.run(["sc", "query", name], capture_output=True, text=True)
    if out.returncode != 0:
        return None
    return parse_sc_query(out.stdout)


def busy_port_help(ports: list[int], state: str | None) -> str:
    """What to tell the user when the broker's ports are already taken."""
    port = ("port " if len(ports) == 1 else "ports ") + " and ".join(str(p) for p in ports)
    if state == "RUNNING":
        return STOP_SERVICE_HELP.format(port=port)
    return PORT_BUSY_HELP.format(port=port)


def mosquitto_cmd(exe: Path, conf: Path = CONF) -> list[str]:
    # No -v: verbose mode logs every publish and the log file would grow fast.
    return [str(exe), "-c", str(conf.relative_to(ROOT))]


def ca_file(cloud) -> str | None:
    """The CA bundle for the cloud broker's TLS certificate, or None if there is none."""
    if cloud.cafile:
        return cloud.cafile if Path(cloud.cafile).is_file() else None
    try:
        import certifi
    except ImportError:
        return None
    return certifi.where()


def bridge_conf(cloud, cafile: str) -> str:
    """The Mosquitto bridge section: alerts out to the cloud broker over TLS, nothing in.

    QoS 1 on the bridge; the detector repeats an alert every second while the
    device is there, so the cloud gets the latest one when the link comes back.
    If the internet drops, only the bridge stops: the unit, the local broker, the
    detector and the dashboard keep working.
    """
    return "\n".join([
        "",
        "# Cloud bridge, written by invigil start from server/config.toml [cloud].",
        f"connection {BRIDGE_NAME}",
        f"address {cloud.host}:{cloud.port}",
        "remote_clientid invigil-bridge",
        f"remote_username {cloud.username}",
        f"remote_password {cloud.password}",
        f"bridge_cafile {cafile}",
        "bridge_insecure false",
        "bridge_protocol_version mqttv311",
        "try_private false",
        "notifications false",
        "cleansession false",
        "restart_timeout 5 30",
        "start_type automatic",
        f"topic {BRIDGE_TOPIC} out 1",
        "",
    ])


def write_run_conf(cloud, cafile: str, path: Path = RUN_CONF) -> Path:
    """server/mosquitto.conf plus the bridge, written where git never sees it."""
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(CONF.read_text(encoding="utf-8").rstrip() + "\n" + bridge_conf(cloud, cafile), encoding="utf-8")
    return path
