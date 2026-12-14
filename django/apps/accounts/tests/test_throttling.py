"""
Rate limit: 10 req/s per user/client. Tested against the (anonymous) health
endpoint, which depends on no product model.
"""

import pytest
from rest_framework.test import APIClient


@pytest.mark.django_db
def test_requests_within_limit_succeed():
    client = APIClient()

    for _ in range(10):
        response = client.get("/api/v1/health/")
        assert response.status_code == 200


@pytest.mark.django_db
def test_requests_over_limit_are_rejected():
    client = APIClient()

    for _ in range(10):
        client.get("/api/v1/health/")

    response = client.get("/api/v1/health/")
    assert response.status_code == 429
