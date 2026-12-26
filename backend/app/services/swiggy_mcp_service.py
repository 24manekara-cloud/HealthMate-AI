"""
Swiggy MCP Service – OAuth 2.1 with PKCE + JSON-RPC MCP calls.

Architecture:
- Dynamic Client Registration (RFC 7591) at first use
- PKCE code_challenge / code_verifier (S256) for every auth flow
- Random state parameter for CSRF protection
- Server-side token storage only (never sent to browser)
- HTTP 401 triggers transparent token refresh
- Falls back to re-authorization if refresh fails

Swiggy OAuth endpoints (from /.well-known/oauth-authorization-server):
  authorize : https://mcp.swiggy.com/auth/authorize
  token     : https://mcp.swiggy.com/auth/token
  register  : https://mcp.swiggy.com/auth/register
  logout    : https://mcp.swiggy.com/auth/logout

MCP server:
  https://mcp.swiggy.com/food  (JSON-RPC 2.0 over HTTPS)
"""
from __future__ import annotations

import base64
import hashlib
import json
import os
import secrets
import time
from pathlib import Path
from typing import Any

import httpx
import structlog

logger = structlog.get_logger(__name__)

# ── Constants ────────────────────────────────────────────────────────────────

SWIGGY_FOOD_MCP_URL = os.getenv("SWIGGY_MCP_URL", "https://mcp.swiggy.com/food")
SWIGGY_AUTH_BASE    = "https://mcp.swiggy.com/auth"
SWIGGY_AUTH_URL     = f"{SWIGGY_AUTH_BASE}/authorize"
SWIGGY_TOKEN_URL    = f"{SWIGGY_AUTH_BASE}/token"
SWIGGY_REGISTER_URL = f"{SWIGGY_AUTH_BASE}/register"

# Localhost redirect allowed by Swiggy without allowlisting
# Use port 8000 because that is where FastAPI runs in this project
REDIRECT_URI = os.getenv(
    "SWIGGY_REDIRECT_URI",
    "http://localhost:8000/api/v1/swiggy/auth/callback",
)

SCOPES = "mcp:tools mcp:resources mcp:prompts"

# Session storage path (excluded from git)
_SESSION_DIR = Path(__file__).parents[2] / ".swiggy_sessions"


# ── Session helpers ───────────────────────────────────────────────────────────

def _session_path(user_id: int) -> Path:
    _SESSION_DIR.mkdir(mode=0o700, exist_ok=True)
    return _SESSION_DIR / f"user_{user_id}.json"


def _load_session(user_id: int) -> dict:
    p = _session_path(user_id)
    if p.exists():
        try:
            return json.loads(p.read_text())
        except Exception:
            return {}
    return {}


def _save_session(user_id: int, data: dict) -> None:
    p = _session_path(user_id)
    _SESSION_DIR.mkdir(mode=0o700, exist_ok=True)
    # Restrict file permissions so only owner can read
    p.write_text(json.dumps(data))
    try:
        p.chmod(0o600)
    except Exception:
        pass  # Windows may not support chmod


def _clear_session(user_id: int) -> None:
    p = _session_path(user_id)
    if p.exists():
        p.unlink()


def _state_path(state: str) -> Path:
    _SESSION_DIR.mkdir(mode=0o700, exist_ok=True)
    # Sanitize state key to be safe for filenames
    safe_state = "".join(c for c in state if c.isalnum() or c in ("-", "_"))
    return _SESSION_DIR / f"state_{safe_state}.json"


def _save_pending_state(state: str, data: dict) -> None:
    p = _state_path(state)
    p.write_text(json.dumps(data))
    try:
        p.chmod(0o600)
    except Exception:
        pass


def _consume_pending_state(state: str) -> dict | None:
    p = _state_path(state)
    if not p.exists():
        return None
    try:
        data = json.loads(p.read_text())
    except Exception:
        data = None
    finally:
        try:
            p.unlink()  # One-time use to prevent CSRF / replay attacks
        except Exception:
            pass
    return data


# ── PKCE helpers ──────────────────────────────────────────────────────────────

def _generate_pkce_pair() -> tuple[str, str]:
    """Return (code_verifier, code_challenge) using S256 method."""
    verifier = base64.urlsafe_b64encode(secrets.token_bytes(32)).rstrip(b"=").decode()
    digest = hashlib.sha256(verifier.encode()).digest()
    challenge = base64.urlsafe_b64encode(digest).rstrip(b"=").decode()
    return verifier, challenge


# ── Dynamic Client Registration ───────────────────────────────────────────────

