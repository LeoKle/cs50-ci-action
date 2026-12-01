import base64
import os
import time

import jwt
import requests
from cryptography.hazmat.primitives import serialization


class GithubAuthProvider:
    def __init__(self, app_id: int, private_key: str, install_id: int):
        private_key_bytes = base64.b64decode(private_key)

        private_key = serialization.load_pem_private_key(
            private_key_bytes,
            password=None,
        )

        # generate JWT (max 10 min validity)
        now = int(time.time())
        payload = {
            "iat": now - 60,  # issued at (backdate 1 min for clock skew)
            "exp": now + (9 * 60),  # expires after 9 minutes
            "iss": str(app_id),  # GitHub App ID; PyJWT requires a string
        }

        jwt_token = jwt.encode(payload, private_key, algorithm="RS256")

        # exchange JWT for installation access token
        headers = {
            "Authorization": f"Bearer {jwt_token}",
            "Accept": "application/vnd.github+json",
        }
        url = f"https://api.github.com/app/installations/{install_id}/access_tokens"
        resp = requests.post(url, headers=headers)
        resp.raise_for_status()
        self.token = resp.json()["token"]

        # The token is generated at runtime, so GitHub does not know to redact it.
        # Register it as a secret so it is masked if it ever shows up in the job log.
        if os.getenv("GITHUB_ACTIONS") == "true":
            print(f"::add-mask::{self.token}")

    def get_token(self):
        return self.token
