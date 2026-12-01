from github import commenter as commenter_module
from github.commenter import COMMENT_MARKER, GitHubPRCommenter
from settings import Settings


class FakeResponse:
    def __init__(self, json_data=None, next_url=None):
        self._json = json_data if json_data is not None else {}
        self.links = {"next": {"url": next_url}} if next_url else {}

    def json(self):
        return self._json

    def raise_for_status(self):
        pass


def make_commenter(monkeypatch):
    monkeypatch.setattr(Settings(), "github_repo", "owner/repo", raising=False)
    monkeypatch.setattr(Settings(), "pr_number", 7, raising=False)
    return GitHubPRCommenter(token="token")


def comment(comment_id, body, user_type="Bot"):
    return {"id": comment_id, "body": body, "user": {"type": user_type}}


def test_finds_marked_bot_comment_on_later_page(monkeypatch):
    pages = {
        "first": FakeResponse(
            [comment(1, "unrelated", "User"), comment(2, "other bot")], next_url="second"
        ),
        "second": FakeResponse([comment(3, f"{COMMENT_MARKER}\nresults")]),
    }
    requested = []

    def fake_get(url, **kwargs):
        requested.append(url)
        return pages["first" if url.endswith("/comments") else url]

    monkeypatch.setattr(commenter_module.requests, "get", fake_get)

    found = make_commenter(monkeypatch)._get_existing_comment()

    assert found["id"] == 3
    assert len(requested) == 2


def test_ignores_marker_quoted_by_human(monkeypatch):
    monkeypatch.setattr(
        commenter_module.requests,
        "get",
        lambda url, **kwargs: FakeResponse([comment(1, f"> {COMMENT_MARKER}", "User")]),
    )

    assert make_commenter(monkeypatch)._get_existing_comment() is None


def test_updates_existing_comment_and_keeps_marker(monkeypatch):
    calls = []
    monkeypatch.setattr(
        commenter_module.requests,
        "get",
        lambda url, **kwargs: FakeResponse([comment(42, f"{COMMENT_MARKER}\nold")]),
    )
    monkeypatch.setattr(
        commenter_module.requests,
        "patch",
        lambda url, **kwargs: calls.append(("patch", url, kwargs["json"])) or FakeResponse(),
    )
    monkeypatch.setattr(
        commenter_module.requests,
        "post",
        lambda url, **kwargs: calls.append(("post", url, kwargs["json"])) or FakeResponse(),
    )

    make_commenter(monkeypatch).post_comment("new results\n")

    assert calls == [
        (
            "patch",
            "https://api.github.com/repos/owner/repo/issues/comments/42",
            {"body": f"{COMMENT_MARKER}\nnew results"},
        )
    ]
