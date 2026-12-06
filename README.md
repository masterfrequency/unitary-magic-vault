# Unitary Magic Vault

**A local-first file vault with downloads for Windows, Android, and Debian/Linux.** Seal a file into one `.uax` vault. Use one credential to restore the original and a separate credential to produce a decoy.

<p align="center">
  <a href="https://github.com/masterfrequency/unitary-magic-vault/releases/download/downloads-2026-12-06/UnitaryMagicVault.exe"><img alt="Download Windows x64 EXE" src="https://img.shields.io/badge/Download-Windows%20x64%20EXE-0078D4?logo=windows&logoColor=white"></a>
  <a href="https://github.com/masterfrequency/unitary-magic-vault/releases/download/downloads-2026-12-06/UnitaryMagicVault-v1.apk"><img alt="Download Android APK" src="https://img.shields.io/badge/Download-Android%20APK-3DDC84?logo=android&logoColor=white"></a>
  <a href="https://github.com/masterfrequency/unitary-magic-vault/releases/download/downloads-2026-12-06/unitary-magic-vault_1.2.0_all.deb"><img alt="Download Debian DEB" src="https://img.shields.io/badge/Download-Debian%20DEB-A81D33?logo=debian&logoColor=white"></a>
</p>

**Direct downloads:** [Windows x64 EXE](https://github.com/masterfrequency/unitary-magic-vault/releases/download/downloads-2026-12-06/UnitaryMagicVault.exe) · [Android APK](https://github.com/masterfrequency/unitary-magic-vault/releases/download/downloads-2026-12-06/UnitaryMagicVault-v1.apk) · [Debian/Ubuntu DEB 1.2.0](https://github.com/masterfrequency/unitary-magic-vault/releases/download/downloads-2026-12-06/unitary-magic-vault_1.2.0_all.deb) · [All downloads and checksums](https://github.com/masterfrequency/unitary-magic-vault/releases/tag/downloads-2026-12-06)

<p align="center"><img src="assets/preview.png" width="760" alt="Unitary Magic Vault artwork supplied via Filebin"></p>

**One vault. Two keys. Two different outcomes.** Created by **PhonkAlphabet**. The public source snapshot contains the Python/GTK4 Linux implementation; the Windows and Android files are supplied prebuilt release artifacts.

[![License: AGPL-3.0-or-later](https://img.shields.io/badge/license-AGPL--3.0--or--later-22c7d6.svg)](LICENSE)
![Downloads: Windows, Android, Linux](https://img.shields.io/badge/downloads-Windows%20%7C%20Android%20%7C%20Linux-17242b.svg)
![Linux source: GTK4](https://img.shields.io/badge/Linux%20source-GTK4-17242b.svg)

[How it compares](#what-uax-adds-beyond-compression) · [Features](#features) · [Screenshots](#screenshots) · [Downloads](#downloads) · [Linux source](#run-the-linux-source) · [Security](#security-and-limitations) · [License](#license)

## What UAX adds beyond compression

The honest comparison is scope, not speed. zlib is a compression library; UAX is a vault format that combines compression with encryption, protected metadata, and credential-dependent outputs.

| Capability | zlib by itself | UAX vault |
|---|---|---|
| Compression | Yes | Pulse Pack and zero-run handling |
| Authenticated encryption | No | ChaCha20-Poly1305 |
| Password-based key derivation | No | Argon2id, with scrypt fallback |
| Encrypted filename and metadata | No | Yes |
| Separate original and decoy credentials | No | Yes |
| Cryptographic tamper authentication | No; checksum is not authentication | Yes, through authenticated encryption |

UAX is not claimed to compress faster or smaller than zlib; results depend on the input. Its difference is that it aims to protect and restore a file, not only compress bytes. The custom format has not had an independent security audit.

## Features

- **Two credentials, two outcomes:** the original key restores the original file; a separate, intentionally easier decoy key opens generated decoy content.
- **Authenticated encryption:** ChaCha20-Poly1305 protects vault slots and detects modified ciphertext or a wrong key.
- **Password-based key derivation:** Argon2id is used when available, with scrypt as a fallback.
- **Protected metadata:** the original filename, extension, and size are stored inside the encrypted payload.
- **Compression and encoding:** Pulse Pack, zero-run handling, and bijective `1–9, X` indexing are part of the UAX format.
- **Bounded decoy generation:** random-looking decoy output is streamed to disk with a 512 MiB safety limit.
- **Local-first workflow:** the supplied source has no cloud-upload feature or account requirement.
- **Linux source tools:** GTK4 graphical interface and command-line sealing, opening, key generation, and strength commands.

## Screenshots

The screenshots below were supplied by the project owner. Both credential fields in the “Vault sealed” screenshot are fully redacted in the published copy.

<p align="center">
  <img src="assets/screenshots/converter-screen.jpg" width="29%" alt="Convert screen in Unitary Magic Vault">
  <img src="assets/screenshots/vault-sealed-redacted.jpg" width="29%" alt="Vault sealed screen with both credentials redacted">
  <img src="assets/screenshots/brand-poster.jpg" width="29%" alt="Unitary Magic Vault poster by PhonkAlphabet">
</p>

## Downloads

Choose a platform above or use the [release page](https://github.com/masterfrequency/unitary-magic-vault/releases/tag/downloads-2026-12-06), which also provides SHA-256 checksums.

- **Windows x64:** [UnitaryMagicVault.exe](https://github.com/masterfrequency/unitary-magic-vault/releases/download/downloads-2026-12-06/UnitaryMagicVault.exe)
- **Android:** [UnitaryMagicVault-v1.apk](https://github.com/masterfrequency/unitary-magic-vault/releases/download/downloads-2026-12-06/UnitaryMagicVault-v1.apk). The internal app version has not been independently verified.
- **Debian/Ubuntu:** [unitary-magic-vault 1.2.0 `.deb`](https://github.com/masterfrequency/unitary-magic-vault/releases/download/downloads-2026-12-06/unitary-magic-vault_1.2.0_all.deb)
- **Checksums:** [SHA256SUMS.txt](https://github.com/masterfrequency/unitary-magic-vault/releases/download/downloads-2026-12-06/SHA256SUMS.txt)
- **Source:** [browse the repository](https://github.com/masterfrequency/unitary-magic-vault/tree/main)

The EXE, APK, and DEB are supplied builds, not builds reproduced from this repository commit. The EXE and APK were not run or independently security-audited. A matching checksum confirms the downloaded file matches this release; it does not certify that a file is safe.

## Run the Linux source

On Debian or Ubuntu, install Python and the GTK4 dependencies:

```sh
sudo apt update
sudo apt install python3 python3-gi gir1.2-gtk-4.0 python3-cryptography
```

The source documents `cryptography>=44`; if your system package is older, install the requirement in an environment compatible with GTK/PyGObject. Launch the GUI from the repository root:

```sh
python3 unitary_magic_vault_v1_2.py gui
```

Create a vault with automatically generated credentials and restore it with either key:

```sh
python3 unitary_magic_vault_v1_2.py seal document.pdf document.uax --auto-keygen
python3 unitary_magic_vault_v1_2.py unseal document.uax restored-file
```

The seal command prints both credentials. Save them securely and note which one restores the original. Other commands include `keygen`, `strength`, and `selftest`.

## Security and limitations

The application and custom UAX format have **not** been independently security-audited. A decoy output does not guarantee plausible deniability against forensic analysis or coercion. Do not rely on it for high-risk data without expert review.

Keep the original credential safe. Test restoration and verify the output before deleting the source file or any backup. No encryption can be promised to be unbreakable.

## Project contents and build provenance

The repository includes the Python/GTK4 Linux source, Linux desktop metadata, artwork, screenshots, and license. Windows and Android downloads are supplied prebuilt artifacts and have not been reproduced from this source snapshot. Debian package metadata identifies version 1.2.0; the Android APK's internal version has not been independently verified.

## License

This project is declared under the **GNU Affero General Public License, version 3 or (at your option) any later version**. See [LICENSE](LICENSE).
