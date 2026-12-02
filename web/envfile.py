"""Read/write the mounted .env file the UI owns.

Job modules capture env vars into module-level constants at import time, so
mutating os.environ at runtime would change nothing. The UI therefore edits a
FILE and reports that a restart is required, rather than pretending an edit
takes effect live.
"""

import os
import re

SECRET_PATTERN = re.compile(
    r"(PASS|PASSWORD|TOKEN|SECRET|SIGNATURE|KEY|WEBHOOK|USERNAME|USER|EMAIL)",
    re.IGNORECASE,
)
MASK = "•" * 18

_LINE = re.compile(r"^\s*(?:export\s+)?([A-Za-z_][A-Za-z0-9_]*)\s*=\s*(.*)$")


def is_secret(key: str) -> bool:
    return bool(SECRET_PATTERN.search(key))


_ESCAPES = {
    "\\": "\\\\",
    '"': '\\"',
    "\n": "\\n",
    "\r": "\\r",
    "\x0b": "\\x0b",
    "\x0c": "\\x0c",
    "\x85": "\\x85",
    "\u2028": "\\u2028",
    "\u2029": "\\u2029",
}

_UNESCAPE_RE = re.compile(r"\\(u[0-9a-fA-F]{4}|x[0-9a-fA-F]{2}|.)")

_SIMPLE_UNESCAPES = {"n": "\n", "r": "\r", '"': '"', "\\": "\\"}


def _needs_escaping(value: str) -> bool:
    """True when a value cannot survive plain line-based quoting.

    Derived from str.splitlines() (what parse_env uses) rather than a
    hand-listed character set, which would drift from it: splitlines() also
    breaks on \\x0b, \\x0c, \\x85, \\u2028 and \\u2029.
    """
    if "\\" in value or '"' in value:
        return True
    lines = value.splitlines()
    if len(lines) > 1:
        return True
    # A trailing separator yields one line but still breaks the format.
    return bool(lines) and lines[0] != value


def _decode_escapes(inner: str) -> str:
    def sub(match):
        token = match.group(1)
        if token.startswith("u") or token.startswith("x"):
            try:
                return chr(int(token[1:], 16))
            except ValueError:
                return "\\" + token
        return _SIMPLE_UNESCAPES.get(token, "\\" + token)

    return _UNESCAPE_RE.sub(sub, inner)


def _unquote(value: str) -> str:
    """Inverse of _format_value.

    Only a $"..." value is unescaped. A plain "..." or '...' value is taken
    literally, so hand-written files (Windows paths, regexes) are never
    mangled. Known limitation: a hand-written value that itself starts with
    $" and ends with " (which no known credential in this project does) will
    still be misread as ours, since the marker cannot be told apart from
    literal content without a format change.
    """
    value = value.strip()
    if value.startswith('$"') and value.endswith('"') and len(value) >= 3:
        return _decode_escapes(value[2:-1])
    if len(value) >= 2 and value[0] == value[-1] and value[0] in ("'", '"'):
        return value[1:-1]
    return value


def parse_env(text: str) -> dict[str, str]:
    """Parse KEY=VALUE lines, ignoring comments, blanks, and malformed lines."""
    out: dict[str, str] = {}
    for line in text.splitlines():
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        match = _LINE.match(line)
        if match:
            out[match.group(1)] = _unquote(match.group(2))
    return out


def load_env(path: str) -> tuple[dict[str, str], bool]:
    """Return (values, writable). Missing file or dir means read-only mode."""
    try:
        with open(path, encoding="utf-8") as fh:
            return parse_env(fh.read()), True
    except (OSError, UnicodeDecodeError):
        return {}, False