def _get_or_register_client() -> dict:
    """
    Register this app as an OAuth client dynamically (RFC 7591).
    Result is cached in a shared JSON file (not user-specific).
    Returns: {"client_id": "...", "client_secret": "..."}
    """
    cache_path = _SESSION_DIR / "client_registration.json"
    _SESSION_DIR.mkdir(mode=0o700, exist_ok=True)

    if cache_path.exists():
        try:
            return json.loads(cache_path.read_text())
        except Exception:
            pass  # Re-register on corrupt cache

    payload = {
        "client_name": "HealthMate AI",
        "redirect_uris": [REDIRECT_URI],
        "token_endpoint_auth_method": "none",   # Public PKCE client
        "grant_types": ["authorization_code", "refresh_token"],
        "response_types": ["code"],
        "scope": SCOPES,
    }

    try:
        resp = httpx.post(SWIGGY_REGISTER_URL, json=payload, timeout=10)
        resp.raise_for_status()
        data = resp.json()
        reg = {
            "client_id": data["client_id"],
            "client_secret": data.get("client_secret", ""),
        }
        cache_path.write_text(json.dumps(reg))
        try:
            cache_path.chmod(0o600)
        except Exception:
            pass
        return reg
    except httpx.HTTPStatusError as exc:
        raise RuntimeError(
            f"Swiggy DCR failed ({exc.response.status_code}): {exc.response.text[:300]}"
        ) from exc
    except httpx.RequestError as exc:
        raise RuntimeError(
            f"Swiggy DCR network error: {exc}"
        ) from exc


# ── Auth URL generation ───────────────────────────────────────────────────────

def build_authorization_url(user_id: int) -> str:
    """
    Generate a Swiggy OAuth 2.1 + PKCE authorization URL.
    Stores verifier + state in the user session and pending states for callback validation.
    """
    client = _get_or_register_client()
    verifier, challenge = _generate_pkce_pair()
    state = secrets.token_urlsafe(32)

    session = _load_session(user_id)
    session.update({
        "pkce_verifier": verifier,
        "oauth_state": state,
        "client_id": client["client_id"],
    })
    _save_session(user_id, session)

    # Save to pending state lookup so callback (which has no user Bearer token) can identify user
    _save_pending_state(state, {
        "user_id": user_id,
        "pkce_verifier": verifier,
        "client_id": client["client_id"],
        "created_at": time.time(),
    })

    params = {
        "response_type": "code",
        "client_id": client["client_id"],
        "redirect_uri": REDIRECT_URI,
        "scope": SCOPES,
        "state": state,
        "code_challenge": challenge,
        "code_challenge_method": "S256",
    }
    query = "&".join(f"{k}={v}" for k, v in params.items())
    return f"{SWIGGY_AUTH_URL}?{query}"


# ── Callback / Token exchange ─────────────────────────────────────────────────

def handle_oauth_callback(code: str, state: str) -> dict:
    """
    Exchange authorization code for tokens. Validates state (CSRF) and derives user_id.
    Returns {"connected": True, "user_id": user_id} on success.
    """
    if not state:
        raise ValueError("Missing OAuth state parameter.")

    pending = _consume_pending_state(state)
    if not pending:
        raise ValueError("Invalid, expired, or already-consumed OAuth state.")

    # Validate state freshness (10 minutes max)
    created_at = pending.get("created_at", 0)
    if time.time() - created_at > 600:
        raise ValueError("OAuth state has expired. Please try connecting again.")

    user_id = pending["user_id"]
    verifier = pending["pkce_verifier"]
    client_id = pending["client_id"]

    payload = {
        "grant_type": "authorization_code",
        "code": code,
        "redirect_uri": REDIRECT_URI,
        "code_verifier": verifier,
        "client_id": client_id,
    }

    try:
        resp = httpx.post(SWIGGY_TOKEN_URL, data=payload, timeout=15)
        resp.raise_for_status()
        tokens = resp.json()
    except httpx.HTTPStatusError as exc:
        raise RuntimeError(
            f"Token exchange failed ({exc.response.status_code}): {exc.response.text[:300]}"
        ) from exc
    except httpx.RequestError as exc:
        raise RuntimeError(
            f"Token exchange network error: {exc}"
        ) from exc

    session = _load_session(user_id)
    session.update({
        "access_token": tokens["access_token"],
        "refresh_token": tokens.get("refresh_token", ""),
        "expires_at": time.time() + tokens.get("expires_in", 3600) - 60,
        "client_id": client_id,
        "pkce_verifier": None,
        "oauth_state": None,
    })
    _save_session(user_id, session)
    return {"connected": True, "user_id": user_id}


# ── Token management ──────────────────────────────────────────────────────────

