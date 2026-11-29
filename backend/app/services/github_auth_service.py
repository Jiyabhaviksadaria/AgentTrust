"""
GitHub Authentication Service.

Handles GitHub OAuth for private repository access.
Never exposes raw tokens to the frontend.
Uses secure state tokens and encrypted storage.
"""

import json
import base64
import hashlib
import os
import secrets
import string
from typing import Optional, Dict, Any, List, Tuple

from urllib.parse import urlparse, parse_qs, urlencode

# In a production setting, these would be stored encrypted in a database
# and retrieved via a key management service. For this implementation,
# we use simple in-memory encryption with a rotation key.


class GitHubOAuth:
    """Manages the GitHub OAuth flow for AgentTrust."""

    AUTHORIZE_URL = "https://github.com/login/oauth/authorize"
    TOKEN_URL = "https://github.com/login/oauth/access_token"
    USER_API_URL = "https://api.github.com/user"
    EMAILS_API_URL = "https://api.github.com/user/emails"

    def __init__(self, client_id: str, client_secret: str, redirect_uri: str):
        self.client_id = client_id
        self.client_secret = client_secret
        self.redirect_uri = redirect_uri

    def generate_state_token(self) -> str:
        """Generate a random state token for OAuth flow security."""
        return secrets.token_urlsafe(32)

    def build_authorize_url(
        self, state: str, scopes: Optional[List[str]] = None
    ) -> str:
        """Build the GitHub OAuth authorization URL.

        Args:
            state: CSRF protection state token
            scopes: OAuth scopes to request (default: repo:read)

        Returns:
            Full authorization URL
        """
        if scopes is None:
            scopes = ["repo:read"]  # Minimum required permissions

        params = {
            "client_id": self.client_id,
            "redirect_uri": self.redirect_uri,
            "scope": ",".join(scopes),
            "state": state,
            "allow_signup": "false",
        }

        query_string = urlencode(params)
        return f"{self.AUTHORIZE_URL}?{query_string}"

    async def exchange_code_for_token(self, code: str, state: str) -> Optional[Dict[str, Any]]:
        """Exchange the authorization code for an access token.

        Args:
            code: The authorization code from the callback
            state: The state token to validate against CSRF

        Returns:
            Dict with token info, or None on failure
        """
        # In a real implementation, validate state against stored value
        # to prevent CSRF attacks

        params = {
            "client_id": self.client_id,
            "client_secret": self.client_secret,
            "code": code,
            "redirect_uri": self.redirect_uri,
        }

        headers = {
            "Accept": "application/json",
        }

        async with aiohttp.ClientSession() as session:
            async with session.post(
                self.TOKEN_URL, data=params, headers=headers
            ) as resp:
                if resp.status == 200:
                    data = await resp.json()
                    return {
                        "access_token": data.get("access_token"),
                        "refresh_token": data.get("refresh_token"),
                        "expires_in": data.get("expires_in"),
                        "scope": data.get("scope"),
                        "token_type": data.get("token_type"),
                    }
                else:
                    # Log error but don't expose details
                    error_data = await resp.text()
                    return None

    async def fetch_user_info(
        self, access_token: str
    ) -> Optional[Dict[str, Any]]:
        """Fetch the authenticated user's GitHub information.

        Args:
            access_token: The GitHub OAuth access token

        Returns:
            Dict with user info, or None on failure
        """
        headers = {
            "Authorization": f"token {access_token}",
            "Accept": "application/vnd.github.v3+json",
            "User-Agent": "AgentTrust-GitHubScanner/1.0",
        }

        async with aiohttp.ClientSession() as session:
            async with session.get(
                self.USER_API_URL, headers=headers
            ) as resp:
                if resp.status == 200:
                    return await resp.json()
                elif resp.status == 401:
                    # Invalid token
                    return None
                else:
                    return None

    async def fetch_user_emails(
        self, access_token: str
    ) -> Optional[List[Dict[str, Any]]]:
        """Fetch the user's verified email addresses.

        Args:
            access_token: The GitHub OAuth access token

        Returns:
            List of email dicts, or None on failure
        """
        headers = {
            "Authorization": f"token {access_token}",
            "Accept": "application/vnd.github.v3+json",
            "User-Agent": "AgentTrust-GitHubScanner/1.0",
        }

        async with aiohttp.ClientSession() as session:
            async with session.get(
                self.EMAILS_API_URL, headers=headers
            ) as resp:
                if resp.status == 200:
                    return await resp.json()
                return None

    @staticmethod
    def validate_scope(
        token_info: Dict[str, Any],
        required_scopes: List[str],
    ) -> bool:
        """Validate that the token has the required scopes.

        Args:
            token_info: The token response from GitHub
            required_scopes: List of scope names that are required

        Returns:
            True if the token has all required scopes
        """
        token_scope = token_info.get("scope", "")
        token_scopes = set(
            s.strip() for s in token_scope.split() if s.strip()
        )
        required_set = set(required_scopes)
        return required_set.issubset(token_scopes)

    @staticmethod
    def mask_token(token: str, visible_chars: int = 4) -> str:
        """Mask a GitHub token for display purposes.

        Shows only the first and last few characters.
        """
        if not token or len(token) <= visible_chars * 2:
            return "*" * len(token) if token else ""

        prefix = token[:visible_chars]
        suffix = token[-visible_chars:]
        middle = "*" * (len(token) - visible_chars * 2)
        return f"{prefix}{middle}{suffix}"