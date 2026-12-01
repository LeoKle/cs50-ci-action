import json

import pytest
from pydantic import ValidationError

from settings import Settings

REQUIRED_ENV = {
    "APP_ID": "12345",
    "INSTALL_ID": "67890",
    "PRIVATE_KEY_B64": "c2VjcmV0",
    "PROBLEMS_REPO": "org/problems",
    "PROBLEMS_BRANCH": "main",
    "SOLUTIONS_REPO": "org/solutions",
    "SOLUTIONS_BRANCH": "dev",
}
OPTIONAL_ENV = ("GITHUB_REPOSITORY", "GITHUB_EVENT_PATH", "PR_NUMBER")


@pytest.fixture
def env(monkeypatch):
    """
    Start every test from a known environment. GitHub Actions sets GITHUB_REPOSITORY and
    GITHUB_EVENT_PATH on the CI runner itself, so they have to be cleared as well.
    """
    for name in OPTIONAL_ENV:
        monkeypatch.delenv(name, raising=False)
    for name, value in REQUIRED_ENV.items():
        monkeypatch.setenv(name, value)
    return monkeypatch


def load() -> Settings:
    return Settings(_env_file=None)  # ignore a developer's local .env


def test_reads_env_vars_by_alias(env):
    settings = load()

    assert settings.GITHUB_APP_ID == 12345
    assert settings.GITHUB_INSTALLATION_ID == 67890
    assert settings.GITHUB_PRIVATE_KEY_BASE64.get_secret_value() == "c2VjcmV0"
    assert settings.PROBLEMS_REPO == "org/problems"
    assert settings.SOLUTIONS_BRANCH == "dev"


def test_private_key_is_hidden_in_repr(env):
    assert "c2VjcmV0" not in repr(load())


def test_missing_required_value_fails(env):
    env.delenv("INSTALL_ID")

    with pytest.raises(ValidationError, match="INSTALL_ID"):
        load()


def test_non_numeric_app_id_fails(env):
    env.setenv("APP_ID", "abc")

    with pytest.raises(ValidationError, match="APP_ID"):
        load()


@pytest.mark.parametrize("value", ["problems", "org/problems/extra", "https://github.com/o/r"])
def test_invalid_repository_fails(env, value):
    env.setenv("PROBLEMS_REPO", value)

    with pytest.raises(ValidationError, match="PROBLEMS_REPO"):
        load()


def test_local_mode_has_no_pr_context(env):
    settings = load()

    assert settings.GITHUB_REPOSITORY is None
    assert settings.PR_NUMBER is None


def test_pr_number_from_event_file(env, tmp_path):
    event = tmp_path / "event.json"
    event.write_text(json.dumps({"pull_request": {"number": 42}}))
    env.setenv("GITHUB_EVENT_PATH", str(event))

    assert load().PR_NUMBER == 42


def test_non_pr_event_has_no_pr_number(env, tmp_path):
    event = tmp_path / "event.json"
    event.write_text(json.dumps({"ref": "refs/heads/main"}))
    env.setenv("GITHUB_EVENT_PATH", str(event))

    assert load().PR_NUMBER is None


def test_unreadable_event_file_is_a_warning(env, tmp_path, capsys):
    env.setenv("GITHUB_EVENT_PATH", str(tmp_path / "missing.json"))

    assert load().PR_NUMBER is None
    assert "Could not read event file" in capsys.readouterr().out


def test_explicit_pr_number_wins_over_event_file(env, tmp_path):
    event = tmp_path / "event.json"
    event.write_text(json.dumps({"pull_request": {"number": 42}}))
    env.setenv("GITHUB_EVENT_PATH", str(event))
    env.setenv("PR_NUMBER", "7")

    assert load().PR_NUMBER == 7