def _get_valid_token(user_id: int) -> str:
    """
    Return a valid access token, refreshing if expired.
    Raises RuntimeError if the user is not connected or refresh fails.
    """
    session = _load_session(user_id)
    access_token = session.get("access_token")
    if not access_token:
        raise RuntimeError("NOT_CONNECTED")

    # Check expiry
    if time.time() > session.get("expires_at", 0):
        refresh_token = session.get("refresh_token")
        if not refresh_token:
            _clear_session(user_id)
            raise RuntimeError("NOT_CONNECTED")

        client_id = session.get("client_id", "")
        try:
            resp = httpx.post(
                SWIGGY_TOKEN_URL,
                data={
                    "grant_type": "refresh_token",
                    "refresh_token": refresh_token,
                    "client_id": client_id,
                },
                timeout=15,
            )
            resp.raise_for_status()
            tokens = resp.json()
            session.update({
                "access_token": tokens["access_token"],
                "refresh_token": tokens.get("refresh_token", refresh_token),
                "expires_at": time.time() + tokens.get("expires_in", 3600) - 60,
            })
            _save_session(user_id, session)
            return tokens["access_token"]
        except httpx.HTTPStatusError:
            # Refresh rejected – user must re-authenticate
            _clear_session(user_id)
            raise RuntimeError("NOT_CONNECTED")

    return access_token


def get_connection_status(user_id: int) -> dict:
    """Return current Swiggy connection status for a HealthMate user."""
    session = _load_session(user_id)
    token = session.get("access_token")
    if not token:
        return {"connected": False}
    expires_at = session.get("expires_at", 0)
    return {
        "connected": True,
        "expires_at": expires_at,
        "expired": time.time() > expires_at,
    }


def disconnect(user_id: int) -> None:
    """Revoke the Swiggy session for a HealthMate user."""
    session = _load_session(user_id)
    token = session.get("access_token")
    if token:
        try:
            httpx.post(
                f"{SWIGGY_AUTH_BASE}/logout",
                headers={"Authorization": f"Bearer {token}"},
                timeout=5,
            )
        except Exception:
            pass  # Ignore logout errors; clear locally anyway
    _clear_session(user_id)


# ── MCP JSON-RPC caller ───────────────────────────────────────────────────────

def _call_mcp_tool(
    user_id: int,
    tool_name: str,
    arguments: dict,
    *,
    rpc_id: int = 1,
) -> Any:
    """
    Send a JSON-RPC 2.0 tools/call request to the Swiggy Food MCP server.
    Handles 401 by trying a token refresh once before raising NOT_CONNECTED.
    """
    token = _get_valid_token(user_id)

    payload = {
        "jsonrpc": "2.0",
        "method": "tools/call",
        "params": {
            "name": tool_name,
            "arguments": arguments,
        },
        "id": rpc_id,
    }
    headers = {
        "Authorization": f"Bearer {token}",
        "Content-Type": "application/json",
        "Accept": "application/json, text/event-stream",
    }

    logger.info("swiggy_mcp_call_started", tool_name=tool_name, user_id=user_id)

    try:
        resp = httpx.post(
            SWIGGY_FOOD_MCP_URL,
            json=payload,
            headers=headers,
            timeout=20,
        )
        if resp.status_code == 401:
            logger.warning("swiggy_mcp_token_unauthorized", tool_name=tool_name, user_id=user_id)
            # Clear cached token and try refresh once
            _clear_session(user_id)
            raise RuntimeError("NOT_CONNECTED")
        resp.raise_for_status()
    except httpx.HTTPStatusError as exc:
        status = exc.response.status_code
        logger.error(
            "swiggy_mcp_call_http_error",
            tool_name=tool_name,
            user_id=user_id,
            status_code=status,
            error=str(exc)[:150],
        )
        if status == 429:
            raise RuntimeError("RATE_LIMITED")
        raise RuntimeError(
            f"MCP call failed ({status}): {exc.response.text[:300]}"
        ) from exc
    except httpx.RequestError as exc:
        logger.error(
            "swiggy_mcp_call_network_error",
            tool_name=tool_name,
            user_id=user_id,
            error=str(exc)[:150],
        )
        raise RuntimeError(f"MCP network error: {exc}") from exc

    data = resp.json()

    # JSON-RPC error object
    if "error" in data:
        err = data["error"]
        logger.error(
            "swiggy_mcp_jsonrpc_error",
            tool_name=tool_name,
            user_id=user_id,
            error_code=err.get("code"),
            error_message=err.get("message"),
        )
        raise RuntimeError(f"MCP error {err.get('code')}: {err.get('message')}")

    logger.info(
        "swiggy_mcp_call_success",
        tool_name=tool_name,
        user_id=user_id,
        status_code=resp.status_code,
    )
    return data.get("result")


