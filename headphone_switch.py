#!/usr/bin/env python3
"""Headphone Switch - System tray app and CLI for switching audio outputs/inputs."""

from __future__ import annotations

import argparse
import json
import signal
import socket
import sys

from PyQt6 import QtCore, QtWidgets, sip

from headphone_switch_pkg import APP_ID, APP_NAME, __version__
from headphone_switch_pkg.audio import (
    AudioBackend,
    AudioSnapshot,
    infer_icon_type,
    match_endpoint,
    resolve_display_name,
    resolve_toggle_target,
    smart_initialize_config,
)
from headphone_switch_pkg.config import AppConfig, load_config, save_config
from headphone_switch_pkg.icons import get_app_icon, get_osd_icon_name
from headphone_switch_pkg.ipc import send_ipc_command
from headphone_switch_pkg.osd import show_kde_osd
from headphone_switch_pkg.ui.tray_app import HeadphoneSwitchTrayApp


def _run_direct_toggle(backend: AudioBackend, config: AppConfig) -> int:
    snapshot = backend.get_snapshot()
    if smart_initialize_config(config, snapshot):
        save_config(config)

    target_id = resolve_toggle_target(config, snapshot)
    if not target_id:
        print("Error: No audio outputs available to toggle.", file=sys.stderr)
        return 1

    ok, err = backend.switch_endpoint(target_id, move_streams=config.move_active_streams, snapshot=snapshot)
    if not ok:
        print(f"Error: {err}", file=sys.stderr)
        return 1

    updated = backend.get_snapshot()
    ep = updated.find(target_id)
    if ep is not None:
        label = resolve_display_name(config, ep)
        if config.show_osd:
            icon_type = infer_icon_type(ep, config.get_alias(ep.endpoint_id))
            show_kde_osd(get_osd_icon_name(icon_type, ep.muted), label)
        print(f"Switched to: {label}")
    return 0


def _run_direct_switch(backend: AudioBackend, config: AppConfig, query: str) -> int:
    snapshot = backend.get_snapshot()
    if smart_initialize_config(config, snapshot):
        save_config(config)
    ep = match_endpoint(config, snapshot, query)
    if ep is None:
        print(f"Error: Unknown audio endpoint {query!r}", file=sys.stderr)
        return 1
    ok, err = backend.switch_endpoint(ep.endpoint_id, move_streams=config.move_active_streams, snapshot=snapshot)
    if not ok:
        print(f"Error: {err}", file=sys.stderr)
        return 1
    label = resolve_display_name(config, ep)
    if config.show_osd:
        icon_type = infer_icon_type(ep, config.get_alias(ep.endpoint_id))
        show_kde_osd(get_osd_icon_name(icon_type, ep.muted), label)
    print(f"Switched to: {label}")
    return 0


def _print_list(config: AppConfig, snapshot: AudioSnapshot, as_json: bool) -> int:
    if as_json:
        payload = {
            "outputs": [
                {
                    "id": ep.endpoint_id,
                    "display_name": resolve_display_name(config, ep),
                    "system_name": ep.system_name,
                    "device": ep.device_label,
                    "active": ep.active,
                    "available": ep.available,
                    "volume_percent": ep.volume_percent,
                    "muted": ep.muted,
                }
                for ep in snapshot.outputs
            ],
            "inputs": [
                {
                    "id": ep.endpoint_id,
                    "display_name": resolve_display_name(config, ep),
                    "system_name": ep.system_name,
                    "device": ep.device_label,
                    "active": ep.active,
                    "available": ep.available,
                    "volume_percent": ep.volume_percent,
                    "muted": ep.muted,
                }
                for ep in snapshot.inputs
            ],
        }
        print(json.dumps(payload, indent=2))
        return 0

    print("Outputs:")
    for ep in snapshot.outputs:
        mark = "*" if ep.active else " "
        avail = "available" if ep.available else "unplugged"
        print(f"  [{mark}] {resolve_display_name(config, ep)} (system: {ep.system_name}, {avail}) -> {ep.endpoint_id}")

    print("Inputs:")
    for ep in snapshot.inputs:
        mark = "*" if ep.active else " "
        avail = "available" if ep.available else "unplugged"
        print(f"  [{mark}] {resolve_display_name(config, ep)} (system: {ep.system_name}, {avail}) -> {ep.endpoint_id}")
    return 0


