# Unitary Magic Vault

**Unitary Magic Vault v1.2.0** is a local Linux desktop and command-line application by **PhonkAlphabet**. It creates `.uax` vaults that can yield the preserved original or a generated decoy when opened with the corresponding credential.

<p align="center"><img src="assets/preview.png" width="760" alt="Unitary Magic Vault promotional artwork supplied via Filebin"></p>

**Local-first file vault for Linux** · Python 3.10+ · GTK4 · AGPL-3.0-or-later

[![License: AGPL-3.0-or-later](https://img.shields.io/badge/license-AGPL--3.0--or--later-22c7d6.svg)](LICENSE)
![Platform: Linux](https://img.shields.io/badge/platform-Linux-17242b.svg)
![Interface: GTK4](https://img.shields.io/badge/interface-GTK4-17242b.svg)

[Overview](#overview) · [Features](#features) · [Screenshots](#screenshots) · [Downloads](#downloads) · [Install](#install) · [Use](#use) · [Security](#security-notes) · [License](#license)

## Overview

Unitary Magic Vault creates a `.uax` container with separate credentials for the preserved original and a generated decoy output. It includes a GTK4 desktop interface and command-line tools. The supplied application source has no cloud-upload feature.

## Features

- Authenticated encryption and encrypted file metadata.
- Separate original and decoy slots, with automatically generated credentials in the GUI workflow.
- Generated random-looking decoy output written as a stream, with a 512 MiB safety ceiling.
- Compression, zero-run handling, integrity checks, and a bijective `1–9, X` index encoding.
- Linux desktop integration plus CLI commands for sealing, opening, key generation, and strength classification.

## Screenshots

The screenshots below are supplied by the project owner. The “Vault sealed” image has both credential fields redacted before publication.

<p align="center">
  <img src="assets/screenshots/converter-screen.jpg" width="29%" alt="Unitary Magic Vault convert screen">
  <img src="assets/screenshots/vault-sealed-redacted.jpg" width="29%" alt="Vault sealed dialog with credentials redacted">
  <img src="assets/screenshots/brand-poster.jpg" width="29%" alt="Unitary Magic Vault poster by PhonkAlphabet">
</p>

## Downloads

The project-owner-supplied binaries are available from the [GitHub Release](https://github.com/masterfrequency/unitary-magic-vault/releases/tag/downloads-2026-12-06):

- [Windows x64 executable](https://github.com/masterfrequency/unitary-magic-vault/releases/download/downloads-2026-12-06/UnitaryMagicVault.exe)
- [Android APK](https://github.com/masterfrequency/unitary-magic-vault/releases/download/downloads-2026-12-06/UnitaryMagicVault-v1.apk)
- [Debian package, version 1.2.0](https://github.com/masterfrequency/unitary-magic-vault/releases/download/downloads-2026-12-06/unitary-magic-vault_1.2.0_all.deb)
- [SHA-256 checksums](https://github.com/masterfrequency/unitary-magic-vault/releases/download/downloads-2026-12-06/SHA256SUMS.txt)

These are supplied prebuilt artifacts, not builds produced from this repository commit. The EXE and APK were not executed, and the binaries have not been independently security-audited. Verify the checksums and use them only if you trust their source.

## Install

On Debian or Ubuntu, install the system GUI dependencies:

```sh
sudo apt update
sudo apt install python3 python3-gi gir1.2-gtk-4.0 python3-cryptography
```

The source documents `cryptography>=44`; if your distribution package is older, install the requirement in an environment compatible with your GTK/PyGObject bindings. Start the graphical interface from the repository root:

```sh
python3 unitary_magic_vault_v1_2.py gui
```

## Use

Generate a credential pair and create a `.uax` vault:

```sh
python3 unitary_magic_vault_v1_2.py seal document.pdf document.uax --auto-keygen
```

The program prints both credentials. Save them securely and label which opens the original. To open the vault, run:

```sh
python3 unitary_magic_vault_v1_2.py unseal document.uax restored-file
```

Enter either credential when prompted. The original credential restores the original file; the decoy credential produces the generated decoy output. Additional commands include `keygen`, `strength`, and `selftest`. Use `--help` for command options.

## Security notes

The source uses authenticated encryption and password-based key derivation. The custom vault format and application have **not** been independently security-audited. A decoy output does not guarantee plausible deniability against forensic analysis or coercion, and no encryption can be promised to be unbreakable.

Keep the original credential safe. Verify that restoration works before deleting the source file or its backup. Do not use the application for high-risk data without an expert security review.

## Repository contents

The source tree contains the Python application, Linux desktop metadata, artwork, screenshots, dependency note, and declared license. Prebuilt `.deb`, `.exe`, and `.apk` downloads are attached to the GitHub Release rather than committed to the source tree.

## Credits

Created by **PhonkAlphabet**. The landscape promotional artwork at the top came from the supplied Filebin share. The app screenshots and portrait poster were supplied by the project owner; the screenshot that displayed credentials is published only as a redacted copy.

## License

This project is declared under the **GNU Affero General Public License, version 3 or (at your option) any later version**. See [LICENSE](LICENSE).
