import pytest


@pytest.mark.parametrize("key", [
    "MYSQL_APP_PASSWORD", "GITEA_TOKEN", "DISCORD_WEBHOOK_URL",
    "API_SIGNATURE", "FTP_PASS", "UI_SECRET_KEY", "SSH_PASSWORD",
    "GITEA_USERNAME", "FTP_USER", "PROXMOX_USER", "DB_USER", "MAIL_BOT_EMAIL",
])
def test_is_secret_true(key):
    from web.envfile import is_secret

    assert is_secret(key) is True


@pytest.mark.parametrize("key", ["DB_HOST", "PROXMOX_NODE", "RETENTION_DAYS", "DRY_RUN", "DB_NAME"])
def test_is_secret_false(key):
    from web.envfile import is_secret

    assert is_secret(key) is False


def test_parse_env_handles_comments_blanks_and_export():
    from web.envfile import parse_env

    text = "\n".join([
        "# a comment", "", "DB_HOST=192.168.2.101",
        "export DB_PORT=5432", 'QUOTED="hello world"', "SINGLE='x=y'",
        "EMPTY=", "  SPACED = value  ", "NOT_A_PAIR",
    ])
    parsed = parse_env(text)
    assert parsed["DB_HOST"] == "192.168.2.101"
    assert parsed["DB_PORT"] == "5432"
    assert parsed["QUOTED"] == "hello world"
    assert parsed["SINGLE"] == "x=y"
    assert parsed["EMPTY"] == ""
    assert parsed["SPACED"] == "value"
    assert "NOT_A_PAIR" not in parsed


def test_load_env_missing_file_is_read_only(tmp_path):
    from web.envfile import load_env

    values, writable = load_env(str(tmp_path / "nope" / ".env"))
    assert values == {}
    assert writable is False


def test_load_env_existing_file_is_writable(tmp_path):
    from web.envfile import load_env

    p = tmp_path / ".env"
    p.write_text("DB_HOST=localhost\n")
    values, writable = load_env(str(p))
    assert values == {"DB_HOST": "localhost"}
    assert writable is True


def test_env_view_masks_secrets(tmp_path):
    from web.envfile import env_view

    p = tmp_path / ".env"
    p.write_text("DB_PASSWORD=hunter2\nDB_HOST=localhost\n")
    view = {row["key"]: row for row in env_view(str(p))}
    assert view["DB_PASSWORD"]["secret"] is True
    assert "hunter2" not in view["DB_PASSWORD"]["display"]
    assert view["DB_HOST"]["display"] == "localhost"


def test_env_view_flags_pending_when_file_differs_from_live(tmp_path, monkeypatch):
    """A value saved to the file but not yet live needs a restart to apply."""
    from web.envfile import env_view

    p = tmp_path / ".env"
    p.write_text("RETENTION_DAYS=180\n")
    monkeypatch.setenv("RETENTION_DAYS", "365")
    row = next(r for r in env_view(str(p)) if r["key"] == "RETENTION_DAYS")
    assert row["pending"] is True
    assert row["file_value"] == "180"
    assert row["live_value"] == "365"


def test_env_view_not_pending_when_matching(tmp_path, monkeypatch):
    from web.envfile import env_view

    p = tmp_path / ".env"
    p.write_text("RETENTION_DAYS=365\n")
    monkeypatch.setenv("RETENTION_DAYS", "365")
    row = next(r for r in env_view(str(p)) if r["key"] == "RETENTION_DAYS")
    assert row["pending"] is False


def test_save_env_updates_only_named_keys(tmp_path):
    from web.envfile import load_env, save_env

    p = tmp_path / ".env"
    p.write_text("# keep me\nDB_HOST=old\nDB_PORT=5432\n")
    save_env(str(p), {"DB_HOST": "new"})

    values, _ = load_env(str(p))
    assert values["DB_HOST"] == "new"
    assert values["DB_PORT"] == "5432"
    assert "# keep me" in p.read_text()


def test_save_env_appends_new_key(tmp_path):
    from web.envfile import load_env, save_env

    p = tmp_path / ".env"
    p.write_text("DB_HOST=x\n")
    save_env(str(p), {"NEW_KEY": "y"})
    assert load_env(str(p))[0]["NEW_KEY"] == "y"


def test_save_env_quotes_values_with_spaces(tmp_path):
    from web.envfile import load_env, save_env

    p = tmp_path / ".env"
    p.write_text("A=1\n")
    save_env(str(p), {"A": "hello world"})
    assert load_env(str(p))[0]["A"] == "hello world"


def test_save_env_raises_when_not_writable(tmp_path):
    from web.envfile import save_env

    with pytest.raises(OSError):
        save_env(str(tmp_path / "missing" / ".env"), {"A": "1"})


def test_env_view_never_leaks_secret_in_display(tmp_path):
    """The display field is what the page renders. It must never hold a secret.

    A screenshot of the panel must not leak credentials.
    """
    from web.envfile import env_view

    p = tmp_path / ".env"
    p.write_text(
        "MYSQL_APP_PASSWORD=hunter2\n"
        "CODEX_GIT_TOKEN=abc123tok\n"
        "DISCORD_WEBHOOK_URL=https://discord.com/api/webhooks/secret\n"
        "API_SIGNATURE=sig-value\n"
        "SSH_PASSWORD=sshpw\n"
    )
    for row in env_view(str(p)):
        if row["secret"]:
            assert row["display"] not in (row["file_value"], row["live_value"])
            assert "hunter2" not in row["display"]
            assert "abc123tok" not in row["display"]
            assert "sig-value" not in row["display"]


