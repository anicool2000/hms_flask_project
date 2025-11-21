def test_register_login(client):
    # register
    resp = client.post(
        "/auth/register",
        data={"username": "testuser", "password": "test", "full_name": "Test User", "usertype": "p"},
        follow_redirects=True,
    )
    assert resp.status_code == 200

    # login
    resp = client.post(
        "/auth/login",
        data={"username": "testuser", "password": "test"},
        follow_redirects=True,
    )
    assert resp.status_code == 200
