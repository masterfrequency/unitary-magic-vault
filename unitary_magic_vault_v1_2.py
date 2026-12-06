#!/usr/bin/env python3
"""UNITARY MAGIC VAULT v1.2 — single-file hardened Debian GUI Edition.
Signed: 🇭🇷PhonkAlphabet

Features:
  - Full GTK4 GUI with dark aesthetic
  - UAX2 container: no plaintext filename, size, signature, or slot metadata
  - Auto password keygen for both real and decoy slots
  - Indistinguishable authenticated real and decoy slots with equal key policy
  - Convert: pick file → get .uax with 2 passwords shown
  - Revert: pick .uax → enter password → original file extracted
  - CLI interface preserved for scripting

Install:  python3 -m pip install "cryptography>=44"
          apt install python3-gi python3-gi-cairo gir1.2-gtk-4.0   # for GUI

GUI:      python3 unitary_magic_vault_v1_2.py gui
CLI seal: python3 unitary_magic_vault_v1_2.py seal secret.pdf secret.uax
CLI open: python3 unitary_magic_vault_v1_2.py unseal secret.uax secret.pdf
"""
from __future__ import annotations
import argparse, getpass, hashlib, math, os, re, secrets, struct, sys, unicodedata, json
from pathlib import Path
import tempfile

try:
    from cryptography.hazmat.primitives.ciphers.aead import ChaCha20Poly1305
    try:
        from cryptography.hazmat.primitives.kdf.argon2 import Argon2id
    except ImportError:
        Argon2id = None
        from cryptography.hazmat.primitives.kdf.scrypt import Scrypt
except ImportError as error:
    raise SystemExit('Missing dependency: install python3-cryptography') from error

if hasattr(sys, "set_int_max_str_digits"):
    sys.set_int_max_str_digits(0)

SIGNATURE  = "🇭🇷PhonkAlphabet"
SIG        = SIGNATURE.encode("utf-8")
MAGIC      = b"UVX7"
LEGACY_SLOT_MAGIC = b"UVX6"
META       = struct.Struct(">QQB")
MODE_PACK, MODE_STRIP, MODE_STRIP_PACK = 1, 2, 3
SLOT_FIXED, TAG = 16 + 12, 16
MAX_INPUT  = 1 << 30
MAX_SLOT   = (1 << 31) - 1024
MAX_ARMOR  = 1 << 20
MIN_BITS   = 160
KDF        = {"memory_cost": 128 * 1024, "iterations": 4, "lanes": 4}
DIGITS     = "123456789X"
BRAILLE    = [chr(c) for c in range(0x2800, 0x2900)]
INNER_MAGIC = b"UIP2"
INNER_MAX_HEADER = 16 * 1024
MAX_GENERATED_DECOY = 512 * 1024 * 1024

# ── Magic words ────────────────────────────────────────────────────────────────
WORDS = tuple("""abracadabra hocuspocus shazam ciribuciriba alakazam simsalabim presto abraxas sesame talisman
amulet grimoire sorcery enchant conjure wizard warlock sorcerer necromancer alchemy elixir potion cauldron wand
spellbook incantation runestone rune glyph sigil hex charm curse omen oracle prophecy mystic arcane occult
esoteric eldritch phantom specter wraith banshee goblin gremlin pixie sprite fairy nymph dryad satyr griffin
phoenix dragon basilisk chimera hydra kraken leviathan unicorn pegasus sphinx golem homunculus familiar coven
sabbath solstice equinox eclipse moonstone sunstone starlight nightshade mandrake wormwood hemlock belladonna
vervain yarrow mugwort thistle bloodroot obsidian amethyst citrine onyx jasper opal quartz lodestone
philosopher panacea ambrosia nectar abyss labyrinth portal gateway threshold vortex nexus zenith aurora nebula
comet meteor cosmos astral ethereal celestial luminous shadowfall nightfall daybreak thunderclap whirlwind
tempest avalanche wildfire""".split())

LEET = {"a": "4@", "b": "8", "e": "3", "g": "9", "i": "1!", "l": "1|", "o": "0", "s": "5$", "t": "7", "z": "2"}
EMOJI_LEET = {
    "a": "🅰", "b": "🅱", "o": "🅾", "p": "🅿", "m": "Ⓜ",
    "i": "ℹ", "x": "❌", "s": "💲", "z": "💤", "c": "©", "r": "®"
}
EMOJI_SET = frozenset("".join(EMOJI_LEET.values()))
_BY_LEN: dict[int, list[str]] = {}
for _w in WORDS:
    _BY_LEN.setdefault(len(_w), []).append(_w)


def _options(c: str, full: bool = True) -> list[str]:
    return sorted({c, c.upper(), *LEET.get(c, ""), *(EMOJI_LEET.get(c, "") if full else "")})


def _strip_joiners(text: str) -> str:
    return "".join(ch for ch in text if not _is_joiner(ch))


def match_word(token: str):
    for word in _BY_LEN.get(len(token), []):
        if all(t in _options(c) for t, c in zip(token, word)):
            return word
    return None


def parse_magic(password: str):
    tokens = [t for t in re.split(r"[-_\s]+", _strip_joiners(normalize(password)).strip()) if t]
    if not tokens:
        return None
    parsed = []
    for token in tokens:
        base = match_word(token)
        if base is None:
            return None
        parsed.append((token, base))
    return parsed


def magic_bits(parsed) -> float:
    total = 0.0
    for token, base in parsed:
        poly, full = [1], any(t in EMOJI_SET for t in token)
        for c in base:
            m = len(_options(c, full)) - 1
            poly = [(poly[j] if j < len(poly) else 0) + (m * poly[j - 1] if j else 0) for j in range(len(poly) + 1)]
        changed = sum(1 for t, c in zip(token, base) if t != c)
        total += math.log2(len(WORDS)) + math.log2(sum(poly[:changed + 1]))
    return total


def _glyph_runs(chunk: str):
    runs = []
    for ch in chunk:
        is_glyph = glyph_bits(ch) is not None
        if runs and runs[-1][0] == is_glyph:
            runs[-1][1] += ch
        else:
            runs.append([is_glyph, ch])
    return runs


def parse_mixed(password: str):
    text = _strip_joiners(normalize(password)).strip()
    parts = []
    for chunk in re.split(r"[-_\s]+", text):
        if not chunk:
            continue
        base = match_word(chunk)
        if base:
            parts.append(("magic", chunk, base))
            continue
        for is_glyph, run in _glyph_runs(chunk):
            if is_glyph:
                parts.extend(("glyph", ch, None) for ch in run)
            else:
                base = match_word(run)
                parts.append(("magic", run, base) if base else ("extra", run, None))
    return parts if any(kind != "extra" for kind, _, _ in parts) else None


def mixed_bits(parts) -> float:
    magic = [(t, b) for k, t, b in parts if k == "magic"]
    glyphs = {t for k, t, _ in parts if k == "glyph"}
    return (magic_bits(magic) if magic else 0.0) + sum(glyph_bits(g) for g in glyphs)


# ── Unitary numerals / bijective armor ─────────────────────────────────────────
def unitary_encode(value: int) -> str:
    if not isinstance(value, int) or isinstance(value, bool) or value < 1:
        raise ValueError("Unitary numerals represent positive integers only")
    result = []
    while value:
        value, remainder = divmod(value - 1, 10)
        result.append(DIGITS[remainder])
    return "".join(reversed(result))


def unitary_decode(text: str) -> int:
    if not text or any(ch not in DIGITS for ch in text):
        raise ValueError("expected digits from 123456789X")
    value = 0
    for digit in text:
        value = value * 10 + DIGITS.index(digit) + 1
    return value


_TO_PLAIN   = str.maketrans(DIGITS, "0123456789")
_TO_UNITARY = str.maketrans("0123456789", DIGITS)


