import base64
import os
import shutil
import subprocess
import tempfile
from pathlib import Path


def _git_auth_env(token: str) -> dict[str, str]:
    env = os.environ.copy()
    env["GIT_TERMINAL_PROMPT"] = "0"  # fail instead of hanging on an auth prompt

    if token:
        basic = base64.b64encode(f"x-access-token:{token}".encode()).decode()
        # append after any GIT_CONFIG_* entries that are already set instead of overwriting them
        index = int(env.get("GIT_CONFIG_COUNT", "0"))
        env[f"GIT_CONFIG_KEY_{index}"] = "http.https://github.com/.extraheader"
        env[f"GIT_CONFIG_VALUE_{index}"] = f"AUTHORIZATION: basic {basic}"
        env["GIT_CONFIG_COUNT"] = str(index + 1)

    return env


class GithubRepoCloner:
    def __init__(self, token, repository, branch):
        self.tmpdir = tempfile.mkdtemp()
        self.repository = repository
        self.repo_name = repository.split("/")[-1]

        self.repo_dir = Path(self.tmpdir) / self.repo_name
        clone_url = f"https://github.com/{repository}.git"
        print(f"Cloning {repository} into {self.repo_dir}...")
        subprocess.run(
            ["git", "clone", "--single-branch", "-b", branch, clone_url, str(self.repo_dir)],
            check=True,
            env=_git_auth_env(token),
        )

        print(f"Repo cloned to: {self.repo_dir}")

    def get_repo_dir(self):
        """Return the full path of the cloned repository folder."""
        return self.repo_dir

    def __del__(self):
        if hasattr(self, "tmpdir") and Path(self.tmpdir).exists():
            print(f"Cleaning up temp directory: {self.tmpdir}")
            shutil.rmtree(self.tmpdir)
