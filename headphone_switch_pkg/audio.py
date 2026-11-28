"""PipeWire / PulseAudio discovery and switching backend using pactl JSON."""

from __future__ import annotations

import json
import re
import shutil
import subprocess
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from headphone_switch_pkg import APP_NAME
from headphone_switch_pkg.config import AppConfig, EndpointAlias

CommandRunner = Callable[[list[str]], subprocess.CompletedProcess[str]]


def default_runner(cmd: list[str]) -> subprocess.CompletedProcess[str]:
    """Run a pactl command with a short timeout and capture UTF-8 output."""
    return subprocess.run(
        cmd,
        capture_output=True,
        text=True,
        timeout=5.0,
        check=False,
    )


def make_endpoint_id(kind: str, node_name: str, port_name: str | None) -> str:
    """Build a deterministic ID string for an audio output or input endpoint."""
    if port_name:
        return f"{kind}::{node_name}::{port_name}"
    return f"{kind}::{node_name}"


def parse_endpoint_id(endpoint_id: str) -> tuple[str, str, str | None]:
    """Parse an endpoint ID into (kind, node_name, port_name)."""
    parts = endpoint_id.split("::", 2)
    if len(parts) < 2 or parts[0] not in ("sink", "source"):
        raise ValueError(f"Invalid endpoint id: {endpoint_id!r}")
    kind = parts[0]
    node_name = parts[1]
    port_name = parts[2] if len(parts) == 3 and parts[2] else None
    return kind, node_name, port_name


@dataclass(frozen=True)
class AudioEndpoint:
    """Represents a switchable audio output (sink/port) or input source (source/port)."""

    endpoint_id: str
    kind: str  # "sink" or "source"
    node_name: str
    node_description: str
    port_name: str | None
    port_description: str | None
    port_type: str
    available: bool
    availability_raw: str
    active: bool
    volume_percent: int
    muted: bool
    bus_type: str

    @property
    def system_name(self) -> str:
        """Default human-readable system label for this endpoint."""
        if self.port_description:
            return self.port_description
        return self.node_description or self.node_name

    @property
    def device_label(self) -> str:
        """Parent device description shown as secondary context."""
        return self.node_description or self.node_name


@dataclass
class AudioSnapshot:
    """Point-in-time snapshot of PipeWire/PulseAudio outputs and inputs."""

    default_sink: str
    default_source: str
    outputs: list[AudioEndpoint]
    inputs: list[AudioEndpoint]

    @property
    def all_endpoints(self) -> list[AudioEndpoint]:
        return [*self.outputs, *self.inputs]

    @property
    def active_output(self) -> AudioEndpoint | None:
        return next((ep for ep in self.outputs if ep.active), None)

    @property
    def active_input(self) -> AudioEndpoint | None:
        return next((ep for ep in self.inputs if ep.active), None)

    def find(self, endpoint_id: str) -> AudioEndpoint | None:
        return next((ep for ep in self.all_endpoints if ep.endpoint_id == endpoint_id), None)


def _extract_volume_percent(volume_obj: Any) -> int:
    """Compute average volume percentage from pactl JSON volume mapping."""
    if not isinstance(volume_obj, dict) or not volume_obj:
        return 0
    percentages: list[int] = []
    for channel in volume_obj.values():
        if not isinstance(channel, dict):
            continue
        raw_pct = str(channel.get("value_percent", ""))
        match = re.search(r"(\d+)\s*%", raw_pct)
        if match:
            percentages.append(int(match.group(1)))
    if not percentages:
        return 0
    return round(sum(percentages) / len(percentages))


def _infer_bus_type(node: dict[str, Any]) -> str:
    props = node.get("properties")
    if not isinstance(props, dict):
        return ""
    factory = str(props.get("factory.name", "")).lower()
    if "null-audio-sink" in factory or "virtual" in factory:
        return "virtual"
    api = str(props.get("device.api", "")).lower()
    if "bluez" in api or "bluez" in str(node.get("name", "")).lower():
        return "bluetooth"
    bus = str(props.get("device.bus", "")).lower()
    if bus:
        return bus
    return ""