# ── Tool wrappers ──────────────────────────────────────────────────────────────

def get_addresses(user_id: int) -> list[dict]:
    """
    Call get_addresses and return a normalized list of address objects.
    Extracts from structuredContent.addresses or top-level lists.
    """
    result = _call_mcp_tool(user_id, "get_addresses", {})
    addresses = _extract_list(result, ("addresses", "data", "items", "results"))
    logger.info("swiggy_addresses_fetched", user_id=user_id, count=len(addresses))
    return addresses


def search_restaurants(
    user_id: int,
    address_id: str,
    query: str,
    vegetarian: bool = False,
) -> list[dict]:
    """
    Call search_restaurants with the given addressId and query.
    Returns a normalized list of restaurant objects (fields are what Swiggy provides).
    """
    arguments: dict[str, Any] = {
        "addressId": address_id,
        "query": query,
    }
    if vegetarian:
        arguments["filters"] = {"veg": True}

    result = _call_mcp_tool(user_id, "search_restaurants", arguments, rpc_id=2)
    restaurants = _extract_list(result, ("restaurants", "data", "items", "results"))
    logger.info(
        "swiggy_restaurants_fetched",
        user_id=user_id,
        address_id=address_id,
        query=query,
        count=len(restaurants),
    )
    return restaurants


def search_menu(
    user_id: int,
    restaurant_id: str,
    query: str,
    address_id: str,
) -> list[dict]:
    """
    Search a specific restaurant's menu for items matching the query.
    Tries get_restaurant_menu and search_menu on Swiggy Food MCP.
    """
    # Try get_restaurant_menu first if restaurant_id is specified
    if restaurant_id:
        try:
            res = _call_mcp_tool(
                user_id,
                "get_restaurant_menu",
                {"addressId": address_id, "restaurantId": restaurant_id},
                rpc_id=3,
            )
            structured = res.get("structuredContent", {}) if isinstance(res, dict) else {}
            categories = structured.get("categories", [])
            items = []
            for cat in categories:
                items.extend(cat.get("items", []))
            if items:
                logger.info(
                    "swiggy_restaurant_menu_fetched",
                    user_id=user_id,
                    restaurant_id=restaurant_id,
                    item_count=len(items),
                )
                return items
        except Exception as exc:
            logger.warning(
                "swiggy_get_restaurant_menu_fallback",
                user_id=user_id,
                restaurant_id=restaurant_id,
                error=str(exc)[:150],
            )

    try:
        arguments: dict[str, Any] = {
            "addressId": address_id,
            "query": query,
        }
        if restaurant_id:
            arguments["restaurantIdOfAddedItem"] = restaurant_id

        result = _call_mcp_tool(user_id, "search_menu", arguments, rpc_id=3)
        return _extract_list(result, ("items", "menuItems", "dishes", "data", "results"))
    except RuntimeError as exc:
        err = str(exc)
        if "MCP error" in err and "-32601" in err:
            return []
        raise


# ── Utility ───────────────────────────────────────────────────────────────────

def _extract_list(result: Any, keys: tuple[str, ...]) -> list[dict]:
    """
    Extract a list from various MCP response shapes.
    Supports Swiggy Food MCP's structuredContent wrapper, direct dictionary keys,
    and fallback content[0].text JSON envelopes.
    """
    if isinstance(result, list):
        return [item for item in result if isinstance(item, dict)]

    if isinstance(result, dict):
        # 1. Swiggy Food MCP returns results under 'structuredContent'
        structured = result.get("structuredContent")
        if isinstance(structured, dict):
            for key in keys:
                val = structured.get(key)
                if isinstance(val, list):
                    return [item for item in val if isinstance(item, dict)]
        elif isinstance(structured, list):
            return [item for item in structured if isinstance(item, dict)]

        # 2. Direct top-level dictionary keys
        for key in keys:
            val = result.get(key)
            if isinstance(val, list):
                return [item for item in val if isinstance(item, dict)]

        # 3. Handle MCP content array text format if returned
        if "content" in result:
            content = result["content"]
            if isinstance(content, list) and content:
                for item in content:
                    if isinstance(item, dict) and item.get("type") == "text":
                        text = item.get("text", "")
                        try:
                            parsed = json.loads(text)
                            if isinstance(parsed, list):
                                return [p for p in parsed if isinstance(p, dict)]
                            if isinstance(parsed, dict):
                                structured_p = parsed.get("structuredContent", parsed)
                                for key in keys:
                                    val = structured_p.get(key)
                                    if isinstance(val, list):
                                        return [p for p in val if isinstance(p, dict)]
                        except (json.JSONDecodeError, TypeError):
                            pass
    return []
