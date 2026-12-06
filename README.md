# Unitary Magic Vault

**Unitary Magic Vault v1.2.0** is a local Linux desktop and command-line application by **PhonkAlphabet**. It creates `.uax` vaults that can yield the preserved original or a generated decoy when opened with the corresponding credential.

![Unitary Magic Vault artwork](assets/preview.png)

## Features

- Convert a file into a UAX vault and restore it with either of two separate credentials.
- Authenticated encryption, protected filename and file metadata, and restoration integrity checks.
- Automatic original and decoy credential generation.
- A generated random-looking decoy output, streamed to disk with a 512 MiB safety ceiling.
- Compression, zero-run handling, and a bijective `1–9, X` index encoding.
- GTK4 graphical interface and command-line operations.
- Designed for local use; the supplied application source has no cloud-upload feature.

A decoy credential is not a guarantee of plausible deniability against forensic analysis or coercion. The software and its custom vault format have not been independently security-audited. Do not rely on it for high-risk use without an expert review. Keep the original credential safe, and verify a successful restore before deleting the source file or any backup.

## Run on Debian or Ubuntu

Install the system GUI dependencies and Python:

```sh
sudo apt update
sudo apt install python3 python3-gi gir1.2-gtk-4.0 python3-cryptography
```

The Python source documents `cryptography>=44`; where the distribution package is older, install the version in `requirements.txt` in an environment appropriate for your system's GTK/PyGObject bindings. Launch the graphical interface with:

```sh
python3 unitary_magic_vault_v1_2.py gui
```

## Command-line examples

Generate an automatic credential pair while creating a `.uax` vault:

```sh
python3 unitary_magic_vault_v1_2.py seal document.pdf document.uax --auto-keygen
```

The program prints both credentials; store them securely and keep track of which one opens the original. Open the vault and enter either credential when prompted:

```sh
python3 unitary_magic_vault_v1_2.py unseal document.uax restored-file
```

Other available commands include `keygen`, `strength`, and `selftest`. Use `--help` on a command for its options.

## Repository contents

The repository contains the Python application source, Linux desktop metadata, artwork, and the declared license. Prebuilt `.deb`, `.exe`, and `.apk` files from the share link are intentionally not included in this source repository.

## License

This project is declared under the **GNU Affero General Public License, version 3 or (at your option) any later version**. See [LICENSE](LICENSE).
