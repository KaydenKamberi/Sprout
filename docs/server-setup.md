# Server setup record (task card B16)

This file records what was done on the live server, step by step, so the next person can rebuild it after a loss (spec 15.1, 15.4). The steps are spec 15.4, in its order.

**Never write a password, key, token, IP address or hostname into this file** (spec 5.2, 8.7). Write *what* was done and *where*, never the secret itself.

Under each step, fill in **What was done** (date, who, and anything the next person needs) and change the status to **done**.

## Decided values

These are placeholders decided for B16. The B16 pull request lists them.

| What | Value |
| --- | --- |
| Repository clone | `/opt/sprout` (the API runs from `/opt/sprout/server`) |
| Settings file | `/etc/sprout/sprout.env` (spec 5.2), owned by `sprout`, mode 600 |
| Service user | `sprout` (spec 15.4 step 1) |
| API service | `sprout-api`, listening on 127.0.0.1:8000 (spec 5.1) |
| `PHOTO_DIR` | `/var/lib/sprout/photos` |
| Backup clone | `/var/lib/sprout/backups` (a local clone of the backup repository; `BACKUP_DIR` setting, this is its default) |
| Backup repository | `KaydenKamberi/sprout-backups`, private, pushed through a deploy key (`BACKUP_REMOTE`; placeholder, B16 question 4) |
| MySQL container | `sprout-mysql` (`MYSQL_CONTAINER` setting, this is its default) |
| Hostname | Still open (Q19). Placeholder: `sprout.<domain>` |
| uv | Installed for all users at `/usr/local/bin/uv` (the systemd unit runs it from there) |

**The `sprout` user must be in the `docker` group,** so the backup job can run `docker exec sprout-mysql mysqldump ...`. Note that the docker group is effectively root on the machine; keep it to the `sprout` user and admins.

## Settings in /etc/sprout/sprout.env

Variable names only (spec 5.2). The values are never written here.

- `DATABASE_URL`, `SECRET_KEY`, `SESSION_DAYS`, `PHOTO_DIR`, `VISION_API_KEY`, `BACKUP_REMOTE` (spec 5.2)
- `CLAIM_CODE_SECRET` (task card B17)
- Optional, only if different from the defaults above: `MYSQL_CONTAINER`, `BACKUP_DIR`

`SPROUT_SCHEDULER=1` (turns the scheduled jobs on) is set in the systemd unit, not in this file.

`deploy.sh` also reads this file with bash, so write each line as plain `NAME=value` with no spaces around `=`. A value with spaces, `$`, quotes or backslashes needs single quotes.

## The steps (spec 15.4)

### 1. Oracle account, machine and service user

> Create the Oracle Cloud account in a parent's name and card, with Kayden added as an admin user (Q29); the free tier is not charged. Choose the home region (5.1). Create a VM.Standard.A1.Flex instance with 1 OCPU and 6 GB, Ubuntu 24.04 arm64 and an SSH key. Leave only SSH open in the network security rules, turn off SSH password login, and create a service user named sprout.

**Status:** not done yet

- Create `sprout` with a home directory (uv keeps its cache there).
- Home region chosen (San Jose or Phoenix, B16 question 3): ______

**What was done:** ______

### 2. Docker and MySQL 8.4

> Install Docker and run MySQL 8.4 LTS from the official mysql:8.4 image (decided 5 Nov, Q28): port 3306 bound to 127.0.0.1 only, a named volume, restart unless-stopped, innodb_buffer_pool_size = 1G. Create the sprout database and a database user with rights to it alone.

**Status:** not done yet

- Name the container `sprout-mysql`.
- Add the `sprout` user to the `docker` group (for the backup job).

**What was done:** ______

### 3. uv, Python 3.12+, Node LTS and git

> Install uv and Python 3.12+, the current Node LTS (to build the dashboard), and git.

**Status:** not done yet

- Install uv at `/usr/local/bin/uv`, where the systemd unit looks for it.

**What was done:** ______

### 4. Clone the repository; write /etc/sprout/sprout.env

> Clone the repository; write /etc/sprout/sprout.env (5.2).

**Status:** not done yet

- Clone to `/opt/sprout`, owned by `sprout`.
- Create `/var/lib/sprout/photos` (`PHOTO_DIR`), owned by `sprout`.
- `/etc/sprout/sprout.env`: owned by `sprout`, mode 600 (readable only by the service user, spec 5.2).

**What was done:** ______

### 5. Migrations, then the ten species

> Run the Alembic migrations, then load the ten species from Design's CSV.

**Status:** not done yet (needs B1 merged)

**What was done:** ______

### 6. Build the dashboard

> Build the dashboard (web/dist).

**Status:** not done yet

- `npm ci` and `npm run build` in `/opt/sprout/web`, as `sprout`. The API serves `/opt/sprout/web/dist`.

**What was done:** ______

### 7. Install the sprout-api service

> Install the systemd service sprout-api (uvicorn, one worker, restart always).

**Status:** not done yet

- The unit file is `server/deploy/sprout-api.service`; the install commands are at its top.
- Check by hand (B16 section 6): `sprout-api` restarts after being stopped; MySQL listens on 127.0.0.1 only.

**What was done:** ______

### 8. cloudflared and the named tunnel

> Install cloudflared, create a named tunnel for the hostname (Q19), and install it as a service.

**Status:** not done yet (blocked on the hostname, Q19)

- The tunnel forwards `https://<hostname>` to `127.0.0.1:8000` (spec 5.1).
- Check by hand (B16 section 6): the `/api` address answers over HTTPS through the tunnel.

**What was done:** ______

### 9. First backup by hand

> Run the first backup by hand and check it arrives off the server.

**Status:** not done yet (needs the backup repository and its deploy key, B16 question 4)

- Clone the backup repository to `/var/lib/sprout/backups`, as `sprout`, over SSH with the deploy key (write access).
- In that clone, set a git `user.name` and `user.email` for the backup commits.
- Run the job once, as `sprout`, with the settings loaded: from `/opt/sprout/server`, `uv run python -m app.jobs.backup`. It prints `Backup succeeded` or `Backup FAILED` with the reason, never the password.
- Check on GitHub that the dump and photos arrived.
- After that it runs by itself daily at 10:00 UTC inside `sprout-api` (spec 10.5); its log lines are in `journalctl -u sprout-api`.

**What was done:** ______

### 10. deploy.sh for every later change

> deploy.sh, for every later change: git pull, migrations, dashboard build, restart sprout-api.

**Status:** not done yet

- Run as `sprout`: `sudo -u sprout /opt/sprout/server/deploy/deploy.sh`.
- Its last step runs `sudo systemctl restart sprout-api`, so `sprout` needs a sudoers rule allowing exactly that one command, and nothing else.

**What was done:** ______