def _parse_node_endpoints(node: dict[str, Any], kind: str, default_node_name: str) -> list[AudioEndpoint]:
    node_name = str(node.get("name", ""))
    if not node_name:
        return []
    node_desc = str(node.get("description") or node_name)
    active_port = node.get("active_port")
    active_port_str = str(active_port) if active_port else None
    muted = bool(node.get("mute", False))
    vol_pct = _extract_volume_percent(node.get("volume"))
    bus_type = _infer_bus_type(node)
    is_default_node = node_name == default_node_name

    ports = node.get("ports")
    if not isinstance(ports, list) or not ports:
        return [
            AudioEndpoint(
                endpoint_id=make_endpoint_id(kind, node_name, None),
                kind=kind,
                node_name=node_name,
                node_description=node_desc,
                port_name=None,
                port_description=None,
                port_type="",
                available=True,
                availability_raw="available",
                active=is_default_node,
                volume_percent=vol_pct,
                muted=muted,
                bus_type=bus_type,
            )
        ]

    endpoints: list[AudioEndpoint] = []
    for port in ports:
        if not isinstance(port, dict):
            continue
        port_name = str(port.get("name", ""))
        if not port_name:
            continue
        avail_raw = str(port.get("availability", "unknown")).lower()
        available = avail_raw != "not available"
        endpoints.append(
            AudioEndpoint(
                endpoint_id=make_endpoint_id(kind, node_name, port_name),
                kind=kind,
                node_name=node_name,
                node_description=node_desc,
                port_name=port_name,
                port_description=str(port.get("description") or port_name),
                port_type=str(port.get("type", "")),
                available=available,
                availability_raw=avail_raw,
                active=is_default_node and active_port_str == port_name,
                volume_percent=vol_pct,
                muted=muted,
                bus_type=bus_type,
            )
        )
    return endpoints


def infer_icon_type(endpoint: AudioEndpoint, alias: EndpointAlias | None = None) -> str:
    """Resolve the display icon type for an endpoint, respecting user overrides."""
    if alias and alias.icon_type != "auto":
        return alias.icon_type

    if endpoint.kind == "source":
        return "mic"

    port_lower = (endpoint.port_name or "").lower()
    type_lower = endpoint.port_type.lower()
    node_lower = endpoint.node_name.lower()
    desc_lower = endpoint.system_name.lower()

    if endpoint.bus_type == "virtual" or "sunshine" in node_lower:
        return "virtual"
    if endpoint.bus_type == "bluetooth" or "bluez" in node_lower or "headset" in port_lower:
        return "bluetooth"
    if "hdmi" in port_lower or "hdmi" in type_lower or "displayport" in desc_lower:
        return "hdmi"
    if "headphone" in port_lower or "headphone" in type_lower:
        return "headphones"
    if "lineout" in port_lower or "speaker" in port_lower or "line" in type_lower:
        return "speakers"
    if endpoint.bus_type == "usb":
        return "usb"
    return "speakers"


def resolve_display_name(config: AppConfig, endpoint: AudioEndpoint) -> str:
    """Return the user's custom name if set, otherwise the system endpoint name."""
    alias = config.get_alias(endpoint.endpoint_id)
    return alias.custom_name if alias.custom_name else endpoint.system_name


def match_endpoint(config: AppConfig, snapshot: AudioSnapshot, query: str) -> AudioEndpoint | None:
    """Find an output or input endpoint matching ID, custom name, system name, or port name."""
    q_lower = query.strip().lower()
    if not q_lower:
        return None
    for ep in snapshot.all_endpoints:
        if ep.endpoint_id.lower() == q_lower:
            return ep
        if resolve_display_name(config, ep).lower() == q_lower:
            return ep
        if ep.system_name.lower() == q_lower:
            return ep
        if ep.port_name and ep.port_name.lower() == q_lower:
            return ep
    return None


