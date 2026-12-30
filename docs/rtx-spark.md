# RTX Spark laptops

This fork installs t3os on an NVIDIA RTX Spark laptop, and adds Hermes and Tern. The rest of the
docs apply too.

The stick is Canonical's [Ubuntu image for RTX Spark](https://ubuntu.com/docs/nvidia-workstation/how-to/rtx-spark/)
with t3os on top. Its kernel, NVIDIA driver and their updates stay Canonical's. **It erases the
laptop, Windows included.**

## Before the install

Do these in Windows. They are hard to do later.

1. Update the firmware. On an ASUS ProArt P14 (H7407BA), it must be version 302 or newer.
2. Turn off device encryption and Secure Boot.

## Make the stick

Put `T3OS_PLATFORM=rtx-spark` in `build.env`, next to the settings of
[setup-by-hand.md](setup-by-hand.md). These laptops have no Ethernet port, so set `WIFI_SSID` and
`WIFI_PASS_FILE` too, or use a USB adapter. `WIFI_NETWORKS_FILE` adds
[more networks](../stick/README.md#settings). Then run `stick/build.sh` and `stick/flash.sh`.

Start the laptop from the stick (ASUS: press Esc at power-on), and pick ERASE.

## After the install

```sh
stick/desktop.sh <host>              # the screens and the desktop tools, as on every t3os PC
ssh -t <host> hermes setup           # log Hermes in
tern remote setup <host>             # on a computer that has Tern: installs Tern on the laptop
```

Give programs the memory that the firmware keeps for displays. This is NVIDIA's script, and it
needs a restart:

```sh
git clone https://github.com/NVIDIA/nvidia-linux-utils.git
cd nvidia-linux-utils/nvidia-display-carveout
sudo ./nvidia-display-carveout.sh --set-display-carveout 4096
```

On BIOS 303 of the ASUS P14 the script stops with `DISP_FRM_POLICY is absent or invalid`, because
this firmware does not report the sizes that it allows. Omarchy's
[omarchy-apply-n1x-gpu-memory](https://github.com/omacom/omarchy/blob/quattro/bin/omarchy-apply-n1x-gpu-memory)
shows how to write the same setting directly. That worked on a P14 with 64 GB: Linux went from 31 to
57 GB. Save the old value first. The setting is in the firmware, so it stays after a reinstall.

The NVIDIA image is a desktop, and t3os leaves its login screen off. `sudo systemctl start gdm`
opens it.
