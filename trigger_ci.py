#!/usr/bin/env python3
"""Start the CI benchmark workflows via GitHub's workflow_dispatch API.

GitHub's `schedule` trigger is best-effort: this repo's hourly cron fired
only 1-7 times a day. Dispatch events aren't dropped like that, so the
local baseline container calls this once per cycle as the reliable clock
(the crons stay as a fallback).

Needs GITHUB_DISPATCH_TOKEN (from the gitignored .env): a token allowed to
run workflows on the repo - a fine-grained token with "Actions: write", or
a classic token with the `repo` scope. Without it, does nothing. Never
fails the caller: errors are printed and the exit code is 0.

Env (all optional except the token):
    GITHUB_DISPATCH_REPO       default dr-robertk/perftest
    GITHUB_DISPATCH_REF        default main
    GITHUB_DISPATCH_WORKFLOWS  space-separated, default "testall.yml dunetests.yml"
"""

import json
import os
import sys
import urllib.error
import urllib.request


def dispatch(token: str, repo: str, workflow: str, ref: str) -> None:
    url = f"https://api.github.com/repos/{repo}/actions/workflows/{workflow}/dispatches"
    req = urllib.request.Request(
        url,
        data=json.dumps({"ref": ref}).encode(),
        method="POST",
        headers={
            "Authorization": f"Bearer {token}",
            "Accept": "application/vnd.github+json",
            "X-GitHub-Api-Version": "2022-11-28",
            "User-Agent": "perftest-local-baseline",
        },
    )
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            print(f"dispatched {workflow} on {ref} (HTTP {resp.status})")
    except urllib.error.HTTPError as e:
        print(f"dispatch of {workflow} failed: HTTP {e.code} {e.read().decode(errors='replace')[:300]}", file=sys.stderr)
    except OSError as e:
        print(f"dispatch of {workflow} failed: {e}", file=sys.stderr)


def main() -> None:
    token = os.environ.get("GITHUB_DISPATCH_TOKEN", "").strip()
    if not token:
        print("GITHUB_DISPATCH_TOKEN not set, not triggering CI")
        return
    repo = os.environ.get("GITHUB_DISPATCH_REPO", "dr-robertk/perftest")
    ref = os.environ.get("GITHUB_DISPATCH_REF", "main")
    workflows = os.environ.get("GITHUB_DISPATCH_WORKFLOWS", "testall.yml dunetests.yml").split()
    for wf in workflows:
        dispatch(token, repo, wf, ref)


if __name__ == "__main__":
    main()