def get_toggle_cycle_ids(config: AppConfig, snapshot: AudioSnapshot) -> list[str]:
    """Build the ordered list of output endpoint IDs participating in toggle/cycle switching."""
    seen: set[str] = set()
    cycle_ids: list[str] = []

    def _add(eid: str) -> None:
        if eid and eid not in seen:
            seen.add(eid)
            cycle_ids.append(eid)

    for slot_id in (config.slot_a_id, config.slot_b_id, config.slot_c_id):
        if not slot_id:
            continue
        ep = snapshot.find(slot_id)
        if ep is not None and ep.available and ep.kind == "sink":
            _add(ep.endpoint_id)

    mode = config.toggle_mode
    if mode in ("slots_plus_bluetooth", "cycle_hardware"):
        for ep in snapshot.outputs:
            if not ep.available or ep.endpoint_id in seen:
                continue
            alias = config.get_alias(ep.endpoint_id)
            if alias.hidden:
                continue
            is_bt = ep.bus_type == "bluetooth" or "bluez" in ep.node_name.lower()
            if (mode == "slots_plus_bluetooth" and is_bt) or (mode == "cycle_hardware" and ep.bus_type != "virtual"):
                _add(ep.endpoint_id)

    if cycle_ids:
        return cycle_ids

    # Fallback if configured slots are absent or nothing hardware-based was added
    for slot_id in (config.slot_a_id, config.slot_b_id, config.slot_c_id):
        if slot_id:
            _add(slot_id)
    if cycle_ids:
        return cycle_ids

    available = [ep for ep in snapshot.outputs if ep.available]
    hardware = [ep for ep in available if ep.bus_type != "virtual"]
    pool = hardware if hardware else available
    for ep in pool:
        _add(ep.endpoint_id)
    return cycle_ids


def resolve_toggle_target(config: AppConfig, snapshot: AudioSnapshot) -> str | None:
    """Return the next endpoint ID that a primary output toggle/cycle should switch to."""
    cycle_ids = get_toggle_cycle_ids(config, snapshot)
    if not cycle_ids:
        return None
    if len(cycle_ids) == 1:
        return cycle_ids[0]

    active = snapshot.active_output
    active_id = active.endpoint_id if active is not None else ""
    if active_id in cycle_ids:
        idx = cycle_ids.index(active_id)
        return cycle_ids[(idx + 1) % len(cycle_ids)]
    return cycle_ids[0]


def smart_initialize_config(config: AppConfig, snapshot: AudioSnapshot) -> bool:
    """Auto-configure the initial quick-toggle pair on first run.

    Prefers hardware output pairs (such as Headphones + Line Out / Speakers on the same
    card, or the first two non-virtual hardware outputs) without assuming non-standard
    wiring, and preserves any existing user configuration.
    Returns True if the configuration was updated.
    """
    if config.auto_initialized or config.slot_a_id or config.slot_b_id:
        return False

    outputs = [ep for ep in snapshot.outputs if ep.available]
    if not outputs:
        return False

    hardware_outputs = [ep for ep in outputs if ep.bus_type != "virtual"]
    pool = hardware_outputs if len(hardware_outputs) >= 2 else outputs

    by_sink: dict[str, list[AudioEndpoint]] = {}
    for ep in pool:
        by_sink.setdefault(ep.node_name, []).append(ep)

    paired: tuple[AudioEndpoint, AudioEndpoint] | None = None
    for sink_eps in by_sink.values():
        hp_ep = next((ep for ep in sink_eps if ep.port_name == "analog-output-headphones"), None)
        spk_ep = next(
            (ep for ep in sink_eps if ep.port_name in ("analog-output-lineout", "analog-output-speaker")),
            None,
        )
        if hp_ep and spk_ep:
            paired = (hp_ep, spk_ep)
            break

    if paired is not None:
        config.slot_a_id = paired[0].endpoint_id
        config.slot_b_id = paired[1].endpoint_id
    else:
        config.slot_a_id = pool[0].endpoint_id
        if len(pool) > 1:
            config.slot_b_id = pool[1].endpoint_id

    config.auto_initialized = True
    return True


