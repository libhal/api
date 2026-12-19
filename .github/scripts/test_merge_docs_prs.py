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
Tests for merge_docs_prs.py. Each test uses throwaway git repositories, one of
them in place of GitHub's, and replaces the GitHub CLI, so nothing reaches
GitHub.

Usage:
    python3 -m unittest discover -s .github/scripts -p "test_*.py"
"""

import json
import os
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import merge_docs_prs


class MergeDocsPrsTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.repo = Path(temp.name) / "api"
        self.repo.mkdir()
        self.output = Path(temp.name) / "output"
        self.addCleanup(os.chdir, os.getcwd())
        os.chdir(self.repo)

        self.git("init", "-q", "-b", "main")
        self.git("config", "user.name", "Test")
        self.git("config", "user.email", "test@example.com")
        self.git("config", "commit.gpgsign", "false")
        self.commit("libhal/main/index.html", "libhal-util/main/index.html")
        remote = str(Path(temp.name) / "remote.git")
        self.git("init", "-q", "--bare", remote)
        self.git("remote", "add", "origin", remote)
        self.git("push", "-q", "origin", "main")

        self.prs = []
        self.merged = []
        # Pull requests whose branch gets another commit right after the merge
        self.pushed_after_merge = []
        # How many times GitHub refuses to merge each pull request
        self.refusals = {}
        self.real_run = merge_docs_prs.run
        self.replace(mock.patch("merge_docs_prs.run", self.fake_run))
        self.replace(mock.patch("merge_docs_prs.time.sleep"))
        self.replace(mock.patch.dict(
            os.environ, {"GITHUB_OUTPUT": str(self.output)}))

    def replace(self, patcher):
        """Apply a mock.patch until the test ends"""
        self.addCleanup(patcher.stop)
        return patcher.start()

    def git(self, *args):
        result = subprocess.run(
            ["git", *args], check=True, capture_output=True, text=True)
        return result.stdout.strip()

    def commit(self, *paths):
        for path in paths:
            file = self.repo / path
            file.parent.mkdir(parents=True, exist_ok=True)
            with file.open("a") as stream:
                stream.write("text\n")
            self.git("add", path)
        self.git("commit", "-q", "-m", "Change files")

    def open_pr(self, number, branch, paths, is_fork=False):
        """Add a pull request that changes the given files"""
        self.git("checkout", "-q", "-b", branch, "origin/main")
        self.commit(*paths)
        self.git("push", "-q", "origin", branch)
        self.prs.append({
            "number": number,
            "headRefName": branch,
            "headRefOid": self.git("rev-parse", "HEAD"),
            "isCrossRepository": is_fork,
        })

    def fake_run(self, *command):
        """Stand in for the GitHub CLI, and run every other command"""
        if command[0] != "gh":
            return self.real_run(*command)
        if command[:3] == ("gh", "pr", "list"):
            return json.dumps(self.prs)
        self.assertEqual(command[:3], ("gh", "pr", "merge"))
        number = int(command[3])
        if self.refusals.get(number, 0) > 0:
            self.refusals[number] -= 1
            raise subprocess.CalledProcessError(1, command, stderr="refused")
        for pr in self.prs:
            if pr["number"] == number:
                self.assertEqual(command[4:], (
                    "--squash", "--match-head-commit", pr["headRefOid"]))
                if number in self.pushed_after_merge:
                    self.git("checkout", "-q", pr["headRefName"])
                    self.commit("libhal/main/newer.html")
                    self.git("push", "-q", "origin", pr["headRefName"])
        self.merged.append(number)
        return ""

    def merge_docs(self, *args):
        with mock.patch("sys.argv", ["merge_docs_prs.py", *args]):
            return merge_docs_prs.main()

    def remote_branches(self):
        lines = self.git("ls-remote", "--heads", "origin").splitlines()
        return [line.split("refs/heads/")[1] for line in lines]

    def reported_merges(self):
        return self.output.exists() and "merged=true" in self.output.read_text()

    # ========================= What gets merged ===========================

    def test_docs_deploys_are_merged_oldest_first(self):
        # Setup
        self.open_pr(8, "libhal-util", ["libhal-util/main/index.html"])
        self.open_pr(7, "libhal", [
            "libhal/5.0.0-alpha.1/index.html", "libhal/switcher.json"])

        # Exercise
        result = self.merge_docs()

        # Verify
        self.assertEqual(result, 0)
        self.assertEqual(self.merged, [7, 8])
        self.assertTrue(self.reported_merges())

    def test_other_pull_requests_are_left_alone(self):
        # Setup
        self.open_pr(1, "fix-index", [".github/scripts/generate_index.py"])
        self.open_pr(2, "generate-index", ["libraries.json"])
        self.open_pr(3, "async_context", ["async_context/main/index.html"])
        self.open_pr(4, "strong_ptr", ["strong_ptr/main/index.html"])

        # Exercise
        result = self.merge_docs()

        # Verify
        self.assertEqual(result, 0)
        self.assertEqual(self.merged, [])
        self.assertFalse(self.reported_merges())

    def test_library_branch_that_changes_another_folder_is_left_alone(self):
        # Setup: one of its folders only starts with the library's name
        self.open_pr(1, "libhal", [
            "libhal/main/index.html", "libhal-util/main/index.html"])

        # Exercise
        self.merge_docs()

        # Verify
        self.assertEqual(self.merged, [])

    def test_file_moved_out_of_another_folder_is_left_alone(self):
        # Setup
        self.git("checkout", "-q", "-b", "move", "origin/main")
        self.git("mv", "libhal-util/main/index.html", "libhal/main/util.html")
        self.git("commit", "-q", "-m", "Move a file")
        commit = self.git("rev-parse", "HEAD")
        self.prs.append({"number": 1, "headRefName": "libhal",
                         "headRefOid": commit, "isCrossRepository": False})

        # Exercise
        self.merge_docs()

        # Verify
        self.assertEqual(self.merged, [])

    def test_fork_is_left_alone(self):
        # Setup
        self.open_pr(1, "libhal", ["libhal/main/index.html"], is_fork=True)

        # Exercise
        self.merge_docs()

        # Verify
        self.assertEqual(self.merged, [])

    def test_dry_run_merges_nothing(self):
        # Setup
        self.open_pr(1, "libhal", ["libhal/main/index.html"])

        # Exercise
        result = self.merge_docs("--dry-run")

        # Verify
        self.assertEqual(result, 0)
        self.assertEqual(self.merged, [])
        self.assertFalse(self.reported_merges())

    # ========================= Deleting branches ==========================

    def test_only_merged_branches_are_deleted(self):
        # Setup
        self.open_pr(1, "libhal", ["libhal/main/index.html"])
        self.open_pr(2, "libhal-util", ["libhal-util/main/index.html"])
        self.open_pr(3, "strong_ptr", ["strong_ptr/main/index.html"])
        self.refusals[2] = merge_docs_prs.MERGE_ATTEMPTS

        # Exercise
        self.merge_docs()

        # Verify
        self.assertEqual(self.merged, [1])
        self.assertEqual(
            self.remote_branches(), ["libhal-util", "main", "strong_ptr"])

    def test_branch_pushed_to_after_the_merge_is_kept(self):
        # Setup
        self.open_pr(1, "libhal", ["libhal/main/index.html"])
        self.pushed_after_merge = [1]

        # Exercise
        result = self.merge_docs()

        # Verify
        self.assertEqual(result, 0)
        self.assertEqual(self.merged, [1])
        self.assertEqual(self.remote_branches(), ["libhal", "main"])

    def test_dry_run_keeps_branches(self):
        # Setup
        self.open_pr(1, "libhal", ["libhal/main/index.html"])

        # Exercise
        self.merge_docs("--dry-run")

        # Verify
        self.assertEqual(self.remote_branches(), ["libhal", "main"])

    # ========================== Refused merges ============================

    def test_refused_merge_is_tried_again(self):
        # Setup
        self.open_pr(1, "libhal", ["libhal/main/index.html"])
        self.refusals[1] = 2

        # Exercise
        result = self.merge_docs()

        # Verify
        self.assertEqual(result, 0)
        self.assertEqual(self.merged, [1])

    def test_failed_merge_does_not_stop_the_others(self):
        # Setup
        self.open_pr(1, "libhal", ["libhal/main/index.html"])
        self.open_pr(2, "libhal-util", ["libhal-util/main/index.html"])
        self.refusals[1] = merge_docs_prs.MERGE_ATTEMPTS

        # Exercise
        result = self.merge_docs()

        # Verify
        self.assertEqual(result, 1)
        self.assertEqual(self.merged, [2])
        self.assertTrue(self.reported_merges())


if __name__ == "__main__":
    unittest.main()