def env_view(path: str) -> list[dict]:
    """Rows for the environment page: file value, live value, mask, pending."""
    file_values, _ = load_env(path)
    others = sorted((set(file_values) | set(os.environ)) - set(EDITABLE))
    rows = []
    for key in [*EDITABLE, *others]:
        if key in NEVER_SHOWN:
            continue
        if key not in file_values and key not in EDITABLE and not _is_app_key(key):
            continue
        file_value = file_values.get(key, "")
        live_value = os.environ.get(key, "")
        secret = is_secret(key)
        rows.append({
            "key": key,
            "file_value": file_value,
            "live_value": live_value,
            "secret": secret,
            # Presence in the file, not truthiness: a key explicitly set empty
            # still differs from a non-empty live value, and a restart would
            # apply that emptiness.
            "pending": key in file_values and file_value != live_value,
            "display": MASK if secret else (file_value or live_value),
            "editable": key in EDITABLE,
            # Set by the compose file's environment: and not in this file.
            # Compose wins over env_file, so a value saved here would never apply.
            "compose": key not in file_values and bool(live_value),
        })
    return rows


# Never surfaced in the panel: these are the panel's OWN credentials, supplied
# by the environment (compose / .env at deploy time) and never part of the
# panel's editable surface. Editing them from inside the panel would let a
# session change the password that gates it, or rotate the key that signs it.
NEVER_SHOWN = ("UI_PASSWORD", "UI_SECRET_KEY")

# The only names the panel may write. Anything else in the file is shown
# read-only: an arbitrary variable (GIT_CONFIG_*, LD_PRELOAD, PYTHONPATH...)
# set from a browser session would run code at the next restart.
EDITABLE = ("GITEA_URL", "GITEA_USERNAME", "GITEA_TOKEN", "KEEP_ARCHIVES",
            "DISCORD_WEBHOOK_URL", "HC_REPOS_URL")

_APP_PREFIXES = ("GITEA_", "DISCORD_", "HC_", "UI_")
_APP_EXACT = ("OVERRIDES_CONFIG",)


def _is_app_key(key: str) -> bool:
    """Filter os.environ down to this app's variables, not the whole shell."""
    return key in _APP_EXACT or key.startswith(_APP_PREFIXES)


def _format_value(value: str) -> str:
    """Serialize a value so parse_env recovers it byte for byte.

    Values needing escapes are written with a $"..." marker and unescaped on
    read. A value that merely LOOKS like the marker is also written escaped, so
    a $"..." line on disk is always ours and a hand-written "C:\\path" is never
    unescaped.
    """
    if _needs_escaping(value) or value.startswith('$"'):
        return '$"' + "".join(_ESCAPES.get(ch, ch) for ch in value) + '"'
    if value == "" or re.search(r"[\s#']", value):
        return f'"{value}"'
    return value


def save_env(path: str, updates: dict[str, str]) -> None:
    """Rewrite only the named keys, preserving comments, order, and other keys.

    Keys in NEVER_SHOWN are silently dropped: the panel's own credentials are
    supplied by the environment (compose / .env at deploy time) and are never
    editable from inside the panel, which would otherwise let a session rewrite
    the password gating it.

    Raises OSError if the file is not writable, so the caller can surface a real
    error instead of implying a save that never happened.
    """
    # Never the panel's own credentials, and only real variable names: a key
    # with a newline or "=" would inject extra lines into the file.
    updates = {k: v for k, v in updates.items()
               if k not in NEVER_SHOWN and re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", k)}
    if not updates:
        return

    try:
        with open(path, encoding="utf-8") as fh:
            lines = fh.read().splitlines()
    except OSError:
        raise

    remaining = dict(updates)
    out = []
    for line in lines:
        match = _LINE.match(line) if line.strip() and not line.lstrip().startswith("#") else None
        if match and match.group(1) in remaining:
            key = match.group(1)
            out.append(f"{key}={_format_value(remaining.pop(key))}")
        else:
            out.append(line)

    for key, value in remaining.items():
        out.append(f"{key}={_format_value(value)}")

    # Keep the file's permissions (it holds the Gitea token): a fresh temp file
    # would otherwise come out world-readable under a default umask.
    mode = os.stat(path).st_mode & 0o777
    tmp = f"{path}.tmp"
    fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, mode)
    with os.fdopen(fd, "w", encoding="utf-8") as fh:
        fh.write("\n".join(out) + "\n")
    os.chmod(tmp, mode)
    os.replace(tmp, path)
