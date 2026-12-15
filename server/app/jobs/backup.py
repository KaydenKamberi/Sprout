"""The nightly backup job (spec 10.5, 15.2; task card B16).

At 10:00 UTC (see scheduler.py) it:

1. runs mysqldump --single-transaction INSIDE the MySQL Docker container (card question 5);
2. gzips the dump to sprout-YYYY-MM-DD.sql.gz (UTC date) in a local clone of the backup
   repository;
3. copies the photo folder (PHOTO_DIR) into the clone;
4. keeps only the 14 newest daily dumps;
5. commits and pushes the clone to BACKUP_REMOTE (a private GitHub repository, through a
   deploy key).

The database password reaches mysqldump only through the MYSQL_PWD environment variable.
It is never a command-line argument (not of docker, not of mysqldump) and is never logged.
`docker exec -e MYSQL_PWD` (a name with no "=value") copies the value from docker's own
environment, so the password does not appear in any process list.

Every outside command goes through one runner function, so tests can swap in a fake.

Settings (environment variables; on the server they live in /etc/sprout/sprout.env):

- DATABASE_URL: database name, user and password (spec 5.2).
- BACKUP_REMOTE: where the backup clone is pushed (spec 5.2).
- PHOTO_DIR: the photo folder to copy (spec 5.2).
- MYSQL_CONTAINER: the MySQL Docker container's name. Default sprout-mysql.
- BACKUP_DIR: the local clone of the backup repository. Default /var/lib/sprout/backups.
"""

import gzip
import logging
import os
import shutil
import subprocess
import tempfile
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import UTC, date, datetime
from pathlib import Path
from typing import BinaryIO, Protocol

from sqlalchemy.engine import make_url

logger = logging.getLogger("sprout.backup")

KEEP_DUMPS = 14  # spec 15.2: keep the last 14 daily dumps
DEFAULT_MYSQL_CONTAINER = "sprout-mysql"
DEFAULT_BACKUP_DIR = "/var/lib/sprout/backups"
PHOTOS_IN_CLONE = "photos"
DUMP_PREFIX = "sprout-"
DUMP_SUFFIX = ".sql.gz"


class BackupError(RuntimeError):
    """A backup step failed. The message never contains the database password."""


# ---------------------------------------------------------------------------------------
# The runner: the one place outside commands run. Tests replace it with a fake.
# ---------------------------------------------------------------------------------------
class Runner(Protocol):
    """runner(args, *, env=None, cwd=None, stdout=None) -> bytes

    - args: the command and its arguments. Never contains a secret.
    - env: extra environment variables for the command (this is how secrets travel).
    - cwd: the working directory.
    - stdout: a binary file to stream the command's output into. When None, the output is
      captured and returned.

    Raises BackupError when the command fails.
    """

    def __call__(
        self,
        args: Sequence[str],
        *,
        env: Mapping[str, str] | None = None,
        cwd: Path | None = None,
        stdout: BinaryIO | None = None,
    ) -> bytes: ...


def run_command(
    args: Sequence[str],
    *,
    env: Mapping[str, str] | None = None,
    cwd: Path | None = None,
    stdout: BinaryIO | None = None,
) -> bytes:
    """The real runner: runs one command with subprocess (no shell)."""
    full_env = {**os.environ, **(env or {})}
    with tempfile.TemporaryFile() as err:
        proc = subprocess.Popen(
            list(args), cwd=cwd, env=full_env, stdout=subprocess.PIPE, stderr=err
        )
        assert proc.stdout is not None
        if stdout is None:
            output = proc.stdout.read()
        else:
            shutil.copyfileobj(proc.stdout, stdout, length=1024 * 1024)
            output = b""
        proc.stdout.close()
        code = proc.wait()
        if code != 0:
            err.seek(0)
            message = err.read().decode(errors="replace").strip()[-2000:]
            # args never hold the password, so naming the command is safe.
            name = " ".join(args[:2])
            raise BackupError(f"{name} failed (exit {code}): {message}")
    return output


# ---------------------------------------------------------------------------------------
# Settings
# ---------------------------------------------------------------------------------------
@dataclass(frozen=True)
class DbCredentials:
    user: str
    password: str
    database: str


@dataclass(frozen=True)
class BackupSettings:
    database_url: str
    backup_remote: str
    backup_dir: Path
    photo_dir: Path | None
    mysql_container: str

    @classmethod
    def from_env(cls) -> "BackupSettings":
        database_url = os.environ.get("DATABASE_URL", "")
        backup_remote = os.environ.get("BACKUP_REMOTE", "")
        if not database_url:
            raise BackupError("DATABASE_URL is not set")
        if not backup_remote:
            raise BackupError("BACKUP_REMOTE is not set")
        photo_dir = os.environ.get("PHOTO_DIR")
        return cls(
            database_url=database_url,
            backup_remote=backup_remote,
            backup_dir=Path(os.environ.get("BACKUP_DIR") or DEFAULT_BACKUP_DIR),
            photo_dir=Path(photo_dir) if photo_dir else None,
            mysql_container=os.environ.get("MYSQL_CONTAINER") or DEFAULT_MYSQL_CONTAINER,
        )


