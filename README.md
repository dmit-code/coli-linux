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

COLI Linux is an Arch-based live ISO customized with the GNOME desktop, COLI branding, and an interactive Archinstall flow.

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

**COLI Welcome** opens in the live GNOME session. The Russian-language GTK 4 wizard previews wallpapers, accent colors and GRUB themes, sets a hostname and timezone, and offers optional applications. Choose “Попробовать COLI” to explore the live desktop. Reopen the wizard from GNOME Favorites.

The final step embeds the official interactive Archinstall text interface in a VTE terminal. Disk selection, partitioning, users and passwords stay in Archinstall. **Review the target disk carefully before confirming partitioning.** The text-only fallback is `bash /usr/local/lib/coli/coli-installer.sh`.

Defaults include GNOME, GDM, GRUB, PipeWire, and Firefox. The build script generates the Archinstall configuration and bundles available COLI wallpapers, icons, GNOME settings, and GRUB branding for the installed system.

### Live wizard preview

Screens captured by the GTK integration test with the repository's artwork. The test uses a mock terminal command and makes no disk changes.

| Welcome | Desktop |
| --- | --- |
| ![Welcome](assets/welcome/01-welcome.png) | ![Wallpaper and accent](assets/welcome/02-style.png) |
| **System settings** | **Review** |
| ![Applications and timezone](assets/welcome/03-system.png) | ![Review before launching Archinstall](assets/welcome/04-review.png) |

![Theme selection in COLI Welcome](assets/welcome/grub.png)

## Boot and branding

- GRUB boots the ISO in UEFI mode; Syslinux is retained for legacy BIOS.
- The UEFI live image uses **Midnight**. In COLI Welcome, choose **Загрузка** to select the installed GRUB theme. The text launcher defaults to Midnight.
- The images below are real GRUB screens from a diskless QEMU test with sample entries. Installed entries follow the system configuration. The normal timeout is ten seconds.
- GNOME defaults are configured through `dconf`.

| Midnight · default | Orbit | Vector |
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
