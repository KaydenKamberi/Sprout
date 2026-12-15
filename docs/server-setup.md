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
| Backup repository | `KaydenKamberi/sprout-backups`, private, pushed through a deploy key made on the server (step 9). `BACKUP_REMOTE=git@github-backups:KaydenKamberi/sprout-backups.git` |
| MySQL container | `sprout-mysql` (`MYSQL_CONTAINER` setting, this is its default) |
| Hostname | The Tailscale Funnel address, `https://<machine>.<tailnet>.ts.net` (Q19). Still open until step 8 records it |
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
- **Let `sprout` restart the API, and nothing else.** `deploy.sh` (step 10) ends with `sudo systemctl restart sprout-api`, so `sprout` may run exactly that one command as root without a password, and no other sudo command (Kayden, 14 Dec). Set it up once:
  1. Create the rule file with `visudo`, which refuses to save a broken rule: `sudo visudo -f /etc/sudoers.d/sprout-api`
  2. Put in exactly this one line, save and close:

     ```
     sprout ALL=(root) NOPASSWD: /usr/bin/systemctl restart sprout-api
     ```

  3. Check it: `sudo -u sprout sudo -n -l` should list only that command, and `sudo -u sprout sudo -n systemctl restart sprout-api` should restart the API without asking for a password.
  - Never give `sprout` any other sudo rights: it runs the internet-facing app.

**What was done:** ______

### 8. Tailscale Funnel

Install Tailscale, sign in to Kayden's Tailscale account, enable Funnel, point Funnel on port 443 at 127.0.0.1:8000, make sure it survives a reboot, and record the ts.net address (Q19).

**Status:** not done yet

**What was done:** ______

### 9. First backup by hand

> Run the first backup by hand and check it arrives off the server.

**Status:** not done yet

**In short** (Kayden, 14 Dec): create the private repository `KaydenKamberi/sprout-backups`; make an SSH key for the `sprout` user; add its public half to that repository as a deploy key with write access (it reaches that repository only); set `BACKUP_REMOTE` in `/etc/sprout/sprout.env` to the repository's SSH address. The numbered steps below do exactly this. The address is written `git@github-backups:KaydenKamberi/sprout-backups.git`: the repository's SSH address `git@github.com:KaydenKamberi/sprout-backups.git` with `github.com` replaced by the host name from item 4, so git uses the deploy key.

**The deploy key.** It is made on the server; GitHub never hands one out. Only the public half (`.pub`) is pasted into GitHub. The private half never leaves the server: never paste it into a chat, this repo or `sprout.env`. If the server is lost, delete the old key under the repo's Deploy keys and make a new one on the new machine.

1. On GitHub, create `KaydenKamberi/sprout-backups`: **Private**, with **"Add a README file"** ticked, so it has a `main` branch.
2. On the server, make the key as `sprout`:

   ```bash
   sudo -u sprout mkdir -p -m 700 /home/sprout/.ssh
   sudo -u sprout ssh-keygen -t ed25519 -N "" -C "sprout-backups deploy key" -f /home/sprout/.ssh/sprout_backups
   sudo -u sprout cat /home/sprout/.ssh/sprout_backups.pub
   ```

3. On GitHub, open `sprout-backups`, then **Settings**, **Deploy keys**, **Add deploy key**. Title `Oracle server backup`, paste the `ssh-ed25519 ...` line from the `.pub` file, **tick "Allow write access"**, then **Add key**.
4. Give the key its own SSH host name, `github-backups`, so it is used for this repository only (a deploy key works for one repository):

   ```bash
   sudo -u sprout tee -a /home/sprout/.ssh/config <<'EOF'
   Host github-backups
     HostName github.com
     User git
     IdentityFile ~/.ssh/sprout_backups
     IdentitiesOnly yes
   EOF
   ```

5. Check it: `sudo -u sprout ssh -T git@github-backups`. The first time, accept GitHub's host key only after checking its fingerprint against GitHub's published SSH key fingerprints. Success prints `Hi KaydenKamberi/sprout-backups! You've successfully authenticated...`.

**The clone and the setting.**

6. Clone the backup repository as `sprout`:

   ```bash
   sudo install -d -o sprout -g sprout /var/lib/sprout
   sudo -u sprout git clone git@github-backups:KaydenKamberi/sprout-backups.git /var/lib/sprout/backups
   ```

7. In that clone, set a git `user.name` and `user.email` for the backup commits.
8. In `/etc/sprout/sprout.env`, set `BACKUP_REMOTE=git@github-backups:KaydenKamberi/sprout-backups.git`.

**The first backup.**

- Run the job once, as `sprout`, with the settings loaded: from `/opt/sprout/server`, `uv run python -m app.jobs.backup`. It prints `Backup succeeded` or `Backup FAILED` with the reason, never the password.
- Check on GitHub that the dump and photos arrived.
- After that it runs by itself daily at 10:00 UTC inside `sprout-api` (spec 10.5); its log lines are in `journalctl -u sprout-api`.
- **Check the backup repository's size** at the G32 restore test (Fri 11 Dec) and the demo-day rehearsal (week of 19 Apr): on GitHub, or with `git count-objects -vH` in the clone. Git history keeps every old dump, so the repository grows by one dump a day; this was accepted in the B16 pull request (question 5). Raise it with the team if it nears 1 GB.

**What was done:** ______

### 10. deploy.sh for every later change

> deploy.sh, for every later change: git pull, migrations, dashboard build, restart sprout-api.

**Status:** not done yet

- Run as `sprout`: `sudo -u sprout /opt/sprout/server/deploy/deploy.sh`.
- Its last step runs `sudo systemctl restart sprout-api`, which works through the sudo rule set up in step 7 (`/etc/sudoers.d/sprout-api`).

**What was done:** ______
