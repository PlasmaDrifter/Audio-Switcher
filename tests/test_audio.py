"""Tests for audio discovery, universal smart initialization, switching, and renaming."""

from __future__ import annotations

import pytest

from headphone_switch_pkg.audio import (
    AudioBackend,
    infer_icon_type,
    make_endpoint_id,
    match_endpoint,
    parse_endpoint_id,
    resolve_display_name,
    resolve_toggle_target,
    smart_initialize_config,
)
from headphone_switch_pkg.config import AppConfig


def test_endpoint_id_roundtrip() -> None:
    eid_port = make_endpoint_id("sink", "card0", "analog-output-lineout")
    assert eid_port == "sink::card0::analog-output-lineout"
    assert parse_endpoint_id(eid_port) == ("sink", "card0", "analog-output-lineout")

    eid_plain = make_endpoint_id("sink", "sunshine-stream", None)
    assert eid_plain == "sink::sunshine-stream"
    assert parse_endpoint_id(eid_plain) == ("sink", "sunshine-stream", None)

    with pytest.raises(ValueError):
        parse_endpoint_id("invalid::foo")


def test_snapshot_and_smart_init_uses_neutral_hardware_pairs(fake_runner) -> None:
    backend = AudioBackend(runner=fake_runner)
    snap = backend.get_snapshot()

    assert snap.default_sink == "alsa_output.pci-0000_0b_00.4.analog-stereo"
    assert len(snap.outputs) == 3  # sunshine-stream + lineout + headphones
    # Monitor sources must be excluded from inputs
    assert len(snap.inputs) == 2
    assert all(ep.kind == "source" for ep in snap.inputs)

    assert snap.active_output is not None
    assert snap.active_output.port_name == "analog-output-headphones"
    assert snap.active_output.volume_percent == 30

    cfg = AppConfig()
    changed = smart_initialize_config(cfg, snap)
    assert changed is True
    # Universal neutral defaults: Slot A = headphones port, Slot B = lineout port, without forced swapped aliases
    assert cfg.slot_a_id == "sink::alsa_output.pci-0000_0b_00.4.analog-stereo::analog-output-headphones"
    assert cfg.slot_b_id == "sink::alsa_output.pci-0000_0b_00.4.analog-stereo::analog-output-lineout"
    assert cfg.aliases == {}

    hp_ep = snap.find(cfg.slot_a_id)
    lineout_ep = snap.find(cfg.slot_b_id)
    assert hp_ep is not None and lineout_ep is not None
    assert resolve_display_name(cfg, hp_ep) == "Headphones"
    assert resolve_display_name(cfg, lineout_ep) == "Line Out"
    assert infer_icon_type(hp_ep, cfg.get_alias(hp_ep.endpoint_id)) == "headphones"
    assert infer_icon_type(lineout_ep, cfg.get_alias(lineout_ep.endpoint_id)) == "speakers"

    # Re-running smart init does not overwrite user settings
    assert smart_initialize_config(cfg, snap) is False


def test_toggle_and_switch_same_sink_vs_cross_sink(fake_runner) -> None:
    backend = AudioBackend(runner=fake_runner)
    snap = backend.get_snapshot()
    cfg = AppConfig()
    smart_initialize_config(cfg, snap)

    # Currently on analog-output-headphones (slot_a); next toggle targets analog-output-lineout (slot_b)
    next_id = resolve_toggle_target(cfg, snap)
    assert next_id == cfg.slot_b_id

    ok, err = backend.switch_endpoint(next_id, move_streams=True, snapshot=snap)
    assert ok is True
    assert err == ""
    assert fake_runner.active_ports["alsa_output.pci-0000_0b_00.4.analog-stereo"] == "analog-output-lineout"
    # Same sink port switch should NOT unnecessarily move sink-inputs
    assert not any("move-sink-input" in cmd for cmd in fake_runner.commands)

    # Refresh and toggle back to slot_a
    snap2 = backend.get_snapshot()
    assert snap2.active_output is not None
    assert snap2.active_output.endpoint_id == cfg.slot_b_id
    assert resolve_toggle_target(cfg, snap2) == cfg.slot_a_id

    # Cross-sink switch to virtual sink should set default sink and move active streams
    ok2, err2 = backend.switch_endpoint("sink::sunshine-stream", move_streams=True, snapshot=snap2)
    assert ok2 is True
    assert err2 == ""
    assert fake_runner.default_sink == "sunshine-stream"
    move_cmds = [cmd for cmd in fake_runner.commands if len(cmd) > 1 and cmd[1] == "move-sink-input"]
    assert len(move_cmds) == 2


