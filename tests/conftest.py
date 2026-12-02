"""Shared fixtures for the chemflux test suite."""
import json

import pytest

from app import create_app


@pytest.fixture(scope="session")
def app():
    app = create_app()
    app.config["TESTING"] = True
    return app


@pytest.fixture()
def client(app):
    with app.test_client() as c:
        yield c


@pytest.fixture()
def post(client):
    def _post(url, payload):
        return client.post(url, data=json.dumps(payload),
                           content_type="application/json")
    return _post