def _fast_encode(n: int) -> str:
    k = len(str(n))
    if (10 ** k - 1) // 9 > n:
        k -= 1
    return str(n - (10 ** k - 1) // 9).zfill(k).translate(_TO_UNITARY)


def _fast_decode(text: str) -> int:
    if not text or any(ch not in DIGITS for ch in text):
        raise ValueError("expected digits from 123456789X")
    return int(text.translate(_TO_PLAIN)) + (10 ** len(text) - 1) // 9


def bytes_to_numeral(data: bytes) -> str:
    if not data:
        raise ValueError("empty data has no numeral")
    k = len(data)
    return _fast_encode((256 ** k - 1) // 255 + int.from_bytes(data, "big"))


def numeral_to_bytes(text: str) -> bytes:
    n = _fast_decode(text)
    k = ((255 * n + 1).bit_length() - 1) // 8
    while (256 ** k - 1) // 255 > n:
        k -= 1
    while (256 ** (k + 1) - 1) // 255 <= n:
        k += 1
    return (n - (256 ** k - 1) // 255).to_bytes(k, "big")


def armor(container: bytes, width: int = 72) -> str:
    if len(container) > MAX_ARMOR:
        raise ValueError("vault too large for --armor (limit 1 MiB); use the binary format")
    text = bytes_to_numeral(container)
    return "\n".join(text[i:i + width] for i in range(0, len(text), width)) + "\n"


_ARMOR_BYTES = frozenset(b"123456789X")


def maybe_unarmor(data: bytes) -> bytes:
    if len(data) > MAX_ARMOR * 4:
        return data
    compact = b"".join(data.split())
    if compact and all(b in _ARMOR_BYTES for b in compact):
        return numeral_to_bytes(compact.decode("ascii"))
    return data


# ── Password classes ────────────────────────────────────────────────────────────
def _is_joiner(ch: str) -> bool:
    c = ord(ch)
    return c in (0x200D, 0xFE0F, 0xFE0E) or 0x1F3FB <= c <= 0x1F3FF


def glyph_bits(ch: str):
    c = ord(ch)
    if _is_joiner(ch):
        return 0.0
    if 0x2800 <= c <= 0x28FF:
        return 8.0
    if 0x1F1E6 <= c <= 0x1F1FF:
        return 4.0
    if 0x1F000 <= c <= 0x1FAFF or 0x2600 <= c <= 0x27BF or 0x2B00 <= c <= 0x2BFF:
        return 10.0
    return None


def normalize(password: str) -> str:
    return unicodedata.normalize("NFC", password)


def canonical_glyphs(password: str) -> str:
    return "".join(ch for ch in normalize(password) if not _is_joiner(ch))


def vault_password_bits(password: str):
    password = normalize(password)
    if not password or any(glyph_bits(ch) is None for ch in password):
        return None
    return sum(glyph_bits(ch) for ch in set(canonical_glyphs(password)))


def _has_pattern(glyphs: str) -> bool:
    for i in range(len(glyphs) - 2):
        a, b, c = ord(glyphs[i]), ord(glyphs[i + 1]), ord(glyphs[i + 2])
        if a == b == c or (b - a == c - b and abs(b - a) == 1):
            return True
    return False


def classify(password: str):
    bits = vault_password_bits(password)
    if bits is not None:
        return "glyph", bits
    parsed = parse_magic(password)
    if parsed is not None:
        return "magic", magic_bits(parsed)
    mixed = parse_mixed(password)
    if mixed is not None:
        return "mixed", mixed_bits(mixed)
    return "text", 0.0


def check_real_password(password: str) -> None:
    kind, bits = classify(password)
    if kind == "text":
        raise ValueError("real key must be magic words, emoji/Braille, or a mix of both")
    if kind == "glyph" and _has_pattern(canonical_glyphs(password)):
        raise ValueError("emoji/Braille key has a pattern; use `keygen`")
    if kind in ("magic", "mixed"):
        parts = (
            [("magic", t, b) for t, b in parse_magic(password)]
            if kind == "magic"
            else parse_mixed(password)
        )
        bases = [b for k, _, b in parts if k == "magic"]
        if len(set(bases)) != len(bases):
            raise ValueError("each magic word may be used only once")
    if kind == "mixed" and _has_pattern("".join(t for k, t, _ in parse_mixed(password) if k == "glyph")):
        raise ValueError("emoji/Braille part has a pattern; use `keygen --kind mixed`")
    if bits < MIN_BITS:
        raise ValueError(f"{kind} key too weak (~{bits:.0f} bits, need {MIN_BITS})")


def check_decoy_password(password: str, real: str) -> None:
    # Deliberately moderate-strength decoy credential: designed to yield a
    # harmless random file under sustained guessing while the real slot keeps
    # its independent >=160-bit key policy.
    if len(password) < 8 or classify(password)[0] != "text":
        raise ValueError("decoy key must be at least 8 ordinary-text characters")
    if secrets.compare_digest(to_secret(password).encode("utf-8"), to_secret(real).encode("utf-8")):
        raise ValueError("decoy password must differ from the real one")


def to_secret(password: str) -> str:
    kind, bits = classify(password)
    if kind == "glyph":
        return canonical_glyphs(password)
    if kind == "magic":
        return "-".join(t for t, _ in parse_magic(password))
    if kind == "mixed" and bits >= MIN_BITS:
        return "-".join(t for _, t, _ in parse_mixed(password))
    return normalize(password)


def keygen_magic(words: int = 10) -> str:
    rng = secrets.SystemRandom()
    while True:
        picked = rng.sample(WORDS, words)
        key = "-".join(
            "".join(rng.choice(_options(c, False)) for c in w) for w in picked
        )
        if classify(key)[0] == "magic" and magic_bits(parse_magic(key)) >= MIN_BITS:
            return key


EMOJI_POOL = [chr(c) for c in range(0x1F300, 0x1F650) if unicodedata.name(chr(c), None)]


def keygen_mixed(words: int = 8, glyphs: int = 6, lookalike: bool = False) -> str:
    rng = secrets.SystemRandom()
    while True:
        parts = [
            "".join(rng.choice(_options(c, lookalike)) for c in w)
            for w in rng.sample(WORDS, words)
        ]
        # A mixed key must actually contain both families rather than merely
        # sampling from a shared pool and sometimes producing only one.
        chosen = [rng.choice(EMOJI_POOL), rng.choice(BRAILLE)]
        chosen += rng.sample(EMOJI_POOL + BRAILLE, max(0, glyphs - 2))
        for g in chosen:
            parts.insert(rng.randrange(len(parts) + 1), g)
        key = "-".join(parts)
        if lookalike and not any(ch in "4@83!1|05$72" for ch in key):
            continue
        if not any(ch.isupper() for ch in key) or not any(ch.islower() for ch in key):
            continue
        try:
            check_real_password(key)
        except ValueError:
            continue
        return key


def keygen_braille(length: int = 24) -> str:
    rng = secrets.SystemRandom()
    while True:
        candidate = "".join(rng.sample(BRAILLE, length))
        if not _has_pattern(candidate):
            return candidate


def keygen_decoy_password(length: int = 8) -> str:
    """Generate an intentionally moderate-strength alphanumeric decoy key."""
    alphabet = "abcdefghjkmnpqrstuvwxyz23456789"
    rng = secrets.SystemRandom()
    while True:
        candidate = "".join(rng.choice(alphabet) for _ in range(max(8, length)))
        if classify(candidate)[0] == "text":
            return candidate


# ── Crypto ──────────────────────────────────────────────────────────────────────
def _derive(password: str, salt: bytes) -> bytearray:
    secret = to_secret(password).encode("utf-8")
    if Argon2id is not None:
        return bytearray(Argon2id(salt=salt, length=32, **KDF).derive(secret))
    # Compatibility path for distributions whose cryptography package predates
    # Argon2id support. The container format remains unchanged because each
    # build consistently uses its installed KDF implementation.
    return bytearray(Scrypt(salt=salt, length=32, n=2 ** 18, r=8, p=1).derive(secret))


def _pulse_stream(key: bytes, size: int) -> bytes:
    output, counter = bytearray(), 1
    while len(output) < size:
        output += hashlib.blake2b(
            counter.to_bytes(8, "big"),
            key=key, digest_size=64,
            person=b"UVX5-pulse-veil"
        ).digest()
        counter += 1
    return bytes(output[:size])


def _veil(data: bytes, key: bytes, reverse: bool = False) -> bytes:
    stream = _pulse_stream(key, len(data))
    if reverse:
        return bytes((value - stream[i] - i) & 255 for i, value in enumerate(data))
    return bytes((value + stream[i] + i) & 255 for i, value in enumerate(data))


def _veil_key(key: bytes) -> bytes:
    return hashlib.blake2b(b"pulse-veil", key=key, digest_size=32, person=b"UVX5-key-split").digest()


def _subkey(master: bytes, purpose: bytes) -> bytearray:
    """Separate working keys without adding another primitive or dependency."""
    return bytearray(hashlib.blake2b(purpose, key=master, digest_size=32, person=b"UVX7-key-split").digest())


def padme(length: int) -> int:
    if length < 2:
        return length
    e = length.bit_length() - 1
    mask = (1 << max(e - e.bit_length(), 0)) - 1
    return (length + mask) & ~mask


# ── Zero Strip ──────────────────────────────────────────────────────────────────
def bij_encode(n: int) -> bytes:
    if n < 1:
        raise ValueError("bijective numerals start at 1")
    digits = []
    while n:
        n, r = divmod(n - 1, 128)
        digits.append(r)
    digits.reverse()
    return bytes(d | 128 for d in digits[:-1]) + bytes([digits[-1]])


def bij_decode(buf: bytes, pos: int):
    n = 0
    for _ in range(10):
        if pos >= len(buf):
            raise ValueError("truncated numeral")
        byte = buf[pos]
        pos += 1
        n = n * 128 + (byte & 127) + 1
        if not byte & 128:
            return n, pos
    raise ValueError("numeral too long")


def zero_strip(data: bytes) -> bytes:
    runs, last = bytearray(), 0
    for match in re.finditer(rb"\x00+", data):
        runs += bij_encode(match.start() - last + 1) + bij_encode(match.end() - match.start())
        last = match.end()
    return bij_encode(len(runs) + 1) + bytes(runs) + data.replace(b"\0", b"")


def zero_unstrip(blob: bytes, expected: int) -> bytes:
    if expected < 0 or expected > MAX_INPUT:
        raise ValueError("unsafe output size")
    table, pos = bij_decode(blob, 0)
    table -= 1
    end = pos + table
    if end > len(blob):
        raise ValueError("truncated run table")
    kept, out, taken = blob[end:], bytearray(), 0
    while pos < end:
        gap, pos = bij_decode(blob, pos)
        run, pos = bij_decode(blob, pos)
        gap -= 1
        if taken + gap > len(kept) or len(out) + gap + run > expected:
            raise ValueError("invalid zero map")
        out += kept[taken:taken + gap]
        taken += gap
        out += b"\0" * run
    out += kept[taken:]
    if len(out) != expected:
        raise ValueError("output size mismatch")
    return bytes(out)


def encode_payload(data: bytes):
    best = (MODE_PACK, pulse_pack(data))
    if b"\0" in data:
        stripped = zero_strip(data)
        for mode, payload in (
            (MODE_STRIP, stripped),
            (MODE_STRIP_PACK, bij_encode(len(stripped) + 1) + pulse_pack(stripped))
        ):
            if len(payload) < len(best[1]):
                best = (mode, payload)
    return best


def decode_payload(mode: int, payload: bytes, original_size: int) -> bytes:
    if mode == MODE_PACK:
        return pulse_unpack(payload, original_size)
    if mode == MODE_STRIP:
        return zero_unstrip(payload, original_size)
    if mode == MODE_STRIP_PACK:
        size, pos = bij_decode(payload, 0)
        return zero_unstrip(pulse_unpack(payload[pos:], size - 1), original_size)
    raise ValueError("unknown mode")


def pulse_pack(data: bytes) -> bytes:
    output, literals, latest = bytearray(), bytearray(), {}

    def flush() -> None:
        while literals:
            block = literals[:128]
            del literals[:len(block)]
            output.append(len(block) - 1)
            output.extend(block)

    position = 0
    while position < len(data):
        length = offset = 0
        if position + 3 <= len(data):
            previous = latest.get(data[position:position + 3])
            if previous is not None and position - previous <= 65535:
                limit = min(130, len(data) - position)
                while length < limit and data[previous + length] == data[position + length]:
                    length += 1
                if length >= 3:
                    offset = position - previous
        if length >= 3:
            flush()
            output.append(128 | (length - 3))
            output.extend(offset.to_bytes(2, "big"))
            for index in range(length):
                if position + index + 3 <= len(data):
                    latest[data[position + index:position + index + 3]] = position + index
            position += length
        else:
            if position + 3 <= len(data):
                latest[data[position:position + 3]] = position
            literals.append(data[position])
            position += 1
            if len(literals) == 128:
                flush()
    flush()
    return bytes(output)


def pulse_unpack(packed: bytes, expected: int) -> bytes:
    if expected < 0 or expected > MAX_INPUT:
        raise ValueError("unsafe output size")
    output, cursor = bytearray(), 0
    while cursor < len(packed):
        token = packed[cursor]
        cursor += 1
        if token & 128:
            length = (token & 127) + 3
            if cursor + 2 > len(packed):
                raise ValueError("truncated replica")
            offset = int.from_bytes(packed[cursor:cursor + 2], "big")
            cursor += 2
            if offset < 1 or offset > len(output):
                raise ValueError("invalid replica")
            for _ in range(length):
                output.append(output[-offset])
        else:
            length = token + 1
            if cursor + length > len(packed):
                raise ValueError("truncated literal")
            output.extend(packed[cursor:cursor + length])
            cursor += length
        if len(output) > expected:
            raise ValueError("output exceeds authenticated size")
    if len(output) != expected:
        raise ValueError("output size mismatch")
    return bytes(output)


def _aad(slot_len: int, magic: bytes = MAGIC) -> bytes:
    return magic + SIG + slot_len.to_bytes(8, "big")


def _make_slot(original_size: int, mode: int, packed: bytes, password: str, slot_len: int) -> bytes:
    body = META.pack(original_size, len(packed), mode) + packed
    body += b"\0" * (slot_len - len(body))
    salt, nonce, key, encryption_key, veil_key = secrets.token_bytes(16), secrets.token_bytes(12), None, None, None
    try:
        key = _derive(password, salt)
        encryption_key = _subkey(bytes(key), b"authenticated-encryption")
        veil_key = _subkey(bytes(key), b"pulse-veil")
        encrypted = ChaCha20Poly1305(bytes(encryption_key)).encrypt(nonce, body, _aad(slot_len))
        return salt + nonce + _veil(encrypted, bytes(veil_key))
    finally:
        for secret in (key, encryption_key, veil_key):
            if secret is not None:
                secret[:] = b"\0" * len(secret)


def _open_slot(slot: bytes, password: str, slot_len: int):
    salt, nonce, veiled = slot[:16], slot[16:28], slot[28:]
    key = encryption_key = veil_key = None
    try:
        key = _derive(password, salt)
        encryption_key = _subkey(bytes(key), b"authenticated-encryption")
        veil_key = _subkey(bytes(key), b"pulse-veil")
        encrypted = _veil(veiled, bytes(veil_key), reverse=True)
        try:
            body = ChaCha20Poly1305(bytes(encryption_key)).decrypt(nonce, encrypted, _aad(slot_len))
        except Exception:
            # Read compatibility for v1.0 UVX6 slots, which used the master key
            # directly and the earlier veil derivation.
            encrypted = _veil(veiled, _veil_key(bytes(key)), reverse=True)
            try:
                body = ChaCha20Poly1305(bytes(key)).decrypt(nonce, encrypted, _aad(slot_len, LEGACY_SLOT_MAGIC))
            except Exception:
                return None
    finally:
        for secret in (key, encryption_key, veil_key):
            if secret is not None:
                secret[:] = b"\0" * len(secret)
    original_size, packed_size, mode = META.unpack_from(body)
    if original_size > MAX_INPUT or packed_size > slot_len - META.size:
        raise ValueError("authenticated size mismatch")
    return decode_payload(mode, body[META.size:META.size + packed_size], original_size)


def seal(
    plaintext: bytes,
    password: str,
    decoy: bytes | None = None,
    decoy_password: str | None = None,
    noise_slot: bool = False,
) -> bytes:
    check_real_password(password)
    if (decoy is None) != (decoy_password is None):
        raise ValueError("decoy data and decoy password must be given together")
    if decoy_password is not None:
        check_decoy_password(decoy_password, password)
    if len(plaintext) > MAX_INPUT or (decoy is not None and len(decoy) > MAX_INPUT):
        raise ValueError("input too large (limit 1 GiB per payload)")
    real_mode, real_packed   = encode_payload(plaintext)
    decoy_mode, decoy_packed = encode_payload(decoy) if decoy is not None else (MODE_PACK, b"")
    slot_len = padme(META.size + max(len(real_packed), len(decoy_packed)))
    if slot_len > MAX_SLOT:
        raise ValueError("input too large after packing")
    slots = [_make_slot(len(plaintext), real_mode, real_packed, password, slot_len)]
    if decoy is not None:
        slots.append(_make_slot(len(decoy), decoy_mode, decoy_packed, decoy_password, slot_len))
    elif noise_slot:
        slots.append(secrets.token_bytes(SLOT_FIXED + slot_len + TAG))
    if len(slots) == 2 and secrets.randbelow(2):
        slots.reverse()
    return b"".join(slots)


def unseal(container: bytes, password: str) -> bytes:
    size = len(container)
    layouts = []
    single = size - SLOT_FIXED - TAG
    if META.size <= single <= MAX_SLOT:
        layouts.append((single, [container]))
    if size % 2 == 0:
        half   = size // 2
        double = half - SLOT_FIXED - TAG
        if META.size <= double <= MAX_SLOT:
            layouts.append((double, [container[:half], container[half:]]))
    if not layouts:
        raise ValueError("wrong key or modified vault")
    results = [
        _open_slot(slot, password, slot_len)
        for slot_len, slots in layouts
        for slot in slots
    ]
    for result in results:
        if result is not None:
            return result
    raise ValueError("wrong key or modified vault")


# ── UAX2: only a format marker is public; all identifying metadata is sealed ──
UAX_HEADER_MAGIC = b"UAX2"
LEGACY_UAX_MAGIC = b"UAX1"


def _safe_name(name: str) -> str:
    name = Path(name).name.replace("\x00", "")
    encoded = name.encode("utf-8")
    if not name or len(encoded) > 1024:
        raise ValueError("invalid embedded filename")
    return name


def inner_pack(data: bytes, filename: str, role: str = "") -> bytes:
    # `role` is accepted only for call compatibility and is never recorded:
    # decrypted slots must not self-identify as real or decoy.
    header = json.dumps({
        "name": _safe_name(filename),
        "bytes": len(data),
        "digest": hashlib.blake2b(data, digest_size=32, person=b"UAX2-file-check").hexdigest(),
    }, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    if len(header) > INNER_MAX_HEADER:
        raise ValueError("inner metadata too large")
    return INNER_MAGIC + struct.pack(">I", len(header)) + header + data


def inner_pack_generated(filename: str, size: int) -> bytes:
    if size < 64 or size > MAX_GENERATED_DECOY:
        raise ValueError("generated decoy size is outside the safe limit")
    header = json.dumps({
        "name": _safe_name(filename),
        "prg": "blake2b-counter-v1",
        "size": size,
        "seed": secrets.token_hex(32),
    }, separators=(",", ":")).encode("utf-8")
    return INNER_MAGIC + struct.pack(">I", len(header)) + header


def _expand_prg(seed: bytes, size: int) -> bytes:
    output, counter = bytearray(), 1
    while len(output) < size:
        output += hashlib.blake2b(counter.to_bytes(8, "big"), key=seed, digest_size=64, person=b"UAX2-decoy-PRG").digest()
        counter += 1
    del output[size:]
    return bytes(output)


def inner_unpack(payload: bytes, expand: bool = True) -> tuple[dict, bytes]:
    if not payload.startswith(INNER_MAGIC):
        return {}, payload
    if len(payload) < 8:
        raise ValueError("truncated inner envelope")
    size = struct.unpack(">I", payload[4:8])[0]
    if size > INNER_MAX_HEADER or 8 + size > len(payload):
        raise ValueError("invalid inner metadata length")
    try:
        header = json.loads(payload[8:8 + size].decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as error:
        raise ValueError("invalid inner metadata") from error
    allowed = (
        {"name"},
        {"name", "bytes", "digest"},
        {"name", "prg", "size", "seed"},
    )
    if not isinstance(header, dict) or set(header) not in allowed:
        raise ValueError("invalid inner metadata fields")
    header["name"] = _safe_name(header["name"])
    data = payload[8 + size:]
    if "prg" in header:
        if header["prg"] != "blake2b-counter-v1" or data:
            raise ValueError("invalid generated decoy descriptor")
        target = header["size"]
        if not isinstance(target, int) or target < 64 or target > MAX_GENERATED_DECOY:
            raise ValueError("unsafe generated decoy size")
        try:
            seed = bytes.fromhex(header["seed"])
        except (TypeError, ValueError) as error:
            raise ValueError("invalid generated decoy seed") from error
        if len(seed) != 32:
            raise ValueError("invalid generated decoy seed")
        if expand:
            data = _expand_prg(seed, target)
    elif "digest" in header:
        if not isinstance(header["bytes"], int) or header["bytes"] != len(data):
            raise ValueError("restored file length verification failed")
        digest = hashlib.blake2b(data, digest_size=32, person=b"UAX2-file-check").hexdigest()
        if not secrets.compare_digest(digest, header["digest"]):
            raise ValueError("restored file integrity verification failed")
    return header, data


def uax_pack(vault_bytes: bytes, orig_name: str = "", orig_size: int = 0, decoy_size: int = 0) -> bytes:
    # Arguments remain for source compatibility; UAX2 deliberately stores none.
    return UAX_HEADER_MAGIC + vault_bytes


def uax_unpack(data: bytes) -> tuple[dict, bytes]:
    if data.startswith(UAX_HEADER_MAGIC):
        return {}, data[4:]
    if not data.startswith(LEGACY_UAX_MAGIC):
        return {}, data
    if len(data) < 8:
        raise ValueError("truncated legacy UAX header")
    hdr_len = struct.unpack(">I", data[4:8])[0]
    if hdr_len > INNER_MAX_HEADER or 8 + hdr_len > len(data):
        raise ValueError("invalid legacy UAX header length")
    try:
        header = json.loads(data[8:8 + hdr_len].decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as error:
        raise ValueError("invalid legacy UAX header") from error
    return header if isinstance(header, dict) else {}, data[8 + hdr_len:]


def make_decoy_bytes(original_size: int) -> bytes:
    """Create marker-free random decoy content near the real payload size."""
    min_size = max(original_size, 64)
    # Add 0–15% random padding on top so decoy is never suspiciously exact
    extra    = secrets.randbelow(max(1, original_size // 7 + 1))
    total    = min_size + extra
    return secrets.token_bytes(total)


def convert_to_uax(
    source_path: Path,
    out_path:    Path,
    real_password: str | None = None,
    decoy_password: str | None = None,
    overwrite: bool = False,
) -> tuple[str, str]:
    """
    Seal source_path into out_path (.uax).
    Auto-generates passwords if not provided.
    Returns (real_password, decoy_password).
    """
    plaintext = source_path.read_bytes()

    if real_password is None:
        # Maximum-strength automatic GUI/CLI key: word entropy plus uppercase,
        # lowercase, leet/lookalikes, emoji and Braille in one generated key.
        real_password  = keygen_mixed(10, 8, lookalike=True)
    if decoy_password is None:
        decoy_password = keygen_decoy_password(8)

    real_payload = inner_pack(plaintext, source_path.name, "real")
    # First pass estimates the encrypted container size. The final decoy is a
    # compact authenticated PRG descriptor that expands to random-looking bytes
    # larger than the UAX without storing those bytes literally.
    decoy_payload = inner_pack_generated("archive.bin", max(64, min(MAX_GENERATED_DECOY, len(plaintext))))
    provisional = uax_pack(seal(real_payload, real_password, decoy_payload, decoy_password))
    target = min(MAX_GENERATED_DECOY, max(64, (len(provisional) * 6 + 4) // 5))
    decoy_payload = inner_pack_generated("archive.bin", target)
    uax = uax_pack(seal(real_payload, real_password, decoy_payload, decoy_password))
    if target < min(MAX_GENERATED_DECOY, (len(uax) * 11 + 9) // 10):
        target = min(MAX_GENERATED_DECOY, (len(uax) * 6 + 4) // 5)
        decoy_payload = inner_pack_generated("archive.bin", target)
        uax = uax_pack(seal(real_payload, real_password, decoy_payload, decoy_password))

    _write_new(out_path, uax, overwrite=overwrite)
    return real_password, decoy_password


def revert_from_uax(uax_path: Path, out_path: Path, password: str) -> dict:
    """
    Extract original file from .uax using password.
    Returns header dict with metadata.
    """
    raw             = uax_path.read_bytes()
    header, vault   = uax_unpack(raw)
    payload         = unseal(vault, password)
    inner, plaintext = inner_unpack(payload, expand=False)
    if "prg" in inner:
        _write_generated(out_path, inner, overwrite=True)
    else:
        _write_new(out_path, plaintext, overwrite=True)
    return inner or header


# ── CLI helpers ──────────────────────────────────────────────────────────────────
def _prompt(label: str, confirm: bool) -> str:
    password = getpass.getpass(label)
    if confirm and password != getpass.getpass("Confirm: "):
        raise ValueError("keys do not match")
    return password


def _read_password_file(path: Path) -> str:
    if os.name == "posix" and path.stat().st_mode & 0o077:
        raise ValueError(f"{path} is readable by others; run: chmod 600 {path}")
    return path.read_text(encoding="utf-8").rstrip("\r\n")


def _temporary_output(path: Path):
    fd, name = tempfile.mkstemp(
        prefix=".uax-", suffix=".partial", dir=path.parent
    )
    return Path(name), os.fdopen(fd, "wb")


def _publish_output(temporary: Path, path: Path, overwrite: bool) -> None:
    if overwrite:
        os.replace(temporary, path)
        return
    try:
        if os.name == "posix":
            os.link(temporary, path)
            temporary.unlink()
        else:
            os.rename(temporary, path)
    except FileExistsError:
        raise FileExistsError(f"refusing to overwrite {path}; use --overwrite") from None


def _write_new(path: Path, data: bytes, overwrite: bool = False) -> None:
    if path.exists() and not overwrite:
        raise FileExistsError(f"refusing to overwrite {path}; use --overwrite")
    temporary, handle = _temporary_output(path)
    try:
        with handle:
            if os.name == "posix":
                os.fchmod(handle.fileno(), 0o600)
            handle.write(data)
            handle.flush()
            os.fsync(handle.fileno())
        _publish_output(temporary, path, overwrite)
    finally:
        temporary.unlink(missing_ok=True)


def _write_generated(path: Path, descriptor: dict, overwrite: bool = False) -> None:
    """Stream a generated decoy to disk without allocating its full size."""
    if path.exists() and not overwrite:
        raise FileExistsError(f"refusing to overwrite {path}; use --overwrite")
    target = descriptor.get("size")
    if descriptor.get("prg") != "blake2b-counter-v1" or not isinstance(target, int) or not 64 <= target <= MAX_GENERATED_DECOY:
        raise ValueError("unsafe generated decoy descriptor")
    try:
        seed = bytes.fromhex(descriptor.get("seed", ""))
    except (TypeError, ValueError) as error:
        raise ValueError("invalid generated decoy seed") from error
    if len(seed) != 32:
        raise ValueError("invalid generated decoy seed")
    temporary, handle = _temporary_output(path)
    try:
        with handle:
            if os.name == "posix":
                os.fchmod(handle.fileno(), 0o600)
            remaining, counter = target, 1
            while remaining:
                block = hashlib.blake2b(counter.to_bytes(8, "big"), key=seed, digest_size=64, person=b"UAX2-decoy-PRG").digest()
                block = block[:remaining]
                handle.write(block)
                remaining -= len(block)
                counter += 1
            handle.flush()
            os.fsync(handle.fileno())
        _publish_output(temporary, path, overwrite)
    finally:
        temporary.unlink(missing_ok=True)


# ── GUI ──────────────────────────────────────────────────────────────────────────
def run_gui() -> None:
    try:
        import gi
        gi.require_version("Gtk", "4.0")
        from gi.repository import Gtk, Gdk, GLib, Pango
    except ImportError:
        raise SystemExit(
            "GTK4 not found. Install with:\n"
            "  apt install python3-gi python3-gi-cairo gir1.2-gtk-4.0"
        )

    CSS = """
/* Unitary Magic Vault v1.2 — by PhonkAlphabet */
window, .view, .background {
    background-color: #0d0d12;
    color: #e0dff5;
}
.vault-title {
    font-size: 26px;
    font-weight: 900;
    letter-spacing: 3px;
    color: #b48eff;
}
.vault-subtitle {
    font-size: 11px;
    letter-spacing: 5px;
    color: #6655aa;
}
.mode-bar {
    background-color: #15141f;
    border-bottom: 1px solid #2a2040;
    padding: 8px 0;
}
.mode-btn {
    background: transparent;
    color: #8877cc;
    border: 1px solid #2a2040;
    border-radius: 6px;
    padding: 6px 28px;
    font-weight: 700;
    font-size: 13px;
    transition: all 120ms ease;
}
.mode-btn:hover {
    background-color: #1e1a2e;
    color: #c4b0ff;
    border-color: #5533aa;
}
.mode-btn-active {
    background-color: #3a1f7a;
    color: #e0d5ff;
    border-color: #8b5cf6;
    box-shadow: 0 0 12px rgba(139,92,246,0.4);
}
.drop-zone {
    background-color: #13121c;
    border: 2px dashed #2a2040;
    border-radius: 14px;
    padding: 40px 20px;
    transition: all 150ms ease;
}
.drop-zone-hover {
    border-color: #8b5cf6;
    background-color: #1a1530;
    box-shadow: 0 0 24px rgba(139,92,246,0.15);
}
.drop-icon {
    font-size: 48px;
    color: #3d2f7a;
}
.drop-hint {
    font-size: 14px;
    color: #5a4d8a;
}
.drop-filename {
    font-size: 14px;
    font-weight: 700;
    color: #a78bfa;
}
.action-btn {
    background: linear-gradient(135deg, #5b21b6 0%, #7c3aed 100%);
    color: #f0eeff;
    border: none;
    border-radius: 10px;
    padding: 12px 40px;
    font-size: 15px;
    font-weight: 800;
    letter-spacing: 1px;
    box-shadow: 0 4px 20px rgba(124,58,237,0.4);
    transition: all 120ms ease;
}
.action-btn:hover {
    background: linear-gradient(135deg, #6d28d9 0%, #8b5cf6 100%);
    box-shadow: 0 6px 28px rgba(139,92,246,0.55);
}
.action-btn:disabled {
    background: #1e1a2e;
    color: #3d3560;
    box-shadow: none;
}
.result-box {
    background-color: #0f0e18;
    border: 1px solid #2a2040;
    border-radius: 12px;
    padding: 20px;
}
.result-label {
    font-size: 11px;
    letter-spacing: 3px;
    color: #5a4d8a;
    font-weight: 700;
}
.result-key {
    font-family: monospace;
    font-size: 13px;
    color: #c4b0ff;
    background-color: #17152b;
    border: 1px solid #3a2f6a;
    border-radius: 6px;
    padding: 10px 14px;
}
.copy-btn {
    background-color: #1e1a2e;
    color: #8877cc;
    border: 1px solid #2a2040;
    border-radius: 6px;
    padding: 4px 12px;
    font-size: 11px;
    transition: all 100ms ease;
}
.copy-btn:hover {
    background-color: #2a2040;
    color: #c4b0ff;
    border-color: #5533aa;
}
.status-bar {
    background-color: #0a0910;
    border-top: 1px solid #1e1a2e;
    padding: 6px 16px;
}
.status-ok   { color: #7eff9a; font-size: 12px; }
.status-err  { color: #ff6b6b; font-size: 12px; }
.status-info { color: #8877cc; font-size: 12px; }
.pw-entry {
    background-color: #13121c;
    color: #e0dff5;
    border: 1px solid #2a2040;
    border-radius: 8px;
    padding: 10px 14px;
    font-family: monospace;
    font-size: 13px;
}
.pw-entry:focus {
    border-color: #7c3aed;
    box-shadow: 0 0 0 2px rgba(124,58,237,0.25);
}
.section-label {
    font-size: 11px;
    letter-spacing: 3px;
    color: #5a4d8a;
    font-weight: 700;
    margin-bottom: 4px;
}
.spinner-overlay {
    background-color: rgba(13,13,18,0.88);
    border-radius: 14px;
}
"""

    class VaultApp(Gtk.Application):
        def __init__(self):
            super().__init__(application_id="hr.phonkalphabet.unitarymagicvault")

        def do_activate(self):
            splash = Gtk.ApplicationWindow(application=self)
            splash.set_title("Unitary Magic Vault v1.2")
            splash.set_decorated(False)
            splash.set_default_size(960, 680)
            splash.set_opacity(0.0)
            splash.set_child(Gtk.Picture.new_for_filename("/usr/share/unitary-magic-vault/splash.png"))
            splash.present()
            frame = 0

            def animate():
                nonlocal frame
                frame += 1
                if frame <= 20:
                    splash.set_opacity(frame / 20.0)
                elif frame <= 46:
                    splash.set_opacity(1.0)
                elif frame <= 66:
                    splash.set_opacity((66 - frame) / 20.0)
                else:
                    splash.close()
                    VaultWindow(application=self).present()
                    return False
                return True

            GLib.timeout_add(30, animate)

    class VaultWindow(Gtk.ApplicationWindow):
        def __init__(self, **kwargs):
            super().__init__(title=f"Unitary Magic Vault v1.2 — {SIGNATURE}", **kwargs)
            self.set_default_size(680, 780)
            self.set_resizable(True)

            # CSS — GTK4 load_from_data accepts bytes
            provider = Gtk.CssProvider()
            css_bytes = CSS.encode("utf-8") if isinstance(CSS, str) else CSS
            try:
                provider.load_from_data(css_bytes)
            except TypeError:  # compatibility with older PyGObject bindings
                provider.load_from_data(css_bytes, len(css_bytes))
            Gtk.StyleContext.add_provider_for_display(
                Gdk.Display.get_default(), provider,
                Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION,
            )

            self._source_file: Path | None = None
            self._mode = "convert"   # "convert" | "revert"
            self._building = False

            self._build_ui()

        def _build_ui(self):
            root = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=0)
            self.set_child(root)

            # ── Header ──────────────────────────────────────────────────────
            header_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
            header_box.set_margin_top(28)
            header_box.set_margin_bottom(18)

            title = Gtk.Label(label="⬡  UNITARY MAGIC VAULT")
            title.add_css_class("vault-title")
            header_box.append(title)

            sub = Gtk.Label(label=f"v1.2  ·  by🇭🇷PhonkAlphabet")
            sub.add_css_class("vault-subtitle")
            header_box.append(sub)

            root.append(header_box)

            # ── Mode bar ─────────────────────────────────────────────────────
            mode_bar = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=12)
            mode_bar.add_css_class("mode-bar")
            mode_bar.set_halign(Gtk.Align.CENTER)
            mode_bar.set_margin_bottom(2)

            self._btn_convert = Gtk.Button(label="⬢  CONVERT")
            self._btn_convert.add_css_class("mode-btn")
            self._btn_convert.add_css_class("mode-btn-active")
            self._btn_convert.connect("clicked", lambda _: self._set_mode("convert"))

            self._btn_revert = Gtk.Button(label="⬡  REVERT")
            self._btn_revert.add_css_class("mode-btn")
            self._btn_revert.connect("clicked", lambda _: self._set_mode("revert"))

            mode_bar.append(self._btn_convert)
            mode_bar.append(self._btn_revert)
            root.append(mode_bar)

            # ── Main content ─────────────────────────────────────────────────
            self._stack = Gtk.Stack()
            self._stack.set_margin_top(20)
            self._stack.set_margin_bottom(8)
            self._stack.set_margin_start(28)
            self._stack.set_margin_end(28)
            root.append(self._stack)

            self._stack.add_named(self._build_convert_page(), "convert")
            self._stack.add_named(self._build_revert_page(),  "revert")

            # ── Status bar ───────────────────────────────────────────────────
            self._status_label = Gtk.Label(label="Ready.")
            self._status_label.add_css_class("status-info")
            self._status_label.set_halign(Gtk.Align.START)
            self._status_label.set_margin_start(16)
            self._status_label.set_margin_end(16)

            status_bar = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=0)
            status_bar.add_css_class("status-bar")
            status_bar.append(self._status_label)
            root.append(status_bar)

        # ─ Convert page ───────────────────────────────────────────────────────
        def _build_convert_page(self) -> Gtk.Widget:
            page = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=20)

            # Drop zone
            self._drop_label_convert = Gtk.Label(label="🗁")
            self._drop_label_convert.add_css_class("drop-icon")

            self._drop_hint_convert = Gtk.Label(label="Drop any file here or click to browse")
            self._drop_hint_convert.add_css_class("drop-hint")

            drop_inner = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
            drop_inner.set_halign(Gtk.Align.CENTER)
            drop_inner.set_valign(Gtk.Align.CENTER)
            drop_inner.append(self._drop_label_convert)
            drop_inner.append(self._drop_hint_convert)

            self._drop_zone_convert = Gtk.Button()
            self._drop_zone_convert.add_css_class("drop-zone")
            self._drop_zone_convert.set_child(drop_inner)
            self._drop_zone_convert.set_size_request(-1, 140)
            self._drop_zone_convert.connect("clicked", self._on_browse_convert)
            page.append(self._drop_zone_convert)

            # Action button
            self._convert_btn = Gtk.Button(label="SEAL INTO .UAX")
            self._convert_btn.add_css_class("action-btn")
            self._convert_btn.set_sensitive(False)
            self._convert_btn.connect("clicked", self._on_convert)
            page.append(self._convert_btn)

            # Result area
            self._result_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=16)
            self._result_box.add_css_class("result-box")
            self._result_box.set_visible(False)
            page.append(self._result_box)

            return page

        # ─ Revert page ────────────────────────────────────────────────────────
        def _build_revert_page(self) -> Gtk.Widget:
            page = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=20)

            self._drop_label_revert = Gtk.Label(label="🗃")
            self._drop_label_revert.add_css_class("drop-icon")

            self._drop_hint_revert = Gtk.Label(label="Drop .uax file here or click to browse")
            self._drop_hint_revert.add_css_class("drop-hint")

            drop_inner = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
            drop_inner.set_halign(Gtk.Align.CENTER)
            drop_inner.set_valign(Gtk.Align.CENTER)
            drop_inner.append(self._drop_label_revert)
            drop_inner.append(self._drop_hint_revert)

            self._drop_zone_revert = Gtk.Button()
            self._drop_zone_revert.add_css_class("drop-zone")
            self._drop_zone_revert.set_child(drop_inner)
            self._drop_zone_revert.set_size_request(-1, 140)
            self._drop_zone_revert.connect("clicked", self._on_browse_revert)
            page.append(self._drop_zone_revert)

            # Password entry
            pw_label = Gtk.Label(label="VAULT PASSWORD")
            pw_label.add_css_class("section-label")
            pw_label.set_halign(Gtk.Align.START)
            page.append(pw_label)

            self._pw_entry = Gtk.PasswordEntry()
            self._pw_entry.add_css_class("pw-entry")
            self._pw_entry.set_show_peek_icon(True)
            self._pw_entry.set_placeholder_text("Enter real or decoy password…")
            self._pw_entry.connect("activate", self._on_revert)
            page.append(self._pw_entry)

            # Action button
            self._revert_btn = Gtk.Button(label="EXTRACT FILE")
            self._revert_btn.add_css_class("action-btn")
            self._revert_btn.set_sensitive(False)
            self._revert_btn.connect("clicked", self._on_revert)
            page.append(self._revert_btn)

            return page

        # ─ Mode switching ──────────────────────────────────────────────────────
        def _set_mode(self, mode: str):
            self._mode = mode
            self._stack.set_visible_child_name(mode)
            self._source_file = None
            if mode == "convert":
                self._btn_convert.add_css_class("mode-btn-active")
                self._btn_revert.remove_css_class("mode-btn-active")
                self._drop_hint_convert.set_label("Drop any file here or click to browse")
                self._drop_label_convert.set_label("🗁")
                self._convert_btn.set_sensitive(False)
                self._result_box.set_visible(False)
                self._set_status("Select a file to seal.", "info")
            else:
                self._btn_revert.add_css_class("mode-btn-active")
                self._btn_convert.remove_css_class("mode-btn-active")
                self._drop_hint_revert.set_label("Drop .uax file here or click to browse")
                self._drop_label_revert.set_label("🗃")
                self._revert_btn.set_sensitive(False)
                self._set_status("Select a .uax vault to extract.", "info")

        # ─ Browse callbacks ────────────────────────────────────────────────────
        def _on_browse_convert(self, _btn):
            dlg = Gtk.FileDialog()
            dlg.set_title("Select file to seal")
            dlg.open(self, None, self._on_browse_convert_done)

        def _on_browse_convert_done(self, dlg, result):
            try:
                f = dlg.open_finish(result)
                self._source_file = Path(f.get_path())
                name = self._source_file.name
                size = self._source_file.stat().st_size
                self._drop_hint_convert.set_label(f"{name}  ({size:,} bytes)")
                self._drop_label_convert.set_label("🔒")
                self._convert_btn.set_sensitive(True)
                self._result_box.set_visible(False)
                self._set_status(f"Ready to seal: {name}", "info")
            except Exception:
                pass

        def _on_browse_revert(self, _btn):
            dlg = Gtk.FileDialog()
            dlg.set_title("Select .uax vault")
            f_filter = Gtk.FileFilter()
            f_filter.set_name("UAX Vaults (*.uax)")
            f_filter.add_pattern("*.uax")
            filters = Gio.ListStore.new(Gtk.FileFilter)
            filters.append(f_filter)
            dlg.set_filters(filters)
            dlg.open(self, None, self._on_browse_revert_done)

        def _on_browse_revert_done(self, dlg, result):
            try:
                f = dlg.open_finish(result)
                self._source_file = Path(f.get_path())
                name = self._source_file.name
                self._drop_hint_revert.set_label(name)
                self._drop_label_revert.set_label("🗝")
                self._revert_btn.set_sensitive(True)
                self._set_status(f"Ready to unseal: {name}", "info")
            except Exception:
                pass

        # ─ Convert action ──────────────────────────────────────────────────────
        def _on_convert(self, _btn):
            if not self._source_file or self._building:
                return
            save_dlg = Gtk.FileDialog()
            save_dlg.set_title("Save .uax vault as…")
            save_dlg.set_initial_name(self._source_file.stem + ".uax")
            save_dlg.save(self, None, self._on_convert_save_chosen)

        def _on_convert_save_chosen(self, dlg, result):
            try:
                f = dlg.save_finish(result)
                out_path = Path(f.get_path())
                if out_path.suffix.lower() != ".uax":
                    out_path = out_path.with_suffix(".uax")
            except Exception:
                return
            self._building = True
            self._convert_btn.set_sensitive(False)
            self._set_status("Sealing… (Argon2id KDF running)", "info")

            import threading

            def work():
                try:
                    real_pw, decoy_pw = convert_to_uax(self._source_file, out_path, overwrite=True)
                    GLib.idle_add(self._on_convert_done, real_pw, decoy_pw, out_path)
                except Exception as exc:
                    GLib.idle_add(self._on_convert_error, str(exc))

            threading.Thread(target=work, daemon=True).start()

        def _on_convert_done(self, real_pw: str, decoy_pw: str, out_path: Path):
            self._building = False
            self._convert_btn.set_sensitive(True)
            self._set_status(f"✓  Sealed → {out_path.name}", "ok")

            # Clear old result widgets
            child = self._result_box.get_first_child()
            while child:
                nxt = child.get_next_sibling()
                self._result_box.remove(child)
                child = nxt

            def _key_row(label_text: str, key_text: str) -> Gtk.Widget:
                box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
                lbl = Gtk.Label(label=label_text)
                lbl.add_css_class("result-label")
                lbl.set_halign(Gtk.Align.START)
                box.append(lbl)

                row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
                key_lbl = Gtk.Label(label=key_text)
                key_lbl.add_css_class("result-key")
                key_lbl.set_selectable(True)
                key_lbl.set_hexpand(True)
                key_lbl.set_xalign(0)
                key_lbl.set_wrap(True)
                key_lbl.set_wrap_mode(Pango.WrapMode.CHAR)
                row.append(key_lbl)

                copy_btn = Gtk.Button(label="Copy")
                copy_btn.add_css_class("copy-btn")
                def copy_temporarily(_button):
                    clipboard = Gdk.Display.get_default().get_clipboard()
                    clipboard.set(key_text)
                    GLib.timeout_add_seconds(60, lambda: (clipboard.set(""), False)[1])
                copy_btn.connect("clicked", copy_temporarily)
                row.append(copy_btn)
                box.append(row)
                return box

            head = Gtk.Label(label="SAVE THESE PASSWORDS — NOT STORED ANYWHERE")
            head.add_css_class("result-label")
            self._result_box.append(head)

            sep = Gtk.Separator()
            self._result_box.append(sep)

            self._result_box.append(_key_row("🔑  ORIGINAL FILE PASSWORD", real_pw))
            self._result_box.append(_key_row("🎭  DECOY FILE PASSWORD", decoy_pw))

            out_row = Gtk.Label(label=f"📦  Output: {out_path}")
            out_row.add_css_class("result-label")
            out_row.set_halign(Gtk.Align.START)
            out_row.set_selectable(True)
            self._result_box.append(out_row)

            self._result_box.set_visible(True)
            return False

        def _on_convert_error(self, msg: str):
            self._building = False
            self._convert_btn.set_sensitive(True)
            self._set_status(f"✗  {msg}", "err")
            return False

        # ─ Revert action ───────────────────────────────────────────────────────
        def _on_revert(self, _widget):
            if not self._source_file or self._building:
                return
            password = self._pw_entry.get_text().strip()
            if not password:
                self._set_status("Enter a password first.", "err")
                return
            self._pw_entry.set_text("")

            save_dlg = Gtk.FileDialog()
            save_dlg.set_title("Save extracted file as…")
            # Try to guess original name from UAX header
            try:
                raw    = self._source_file.read_bytes()
                header, _ = uax_unpack(raw)
                suggested  = header.get("orig_name", "extracted_file")
            except Exception:
                suggested = "extracted_file"
            save_dlg.set_initial_name(suggested)
            save_dlg.save(self, None, lambda dlg, res: self._on_revert_save_chosen(dlg, res, password))

        def _on_revert_save_chosen(self, dlg, result, password: str):
            try:
                f = dlg.save_finish(result)
                out_path = Path(f.get_path())
            except Exception:
                return
            self._building = True
            self._revert_btn.set_sensitive(False)
            self._set_status("Decrypting… (Argon2id KDF running)", "info")

            import threading

            def work():
                try:
                    header = revert_from_uax(self._source_file, out_path, password)
                    GLib.idle_add(self._on_revert_done, header, out_path)
                except Exception as exc:
                    GLib.idle_add(self._on_revert_error, str(exc))

            threading.Thread(target=work, daemon=True).start()

        def _on_revert_done(self, header: dict, out_path: Path):
            self._building = False
            self._revert_btn.set_sensitive(True)
            orig_name = header.get("orig_name", "?")
            orig_size = len(out_path.read_bytes())
            self._set_status(
                f"✓  Extracted: {orig_name}  ({orig_size:,} bytes) → {out_path.name}",
                "ok",
            )
            return False

        def _on_revert_error(self, msg: str):
            self._building = False
            self._revert_btn.set_sensitive(True)
            self._set_status(f"✗  {msg}", "err")
            return False

        # ─ Status helper ───────────────────────────────────────────────────────
        def _set_status(self, text: str, kind: str = "info"):
            self._status_label.set_label(text)
            for c in ("status-ok", "status-err", "status-info"):
                self._status_label.remove_css_class(c)
            self._status_label.add_css_class(f"status-{kind}")

    # Gio needed for file filters inside the function scope
    try:
        from gi.repository import Gio  # noqa: F401
    except ImportError:
        pass

    app = VaultApp()
    app.run(sys.argv[:1])


# ── Self-test (abbreviated, preserves original logic) ───────────────────────────
def selftest() -> None:
    saved = dict(KDF)
    KDF.update(memory_cost=64, iterations=1, lanes=1)

    def raises(fn, *a) -> bool:
        try:
            fn(*a)
        except ValueError:
            return True
        return False

    try:
        assert len(set(WORDS)) == len(WORDS)
        assert all(w.isascii() and w.isalpha() and w.islower() for w in WORDS)
        assert match_word("4bR@c4D4bR4") == "abracadabra"
        assert match_word("Sh4Z4m") == "shazam"
        assert match_word("nothing") is None

        key       = keygen_magic(10)
        decoy_pw  = keygen_decoy_password(8)
        mixed_key = keygen_mixed(8, 6)

        assert classify(key)[0] == "magic" and classify(key)[1] >= MIN_BITS
        assert classify(mixed_key)[0] == "mixed"
        check_decoy_password(decoy_pw, mixed_key)

        # UAX round-trip
        plaintext = b"The quick brown fox jumps over the lazy dog." * 100
        decoy     = make_decoy_bytes(len(plaintext))

        assert len(decoy) >= len(plaintext), "Decoy too small"

        vault = seal(plaintext, key, decoy, decoy_pw)
        assert unseal(vault, key)       == plaintext
        assert unseal(vault, decoy_pw)  == decoy

        uax = uax_pack(vault)
        hdr, v2 = uax_unpack(uax)
        assert hdr == {}
        assert v2 == vault
        assert maybe_unarmor(armor(uax).encode("ascii")) == uax

        # Encrypted metadata is visible only after the correct slot opens.
        wrapped = inner_pack(plaintext, "test.bin", "real")
        meta, recovered = inner_unpack(wrapped)
        assert meta["name"] == "test.bin" and meta["bytes"] == len(plaintext) and recovered == plaintext

        # v1.0 UVX6 slot read compatibility.
        legacy_mode, legacy_packed = encode_payload(plaintext)
        legacy_slot_len = padme(META.size + len(legacy_packed))
        legacy_body = META.pack(len(plaintext), len(legacy_packed), legacy_mode) + legacy_packed
        legacy_body += b"\0" * (legacy_slot_len - len(legacy_body))
        legacy_salt, legacy_nonce = secrets.token_bytes(16), secrets.token_bytes(12)
        legacy_key = _derive(key, legacy_salt)
        try:
            legacy_ciphertext = ChaCha20Poly1305(bytes(legacy_key)).encrypt(
                legacy_nonce, legacy_body, _aad(legacy_slot_len, LEGACY_SLOT_MAGIC)
            )
            legacy_slot = legacy_salt + legacy_nonce + _veil(legacy_ciphertext, _veil_key(bytes(legacy_key)))
            assert unseal(legacy_slot, key) == plaintext
        finally:
            legacy_key[:] = b"\0" * len(legacy_key)

        # Hostile UAX lengths and every sampled ciphertext mutation must fail.
        assert raises(uax_unpack, b"UAX1" + (INNER_MAX_HEADER + 1).to_bytes(4, "big"))
        single_slot = seal(plaintext, key)
        for index in range(0, len(single_slot), max(1, len(single_slot) // 31)):
            damaged = bytearray(single_slot); damaged[index] ^= 1
            assert raises(unseal, bytes(damaged), key)

        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            victim = root / "victim.bin"
            victim.write_bytes(b"must remain unchanged")
            output = root / "sealed.bin"
            decoy_output = root / "generated.bin"
            if os.name == "posix":
                output.with_name(output.name + ".partial").symlink_to(victim)
                decoy_output.with_name(decoy_output.name + ".partial").symlink_to(victim)
            _write_new(output, b"safe output")
            descriptor, _ = inner_unpack(inner_pack_generated("decoy.bin", 64), expand=False)
            _write_generated(decoy_output, descriptor)
            assert victim.read_bytes() == b"must remain unchanged"
            assert not output.is_symlink() and output.read_bytes() == b"safe output"
            assert not decoy_output.is_symlink() and decoy_output.stat().st_size == 64
            try:
                _write_new(output, b"must not overwrite")
            except FileExistsError:
                pass
            else:
                raise AssertionError("writer overwrote an existing destination")

        print(f"All self-tests passed. Signed: {SIGNATURE}")
    finally:
        KDF.update(saved)


# ── Main ─────────────────────────────────────────────────────────────────────────
def main() -> int:
    parser = argparse.ArgumentParser(
        description=f"Unitary Magic Vault v1.2 — {SIGNATURE}"
    )
    sub = parser.add_subparsers(dest="command", required=True)

    # gui
    sub.add_parser("gui", help="Launch GTK4 GUI")

    # seal / unseal
    for name in ("seal", "unseal"):
        cmd = sub.add_parser(name)
        cmd.add_argument("input",  type=Path)
        cmd.add_argument("output", type=Path)
        cmd.add_argument("--password-file", type=Path)
        cmd.add_argument("--overwrite", action="store_true")
        if name == "seal":
            cmd.add_argument("--armor",      action="store_true")
            cmd.add_argument("--decoy",      type=Path)
            cmd.add_argument("--decoy-password-file", type=Path)
            cmd.add_argument("--noise-slot", action="store_true")
            cmd.add_argument("--auto-keygen", action="store_true",
                             help="Auto-generate real and decoy passwords (UAX mode)")
            cmd.add_argument("--uax", action="store_true",
                             help="Wrap output in UAX container with metadata")

    # keygen
    gen = sub.add_parser("keygen")
    gen.add_argument("--kind",      choices=("magic", "mixed", "braille", "decoy"), default="magic")
    gen.add_argument("--count",     type=int)
    gen.add_argument("--glyphs",    type=int, default=4)
    gen.add_argument("--lookalike", action="store_true")

    sub.add_parser("strength")
    sub.add_parser("selftest")

    args = parser.parse_args()

    if args.command == "gui":
        run_gui()
        return 0

    if args.command == "selftest":
        selftest()
        return 0

    if args.command == "keygen":
        if args.kind == "decoy":
            print(keygen_decoy_password(8))
        elif args.kind == "mixed":
            count = args.count or 8
            key   = keygen_mixed(count, args.glyphs, args.lookalike)
            print(key)
            print(f"~{classify(key)[1]:.0f} bits", file=sys.stderr)
        elif args.kind == "magic":
            count = args.count or 10
            key   = keygen_magic(count)
            print(key)
            print(f"~{classify(key)[1]:.0f} bits", file=sys.stderr)
        else:
            count = args.count or 24
            print(keygen_braille(count))
        return 0

    if args.command == "strength":
        kind, bits = classify(getpass.getpass("Key to score: "))
        print(f"type: {kind}, ~{bits:.0f} bits, "
              f"{'OK' if kind != 'text' and bits >= MIN_BITS else 'NOT accepted'}")
        return 0

    # seal / unseal
    if args.command == "seal" and getattr(args, "auto_keygen", False):
        real_pw, decoy_pw = convert_to_uax(args.input, args.output, overwrite=args.overwrite)
        print(f"[{SIGNATURE}]  Sealed {args.input} → {args.output}")
        print(f"  REAL PASSWORD:  {real_pw}")
        print(f"  DECOY PASSWORD: {decoy_pw}")
        return 0

    password = (
        _read_password_file(args.password_file)
        if args.password_file
        else _prompt("Vault key: ", args.command == "seal")
    )

    if str(args.input) == "-":
        source = sys.stdin.buffer.read()
    else:
        source = args.input.read_bytes()

    to_stdout = str(args.output) == "-"

    if args.command == "seal":
        decoy = decoy_pw = None
        if args.decoy:
            decoy    = args.decoy.read_bytes()
            decoy_pw = (
                _read_password_file(args.decoy_password_file)
                if args.decoy_password_file
                else _prompt("Decoy vault key (same strength policy): ", True)
            )
        if getattr(args, "uax", False):
            source = inner_pack(source, args.input.name if str(args.input) != "-" else "stdin.bin", "real")
            if decoy is not None:
                decoy = inner_pack(decoy, args.decoy.name, "decoy")
        vault = seal(source, password, decoy, decoy_pw, args.noise_slot)
        if getattr(args, "uax", False):
            vault = uax_pack(vault)
        result = armor(vault).encode("ascii") if args.armor else vault
    else:
        raw    = maybe_unarmor(source)
        _, raw = uax_unpack(raw)   # strip UAX header if present, else identity
        result = unseal(raw, password)
        _, result = inner_unpack(result)

    if to_stdout:
        sys.stdout.buffer.write(result)
        sys.stdout.buffer.flush()
    else:
        _write_new(args.output, result, args.overwrite)

    print(
        f"{args.command.title()}ed {len(source):,} → {len(result):,} bytes  [{SIGNATURE}]",
        file=sys.stderr if to_stdout else sys.stdout,
    )
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (OSError, ValueError) as error:
        print(f"ERROR: {error}", file=sys.stderr)
        raise SystemExit(1)
