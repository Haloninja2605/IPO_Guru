def test_register_hashes_password_and_login_is_case_insensitive(client):
    response = client.post(
        "/api/auth/register",
        json={
            "full_name": "Test Investor",
            "email": "Investor@Example.com",
            "investor_horizon": "long_term",
            "password": "secure-password",
            "terms_accepted": True,
        },
    )
    assert response.status_code == 201

    login_response = client.post(
        "/api/auth/login",
        json={"email": "investor@example.com", "password": "secure-password"},
    )
    assert login_response.status_code == 200
    assert login_response.get_json()["access_token"]
    assert login_response.get_json()["refresh_token"]
    assert login_response.get_json()["user"]["investor_profile"] == "LONG_TERM"


def test_register_rejects_missing_terms(client):
    response = client.post(
        "/api/auth/register",
        json={
            "full_name": "Test Investor",
            "email": "investor@example.com",
            "investor_profile": "BOTH",
            "password": "secure-password",
            "terms_accepted": False,
        },
    )
    assert response.status_code == 400


def test_register_rejects_short_password(client):
    response = client.post(
        "/api/auth/register",
        json={
            "full_name": "Test Investor",
            "email": "investor@example.com",
            "investor_profile": "BOTH",
            "password": "short",
            "terms_accepted": True,
        },
    )
    assert response.status_code == 400


def test_register_rejects_duplicate_email(client, registered_user):
    response = client.post(
        "/api/auth/register",
        json={
            "full_name": "Another Investor",
            "email": "INVESTOR@example.com",
            "investor_profile": "SHORT_TERM",
            "password": "secure-password",
            "terms_accepted": True,
        },
    )
    assert response.status_code == 409


def test_login_rejects_wrong_password(client, registered_user):
    response = client.post(
        "/api/auth/login",
        json={"email": "investor@example.com", "password": "wrong-password"},
    )
    assert response.status_code == 401


def test_authenticated_profile_returns_user(client, registered_user):
    response = client.get(
        "/api/auth/me",
        headers={"Authorization": f"Bearer {registered_user['access_token']}"},
    )

    assert response.status_code == 200
    assert response.get_json()["user"]["email"] == "investor@example.com"
    assert response.get_json()["user"]["investor_profile"] == "BOTH"


def test_refresh_and_logout_revoke_both_tokens(client, app, registered_user):
    headers = {"Authorization": f"Bearer {registered_user['access_token']}"}
    refresh_response = client.post(
        "/api/auth/refresh",
        headers={"Authorization": f"Bearer {registered_user['refresh_token']}"},
    )
    assert refresh_response.status_code == 200
    assert refresh_response.get_json()["access_token"]

    logout_response = client.post(
        "/api/auth/logout",
        headers=headers,
        json={"refresh_token": registered_user["refresh_token"]},
    )
    assert logout_response.status_code == 200

    assert app.extensions["redis"].values
    revoked_access = client.get("/api/auth/me", headers=headers)
    assert revoked_access.status_code == 401

    revoked_refresh = client.post(
        "/api/auth/refresh",
        headers={"Authorization": f"Bearer {registered_user['refresh_token']}"},
    )
    assert revoked_refresh.status_code == 401