@pytest.mark.parametrize("value", [
    "line1\nline2",
    'she said "hi"',
    "back\\slash",
    "trailing space ",
    " leading space",
    "hash # inside",
    "equals=inside",
    "it's mine",
    "",
    "multi\nline\nwith \"quotes\" and \\ backslash",
])
def test_save_env_round_trips_adversarial_values(tmp_path, value):
    """save_env -> load_env must be lossless, or a saved secret is corrupted.

    A .env value can legitimately contain a newline (an SSH key, a PEM cert).
    Line-based writing without escaping silently truncates it.
    """
    from web.envfile import load_env, save_env

    p = tmp_path / ".env"
    p.write_text("KEEP=untouched\n")
    save_env(str(p), {"VAL": value})

    values, _ = load_env(str(p))
    assert values["VAL"] == value
    assert values["KEEP"] == "untouched"


@pytest.mark.parametrize("raw,expected", [
    ('KEY="C:\\newfolder\\report.txt"', "C:\\newfolder\\report.txt"),
    ("KEY='C:\\newfolder\\report.txt'", "C:\\newfolder\\report.txt"),
    ('KEY="plain value"', "plain value"),
    ('KEY="has # hash"', "has # hash"),
    ("KEY=unquoted", "unquoted"),
])
def test_hand_written_values_are_never_unescaped(tmp_path, raw, expected):
    """A .env written by a human must be read literally.

    Backslash sequences in a hand-typed Windows path are not our escapes, and
    decoding them silently corrupts the value with no error.
    """
    from web.envfile import load_env

    p = tmp_path / ".env"
    p.write_text(raw + "\n", encoding="utf-8", newline="")
    values, _ = load_env(str(p))
    assert values["KEY"] == expected


@pytest.mark.parametrize("sep", ["\n", "\r", "\r\n", "\x0b", "\x0c", "\x85", "\u2028", "\u2029"])
def test_save_env_round_trips_every_line_separator(tmp_path, sep):
    """str.splitlines() breaks on more than \\n and \\r; all must survive."""
    from web.envfile import load_env, save_env

    p = tmp_path / ".env"
    p.write_text("KEEP=untouched\n", encoding="utf-8", newline="")
    value = "before" + sep + "after"
    save_env(str(p), {"VAL": value})

    values, _ = load_env(str(p))
    assert values["VAL"] == value
    assert values["KEEP"] == "untouched"


def test_value_resembling_the_marker_round_trips(tmp_path):
    """A value that merely looks like our marker must not be misread."""
    from web.envfile import load_env, save_env

    p = tmp_path / ".env"
    p.write_text("KEEP=x\n", encoding="utf-8", newline="")
    save_env(str(p), {"VAL": '$"not ours"'})
    assert load_env(str(p))[0]["VAL"] == '$"not ours"'


def test_needs_escaping_agrees_with_splitlines():
    """The guard must cover every character the parser actually splits on."""
    from web.envfile import _needs_escaping

    for ch in "\n\r\x0b\x0c\x85\u2028\u2029":
        assert _needs_escaping("a" + ch + "b") is True, f"missed {ch!r}"


def test_env_view_flags_pending_when_file_empties_a_live_value(tmp_path, monkeypatch):
    """Explicitly blanking a key in the file is a pending change, not a no-op."""
    from web.envfile import env_view

    p = tmp_path / ".env"
    p.write_text("RETENTION_DAYS=\n")
    monkeypatch.setenv("RETENTION_DAYS", "365")
    row = next(r for r in env_view(str(p)) if r["key"] == "RETENTION_DAYS")
    assert row["pending"] is True


def test_save_env_preserves_unrelated_keys_and_comments(tmp_path):
    """Saving one key must not disturb the rest of the file."""
    from web.envfile import save_env

    p = tmp_path / ".env"
    original = (
        "# Discord\n"
        "DISCORD_WEBHOOK_URL=https://old\n"
        "\n"
        "# Database\n"
        "DB_HOST=192.168.2.101\n"
        "DB_PASSWORD=oldpw\n"
    )
    p.write_text(original)
    save_env(str(p), {"DB_HOST": "10.0.0.5"})

    text = p.read_text()
    assert "# Discord" in text
    assert "# Database" in text
    assert "DISCORD_WEBHOOK_URL=https://old" in text
    assert "DB_PASSWORD=oldpw" in text
    assert "DB_HOST=10.0.0.5" in text
    assert "DB_HOST=192.168.2.101" not in text


def test_panel_credentials_are_never_shown(tmp_path, monkeypatch):
    """The panel must not expose or allow editing of its own auth.

    A session that could rewrite UI_PASSWORD could lock the owner out; one that
    could rotate UI_SECRET_KEY could invalidate every session.
    """
    from web.envfile import env_view

    p = tmp_path / ".env"
    p.write_text("UI_PASSWORD=hunter2\nUI_SECRET_KEY=abc\nUI_PORT=8080\n", encoding="utf-8")
    monkeypatch.setenv("UI_PASSWORD", "hunter2")
    monkeypatch.setenv("UI_SECRET_KEY", "abc")

    keys = [row["key"] for row in env_view(str(p))]
    assert "UI_PASSWORD" not in keys
    assert "UI_SECRET_KEY" not in keys
    assert "UI_PORT" in keys


def test_save_env_refuses_panel_credentials_directly(tmp_path):
    """The guard lives in save_env, not only in the route that calls it."""
    from web.envfile import save_env

    p = tmp_path / ".env"
    p.write_text("DB_HOST=localhost\n", encoding="utf-8")

    save_env(str(p), {"UI_PASSWORD": "pwned", "UI_SECRET_KEY": "pwned"})
    text = p.read_text(encoding="utf-8")
    assert "UI_PASSWORD" not in text
    assert "UI_SECRET_KEY" not in text
    assert "pwned" not in text
    assert "DB_HOST=localhost" in text
