"""Target URL validation guard defending against SSRF and unsafe schemes."""

from __future__ import annotations

import ipaddress
import socket
from urllib.parse import urljoin, urlparse

BLOCKED_METADATA_HOSTS = frozenset(
    {
        "169.254.169.254",
        "metadata.google.internal",
        "metadata.goog",
    }
)


class UnsafeTargetURLError(ValueError):
    """Raised when a test target URL violates TestFlow's security guard."""


class URLGuard:
    """Validates HTTP(S) target URLs before any API or Playwright request executes."""

    def __init__(self, *, allow_local_targets: bool = False) -> None:
        self._allow_local_targets = allow_local_targets

    def resolve_and_validate(self, *, base_url: str, raw_path_or_url: str) -> str:
        target = raw_path_or_url.strip() if raw_path_or_url.strip() else base_url.strip()
        if not target.startswith(("http://", "https://")):
            if "://" in target:
                raise UnsafeTargetURLError(f"Disallowed URL scheme in '{target}'.")
            target = urljoin(base_url.rstrip("/") + "/", target.lstrip("/"))
        return self.validate(target)

    def validate(self, url: str) -> str:
        parsed = urlparse(url.strip())
        if parsed.scheme.lower() not in {"http", "https"}:
            raise UnsafeTargetURLError(f"Scheme '{parsed.scheme}' is not allowed; use http/https.")
        hostname = (parsed.hostname or "").strip().lower()
        if not hostname:
            raise UnsafeTargetURLError("Target URL must include a valid hostname.")
        if hostname in BLOCKED_METADATA_HOSTS:
            raise UnsafeTargetURLError("Cloud metadata hosts are strictly blocked.")

        if self._is_local_or_private(hostname) and not self._allow_local_targets:
            raise UnsafeTargetURLError(
                f"Local/private target '{hostname}' is blocked "
                "(set ALLOW_LOCAL_TARGETS=true to permit)."
            )
        return url.strip()

    def ensure_authorized_origin(self, *, base_url: str, target_url: str) -> str:
        """Ensure target_url stays on the project's authorized origin (scheme + host + port)."""
        validated_base = self.validate(base_url)
        validated_target = self.validate(target_url)
        b = urlparse(validated_base)
        t = urlparse(validated_target)
        base_port = b.port or (443 if b.scheme.lower() == "https" else 80)
        target_port = t.port or (443 if t.scheme.lower() == "https" else 80)
        if (
            b.scheme.lower() != t.scheme.lower()
            or (b.hostname or "").lower() != (t.hostname or "").lower()
            or base_port != target_port
        ):
            raise UnsafeTargetURLError(
                f"Target '{validated_target}' is outside the authorized project origin "
                f"'{b.scheme}://{b.netloc}'."
            )
        return validated_target

    def _is_local_or_private(self, hostname: str) -> bool:
        if hostname in {"localhost", "127.0.0.1", "::1", "0.0.0.0"}:
            return True
        try:
            ip = ipaddress.ip_address(hostname)
            return ip.is_private or ip.is_loopback or ip.is_link_local or ip.is_reserved
        except ValueError:
            pass
        try:
            resolved = socket.getaddrinfo(hostname, None)
            for info in resolved:
                addr_str = info[4][0]
                ip = ipaddress.ip_address(addr_str)
                if ip.is_private or ip.is_loopback or ip.is_link_local:
                    return True
        except OSError:
            return False
        return False
