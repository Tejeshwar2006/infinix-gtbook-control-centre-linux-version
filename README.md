# GTCTL - Infinix GT Book Linux Control Center

> **A Linux control center for the Infinix GT Book GL613**


When I switched from **Windows to Arch Linux**, I expected a few driver quirks—but I didn't expect to lose control over my laptop's hardware.

There was **no Linux equivalent** of the Infinix Control Center.

That meant:

* ❌ No fan control
* ❌ No performance modes
* ❌ No RGB keyboard customization
* ❌ No chassis lighting controls

I searched GitHub, forums, Reddit, and Linux communities hoping someone had already solved it.

No luck.

So I decided to build it myself.

What started as a weekend project quickly turned into a deep dive into **embedded systems, ACPI, USB HID communication, and reverse engineering**. I spent countless hours dumping EC memory, decoding undocumented ACPI methods, sniffing USB packets, and mapping hardware registers until I finally understood how the laptop communicated with its hardware.

The result is **GTCTL**—an open-source Linux Control Center that brings back the features missing after leaving Windows.

---

A hardware control center for the Infinix GT Book GL613 on Linux: fan and
performance-mode control, keyboard + backstrip RGB, with a Textual TUI and a
scriptable CLI sharing one codebase.

```
gtctl/
├── gtctl          CLI entry point
├── gtctl-tui      TUI entry point
├── gtctl_tui.py   2-screen TUI (Fans + RGB)
├── setup.sh       one-time system setup (root)
├── app/           the actual package
├── tests/         headless TUI smoke test + pure-logic unit tests
├── legacy/        the original two-file implementation, kept for diffing
└── docs/CHANGELOG.md   what changed in the v2.0.0 rewrite, and why
```

> **No Infinix hardware? No problem.** If `gtctl` can't find the EC
> debugfs interface, the WMBA/ACPI bridge, or the USB RGB device, it
> automatically runs on a simulated backend — every screen stays fully
> interactive, and a small **SIM**/**LIVE** badge tells you which one
> you're looking at.

## Quick start

```bash
# one-time setup (needs root) - kernel modules, ACPI permissions, udev rules
sudo sh setup.sh

# install Python deps
pip install -r requirements.txt
# or: pip install -e .[usb]

# CLI
./gtctl caps                   # what hardware did we actually find?
./gtctl status                 # read all EC registers
./gtctl mode gaming            # quiet | balanced | gaming
./gtctl fan full               # full | off | quiet | balanced | gaming
./gtctl fan-speed 75           # CPU & GPU at 75%
./gtctl fan-speed 80 60        # CPU 80%, GPU 60%
./gtctl monitor                # live temperature monitor

# TUI (interactive)
./gtctl-tui
```

After `setup.sh` and a relogin, `gtctl`/`gtctl-tui` should work without
`sudo` for USB RGB and serial-backstrip control.

## TUI keybindings

| Key | Action | Key | Action |
|---|---|---|---|
| `1` | Fan control | `2` | RGB control |
| `q` | Quit | `escape` | Back |

## Screens

* **Fan control** — live CPU/GPU fan gauges, quiet/balanced/gaming mode
  buttons, a full-speed override, and custom CPU/GPU speed sliders.
* **RGB** — combined keyboard + backstrip control: full RGB/HSV/HEX color
  picker with a live swatch, color presets, keyboard effects
  (static/breathing/wave/spectrum/marquee/neon/raindrop/reactive),
  backstrip modes (always/breath/rythm/jump/round/cover/slice/balance/game),
  brightness, and speed controls.

## Hardware support

| Interface | Used for | Detected via |
|---|---|---|
| `ec_sys` debugfs | Live CPU/GPU/PCH temps, raw EC dump | `/sys/kernel/debug/ec/ec0/io` readable |
| `acpi_call` | Performance mode, fan override/custom speed, backstrip enable bit | `/proc/acpi/call` writable |
| USB vendor interface (`340e:8002`) | Fan-mode notify packets, keyboard RGB | `pyusb` + device present |
| `hidraw` | Diagnostic HID probe only | `/dev/hidraw1` readable/writable |
| Serial (`SerialIoUart1`) | Backstrip RGB packets | tty auto-detected via ACPI firmware-node UID |
| `lm-sensors` | Extra CPU/AMD-GPU temps | `sensors -j` |
| `nvidia-smi` | Discrete NVIDIA GPU usage/temp/VRAM | binary present |
| `upower` | Battery health %, cycle count | binary present |

Every one of these is optional — missing pieces just disable that feature.

## Development

```bash
pip install -e .[dev]
python -m pyflakes app/ tests/
python -m pytest tests/test_units.py -v
```

## License

MIT