class AudioBackend:
    """Interface to PipeWire/PulseAudio audio routing via pactl."""

    def __init__(self, runner: CommandRunner | None = None) -> None:
        self._run = runner or default_runner
        self._custom_runner = runner is not None

    def _run_json(self, args: list[str]) -> Any:
        if not self._custom_runner and shutil.which("pactl") is None:
            raise RuntimeError(
                f"{APP_NAME} requires 'pactl' (from PipeWire pipewire-pulse or PulseAudio utils)."
            )
        try:
            proc = self._run(["pactl", "--format=json", *args])
        except (OSError, subprocess.SubprocessError) as exc:
            raise RuntimeError(f"Failed to run pactl: {exc}") from exc
        if proc.returncode != 0:
            raise RuntimeError(proc.stderr.strip() or f"pactl {' '.join(args)} failed")
        try:
            return json.loads(proc.stdout)
        except ValueError as exc:
            raise RuntimeError(f"Failed to parse pactl JSON output: {exc}") from exc

    def _run_ok(self, args: list[str]) -> tuple[bool, str]:
        if not self._custom_runner and shutil.which("pactl") is None:
            return False, f"{APP_NAME} requires 'pactl' (from PipeWire pipewire-pulse or PulseAudio utils)."
        try:
            proc = self._run(["pactl", *args])
        except (OSError, subprocess.SubprocessError) as exc:
            return False, f"Failed to run pactl: {exc}"
        if proc.returncode != 0:
            return False, proc.stderr.strip() or f"pactl {' '.join(args)} failed"
        return True, ""

    def get_snapshot(self) -> AudioSnapshot:
        """Query current default devices, sinks, sources, and ports."""
        info = self._run_json(["info"])
        sinks = self._run_json(["list", "sinks"])
        sources = self._run_json(["list", "sources"])

        default_sink = str(info.get("default_sink_name", "")) if isinstance(info, dict) else ""
        default_source = str(info.get("default_source_name", "")) if isinstance(info, dict) else ""

        outputs: list[AudioEndpoint] = []
        if isinstance(sinks, list):
            for sink in sinks:
                if isinstance(sink, dict):
                    outputs.extend(_parse_node_endpoints(sink, "sink", default_sink))

        inputs: list[AudioEndpoint] = []
        if isinstance(sources, list):
            for source in sources:
                if not isinstance(source, dict):
                    continue
                if source.get("monitor_source"):
                    continue
                inputs.extend(_parse_node_endpoints(source, "source", default_source))

        return AudioSnapshot(
            default_sink=default_sink,
            default_source=default_source,
            outputs=outputs,
            inputs=inputs,
        )

    def switch_endpoint(
        self,
        endpoint_id: str,
        move_streams: bool = True,
        snapshot: AudioSnapshot | None = None,
    ) -> tuple[bool, str]:
        """Activate the specified output or input endpoint."""
        try:
            kind, node_name, port_name = parse_endpoint_id(endpoint_id)
        except ValueError as exc:
            return False, str(exc)

        if snapshot is None:
            try:
                snap = self.get_snapshot()
            except RuntimeError as exc:
                return False, str(exc)
        else:
            snap = snapshot

        if kind == "sink":
            sink_changed = snap.default_sink != node_name
            if sink_changed:
                ok, err = self._run_ok(["set-default-sink", node_name])
                if not ok:
                    return False, err

            if port_name:
                ok, err = self._run_ok(["set-sink-port", node_name, port_name])
                if not ok:
                    return False, err

            if move_streams and sink_changed:
                self._move_active_streams("sink-inputs", "move-sink-input", node_name)
            return True, ""

        source_changed = snap.default_source != node_name
        if source_changed:
            ok, err = self._run_ok(["set-default-source", node_name])
            if not ok:
                return False, err

        if port_name:
            ok, err = self._run_ok(["set-source-port", node_name, port_name])
            if not ok:
                return False, err

        if move_streams and source_changed:
            self._move_active_streams("source-outputs", "move-source-output", node_name)
        return True, ""

    def _move_active_streams(self, list_cmd: str, move_cmd: str, target_node: str) -> None:
        try:
            streams = self._run_json(["list", list_cmd])
        except RuntimeError:
            return
        if not isinstance(streams, list):
            return
        for item in streams:
            if not isinstance(item, dict):
                continue
            idx = item.get("index")
            if idx is not None:
                self._run_ok([move_cmd, str(idx), target_node])

    def set_mute(self, kind: str, node_name: str, muted: bool) -> tuple[bool, str]:
        """Set mute state on a sink or source."""
        cmd = "set-sink-mute" if kind == "sink" else "set-source-mute"
        return self._run_ok([cmd, node_name, "1" if muted else "0"])

    def set_volume_percent(self, kind: str, node_name: str, percent: int) -> tuple[bool, str]:
        """Set volume percentage (clamped 0..150) on a sink or source."""
        clamped = max(0, min(150, int(percent)))
        cmd = "set-sink-volume" if kind == "sink" else "set-source-volume"
        return self._run_ok([cmd, node_name, f"{clamped}%"])
