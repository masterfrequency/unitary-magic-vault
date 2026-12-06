# 🔐 UNITARY MAGIC VAULT v1.2

**One encrypted `.uax` vault. Two separate credentials. Two different outcomes.**

Turn a file into a local vault: use the original credential to recover your file, or a separate decoy credential to produce generated random-looking output. Created by **PhonkAlphabet**.

<p align="center">
  <a href="https://raw.githubusercontent.com/masterfrequency/unitary-magic-vault/main/downloads/UnitaryMagicVault.exe"><img alt="Download Windows x64 EXE" src="https://img.shields.io/badge/Download-Windows%20x64%20EXE-0078D4?logo=windows&logoColor=white"></a>
  <a href="https://raw.githubusercontent.com/masterfrequency/unitary-magic-vault/main/downloads/UnitaryMagicVault-v1.apk"><img alt="Download Android APK" src="https://img.shields.io/badge/Download-Android%20APK-3DDC84?logo=android&logoColor=white"></a>
  <a href="https://raw.githubusercontent.com/masterfrequency/unitary-magic-vault/main/downloads/unitary-magic-vault_1.2.0_all.deb"><img alt="Download Debian DEB" src="https://img.shields.io/badge/Download-Debian%20DEB-A81D33?logo=debian&logoColor=white"></a>
</p>

