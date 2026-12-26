"""
Tests for Swiggy MCP integration endpoints.
"""
from unittest.mock import patch
from app.services import swiggy_mcp_service as svc


def _get_auth_headers(client, email="swiggyuser@example.com"):
    client.post("/api/v1/auth/register", json={
        "email": email,
        "password": "password123"
    })
    resp = client.post("/api/v1/auth/login", data={
        "username": email,
        "password": "password123"
    })
    token = resp.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


def test_swiggy_status_disconnected(client):
    headers = _get_auth_headers(client, "disconnected@example.com")
    resp = client.get("/api/v1/swiggy/status", headers=headers)
    assert resp.status_code == 200
    data = resp.json()
    assert data["connected"] is False


def test_swiggy_addresses_not_connected(client):
    headers = _get_auth_headers(client, "noaddr@example.com")
    resp = client.get("/api/v1/swiggy/addresses", headers=headers)
    assert resp.status_code == 401
    assert resp.json()["detail"]["error"] == "NOT_CONNECTED"


def test_swiggy_search_validation_empty_fields(client):
    headers = _get_auth_headers(client, "searchval@example.com")
    resp = client.post("/api/v1/swiggy/search-restaurants", json={
        "address_id": "",
        "meal_name": "",
        "meal_type": "lunch",
    }, headers=headers)
    assert resp.status_code == 400


def test_swiggy_auth_start_builds_url(client):
    headers = _get_auth_headers(client, "authstart@example.com")
    with patch("app.services.swiggy_mcp_service._get_or_register_client") as mock_reg:
        mock_reg.return_value = {"client_id": "test_client_123", "client_secret": ""}
        resp = client.get("/api/v1/swiggy/auth/start", headers=headers)
        assert resp.status_code == 200
        url = resp.json()["authorization_url"]
        assert "https://mcp.swiggy.com/auth/authorize" in url
        assert "client_id=test_client_123" in url
        assert "code_challenge=" in url


def test_swiggy_callback_without_auth_header_succeeds(client):
    """
    Verify the OAuth callback can be reached by a browser redirect WITHOUT
    any Authorization header, and securely resolves user_id via the state parameter.
    """
    user_id = 42
    state = "test_valid_oauth_state_12345"
    verifier = "test_pkce_verifier_secret_12345"

    # Pre-save pending state as would happen during auth_start
    svc._save_pending_state(state, {
        "user_id": user_id,
        "pkce_verifier": verifier,
        "client_id": "test_client_123",
        "created_at": 9999999999.0,  # far future
    })

    with patch("httpx.post") as mock_post:
        # Mock Swiggy token endpoint response
        mock_post.return_value.status_code = 200
        mock_post.return_value.json.return_value = {
            "access_token": "swiggy_test_access_token_jwt",
            "refresh_token": "swiggy_test_refresh_token",
            "expires_in": 3600,
        }
        mock_post.return_value.raise_for_status = lambda: None

        # Request callback with NO auth header, following redirect=False
        resp = client.get(
            f"/api/v1/swiggy/auth/callback?code=swiggy_auth_code_xyz&state={state}",
            follow_redirects=False,
        )

        # Must redirect to frontend with success flag
        assert resp.status_code == 307
        assert "http://localhost:5173/meal-plan?swiggy=connected" in resp.headers["location"]

        # User session must now have the access token stored securely
        session = svc._load_session(user_id)
        assert session.get("access_token") == "swiggy_test_access_token_jwt"

        # State must have been consumed (one-time use, cannot be replayed)
        assert svc._consume_pending_state(state) is None


def test_swiggy_callback_with_invalid_state_redirects_error(client):
    resp = client.get(
        "/api/v1/swiggy/auth/callback?code=anycode&state=non_existent_state",
        follow_redirects=False,
    )
    assert resp.status_code == 307
    assert "swiggy=error" in resp.headers["location"]


def test_swiggy_callback_with_error_param_redirects_denied(client):
    resp = client.get(
        "/api/v1/swiggy/auth/callback?error=access_denied&state=anystate",
        follow_redirects=False,
    )
    assert resp.status_code == 307
    assert "swiggy=denied" in resp.headers["location"]


