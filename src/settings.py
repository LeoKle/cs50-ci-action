import json
from functools import lru_cache
from pathlib import Path
from typing import Annotated

from pydantic import Field, SecretStr, StringConstraints, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

# GitHub "owner/repo"
Repository = Annotated[str, StringConstraints(pattern=r"^[\w.-]+/[\w.-]+$")]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        extra="ignore",
        validate_by_name=True,  # allows Settings(GITHUB_APP_ID=...) in tests
        validate_by_alias=True,
    )

    GITHUB_APP_ID: int = Field(validation_alias="APP_ID")
    GITHUB_INSTALLATION_ID: int = Field(validation_alias="INSTALL_ID")
    GITHUB_PRIVATE_KEY_BASE64: SecretStr = Field(validation_alias="PRIVATE_KEY_B64")

    PROBLEMS_REPO: Repository  # the repository which holds the CS50 tests
    PROBLEMS_BRANCH: str  # the branch to test
    SOLUTIONS_REPO: Repository  # the repository which holds the solutions
    SOLUTIONS_BRANCH: str  # the branch of the solutions repository to use

    # for feedback on PRs; set by GitHub Actions, absent when running locally
    GITHUB_REPOSITORY: Repository | None = None
    GITHUB_EVENT_PATH: Path | None = None
    # taken from the event payload if not set explicitly (set it to test commenting locally)
    PR_NUMBER: int | None = None

    @model_validator(mode="after")
    def _pr_number_from_event(self) -> "Settings":
        if self.PR_NUMBER is None and self.GITHUB_EVENT_PATH is not None:
            self.PR_NUMBER = _read_pr_number(self.GITHUB_EVENT_PATH)
        return self


def _read_pr_number(event_path: Path) -> int | None:
    """Return the pull request number from a GitHub event payload, or None if it has none."""
    try:
        event = json.loads(event_path.read_text())
    except (OSError, ValueError) as e:
        print(f"⚠️ Warning: Could not read event file ({event_path}): {e}")
        return None

    return (event.get("pull_request") or {}).get("number")


@lru_cache
def get_settings() -> Settings:
    return Settings()