def test_match_endpoint_supports_custom_and_system_names(fake_runner) -> None:
    backend = AudioBackend(runner=fake_runner)
    snap = backend.get_snapshot()
    cfg = AppConfig()
    smart_initialize_config(cfg, snap)

    # User renames Line Out -> Studio Headphones and Headphones -> Desk Speakers
    cfg.set_custom_name("sink::alsa_output.pci-0000_0b_00.4.analog-stereo::analog-output-lineout", "Studio Headphones", "headphones")
    cfg.set_custom_name("sink::alsa_output.pci-0000_0b_00.4.analog-stereo::analog-output-headphones", "Desk Speakers", "speakers")

    ep_hp = match_endpoint(cfg, snap, "studio headphones")
    assert ep_hp is not None
    assert ep_hp.port_name == "analog-output-lineout"

    ep_spk = match_endpoint(cfg, snap, "DESK SPEAKERS")
    assert ep_spk is not None
    assert ep_spk.port_name == "analog-output-headphones"

    # Match input source by custom renamed label
    mic_id = "source::alsa_input.pci-0000_0b_00.4.analog-stereo::analog-input-rear-mic"
    cfg.set_custom_name(mic_id, "Headset Boom Mic", "mic")
    ep_mic = match_endpoint(cfg, snap, "headset boom mic")
    assert ep_mic is not None
    assert ep_mic.endpoint_id == mic_id


def test_smart_init_prefers_hardware_over_virtual_sinks() -> None:
    from headphone_switch_pkg.audio import AudioEndpoint, AudioSnapshot

    snap = AudioSnapshot(
        default_sink="usb_dac",
        default_source="",
        outputs=[
            AudioEndpoint(
                endpoint_id="sink::virtual-null",
                kind="sink",
                node_name="virtual-null",
                node_description="Virtual Stream",
                port_name=None,
                port_description=None,
                port_type="",
                available=True,
                availability_raw="available",
                active=False,
                volume_percent=100,
                muted=False,
                bus_type="virtual",
            ),
            AudioEndpoint(
                endpoint_id="sink::usb_dac",
                kind="sink",
                node_name="usb_dac",
                node_description="USB DAC",
                port_name=None,
                port_description=None,
                port_type="",
                available=True,
                availability_raw="available",
                active=True,
                volume_percent=50,
                muted=False,
                bus_type="usb",
            ),
            AudioEndpoint(
                endpoint_id="sink::hdmi_out",
                kind="sink",
                node_name="hdmi_out",
                node_description="Monitor HDMI",
                port_name=None,
                port_description=None,
                port_type="",
                available=True,
                availability_raw="available",
                active=False,
                volume_percent=50,
                muted=False,
                bus_type="pci",
            ),
        ],
        inputs=[],
    )
    cfg = AppConfig()
    assert smart_initialize_config(cfg, snap) is True
    assert cfg.slot_a_id == "sink::usb_dac"
    assert cfg.slot_b_id == "sink::hdmi_out"


def test_missing_pactl_returns_clear_error(monkeypatch) -> None:
    monkeypatch.setattr("shutil.which", lambda _name: None)
    backend = AudioBackend()
    with pytest.raises(RuntimeError, match="requires 'pactl'"):
        backend.get_snapshot()
    ok, msg = backend.switch_endpoint("sink::dummy")
    assert ok is False
    assert "requires 'pactl'" in msg
