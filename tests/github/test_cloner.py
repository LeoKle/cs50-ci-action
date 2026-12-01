import base64
import subprocess
import unittest
from pathlib import Path
from unittest import mock

from github.cloner import GithubRepoCloner, _git_auth_env


class TestGithubRepoCloner(unittest.TestCase):
    def test_cloner(self):
        # NOTE: Public repos can be cloned with an empty token ("")
        repo = "github/.github"
        branch = "main"

        cloner = GithubRepoCloner(token="", repository=repo, branch=branch)

        repo_dir = cloner.get_repo_dir()
        self.assertTrue(Path(repo_dir).exists(), f"Repo dir does not exist: {repo_dir}")

        git_dir = Path(repo_dir) / ".git"
        self.assertTrue(git_dir.exists(), f".git directory missing in {repo_dir}")

    def test_token_not_in_command_line(self):
        token = "ghs_secret"
        with (
            mock.patch.dict("os.environ", clear=True),
            mock.patch("github.cloner.subprocess.run") as run,
        ):
            GithubRepoCloner(token=token, repository="owner/repo", branch="main")

        args = run.call_args.args[0]
        self.assertFalse(any(token in arg for arg in args), args)

        env = run.call_args.kwargs["env"]
        expected = base64.b64encode(f"x-access-token:{token}".encode()).decode()
        self.assertEqual(env["GIT_CONFIG_COUNT"], "1")
        self.assertEqual(env["GIT_CONFIG_KEY_0"], "http.https://github.com/.extraheader")
        self.assertEqual(env["GIT_CONFIG_VALUE_0"], f"AUTHORIZATION: basic {expected}")

    def test_error_message_does_not_leak_token(self):
        token = "ghs_secret"
        failure = subprocess.CalledProcessError(128, ["git", "clone", "https://github.com/x/y"])
        with (
            mock.patch("github.cloner.subprocess.run", side_effect=failure) as run,
            self.assertRaises(subprocess.CalledProcessError) as ctx,
        ):
            GithubRepoCloner(token=token, repository="owner/repo", branch="main")

        self.assertNotIn(token, str(ctx.exception))
        self.assertNotIn(token, str(run.call_args.args[0]))

    def test_keeps_existing_git_config_env(self):
        existing = {
            "GIT_CONFIG_COUNT": "1",
            "GIT_CONFIG_KEY_0": "core.autocrlf",
            "GIT_CONFIG_VALUE_0": "false",
        }
        with mock.patch.dict("os.environ", existing, clear=True):
            env = _git_auth_env("ghs_secret")

        self.assertEqual(env["GIT_CONFIG_COUNT"], "2")
        self.assertEqual(env["GIT_CONFIG_KEY_0"], "core.autocrlf")
        self.assertEqual(env["GIT_CONFIG_KEY_1"], "http.https://github.com/.extraheader")

    def test_no_auth_header_without_token(self):
        with mock.patch.dict("os.environ", clear=True):
            env = _git_auth_env("")
        self.assertNotIn("GIT_CONFIG_COUNT", env)
        self.assertEqual(env["GIT_TERMINAL_PROMPT"], "0")