**Download now:** [Windows x64 EXE](https://raw.githubusercontent.com/masterfrequency/unitary-magic-vault/main/downloads/UnitaryMagicVault.exe) · [Android APK](https://raw.githubusercontent.com/masterfrequency/unitary-magic-vault/main/downloads/UnitaryMagicVault-v1.apk) · [Debian/Ubuntu DEB 1.2.0](https://raw.githubusercontent.com/masterfrequency/unitary-magic-vault/main/downloads/unitary-magic-vault_1.2.0_all.deb) · [Browse every file and checksum](https://github.com/masterfrequency/unitary-magic-vault/tree/main/downloads)

<p align="center"><img src="assets/preview.png" width="760" alt="Unitary Magic Vault artwork supplied via Filebin"></p>

> **Your files stay on your device in the inspected Linux source workflow.** The public source snapshot is Python/GTK4 for Linux. The project owner reports that the Android APK was tested and is fully working; this source review did not independently execute the APK or Windows EXE.

[![License: AGPL-3.0-or-later](https://img.shields.io/badge/license-AGPL--3.0--or--later-22c7d6.svg)](LICENSE)
![Downloads: Windows, Android, Linux](https://img.shields.io/badge/downloads-Windows%20%7C%20Android%20%7C%20Linux-17242b.svg)
![Linux source: GTK4](https://img.shields.io/badge/Linux%20source-GTK4-17242b.svg)

[The two-key idea](#one-vault-two-credentials) · [Why UAX](#more-than-compression) · [Features](#built-for-a-local-workflow) · [Downloads](#downloads) · [Linux source](#run-the-linux-source) · [Test findings](#test-and-source-review-findings) · [Security limits](#security-and-limitations) · [License](#license)

## One vault, two credentials

Seal once. Keep the original key safe. A different key opens the decoy payload instead of the preserved file.

- **Original credential:** recovers the file payload and its protected name, size, and integrity digest.
- **Decoy credential:** opens a separate slot containing generated random-looking output.
- **One `.uax` container:** the source pads both slots to the same length and randomizes their order; filenames and other inner metadata are not written in the clear UAX2 header.

This is a distinct workflow—not a promise of plausible deniability. The decoy credential is intentionally easier to guess than the original-key policy, and no app can promise protection from forensic analysis or coercion. Read [Security and limitations](#security-and-limitations) before relying on decoy mode.

## More than compression

The comparison is about built-in scope, not speed. **zlib is a compression library**; other software can combine zlib with encryption or file-vault features. UAX combines several operations in one custom format, but it is not claimed to compress faster or smaller than zlib.

| Capability | zlib by itself | UAX source |
|---|---|---|
| Compression | Yes | Pulse Pack and zero-run handling; results depend on the file |
| Authenticated encryption | No | ChaCha20-Poly1305 per slot |
| Password-based key derivation | No | Argon2id when available; scrypt fallback |
| Protected filename and metadata | No | Stored inside the encrypted file envelope |
| Separate original and decoy credentials | No | Yes, in separate vault slots |
| Reject wrong keys or modified ciphertext | No | Authenticated-decryption checks |

UAX adds a file-protection workflow that compression alone does not provide. The custom container, codecs, and application have not had an independent security audit.

## Built for a local workflow

- **Seal and restore files:** convert a document or other file into `.uax`, then recover it with the original credential.
- **Generate credentials:** the Linux source can generate a mixed Unicode real key and a separate, intentionally moderate-strength decoy key. Its strength score is an estimate, not a mathematical guarantee about a user-chosen password.
- **Authenticate each slot:** the reviewed source derives a key per slot and uses ChaCha20-Poly1305 to detect a wrong key or modified ciphertext.
- **Keep identifying metadata inside encryption:** the UAX2 wrapper contains a format marker; the file envelope carries the name, byte count, and digest inside the authenticated payload.
- **Pack and restore:** Pulse Pack, zero-run handling, and bijective `1–9, X` indexing are part of the custom format. No compression-ratio claim is made.
- **Produce a generated decoy:** the source stores a compact encrypted descriptor and expands it into pseudorandom-looking bytes during extraction, subject to a 512 MiB limit.
- **Use the Linux tools locally:** the Python source includes a GTK4 interface and command-line sealing, opening, key-generation, strength, and self-test commands. The inspected source has no account or file-upload flow.

## Downloads

The EXE, APK, DEB, and checksum manifest are committed directly to the default branch in [`downloads/`](https://github.com/masterfrequency/unitary-magic-vault/tree/main/downloads). They are also attached to the [GitHub Release](https://github.com/masterfrequency/unitary-magic-vault/releases/tag/downloads-2026-12-06).

- **Windows x64:** [UnitaryMagicVault.exe](https://raw.githubusercontent.com/masterfrequency/unitary-magic-vault/main/downloads/UnitaryMagicVault.exe)
- **Android:** [UnitaryMagicVault-v1.apk](https://raw.githubusercontent.com/masterfrequency/unitary-magic-vault/main/downloads/UnitaryMagicVault-v1.apk). Project-owner tested and reported fully working; its internal app version has not been independently verified here.
- **Debian/Ubuntu:** [unitary-magic-vault 1.2.0 `.deb`](https://raw.githubusercontent.com/masterfrequency/unitary-magic-vault/main/downloads/unitary-magic-vault_1.2.0_all.deb)
- **Checksums:** [SHA256SUMS.txt](https://raw.githubusercontent.com/masterfrequency/unitary-magic-vault/main/downloads/SHA256SUMS.txt)
- **Source:** [browse `main`](https://github.com/masterfrequency/unitary-magic-vault/tree/main)

A checksum verifies that a downloaded file matches the published hash; it does not certify that a build is safe. The binaries are prebuilt and were not reproduced from this source snapshot. The source-level fix described below does not update those prebuilt artifacts.

## Screenshots

The “Vault sealed” screenshot below shows disposable demo credentials supplied by the project owner. **Never reuse those demo values.**

<p align="center">
  <img src="assets/screenshots/converter-screen.jpg" width="29%" alt="Convert screen in Unitary Magic Vault">
  <img src="assets/screenshots/vault-sealed.jpg" width="29%" alt="Vault sealed screen displaying disposable demo credentials">
  <img src="assets/screenshots/brand-poster.jpg" width="29%" alt="Unitary Magic Vault poster by PhonkAlphabet">
</p>

## Run the Linux source

On Debian or Ubuntu, install Python and the GTK4 dependencies:

```sh
sudo apt update
sudo apt install python3 python3-gi gir1.2-gtk-4.0 python3-cryptography
```

The source requires `cryptography>=44` for its preferred Argon2id path. If the system package is older, use an environment compatible with GTK/PyGObject. Start the GUI from the repository root:

```sh
python3 unitary_magic_vault_v1_2.py gui
```

Seal a file with automatically generated credentials, then open the vault:

```sh
python3 unitary_magic_vault_v1_2.py seal document.pdf document.uax --auto-keygen
python3 unitary_magic_vault_v1_2.py unseal document.uax restored-file
```

The auto-keygen command prints both credentials. Save the **original** credential securely and separately from the vault; do not delete the source or its backups until you have tested recovery. A decoy credential is not a substitute for a recovery key.

## Test and source review findings

Checks run on **2026-12-06** in a Linux sandbox using **Python 3.12.3** and **cryptography 51.0.1** in a disposable virtual environment:

- **PASS — Syntax and built-in self-test.** The self-test covers key generation, original/decoy round-trips, UAX packing, protected metadata, legacy UVX6 slot reading, hostile-length rejection, and sampled ciphertext mutations. It deliberately lowers its KDF parameters, so it is a functional test—not a production KDF benchmark.
- **PASS — Default auto-keygen workflow.** Sealed a small binary fixture; the original credential restored it byte-for-byte, and the decoy credential produced a generated output. In the final small test the decoy was 495 bytes and the vault 412 bytes; that observation is not a guarantee for large vaults.
- **PASS — Failure handling.** A wrong credential and a one-byte-modified vault were rejected without creating output files.
- **PASS — Password-file permissions.** On POSIX, the CLI rejected a key file with group/other access bits; use `chmod 600 keyfile` for password files.
- **PASS — Output and parser regressions.** The self-test verifies that a planted symlink at the old `.partial` path is not followed, that an existing destination is not overwritten by default, and that armored data round-trips. A targeted check confirmed inputs over 4 MiB bypass decimal armor conversion.
- **Regressions found and fixed in the Linux source:** (1) the real/decoy comparison passed Unicode Python strings to `compare_digest`, causing the default mixed-Unicode auto-key path to raise a `TypeError`; it now compares UTF-8 bytes, with a regression assertion. (2) output writers used a predictable `.partial` path; they now create unique temporary files and publish without replacing an existing destination by default. (3) armor input is capped before decimal conversion. The default auto-keygen CLI workflow passed after these fixes.

This was a focused source review, not a formal audit or proof. No direct misuse was identified in the reviewed ChaCha20-Poly1305 path: the source creates a fresh salt and nonce per slot and authenticates the slot body with format/signature/length associated data. That finding does **not** establish that the entire application or format is flawless.

The GTK4 GUI was not launched, the DEB was not installed, and I did not execute the EXE or APK during this review. The project owner reports that the APK was tested and is fully working. No large-file benchmark, systematic fuzzing, or independent cryptographic audit was performed.

## Security and limitations

**No “flawless encryption” claim.** ChaCha20-Poly1305 and the available password KDFs are library primitives; the UAX framing, key policy, decoy behavior, compression, and file handling are custom application code. Passing tests show only that the tested paths behaved as expected.

- **KDF portability:** the source uses Argon2id when the installed `cryptography` provides it, otherwise it falls back to scrypt. The current slot format does not record which KDF was used, so a vault created under one path may not open under a build using the other. Keep a compatible environment and test recovery before depending on a vault.
- **Decoy is not deniability:** the decoy key policy is intentionally weaker; the generated decoy descriptor has a different inner structure from a normal file envelope; and there is no guarantee against guessing, forensics, or coercion. The 512 MiB decoy cap also means generated output is not guaranteed to be larger than every vault.
- **Visible size information:** the original name, size, and digest are inside the authenticated encrypted envelope, but the total vault length remains visible and reveals an approximate padded/compressed size.
- **Memory and hostile-input limits:** source paths still read whole files/containers into memory. The 1 GiB payload check is not a promise that a 1 GiB file will fit comfortably in RAM. Armor conversion now skips inputs larger than 4 MiB before decimal parsing, but binary containers and smaller inputs are still processed in memory; use caution with untrusted files.
- **Password files and output paths:** on POSIX the CLI checks group/other permission bits on password files; it does not evaluate every ACL. Keep credentials owner-only. Writers now use unique same-directory temporary files and refuse to replace an existing destination by default; still extract into a directory you control, and use `--overwrite` only when replacement is intended.
- **Secrets and recovery:** mutable derived-key buffers are cleared on some paths, but Python cannot guarantee that every immutable password/key copy is erased from process memory. Keep the original key safe, retain a separate backup, and verify recovery before deleting plaintext.

Do not use this project for high-risk data without an independent expert review. No encryption can be promised unbreakable.

## Project contents and build provenance

The repository contains the Python/GTK4 Linux source, Linux desktop metadata, artwork, screenshots, and the platform files in `downloads/`. The Windows EXE, Android APK, and Debian package are supplied prebuilt artifacts; they have not been rebuilt from this source snapshot. Debian package metadata identifies version 1.2.0; the APK's internal version has not been independently verified.

## License

This project is declared under the **GNU Affero General Public License, version 3 or (at your option) any later version**. See [LICENSE](LICENSE).
