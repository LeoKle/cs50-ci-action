import requests

from settings import Settings

COMMENT_MARKER = "<!-- cs50-ci-action -->"  # the HTML comment we identify the result comment by


class GitHubPRCommenter:
    def __init__(self, token, username=None):
        """
        Initialize the commenter using environment and Settings.
        If there is no repo or PR context, commenting will be disabled.
        """
        self.settings = Settings()
        self.token = token
        self.disabled = False

        if not self.settings.github_repo or not self.settings.pr_number:
            print(
                "💤 No PR context detected (missing GITHUB_REPOSITORY or PR number) "
                "— commenting disabled."
            )
            self.disabled = True
            return

        self.repo_owner, self.repo_name = self.settings.github_repo.split("/")
        self.pr_number = self.settings.pr_number
        self.api_base = f"https://api.github.com/repos/{self.repo_owner}/{self.repo_name}"

        self.headers = {
            "Authorization": f"Bearer {self.token}",
            "Accept": "application/vnd.github+json",
        }

    def _get_existing_comment(self):
        """
        Find the comment previously posted by this action on this PR.

        A comment counts as ours if it was written by a bot account (comments created with a
        GitHub App installation token are authored by `<app-slug>[bot]`) and contains
        COMMENT_MARKER. Requiring both avoids matching a human who quotes the comment.
        Follows pagination, since the API returns at most 100 comments per page.
        """
        if self.disabled:
            return None

        url = f"{self.api_base}/issues/{self.pr_number}/comments"
        params = {"per_page": 100}

        while url:
            response = requests.get(url, headers=self.headers, params=params)
            response.raise_for_status()

            for comment in response.json():
                is_bot = (comment.get("user") or {}).get("type") == "Bot"
                if is_bot and COMMENT_MARKER in (comment.get("body") or ""):
                    return comment

            # the "next" URL already carries the query string
            url = response.links.get("next", {}).get("url")
            params = None

        return None

    def post_comment(self, body):
        """
        Create or update a comment on the PR, unless commenting is disabled.
        """
        if self.disabled:
            return None

        existing_comment = self._get_existing_comment()
        comments_url = f"{self.api_base}/issues/{self.pr_number}/comments"
        body = f"{COMMENT_MARKER}\n{body.strip()}"

        if existing_comment:
            comment_id = existing_comment["id"]
            print(f"📝 Updating existing comment (id={comment_id})...")
            response = requests.patch(
                f"{self.api_base}/issues/comments/{comment_id}",
                headers=self.headers,
                json={"body": body},
            )
            response.raise_for_status()
        else:
            print("💬 Creating new PR comment...")
            response = requests.post(
                comments_url,
                headers=self.headers,
                json={"body": body},
            )
            response.raise_for_status()

        print("✅ Comment posted/updated successfully.")
