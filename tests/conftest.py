import secrets
import pytest
from fastapi.testclient import TestClient
from directorygate.app import create_app
from directorygate.store import digest


@pytest.fixture
def setup(tmp_path):
    tokens = {t: secrets.token_urlsafe(32) for t in ["alpha", "beta"]}
    config = {
        "cookie_key": secrets.token_urlsafe(40),
        "app_url": "http://testserver",
        "tenants": {
            t: {
                "token_sha256": digest(token),
                "issuer": "http://127.0.0.1:8898/realms/" + t,
                "label": t,
            }
            for t, token in tokens.items()
        },
    }
    app = create_app(config, tmp_path, False)
    return TestClient(app), app.state.store, tokens