def test_swiggy_search_restaurants_with_mock_mcp(client):
    headers = _get_auth_headers(client, "mcpsearch@example.com")
    mock_restaurants = [
        {
            "restaurantId": "rest_101",
            "name": "Punjabi Rasoi",
            "rating": 4.5,
            "cuisines": ["North Indian", "Punjabi"],
            "deliveryTime": "25 mins",
            "isVeg": True,
        }
    ]
    with patch("app.services.swiggy_mcp_service.search_restaurants") as mock_search:
        mock_search.return_value = mock_restaurants
        resp = client.post("/api/v1/swiggy/search-restaurants", json={
            "address_id": "addr_999",
            "meal_name": "Paneer Roti Thali",
            "meal_type": "lunch",
            "vegetarian": True,
        }, headers=headers)
        assert resp.status_code == 200
        data = resp.json()
        assert data["count"] == 1
        assert data["restaurants"][0]["name"] == "Punjabi Rasoi"
        assert data["vegetarian_filter"] is True


def test_swiggy_addresses_success(client):
    """Test successful address retrieval with Swiggy Food MCP structuredContent envelope."""
    headers = _get_auth_headers(client, "addr_success@example.com")
    mock_mcp_result = {
        "structuredContent": {
            "addresses": [
                {
                    "id": "crk2la1nn1bqj8t8nk7g__AUMjAQS2Yu03C-5vuQqVMZ",
                    "addressLine": "Ramdeobaba University, Nagpur, Maharashtra 440013, India",
                    "phoneNumber": "****2070",
                    "addressCategory": "Work",
                    "addressTag": "Work",
                }
            ]
        }
    }
    with patch("app.services.swiggy_mcp_service._call_mcp_tool") as mock_tool:
        mock_tool.return_value = mock_mcp_result
        resp = client.get("/api/v1/swiggy/addresses", headers=headers)
        assert resp.status_code == 200
        data = resp.json()
        assert data["count"] == 1
        assert len(data["addresses"]) == 1
        addr = data["addresses"][0]
        assert addr["id"] == "crk2la1nn1bqj8t8nk7g__AUMjAQS2Yu03C-5vuQqVMZ"
        assert "Ramdeobaba University" in addr["addressLine"]
        assert addr["addressTag"] == "Work"


def test_swiggy_addresses_empty_list(client):
    """Test when Swiggy account has no saved addresses."""
    headers = _get_auth_headers(client, "addr_empty@example.com")
    mock_mcp_result = {
        "structuredContent": {
            "addresses": []
        }
    }
    with patch("app.services.swiggy_mcp_service._call_mcp_tool") as mock_tool:
        mock_tool.return_value = mock_mcp_result
        resp = client.get("/api/v1/swiggy/addresses", headers=headers)
        assert resp.status_code == 200
        data = resp.json()
        assert data["count"] == 0
        assert data["addresses"] == []


def test_swiggy_addresses_expired_auth(client):
    """Test handling of expired token or rejected session (401 NOT_CONNECTED)."""
    headers = _get_auth_headers(client, "addr_expired@example.com")
    with patch("app.services.swiggy_mcp_service._call_mcp_tool") as mock_tool:
        mock_tool.side_effect = RuntimeError("NOT_CONNECTED")
        resp = client.get("/api/v1/swiggy/addresses", headers=headers)
        assert resp.status_code == 401
        data = resp.json()
        assert data["detail"]["error"] == "NOT_CONNECTED"
        assert "Connect your Swiggy account first" in data["detail"]["message"]


def test_swiggy_addresses_mcp_error(client):
    """Test handling of downstream MCP server error (502 MCP_ERROR)."""
    headers = _get_auth_headers(client, "addr_mcperr@example.com")
    with patch("app.services.swiggy_mcp_service._call_mcp_tool") as mock_tool:
        mock_tool.side_effect = RuntimeError("MCP error -32603: Internal JSON-RPC error")
        resp = client.get("/api/v1/swiggy/addresses", headers=headers)
        assert resp.status_code == 502
        data = resp.json()
        assert data["detail"]["error"] == "MCP_ERROR"
        assert "-32603" in data["detail"]["message"]


def test_swiggy_addresses_malformed_response(client):
    """Test that malformed/corrupted MCP responses safely return empty list without crashing."""
    headers = _get_auth_headers(client, "addr_malformed@example.com")
    # Various malformed payloads
    for malformed_payload in [
        {"structuredContent": "not-a-dict"},
        {"structuredContent": None},
        {"content": [{"type": "text", "text": "invalid { json"}]},
        {"unexpected_key": [1, 2, 3]},
        None,
    ]:
        with patch("app.services.swiggy_mcp_service._call_mcp_tool") as mock_tool:
            mock_tool.return_value = malformed_payload
            resp = client.get("/api/v1/swiggy/addresses", headers=headers)
            assert resp.status_code == 200
            data = resp.json()
            assert data["count"] == 0
            assert data["addresses"] == []

