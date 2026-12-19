#!/usr/bin/env python3

# Copyright 2026 Khalil Estell and the libhal contributors
#
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
#      http://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.

"""
Merges the open docs pull requests that library deploys create.

A deploy pushes to a branch named after its library, and changes only that
library's folder. Pull requests that don't match this, such as ones written by
hand, are left alone.

Deletes each branch it merges. A deploy continues its library's branch if there
is one, and continuing one that was squash merged conflicts with main.

Requires git, the GitHub CLI, and a clone of this repository with the branches
of all pull requests. In a GitHub Actions job, sets the output "merged" to
"true" if it merged anything.

Usage:
    python3 merge_docs_prs.py
    python3 merge_docs_prs.py --dry-run
"""

import argparse
import json
import os
import subprocess
import sys
import time

# libhal v5 doesn't use these libraries, and the site keeps only their last
# release. Their docs wait for someone to merge them by hand.
MERGED_BY_HAND = ["async_context", "strong_ptr"]

MERGE_ATTEMPTS = 5


def run(*command) -> str:
    """Run a command and return what it prints. Raises if it fails."""
    result = subprocess.run(
        command, check=True, capture_output=True, text=True)
    return result.stdout


def list_open_prs() -> list:
    """Get the open pull requests, oldest first."""
    prs = json.loads(run(
        "gh", "pr", "list", "--state", "open", "--limit", "100",
        "--json", "number,headRefName,headRefOid,isCrossRepository"))
    prs.sort(key=lambda pr: pr["number"])
    return prs


def list_changed_files(commit: str) -> list:
    """Get the files a pull request changes, given its newest commit."""
    return run("git", "diff", "--name-only", "--no-renames",
               f"origin/main...{commit}").splitlines()


def reason_to_skip(pr: dict, changed_files: list) -> str:
    """
    Check if a pull request is a library's docs deploy.

    Args:
        pr: The pull request, from list_open_prs()
        changed_files: Paths of the files it changes

    Returns:
        str: Why it must not be merged, or an empty string to merge it
    """
    library = pr["headRefName"]
    if pr["isCrossRepository"]:
        return "it comes from a fork"
    if library in MERGED_BY_HAND:
        return f"{library} docs are merged by hand"
    if not changed_files:
        return "it changes no files"
    for file in changed_files:
        if not file.startswith(f"{library}/"):
            return f"it changes {file}, outside {library}/"
    return ""


def merge(pr: dict) -> bool:
    """
    Squash merge a pull request, if its branch hasn't changed since it was
    listed.

    GitHub can refuse a merge for a few seconds after another one, while it
    works out if the pull request still applies, so this tries a few times.

    Returns:
        bool: True if it was merged
    """
    for attempt in range(1, MERGE_ATTEMPTS + 1):
        try:
            run("gh", "pr", "merge", str(pr["number"]), "--squash",
                "--match-head-commit", pr["headRefOid"])
            return True
        except subprocess.CalledProcessError as error:
            print(f"  Attempt {attempt} of {MERGE_ATTEMPTS} failed: "
                  f"{error.stderr.strip()}")
        if attempt < MERGE_ATTEMPTS:
            time.sleep(5)
    return False


def delete_branch(pr: dict):
    """
    Delete a merged pull request's branch, unless a deploy has pushed to it
    since the merge.
    """
    branch = pr["headRefName"]
    try:
        # With a lease, git deletes the branch only if it's still at the commit
        # that was merged.
        run("git", "push",
            f"--force-with-lease=refs/heads/{branch}:{pr['headRefOid']}",
            "origin", f":refs/heads/{branch}")
    except subprocess.CalledProcessError as error:
        print(f"::warning::Could not delete the branch {branch}: "
              f"{error.stderr.strip()}")


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Merge the open docs pull requests")
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Only print what would be merged")
    args = parser.parse_args()

    merged = 0
    failed = 0
    for pr in list_open_prs():
        name = f"#{pr['number']} ({pr['headRefName']})"
        changed_files = []
        if not pr["isCrossRepository"]:
            changed_files = list_changed_files(pr["headRefOid"])
        reason = reason_to_skip(pr, changed_files)
        if reason:
            print(f"Skipping {name}: {reason}")
        elif args.dry_run:
            print(f"Would merge {name}")
        elif merge(pr):
            print(f"Merged {name}")
            merged += 1
            delete_branch(pr)
        else:
            print(f"::error::Could not merge {name}")
            failed += 1

    output_path = os.environ.get("GITHUB_OUTPUT")
    if output_path and merged > 0:
        with open(output_path, "a") as output:
            output.write("merged=true\n")

    return 1 if failed > 0 else 0


if __name__ == "__main__":
    sys.exit(main())
