"""B16: the nightly backup job (spec 10.5, 15.2) and the scheduler switch.

Every outside command goes through a fake runner: no test touches Docker, a real database
dump or a git remote. The fake password below is a throwaway test value.
"""

import gzip
import logging
from datetime import UTC, date, datetime, timedelta, timezone
from pathlib import Path

import pytest
from apscheduler.triggers.cron import CronTrigger
from fastapi.testclient import TestClient

from app.jobs import scheduler as scheduler_module
from app.jobs.backup import (
    KEEP_DUMPS,
    BackupError,
    BackupSettings,
    backup,
    dump_filename,
    parse_database_url,
    prune_dumps,
    run_backup,
)

FAKE_PASSWORD = "t3st-only-pw!@#"
FAKE_URL = "mysql+pymysql://sprout:t3st-only-pw%21%40%23@127.0.0.1:3306/sprout"
FAKE_DUMP = b"-- MySQL dump (fake)\nCREATE TABLE plants (id INT);\n"
NOW = datetime(2026, 12, 9, 10, 0, tzinfo=UTC)


class FakeRunner:
    """Records every command. 'mysqldump' writes FAKE_DUMP; 'git status' reports a change."""

    def __init__(self, fail_on: str | None = None):
        self.calls: list[dict] = []
        self.fail_on = fail_on

    def __call__(self, args, *, env=None, cwd=None, stdout=None) -> bytes:
        args = list(args)
        self.calls.append({"args": args, "env": dict(env or {}), "cwd": cwd})
        if self.fail_on and self.fail_on in args:
            raise BackupError(f"{self.fail_on} failed (exit 2): fake failure")
        if "mysqldump" in args:
            assert stdout is not None, "the dump must be streamed into the gzip file"
            stdout.write(FAKE_DUMP)
            return b""
        if args[:2] == ["git", "status"]:
            return b"?? something\n"
        return b""

    def find(self, word: str) -> dict:
        return next(c for c in self.calls if word in c["args"])


@pytest.fixture
def clone(tmp_path: Path) -> Path:
    path = tmp_path / "backups"
    (path / ".git").mkdir(parents=True)  # looks like a clone; no real git is run
    return path


@pytest.fixture
def photos(tmp_path: Path) -> Path:
    path = tmp_path / "photos" / "plant-1"
    path.mkdir(parents=True)
    (path / "leaf.jpg").write_bytes(b"fake jpeg")
    return path.parent


@pytest.fixture
def backup_log(monkeypatch, caplog):
    """Capture sprout.backup's log. The test session's Alembic run (logging.fileConfig)
    disables loggers that already exist, so switch this one back on for the test."""
    monkeypatch.setattr(logging.getLogger("sprout.backup"), "disabled", False)
    caplog.set_level(logging.INFO, logger="sprout.backup")
    return caplog


def settings_for(clone: Path, photos: Path | None, container: str = "sprout-mysql"):
    return BackupSettings(
        database_url=FAKE_URL,
        backup_remote="git@example.invalid:fake/backups.git",
        backup_dir=clone,
        photo_dir=photos,
        mysql_container=container,
    )


# --- DATABASE_URL ---------------------------------------------------------------------


def test_parse_database_url_decodes_user_password_and_database():
    creds = parse_database_url(FAKE_URL)
    assert (creds.user, creds.password, creds.database) == ("sprout", FAKE_PASSWORD, "sprout")


def test_parse_database_url_error_never_shows_the_password():
    with pytest.raises(BackupError) as error:
        parse_database_url("mysql+pymysql://sprout:secret-pw@127.0.0.1:3306/")
    assert "secret-pw" not in str(error.value)


# --- The dump -------------------------------------------------------------------------


def test_dump_uses_docker_exec_mysqldump_single_transaction(clone, photos):
    runner = FakeRunner()
    backup(settings_for(clone, photos, container="my-container"), runner=runner, now=NOW)

    dump_call = runner.find("mysqldump")
    assert dump_call["args"] == [
        "docker",
        "exec",
        "-e",
        "MYSQL_PWD",
        "my-container",
        "mysqldump",
        "--single-transaction",
        "--no-tablespaces",
        "-u",
        "sprout",
        "sprout",
    ]


def test_password_travels_only_in_mysql_pwd(clone, photos):
    runner = FakeRunner()
    backup(settings_for(clone, photos), runner=runner, now=NOW)

    dump_call = runner.find("mysqldump")
    assert dump_call["env"] == {"MYSQL_PWD": FAKE_PASSWORD}
    for call in runner.calls:
        assert not any(FAKE_PASSWORD in arg for arg in call["args"])
        assert not any("MYSQL_PWD=" in arg for arg in call["args"])
    # Only the dump command is given the password at all.
    assert [c for c in runner.calls if c["env"]] == [dump_call]


def test_container_name_defaults_to_sprout_mysql(monkeypatch, tmp_path):
    monkeypatch.setenv("DATABASE_URL", FAKE_URL)
    monkeypatch.setenv("BACKUP_REMOTE", "git@example.invalid:fake/backups.git")
    monkeypatch.delenv("MYSQL_CONTAINER", raising=False)
    monkeypatch.delenv("BACKUP_DIR", raising=False)
    settings = BackupSettings.from_env()
    assert settings.mysql_container == "sprout-mysql"
    assert settings.backup_dir == Path("/var/lib/sprout/backups")

    monkeypatch.setenv("MYSQL_CONTAINER", "other-mysql")
    assert BackupSettings.from_env().mysql_container == "other-mysql"