def parse_database_url(database_url: str) -> DbCredentials:
    """The user, password and database name from DATABASE_URL (URL-escapes decoded)."""
    try:
        url = make_url(database_url)
    except Exception as error:  # never echo the URL: it holds the password
        raise BackupError("DATABASE_URL could not be parsed") from error
    if not url.username or url.password is None or not url.database:
        raise BackupError("DATABASE_URL must name a user, a password and a database")
    return DbCredentials(user=url.username, password=str(url.password), database=url.database)


# ---------------------------------------------------------------------------------------
# The steps
# ---------------------------------------------------------------------------------------
def dump_filename(day: date) -> str:
    return f"{DUMP_PREFIX}{day.isoformat()}{DUMP_SUFFIX}"


def mysqldump_command(container: str, creds: DbCredentials) -> list[str]:
    """docker exec ... mysqldump. The password is NOT in here: see MYSQL_PWD in dump_database.

    --no-tablespaces: the sprout database user has rights to the sprout database alone
    (spec 15.4 step 2), and MySQL 8.4's mysqldump refuses to dump tablespace information
    without the global PROCESS privilege. Tablespaces are not needed to restore one database.
    """
    return [
        "docker",
        "exec",
        "-e",
        "MYSQL_PWD",  # no "=value": docker copies it from its own environment
        container,
        "mysqldump",
        "--single-transaction",
        "--no-tablespaces",
        "-u",
        creds.user,
        creds.database,
    ]


def dump_database(runner: Runner, container: str, creds: DbCredentials, target: Path) -> Path:
    """Stream mysqldump's output, gzipped, into target. Written to a temporary name first,
    so a failed dump never replaces or counts as a good one."""
    partial = target.with_name(target.name + ".partial")
    try:
        with gzip.open(partial, "wb") as gz:
            runner(
                mysqldump_command(container, creds),
                env={"MYSQL_PWD": creds.password},
                stdout=gz,
            )
        partial.replace(target)
    finally:
        partial.unlink(missing_ok=True)
    return target


def copy_photos(photo_dir: Path | None, clone: Path) -> None:
    if photo_dir is None or not photo_dir.is_dir():
        logger.warning("Backup: photo folder %s not found; photos not copied", photo_dir)
        return
    # Intended: copy only, never delete. A photo removed from PHOTO_DIR stays in the
    # backup, so a backup can never lose a photo.
    shutil.copytree(photo_dir, clone / PHOTOS_IN_CLONE, dirs_exist_ok=True)


def prune_dumps(clone: Path, keep: int = KEEP_DUMPS) -> list[Path]:
    """Delete all but the `keep` newest daily dumps. Returns the deleted files.

    The UTC date is in the name, so name order is date order."""
    dumps = sorted(
        p
        for p in clone.glob(f"{DUMP_PREFIX}*{DUMP_SUFFIX}")
        if p.is_file() and _is_daily_dump(p.name)
    )
    old = dumps[:-keep] if len(dumps) > keep else []
    for path in old:
        path.unlink()
    return old


def _is_daily_dump(name: str) -> bool:
    middle = name[len(DUMP_PREFIX) : -len(DUMP_SUFFIX)]
    try:
        date.fromisoformat(middle)
    except ValueError:
        return False
    return len(middle) == 10


def commit_and_push(runner: Runner, clone: Path, remote: str, day: date) -> bool:
    """git add, commit and push. Returns False when there was nothing new to commit."""
    runner(["git", "add", "--all"], cwd=clone)
    status = runner(["git", "status", "--porcelain"], cwd=clone)
    if not status.strip():
        logger.info("Backup: nothing changed since the last backup; nothing to push")
        return False
    runner(["git", "commit", "--quiet", "-m", f"Backup {day.isoformat()}"], cwd=clone)
    runner(["git", "push", "--quiet", remote, "HEAD"], cwd=clone)
    return True


def backup(
    settings: BackupSettings,
    *,
    runner: Runner = run_command,
    now: datetime | None = None,
) -> Path:
    """Run every backup step once. Returns the new dump's path. Raises on any failure."""
    day = (now or datetime.now(UTC)).astimezone(UTC).date()
    creds = parse_database_url(settings.database_url)
    clone = settings.backup_dir
    if not (clone / ".git").exists():
        raise BackupError(f"{clone} is not a git clone of the backup repository")

    dump = dump_database(runner, settings.mysql_container, creds, clone / dump_filename(day))
    copy_photos(settings.photo_dir, clone)
    removed = prune_dumps(clone)
    if removed:
        logger.info("Backup: removed old dumps %s", [p.name for p in removed])
    commit_and_push(runner, clone, settings.backup_remote, day)
    return dump


def run_backup(runner: Runner = run_command, now: datetime | None = None) -> bool:
    """The scheduled job: back up, log success or failure, never raise, never log secrets."""
    try:
        dump = backup(BackupSettings.from_env(), runner=runner, now=now)
    except Exception as error:
        # Only the error's type and our own message: never the URL or the password.
        logger.error("Backup FAILED: %s: %s", type(error).__name__, error)
        return False
    logger.info("Backup succeeded: %s pushed", dump.name)
    return True


if __name__ == "__main__":  # run by hand: uv run python -m app.jobs.backup (15.4 step 9)
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")
    raise SystemExit(0 if run_backup() else 1)
