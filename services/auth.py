"""Duffel Bearer token authentication provider for FlightFinder."""

from __future__ import annotations

from typing import Dict, Optional

from config.settings import DuffelConfig, get_duffel_config


class DuffelAuthError(Exception):
    """Raised when Duffel Bearer token authentication is missing or rejected."""

    def __init__(self, user_message: str, status_code: Optional[int] = None) -> None:
        super().__init__(user_message)
        self.user_message = user_message
        self.status_code = status_code


class DuffelAuthProvider:
    """Provides validated Bearer token authentication headers for Duffel REST API calls."""

    def __init__(self, config: Optional[DuffelConfig] = None) -> None:
        self._config = config or get_duffel_config()

    @property
    def config(self) -> DuffelConfig:
        return self._config

    def get_access_token(self) -> str:
        """Return the configured Duffel Bearer access token or raise DuffelAuthError."""
        token = self._config.access_token.strip()
        if not token:
            raise DuffelAuthError(
                "Duffel API access token is missing. Set DUFFEL_ACCESS_TOKEN in your .env file."
            )
        return token

    def get_auth_headers(self) -> Dict[str, str]:
        """Build Duffel REST API request headers with Bearer token and Duffel-Version."""
        token = self.get_access_token()
        return {
            "Authorization": f"Bearer {token}",
            "Duffel-Version": self._config.api_version,
            "Accept": "application/json",
            "Content-Type": "application/json",
        }


def get_auth_provider() -> DuffelAuthProvider:
    """Return a DuffelAuthProvider loaded with the latest environment configuration."""
    return DuffelAuthProvider(config=get_duffel_config())