def test_dump_is_gzipped_with_the_utc_date_in_its_name(clone, photos):
    # 8 pm Pacific on 9 Dec is already 10 Dec in UTC: the name uses the UTC date.
    pacific_evening = datetime(2026, 12, 9, 20, 0, tzinfo=timezone(timedelta(hours=-8)))
    dump = backup(settings_for(clone, photos), runner=FakeRunner(), now=pacific_evening)

    assert dump == clone / "sprout-2026-12-10.sql.gz"
    assert gzip.decompress(dump.read_bytes()) == FAKE_DUMP
    assert not list(clone.glob("*.partial"))


def test_photos_are_copied_into_the_clone(clone, photos):
    backup(settings_for(clone, photos), runner=FakeRunner(), now=NOW)
    assert (clone / "photos" / "plant-1" / "leaf.jpg").read_bytes() == b"fake jpeg"


def test_commits_and_pushes_to_backup_remote(clone, photos):
    runner = FakeRunner()
    backup(settings_for(clone, photos), runner=runner, now=NOW)

    git_calls = [c["args"] for c in runner.calls if c["args"][0] == "git"]
    assert git_calls == [
        ["git", "add", "--all"],
        ["git", "status", "--porcelain"],
        ["git", "commit", "--quiet", "-m", "Backup 2026-12-09"],
        ["git", "push", "--quiet", "git@example.invalid:fake/backups.git", "HEAD"],
    ]
    assert all(c["cwd"] == clone for c in runner.calls if c["args"][0] == "git")


# --- Keep 14 --------------------------------------------------------------------------


def test_only_the_14_newest_dumps_are_kept(clone, photos):
    first = date(2026, 11, 1)
    for offset in range(20):
        (clone / dump_filename(first + timedelta(days=offset))).write_bytes(b"old")
    (clone / "README.md").write_text("not a dump")

    backup(settings_for(clone, photos), runner=FakeRunner(), now=NOW)

    kept = sorted(p.name for p in clone.glob("sprout-*.sql.gz"))
    assert len(kept) == KEEP_DUMPS == 14
    assert kept[-1] == "sprout-2026-12-09.sql.gz"  # today's dump is kept
    assert kept[0] == dump_filename(first + timedelta(days=7))
    assert (clone / "README.md").exists()


def test_prune_keeps_everything_when_there_are_14_or_fewer(clone):
    for offset in range(14):
        (clone / dump_filename(date(2026, 1, 1) + timedelta(days=offset))).write_bytes(b"x")
    assert prune_dumps(clone) == []
    assert len(list(clone.glob("sprout-*.sql.gz"))) == 14


# --- Failure --------------------------------------------------------------------------


def test_failed_dump_leaves_no_file_and_pushes_nothing(clone, photos):
    runner = FakeRunner(fail_on="mysqldump")
    with pytest.raises(BackupError):
        backup(settings_for(clone, photos), runner=runner, now=NOW)
    assert list(clone.glob("sprout-*")) == []
    assert not any(c["args"][0] == "git" for c in runner.calls)


def test_run_backup_logs_failure_without_the_password(monkeypatch, backup_log, clone):
    monkeypatch.setenv("DATABASE_URL", FAKE_URL)
    monkeypatch.setenv("BACKUP_REMOTE", "git@example.invalid:fake/backups.git")
    monkeypatch.setenv("BACKUP_DIR", str(clone))
    assert run_backup(runner=FakeRunner(fail_on="mysqldump"), now=NOW) is False
    assert "Backup FAILED" in backup_log.text
    assert FAKE_PASSWORD not in backup_log.text
    assert "t3st-only-pw" not in backup_log.text


def test_run_backup_logs_success(monkeypatch, backup_log, clone, photos):
    monkeypatch.setenv("DATABASE_URL", FAKE_URL)
    monkeypatch.setenv("BACKUP_REMOTE", "git@example.invalid:fake/backups.git")
    monkeypatch.setenv("BACKUP_DIR", str(clone))
    monkeypatch.setenv("PHOTO_DIR", str(photos))
    assert run_backup(runner=FakeRunner(), now=NOW) is True
    assert "Backup succeeded: sprout-2026-12-09.sql.gz" in backup_log.text
    assert "t3st-only-pw" not in backup_log.text


# --- The schedule ---------------------------------------------------------------------


def test_backup_is_scheduled_daily_at_10_00_utc():
    scheduler = scheduler_module.build_scheduler()  # built, never started
    job = scheduler.get_job("database_backup")
    assert job is not None
    assert job.func is run_backup
    assert isinstance(job.trigger, CronTrigger)
    assert str(job.trigger.timezone) == "UTC"
    fields = {f.name: str(f) for f in job.trigger.fields}
    assert fields["hour"] == "10"
    assert fields["minute"] == "0"
    assert fields["second"] == "0"
    assert fields["day"] == "*" and fields["day_of_week"] == "*"
    nxt = job.trigger.get_next_fire_time(None, datetime(2026, 12, 9, 10, 0, 1, tzinfo=UTC))
    assert nxt == datetime(2026, 12, 10, 10, 0, tzinfo=UTC)


# --- The scheduler stays off in tests --------------------------------------------------


def test_scheduler_does_not_start_during_tests(monkeypatch):
    monkeypatch.delenv("SPROUT_SCHEDULER", raising=False)
    from app.main import app

    with TestClient(app):  # runs the app's startup (lifespan)
        assert scheduler_module.get_scheduler() is None
    assert scheduler_module.start_scheduler() is None


def test_scheduler_starts_only_with_the_flag(monkeypatch):
    monkeypatch.setenv("SPROUT_SCHEDULER", "1")
    try:
        started = scheduler_module.start_scheduler()
        assert started is not None and started.running
        assert {job.id for job in started.get_jobs()} == {"database_backup", "request_expiry"}
    finally:
        scheduler_module.shutdown_scheduler()
    assert scheduler_module.get_scheduler() is None
