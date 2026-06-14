from __future__ import annotations

import hashlib
import re
from pathlib import Path
from typing import Protocol

from config import save_password_file


class MT5CredentialsLike(Protocol):
    login: int
    password: str
    server: str


def erase_legacy_password_file(password_file: str | Path | None, logger: object | None = None) -> None:
    legacy_path = str(password_file or "").strip()
    if not legacy_path:
        return
    target = Path(legacy_path)
    if not target.exists():
        return
    try:
        target.unlink()
        if logger is not None:
            logger.info("Removed legacy MT5 password file %s", target)
    except Exception:
        try:
            target.write_text("", encoding="utf-8")
            if logger is not None:
                logger.info("Cleared legacy MT5 password file %s", target)
        except Exception as exc:
            if logger is not None:
                logger.debug("Could not clear legacy MT5 password file %s: %s", target, exc)


def read_text_with_detected_encoding(path: Path) -> tuple[str, str]:
    raw = path.read_bytes()
    if raw.startswith((b"\xff\xfe", b"\xfe\xff")):
        return raw.decode("utf-16", errors="ignore"), "utf-16"
    if raw.startswith(b"\xef\xbb\xbf"):
        return raw.decode("utf-8-sig", errors="ignore"), "utf-8-sig"

    sample = raw[:4096]
    if sample:
        even_nuls = sample[0::2].count(0)
        odd_nuls = sample[1::2].count(0)
        if odd_nuls > max(4, len(sample[1::2]) * 0.20) or even_nuls > max(4, len(sample[0::2]) * 0.20):
            encoding = "utf-16-le" if odd_nuls >= even_nuls else "utf-16-be"
            return raw.decode(encoding, errors="ignore"), encoding

    for encoding in ("utf-8", "cp1251", "latin-1"):
        try:
            return raw.decode(encoding), encoding
        except Exception:
            continue
    return raw.decode("utf-8", errors="ignore"), "utf-8"


def write_mt5_unicode_file(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    normalized = str(text).replace("\r\n", "\n").replace("\r", "\n").replace("\n", "\r\n")
    path.write_text(normalized, encoding="utf-16")


def upsert_ini_key(text: str, section: str, key: str, value: str) -> str:
    pattern = re.compile(rf"(?ms)(^\[{re.escape(section)}\]\r?\n)(.*?)(?=^\[|\Z)")
    match = pattern.search(text)
    if match:
        block = match.group(2)
        key_pattern = re.compile(rf"(?mi)^({re.escape(key)}=).*$")
        if key_pattern.search(block):
            block = key_pattern.sub(lambda item: f"{item.group(1)}{value}", block)
        else:
            if block and not block.endswith(("\n", "\r")):
                block += "\n"
            block += f"{key}={value}\n"
        return text[: match.start(2)] + block + text[match.end(2) :]
    suffix = "" if not text or text.endswith(("\n", "\r")) else "\n"
    return f"{text}{suffix}[{section}]\n{key}={value}\n"


def sync_terminal_runtime_credentials(
    terminal_path: str,
    credentials: MT5CredentialsLike,
    *,
    purge_state: bool = False,
    logger: object | None = None,
) -> None:
    terminal_root = Path(terminal_path).parent
    save_password_file(terminal_root / "password.txt", credentials)
    common_ini = terminal_root / "Config" / "common.ini"
    common_ini.parent.mkdir(parents=True, exist_ok=True)
    if common_ini.exists():
        content, _encoding = read_text_with_detected_encoding(common_ini)
    else:
        content = "[Common]\n"
    updated = upsert_ini_key(content, "Common", "Login", str(int(credentials.login)))
    updated = upsert_ini_key(updated, "Common", "Server", str(credentials.server))
    updated = upsert_ini_key(updated, "Common", "Password", str(credentials.password))
    write_mt5_unicode_file(common_ini, updated)
    if purge_state:
        for relative_path in (Path("Config") / "accounts.dat", Path("Config") / "terminal.dat"):
            target = terminal_root / relative_path
            if target.exists():
                try:
                    target.unlink()
                except Exception as exc:
                    if logger is not None:
                        logger.debug("Could not purge MT5 runtime state %s: %s", target, exc)


def file_sha256(path: str | Path) -> str:
    digest = hashlib.sha256()
    with Path(path).open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()
