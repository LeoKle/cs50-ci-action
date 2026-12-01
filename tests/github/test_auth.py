import base64
from unittest import mock

import jwt
import pytest
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import rsa

from github.auth import GithubAuthProvider


@pytest.fixture(scope="module")
def key():
    return rsa.generate_private_key(public_exponent=65537, key_size=2048)


@pytest.fixture
def private_key_b64(key):
    pem = key.private_bytes(
        serialization.Encoding.PEM,
        serialization.PrivateFormat.PKCS8,
        serialization.NoEncryption(),
    )
    return base64.b64encode(pem).decode()


@pytest.fixture
def post():
    with mock.patch("github.auth.requests.post") as post:
        post.return_value.json.return_value = {"token": "ghs_installation"}
        yield post


def test_exchanges_jwt_for_installation_token(post, key, private_key_b64):
    token = GithubAuthProvider(app_id=123, private_key=private_key_b64, install_id=456).get_token()

    assert token == "ghs_installation"
    assert post.call_args.args[0] == "https://api.github.com/app/installations/456/access_tokens"

    sent_jwt = post.call_args.kwargs["headers"]["Authorization"].removeprefix("Bearer ")
    claims = jwt.decode(sent_jwt, key.public_key(), algorithms=["RS256"], issuer="123")
    assert claims["iss"] == "123"


def test_masks_token_in_github_actions(post, private_key_b64, monkeypatch, capsys):
    monkeypatch.setenv("GITHUB_ACTIONS", "true")

    GithubAuthProvider(app_id=123, private_key=private_key_b64, install_id=456)

    assert "::add-mask::ghs_installation" in capsys.readouterr().out


def test_does_not_print_token_outside_github_actions(post, private_key_b64, monkeypatch, capsys):
    monkeypatch.delenv("GITHUB_ACTIONS", raising=False)

    GithubAuthProvider(app_id=123, private_key=private_key_b64, install_id=456)

    assert "ghs_installation" not in capsys.readouterr().out
