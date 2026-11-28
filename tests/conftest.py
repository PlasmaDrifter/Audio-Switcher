"""Shared fixtures and mock pactl JSON payloads for Headphone Switch tests."""

from __future__ import annotations

import json
import subprocess
from typing import Any

import pytest


class FakePactlRunner:
    """Deterministic fake pactl command runner simulating an ALC897 dual-jack setup + Sunshine sink."""

    def __init__(self) -> None:
        self.default_sink = "alsa_output.pci-0000_0b_00.4.analog-stereo"
        self.default_source = "alsa_input.pci-0000_0b_00.4.analog-stereo"
        self.active_ports: dict[str, str] = {
            "alsa_output.pci-0000_0b_00.4.analog-stereo": "analog-output-headphones",
            "alsa_input.pci-0000_0b_00.4.analog-stereo": "analog-input-rear-mic",
        }
        self.muted: dict[str, bool] = {
            "alsa_output.pci-0000_0b_00.4.analog-stereo": False,
            "sunshine-stream": False,
            "alsa_input.pci-0000_0b_00.4.analog-stereo": False,
        }
        self.sink_inputs: list[dict[str, Any]] = [
            {"index": 101, "sink": 6626, "properties": {"application.name": "Firefox"}},
            {"index": 102, "sink": 6626, "properties": {"application.name": "Zen"}},
        ]
        self.bluetooth_sinks: list[dict[str, Any]] = []
        self.commands: list[list[str]] = []

    def add_bluetooth_earbuds(
        self,
        node_name: str = "bluez_output.58_FC_C6_9C_8A_2F.1",
        description: str = "TOZO-A2",
    ) -> None:
        self.muted.setdefault(node_name, False)
        self.active_ports[node_name] = "headset-output"
        self.bluetooth_sinks = [
            sink for sink in self.bluetooth_sinks if sink.get("name") != node_name
        ]
        self.bluetooth_sinks.append(
            {
                "name": node_name,
                "description": description,
                "active_port": self.active_ports[node_name],
                "mute": self.muted[node_name],
                "volume": {"front-left": {"value_percent": "76%"}, "front-right": {"value_percent": "76%"}},
                "properties": {"device.api": "bluez5", "device.bus": "bluetooth"},
                "ports": [
                    {
                        "name": "headset-output",
                        "description": "Headphones",
                        "type": "Headset",
                        "availability": "available",
                    }
                ],
            }
        )

    def remove_bluetooth_earbuds(self, node_name: str = "bluez_output.58_FC_C6_9C_8A_2F.1") -> None:
        self.bluetooth_sinks = [sink for sink in self.bluetooth_sinks if sink.get("name") != node_name]
        if self.default_sink == node_name:
            self.default_sink = "alsa_output.pci-0000_0b_00.4.analog-stereo"

    def __call__(self, cmd: list[str]) -> subprocess.CompletedProcess[str]:
        self.commands.append(cmd)
        args = cmd[1:]
        if args[:2] == ["--format=json", "info"]:
            return self._ok(
                json.dumps(
                    {
                        "default_sink_name": self.default_sink,
                        "default_source_name": self.default_source,
                    }
                )
            )
        if args[:3] == ["--format=json", "list", "sinks"]:
            return self._ok(json.dumps(self._sinks_payload()))
        if args[:3] == ["--format=json", "list", "sources"]:
            return self._ok(json.dumps(self._sources_payload()))
        if args[:3] == ["--format=json", "list", "sink-inputs"]:
            return self._ok(json.dumps(self.sink_inputs))
        if args[:3] == ["--format=json", "list", "source-outputs"]:
            return self._ok("[]")

        if args[0] == "set-default-sink" and len(args) == 2:
            self.default_sink = args[1]
            return self._ok("")
        if args[0] == "set-sink-port" and len(args) == 3:
            self.active_ports[args[1]] = args[2]
            return self._ok("")
        if args[0] == "set-default-source" and len(args) == 2:
            self.default_source = args[1]
            return self._ok("")
        if args[0] == "set-source-port" and len(args) == 3:
            self.active_ports[args[1]] = args[2]
            return self._ok("")
        if args[0] == "set-sink-mute" and len(args) == 3:
            self.muted[args[1]] = args[2] == "1"
            return self._ok("")
        if args[0] == "move-sink-input" and len(args) == 3:
            return self._ok("")
        if args[0] == "set-sink-volume" and len(args) == 3:
            return self._ok("")

        return subprocess.CompletedProcess(cmd, 1, stdout="", stderr=f"Unsupported fake command: {cmd}")

    @staticmethod
    def _ok(stdout: str) -> subprocess.CompletedProcess[str]:
        return subprocess.CompletedProcess(["pactl"], 0, stdout=stdout, stderr="")

    def _sinks_payload(self) -> list[dict[str, Any]]:
        return [
            {
                "name": "sunshine-stream",
                "description": "Sunshine Stream",
                "active_port": None,
                "mute": self.muted["sunshine-stream"],
                "volume": {"front-left": {"value_percent": "82%"}, "front-right": {"value_percent": "82%"}},
                "ports": [],
                "properties": {"factory.name": "support.null-audio-sink"},
            },
            {
                "name": "alsa_output.pci-0000_0b_00.4.analog-stereo",
                "description": "Starship/Matisse HD Audio Controller Analog Stereo",
                "active_port": self.active_ports["alsa_output.pci-0000_0b_00.4.analog-stereo"],
                "mute": self.muted["alsa_output.pci-0000_0b_00.4.analog-stereo"],
                "volume": {"front-left": {"value_percent": "30%"}, "front-right": {"value_percent": "30%"}},
                "properties": {"device.bus": "pci"},
                "ports": [
                    {
                        "name": "analog-output-lineout",
                        "description": "Line Out",
                        "type": "Line",
                        "availability": "available",
                    },
                    {
                        "name": "analog-output-headphones",
                        "description": "Headphones",
                        "type": "Headphones",
                        "availability": "available",
                    },
                ],
            },
            *[
                {
                    **sink,
                    "active_port": self.active_ports.get(str(sink["name"]), sink.get("active_port")),
                    "mute": self.muted.get(str(sink["name"]), False),
                }
                for sink in self.bluetooth_sinks
            ],
        ]

    def _sources_payload(self) -> list[dict[str, Any]]:
        return [
            {
                "name": "alsa_output.pci-0000_0b_00.4.analog-stereo.monitor",
                "description": "Monitor of Starship/Matisse",
                "monitor_source": "alsa_output.pci-0000_0b_00.4.analog-stereo",
                "active_port": "analog-output-headphones",
                "mute": False,
                "volume": {"front-left": {"value_percent": "100%"}},
                "ports": [],
                "properties": {},
            },
            {
                "name": "alsa_input.pci-0000_0b_00.4.analog-stereo",
                "description": "Starship/Matisse HD Audio Controller Analog Stereo",
                "monitor_source": "",
                "active_port": self.active_ports["alsa_input.pci-0000_0b_00.4.analog-stereo"],
                "mute": self.muted["alsa_input.pci-0000_0b_00.4.analog-stereo"],
                "volume": {"front-left": {"value_percent": "100%"}, "front-right": {"value_percent": "100%"}},
                "properties": {"device.bus": "pci"},
                "ports": [
                    {
                        "name": "analog-input-front-mic",
                        "description": "Front Microphone",
                        "type": "Mic",
                        "availability": "not available",
                    },
                    {
                        "name": "analog-input-rear-mic",
                        "description": "Rear Microphone",
                        "type": "Mic",
                        "availability": "available",
                    },
                ],
            },
        ]


@pytest.fixture
def fake_runner() -> FakePactlRunner:
    return FakePactlRunner()
