# COLI Linux

> A custom Arch Linux live system built with `archiso`.

<p align="center">
  <a href="https://github.com/dmit-code/coli-linux/graphs/commit-activity"><img alt="Monthly commit activity" src="https://img.shields.io/github/commit-activity/m/dmit-code/coli-linux?style=for-the-badge&color=1F6FEB&label=commits%20per%20month"></a>
  <a href="https://github.com/dmit-code/coli-linux/commits/main"><img alt="Latest commit" src="https://img.shields.io/github/last-commit/dmit-code/coli-linux?style=for-the-badge&color=111827"></a>
</p>

<p align="center">
  <img src="assets/coli-linux-first-release.png" alt="COLI Linux — first release" width="100%">
</p>

## Overview

COLI Linux is an Arch-based live ISO customized with the GNOME desktop, COLI branding, and a graphical GTK 4 installer.

## Build

Build on Arch Linux, either in a virtual machine or on an installed system.

```bash
bash build.sh deps
bash build.sh check
bash build.sh
```

Run the build script as a regular user; it requests `sudo` only where needed. The generated ISO is written to `build/arch-out/coli-linux-*.iso`.

Each ISO has a matching `.iso.sha256` file. Verify it from the output directory with `sha256sum -c ./*.iso.sha256`.

Pull requests run shell and installer checks. Pushes to main and manual runs build seven-day ISO artifacts. A version tag such as `v1.0.0` builds and publishes a GitHub Release. See [the build and VM checklist](docs/INSTALL.md).

## Installer

**COLI Installer** runs in the live GNOME session. Its eight Russian-language GTK 4 screens take you from desktop and boot theme previews through partitioning, account creation and installation progress. Choose “Попробовать COLI” to explore the live desktop. Reopen the wizard from GNOME Favorites.

**Use an empty, disposable virtual disk for testing.** The graphical installer requires x86-64 UEFI, internet access and an unpartitioned internal drive of at least 32 GiB. It creates a new GPT, a 1 GiB EFI partition and an ext4 root. A separate ext4 home is available on drives of at least 48 GiB. No dual boot, disk encryption or partition resizing in this mode.

Verify the disk, type its full device path, check the confirmation box and click Install. Formatting destroys existing data. The installer uses pacstrap, configures GNOME, GRUB, PipeWire and NetworkManager, then applies the selected COLI branding. The text fallback remains available separately with `bash /usr/local/lib/coli/coli-installer.sh`.

### Live wizard preview

GTK integration tests capture the following screens on a virtual display with a mock disk and simulated progress.

| Welcome | Desktop |
| --- | --- |
| ![Welcome](assets/welcome/01-welcome.png) | ![Wallpaper and accent](assets/welcome/02-style.png) |
| **Boot theme** | **System settings** |
| ![Boot](assets/welcome/grub.png) | ![Applications and timezone](assets/welcome/03-system.png) |
| **Disk layout** | **Administrator** |
| ![Disk](assets/welcome/disk.png) | ![Account](assets/welcome/account.png) |
| **Review** | **Progress** |
| ![Confirmation](assets/welcome/04-review.png) | ![Progress](assets/welcome/progress.png) |

## Boot and branding

- GRUB boots the ISO in UEFI mode; Syslinux is retained for legacy BIOS.
- The UEFI live image and graphical installer default to **Orbit**. In COLI Installer, choose **Загрузка** to select the installed GRUB theme. The text launcher defaults to Midnight.
- [Install Orbit on an existing COLI system](docs/ORBIT.md).
- The images below are real GRUB screens from a diskless QEMU test with sample entries. Installed entries follow the system configuration. The normal timeout is ten seconds.
- GNOME defaults are configured through `dconf`.

| Midnight | Orbit · default | Vector |
| --- | --- | --- |
| ![Midnight](arch/overlay/airootfs/usr/share/coli/grub-preview/midnight.jpg) | ![Orbit](arch/overlay/airootfs/usr/share/coli/grub-preview/orbit.jpg) | ![Vector](arch/overlay/airootfs/usr/share/coli/grub-preview/vector.jpg) |

## Project structure

- `arch/overlay/packages.add` — additional packages for the live system.
- `arch/overlay/airootfs/` — live-system files and settings.
- `arch/scripts/make_archinstall_defaults.py` — generates guided installer defaults and packages available branding assets.
- `arch/overlay/dconf/coli.d/00-coli` — default GNOME settings.
- `docs/INSTALL.md` — installation notes.

## Commit activity

The badges above show this repository's monthly commit activity and most recent commit. For the full history, see [Commits](https://github.com/dmit-code/coli-linux/commits/main) and [Commit activity](https://github.com/dmit-code/coli-linux/graphs/commit-activity).

## License

Original COLI scripts, configuration, and documentation in this repository are licensed under **GNU GPL-3.0-or-later**; see [`LICENSE`](LICENSE). Third-party software, packages, and assets retain their respective upstream licenses and are not relicensed by this notice. Check their notices before redistribution.

## Security

Please report security issues privately; see [`SECURITY.md`](SECURITY.md). Do not post vulnerability details in a public issue.
