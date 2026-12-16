# Setting up the CI trigger token on the local baseline laptop

The local baseline container starts the GitHub CI benchmark workflows
(`testall.yml`, `dunetests.yml`) once per cycle through `trigger_ci.py`,
because GitHub's own cron only fires a few times a day. To do that it needs
a GitHub token in the laptop's `.env`. Without one, it silently skips the
trigger and CI falls back to the unreliable cron.

Takes about 10 minutes.

## 1. Check that your account can run workflows on the repo

The repo is `dr-robertk/perftest`, so your account needs **write** access
(collaborator). On any machine with `gh` logged in as you:

```sh
gh api repos/dr-robertk/perftest --jq .permissions
```

You need `"push": true` (or `admin`/`maintain`). If it's `false`, ask the
repo owner to add you as a collaborator with write access first. A token
can never do more than your account can.

## 2. Create the token

Use a **classic** token. Fine-grained tokens only cover repos owned by you
or by an organization you belong to, and this repo belongs to another
user's personal account, so a fine-grained token usually can't select it.

1. Go to <https://github.com/settings/tokens/new> (Settings → Developer
   settings → Personal access tokens → Tokens (classic) → Generate new
   token (classic)).
2. **Note:** `perftest local baseline CI trigger`
3. **Expiration:** pick a date after the experiment ends (e.g. 90 days, or
   a custom date). Put a reminder in your calendar: when it expires, CI
   triggering stops (see "Renewing" below).
4. **Scopes:** tick **`repo`** and nothing else. This is the scope GitHub
   requires for starting workflows with a classic token.
5. Click **Generate token** and copy it (starts with `ghp_`). GitHub only
   shows it once.

Treat it like a password: it can push to every repo you have access to.
Don't paste it in chat, commits or issues.

## 3. Put it on the laptop

```sh
cd <path to perftest on the laptop>
git pull                      # gets trigger_ci.py and the updated workflows
git check-ignore .env         # must print ".env" - i.e. it's gitignored
```

Add this line to `.env` (same file as `SUPABASE_DB_URL`):

```
GITHUB_DISPATCH_TOKEN=ghp_your_token_here
```

No quotes, no spaces around `=`.

## 4. Recreate the container

The container reads `.env` only when it is created, so a plain
`docker compose restart` will **not** pick up the new variable. Rebuild the
image at the same time:

```sh
docker compose up -d --build --force-recreate
```

The repo is bind-mounted, so script and test edits never need a rebuild,
but Python packages live in the image. Commit `c84b29b` added
`threadpoolctl`, which `test_anchors.py` imports. On an image built before
it, both local suites fail at collection and nothing gets ingested, while
the CI trigger (which runs first) keeps working, so the failure is easy to
miss. The first rebuild also rebuilds DUNE and takes a while.

## 5. Check that it works

Watch the log until the start of the next cycle (right after startup for
the first one):

```sh
docker compose logs -f baseline | grep -i dispatch
```

You want to see:

```
dispatched testall.yml on main (HTTP 204)
dispatched dunetests.yml on main (HTTP 204)
```

Then confirm GitHub actually started the runs:

```sh
gh run list --workflow testall.yml --event workflow_dispatch -L 5
gh run list --workflow dunetests.yml --event workflow_dispatch -L 5
```

A new run should appear roughly every 68 minutes (one per laptop cycle).

## Troubleshooting

| Log message | Cause | Fix |
|---|---|---|
| `GITHUB_DISPATCH_TOKEN not set` | Container doesn't see the variable | Check the `.env` line, then `docker compose up -d --force-recreate` (not `restart`) |
| `HTTP 401 Bad credentials` | Token mistyped, revoked or expired | Create a new token (step 2) |
| `HTTP 403` | Token lacks the `repo` scope, or your account lacks write access | Regenerate with `repo` ticked; check step 1 |
| `HTTP 404` | Token can't see the repo, or the workflow file name is wrong | Check step 1; check `GITHUB_DISPATCH_WORKFLOWS` if you set it |
| `HTTP 422` on `testall.yml` | `workflow_dispatch` isn't on `main` | Make sure commit `4e513b4` (or later) is on `main` |
| `pytest failed, skipping ingestion` with `No module named 'threadpoolctl'` | Image built before `threadpoolctl` was added | `docker compose up -d --build --force-recreate` (step 4) |
| `HTTP 422` on `dunetests.yml` only | GitHub wants its required inputs sent explicitly | Tell Claude / fix `trigger_ci.py` to send `inputs` for that workflow; `testall.yml` is unaffected |

To test the token without starting any workflow:

```sh
curl -s -o /dev/null -w "%{http_code}\n" \
  -H "Authorization: Bearer ghp_your_token_here" \
  https://api.github.com/repos/dr-robertk/perftest/actions/workflows
```

`200` means the token works and can see the repo.

## Renewing

When the token expires, the log shows `HTTP 401` every cycle and CI drops
back to a few runs a day. Create a new token (step 2), replace the value in
`.env` (step 3), and recreate the container (step 4). Delete the old token
at <https://github.com/settings/tokens>.

## Optional settings

All read from `.env`, all optional:

| Variable | Default | Purpose |
|---|---|---|
| `GITHUB_DISPATCH_REPO` | `dr-robertk/perftest` | Repo to trigger |
| `GITHUB_DISPATCH_REF` | `main` | Branch the workflows run on |
| `GITHUB_DISPATCH_WORKFLOWS` | `testall.yml dunetests.yml` | Space-separated workflow files to start |