def build_arg_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog=APP_ID, description=f"{APP_NAME} - System tray audio switcher")
    parser.add_argument("--version", action="version", version=f"{APP_NAME} {__version__}")
    parser.add_argument("--toggle", action="store_true", help="Toggle between primary Slot A and Slot B outputs")
    parser.add_argument("--switch", metavar="TARGET", help="Switch to output/input by custom name, system name, or ID")
    parser.add_argument("--list", action="store_true", help="List detected audio outputs and input sources")
    parser.add_argument("--status", action="store_true", help="Show currently active output and input")
    parser.add_argument("--json", action="store_true", help="Output --list or --status as JSON")
    parser.add_argument("--settings", action="store_true", help="Open the settings window")
    parser.add_argument("--icons", action="store_true", help="Open the tray icon picker in Settings")
    parser.add_argument("--quit", action="store_true", help="Quit any running Headphone Switch tray instance")
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_arg_parser()
    args = parser.parse_args(argv)

    config = load_config()
    backend = AudioBackend()

    if args.list:
        snapshot = backend.get_snapshot()
        smart_initialize_config(config, snapshot)
        return _print_list(config, snapshot, as_json=args.json)

    if args.status:
        snapshot = backend.get_snapshot()
        smart_initialize_config(config, snapshot)
        active_out = snapshot.active_output
        active_in = snapshot.active_input
        if args.json:
            print(
                json.dumps(
                    {
                        "active_output": resolve_display_name(config, active_out) if active_out else None,
                        "active_output_id": active_out.endpoint_id if active_out else None,
                        "active_input": resolve_display_name(config, active_in) if active_in else None,
                        "active_input_id": active_in.endpoint_id if active_in else None,
                    },
                    indent=2,
                )
            )
        else:
            out_name = resolve_display_name(config, active_out) if active_out else "None"
            in_name = resolve_display_name(config, active_in) if active_in else "None"
            print(f"Active Output: {out_name}")
            print(f"Active Input:  {in_name}")
        return 0

    if args.quit:
        reply = send_ipc_command("quit")
        if reply and reply.startswith("ok:"):
            return 0
        print("No running Headphone Switch instance found.")
        return 0

    if args.toggle:
        reply = send_ipc_command("toggle")
        if reply is not None:
            if reply.startswith("ok:"):
                print(f"Switched to: {reply[3:]}")
                return 0
            print(f"Error: {reply[4:]}", file=sys.stderr)
            return 1
        return _run_direct_toggle(backend, config)

    if args.switch:
        reply = send_ipc_command(f"switch:{args.switch}")
        if reply is not None:
            if reply.startswith("ok:"):
                print(f"Switched to: {reply[3:]}")
                return 0
            print(f"Error: {reply[4:]}", file=sys.stderr)
            return 1
        return _run_direct_switch(backend, config, args.switch)

    if send_ipc_command("ping", timeout_ms=250) == "ok:pong":
        send_ipc_command("show-icons" if args.icons else "show-settings")
        return 0

    try:
        import setproctitle  # type: ignore[import-untyped]

        setproctitle.setproctitle(APP_ID)
    except ImportError:
        pass

    app = QtWidgets.QApplication(sys.argv)
    tray_identity = config.tray_sort_name.strip() or APP_NAME
    app.setApplicationName(tray_identity)
    app.setApplicationDisplayName(tray_identity)
    app.setDesktopFileName(APP_ID)
    app.setWindowIcon(get_app_icon())
    app.setQuitOnLastWindowClosed(False)

    tray_app = HeadphoneSwitchTrayApp(
        backend=backend,
        config=config,
        open_settings_on_start=args.settings,
        open_icons_on_start=args.icons,
    )

    sig_r, sig_w = socket.socketpair()
    sig_r.setblocking(False)
    sig_w.setblocking(False)
    notifier = QtCore.QSocketNotifier(sip.voidptr(sig_r.fileno()), QtCore.QSocketNotifier.Type.Read, app)

    def _on_signal_ready() -> None:
        try:
            sig_r.recv(16)
        except OSError:
            pass
        tray_app.shutdown()

    notifier.activated.connect(_on_signal_ready)

    def _handle_sig(_signum: int, _frame: object) -> None:
        try:
            sig_w.send(b"q")
        except OSError:
            pass

    signal.signal(signal.SIGINT, _handle_sig)
    signal.signal(signal.SIGTERM, _handle_sig)

    try:
        return app.exec()
    finally:
        sig_r.close()
        sig_w.close()


if __name__ == "__main__":
    sys.exit(main())
