#!/bin/sh
# gtctl - one-time system setup for the Infinix GT Book GL613.
# Run as root: sudo sh setup.sh
#
# This is the original setup-infinix.sh (ec_sys + acpi_call boot
# persistence) plus udev rules so a regular user account can run
# `gtctl`/`gtctl-tui` without sudo after a relogin, which the README
# advertises under "Install (system-wide)" but the original script never
# actually implemented.

set -e

if [ "$(id -u)" -ne 0 ]; then
    echo "Please run as root: sudo sh setup.sh" >&2
    exit 1
fi

GROUP_NAME="${GTCTL_GROUP:-gtctl}"
TARGET_USER="${SUDO_USER:-$(logname 2>/dev/null || echo "")}"

echo "==> [1/5] Loading ec_sys at boot (debugfs EC read access)"
echo "ec_sys" > /etc/modules-load.d/ec_sys.conf
echo "options ec_sys write_support=1" > /etc/modprobe.d/ec_sys.conf
modprobe ec_sys write_support=1 2>/dev/null || echo "    (ec_sys not loaded right now; will load on next boot)"

echo "==> [2/5] Loading acpi_call at boot (WMBA fan/mode control)"
echo "acpi_call" > /etc/modules-load.d/acpi_call.conf
modprobe acpi_call 2>/dev/null || echo "    (acpi_call not loaded right now - install your distro's acpi-call package first)"

echo "==> [3/5] Making /proc/acpi/call world-writable at boot"
cat > /etc/systemd/system/acpi-call-perms.service << 'EOF'
[Unit]
Description=Make /proc/acpi/call world-writable
After=systemd-modules-load.service

[Service]
Type=oneshot
ExecStart=/bin/sh -c 'chmod 666 /proc/acpi/call'
RemainAfterExit=yes

[Install]
WantedBy=sysinit.target
EOF
systemctl enable acpi-call-perms.service >/dev/null 2>&1 || true
systemctl start acpi-call-perms.service >/dev/null 2>&1 || true
chmod 666 /proc/acpi/call 2>/dev/null || true

echo "==> [4/5] Creating '$GROUP_NAME' group and udev rules for USB/hidraw/EC access"
getent group "$GROUP_NAME" >/dev/null 2>&1 || groupadd "$GROUP_NAME"
if [ -n "$TARGET_USER" ]; then
    usermod -aG "$GROUP_NAME" "$TARGET_USER"
    usermod -aG dialout "$TARGET_USER" 2>/dev/null || true   # serial backstrip tty
fi

cat > /etc/udev/rules.d/99-gtctl.rules << EOF
# Infinix GT Book GL613 vendor USB interface (fan notify / keyboard RGB)
SUBSYSTEM=="usb", ATTR{idVendor}=="340e", ATTR{idProduct}=="8002", MODE="0660", GROUP="$GROUP_NAME"
# BYD HID vendor interface (diagnostic probe)
KERNEL=="hidraw*", ATTRS{idVendor}=="340e", ATTRS{idProduct}=="8002", MODE="0660", GROUP="$GROUP_NAME"
# EC debugfs (read-only telemetry) - debugfs itself is root-only by default;
# this rule covers distros that bind-mount it with relaxed permissions.
SUBSYSTEM=="ec_sys", MODE="0660", GROUP="$GROUP_NAME"
EOF
udevadm control --reload-rules 2>/dev/null || true
udevadm trigger 2>/dev/null || true

echo "==> [5/5] Done."
echo
echo "Reboot, or for this session run:"
echo "    sudo modprobe ec_sys write_support=1"
echo "    sudo modprobe acpi_call"
echo "    sudo chmod 666 /proc/acpi/call"
echo
echo "After a relogin, '$TARGET_USER' should be able to run gtctl/gtctl-tui"
echo "without sudo for USB RGB and serial backstrip control. EC debugfs and"
echo "/proc/acpi/call access on most distros still require root or the"
echo "chmod above, since debugfs itself doesn't respect udev group rules."
