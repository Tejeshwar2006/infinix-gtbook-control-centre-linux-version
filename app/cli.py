"""``gtctl`` command-line interface.

This is a thin argparse front-end over the same ``app.hardware`` /
``app.services`` modules the TUI uses — there is exactly one
implementation of EC/WMBA/USB/serial access in this codebase now, shared
by both entry points, instead of the CLI and TUI each having their own
copy (which is what the original two-file project did, and a real source
of bugs whenever one copy got a fix and the other didn't).
"""
from __future__ import annotations

import argparse
import sys
import time

from app.hardware import ec as ec_mod
from app.hardware import facade
from app.hardware.capabilities import HardwareError, detect, force_simulated_mode
from app.hardware.hid_keyboard import BYDKeyboard
from app.hardware.wmba import mode_label, wmi_query
from app.logging_setup import setup_logging


def _print_caps() -> None:
    caps = detect()
    print("Capabilities:")
    for field in (
        "ec_debugfs", "acpi_call", "usb_device", "hidraw", "serial_backstrip",
        "lm_sensors", "upower", "power_profiles_daemon", "brightnessctl", "supergfxctl",
    ):
        print(f"  {field:22s} {'yes' if getattr(caps, field) else 'no'}")


def cmd_status(_args: argparse.Namespace) -> int:
    caps = detect()
    if not caps.ec_debugfs:
        print("EC debugfs not available; showing simulated values.", file=sys.stderr)
    try:
        status = ec_mod.get_status()
    except HardwareError:
        data = facade.read_telemetry()
        print(f"(simulated) CPU={data['cpu_temp']}C GPU={data['gpu_temp']}C PWM={data['pwm']}")
        return 0
    for name, value in status.items():
        desc = next((d for off, (n, d) in ec_mod.EC_MAP.items() if n == name), "")
        print(f"{name:6s} = 0x{value:04X} ({value:>5d})   {desc}")
    return 0


def cmd_temps(_args: argparse.Namespace) -> int:
    data = facade.read_telemetry()
    tag = " (simulated)" if data["simulated"] else ""
    print(f"CPU: {data['cpu_temp']}C   GPU: {data['gpu_temp']}C   PCH: {data['pch_temp']}C{tag}")
    return 0


def cmd_monitor(args: argparse.Namespace) -> int:
    try:
        while True:
            data = facade.read_telemetry()
            tag = " [SIM]" if data["simulated"] else ""
            print(
                f"\rCPU {data['cpu_temp']:3d}C  GPU {data['gpu_temp']:3d}C  "
                f"PWM {data['pwm']:3d}{tag}   ",
                end="", flush=True,
            )
            time.sleep(args.interval)
    except KeyboardInterrupt:
        print()
    return 0


def cmd_mode(args: argparse.Namespace) -> int:
    result = facade.set_mode(args.mode)
    tag = " (simulated)" if result["simulated"] else ""
    print(f"mode: {mode_label(result['before'])} -> {mode_label(result['after'])}{tag}")
    return 0


def cmd_fan(args: argparse.Namespace) -> int:
    if args.action == "full":
        result = facade.set_full_fan(True)
    elif args.action == "off":
        result = facade.set_full_fan(False)
    else:
        result = facade.set_mode(args.action)
    tag = " (simulated)" if result["simulated"] else ""
    print(f"fan: {result.get('before')} -> {result.get('after')}{tag}")
    return 0


def cmd_fan_speed(args: argparse.Namespace) -> int:
    gpu = args.gpu_pct if args.gpu_pct is not None else args.cpu_pct
    result = facade.set_custom_fan(args.cpu_pct, gpu)
    tag = " (simulated)" if result["simulated"] else ""
    print(f"fan-speed: CPU={result['cpu_pct']}% GPU={result['gpu_pct']}%{tag}")
    return 0


def cmd_usb_fan(args: argparse.Namespace) -> int:
    from app.hardware.usb_rgb import send_usb_fan

    try:
        n = send_usb_fan(args.mode)
        print(f"sent {n} bytes")
    except HardwareError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    return 0


def cmd_wmi(args: argparse.Namespace) -> int:
    try:
        value = wmi_query(args.bu01)
        print(f"WMI query(0x{args.bu01:02X}) = 0x{value:X} ({value})")
    except HardwareError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    return 0


def cmd_ec_dump(args: argparse.Namespace) -> int:
    data = facade.ec_dump(args.length)
    if data is None:
        print("EC debugfs not available.", file=sys.stderr)
        return 1
    for offset in range(0, len(data), 16):
        chunk = data[offset : offset + 16]
        hex_part = " ".join(f"{b:02x}" for b in chunk)
        print(f"{offset:03x}: {hex_part}")
    return 0


def cmd_hid_probe(_args: argparse.Namespace) -> int:
    caps = detect()
    if not caps.hidraw:
        print("hidraw vendor interface not found.", file=sys.stderr)
        return 1
    result = BYDKeyboard().probe()
    print(f"probe response: {result}")
    return 0


def cmd_caps(_args: argparse.Namespace) -> int:
    _print_caps()
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="gtctl", description="Infinix GT Book GL613 hardware control")
    parser.add_argument("--debug", action="store_true", help="verbose logging")
    parser.add_argument("--simulate", action="store_true", help="force the simulated hardware backend")
    sub = parser.add_subparsers(dest="command", required=True)

    sub.add_parser("status", help="read all EC registers").set_defaults(func=cmd_status)
    sub.add_parser("temps", help="CPU + GPU temperature").set_defaults(func=cmd_temps)

    p = sub.add_parser("monitor", help="live temperature monitor")
    p.add_argument("--interval", type=float, default=1.0)
    p.set_defaults(func=cmd_monitor)

    p = sub.add_parser("mode", help="system mode: quiet | balanced | gaming")
    p.add_argument("mode", choices=["quiet", "balanced", "gaming"])
    p.set_defaults(func=cmd_mode)

    p = sub.add_parser("fan", help="fan: full | off | <mode>")
    p.add_argument("action", choices=["full", "off", "quiet", "balanced", "gaming"])
    p.set_defaults(func=cmd_fan)

    p = sub.add_parser("fan-speed", help="custom PWM %%: cpu_pct [gpu_pct]")
    p.add_argument("cpu_pct", type=int)
    p.add_argument("gpu_pct", type=int, nargs="?", default=None)
    p.set_defaults(func=cmd_fan_speed)

    p = sub.add_parser("usb-fan", help="send a USB fan packet directly")
    p.add_argument("mode", choices=["quiet", "balanced", "gaming", "full", "off"])
    p.set_defaults(func=cmd_usb_fan)

    p = sub.add_parser("wmi", help="raw WMI query")
    p.add_argument("bu01", type=lambda s: int(s, 0))
    p.set_defaults(func=cmd_wmi)

    p = sub.add_parser("ec-dump", help="full EC RAM hex dump")
    p.add_argument("--length", type=int, default=256)
    p.set_defaults(func=cmd_ec_dump)

    sub.add_parser("hid-probe", help="probe BYD HID interface").set_defaults(func=cmd_hid_probe)
    sub.add_parser("caps", help="show detected hardware capabilities").set_defaults(func=cmd_caps)

    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    setup_logging(args.debug)
    if args.simulate:
        force_simulated_mode(True)
    try:
        return args.func(args)
    except HardwareError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    except KeyboardInterrupt:
        return 130


if __name__ == "__main__":
    sys.exit(main())
