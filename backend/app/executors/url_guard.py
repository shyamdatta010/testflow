"""Target URL validation guard defending against SSRF, metadata abuse & unsafe schemes."""

from __future__ import annotations

import ipaddress
import socket
from urllib.parse import urljoin, urlparse

BLOCKED_METADATA_HOSTS = frozenset(
    {
        "169.254.169.254",
        "169.254.170.2",
        "metadata.google.internal",
        "metadata.goog",
        "metadata.azure.internal",
        "fd00:ec2::254",
    }
)

_METADATA_NETWORKS = (
    ipaddress.ip_network("169.254.0.0/16"),  # AWS/GCP/Azure link-local metadata range
    ipaddress.ip_network("fd00:ec2::/64"),  # AWS IPv6 IMDS
)


class UnsafeTargetURLError(ValueError):
    """Raised when a test target URL violates TestFlow's security guard."""


def _unwrap_ip(
    addr: ipaddress.IPv4Address | ipaddress.IPv6Address,
) -> ipaddress.IPv4Address | ipaddress.IPv6Address:
    """Unwrap IPv4-mapped IPv6 addresses (e.g. ::ffff:169.254.169.254 -> 169.254.169.254)."""
    if isinstance(addr, ipaddress.IPv6Address) and addr.ipv4_mapped is not None:
        return addr.ipv4_mapped
    return addr


def _is_metadata_ip(addr: ipaddress.IPv4Address | ipaddress.IPv6Address) -> bool:
    unwrapped = _unwrap_ip(addr)
    return any(unwrapped in net for net in _METADATA_NETWORKS)


def _is_non_public_ip(addr: ipaddress.IPv4Address | ipaddress.IPv6Address) -> bool:
    unwrapped = _unwrap_ip(addr)
    return (
        unwrapped.is_private
        or unwrapped.is_loopback
        or unwrapped.is_link_local
        or unwrapped.is_reserved
        or unwrapped.is_multicast
        or unwrapped.is_unspecified
    )


class URLGuard:
    """Validates HTTP(S) target URLs before any API or Playwright request executes.

    Note on DNS rebinding: resolving before HTTPX/Playwright connects reduces exposure
    and blocks unsafe/metadata IPs, but cannot eliminate the TOCTOU window alone.
    Production deployments must enforce container/VPC egress firewall rules.
    """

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
        hostname = (parsed.hostname or "").strip().lower().rstrip(".")
        if not hostname:
            raise UnsafeTargetURLError("Target URL must include a valid hostname.")
        if hostname in BLOCKED_METADATA_HOSTS:
            raise UnsafeTargetURLError("Cloud metadata hosts are strictly blocked.")

        # Literal IP inspection (also catches IPv4-mapped IPv6 & link-local metadata even locally)
        try:
            literal_ip = ipaddress.ip_address(hostname)
        except ValueError:
            literal_ip = None

        if literal_ip is not None:
            if _is_metadata_ip(literal_ip):
                raise UnsafeTargetURLError("Cloud metadata / link-local IPs are strictly blocked.")
            if _is_non_public_ip(literal_ip) and not self._allow_local_targets:
                raise UnsafeTargetURLError(
                    f"Local/private target '{hostname}' is blocked "
                    "(set ALLOW_LOCAL_TARGETS=true to permit)."
                )
            return url.strip()

        # Hostname checks (blocks localhost/decimal/octal aliases when local targets disabled)
        if hostname in {"localhost", "localhost.localdomain"}:
            if not self._allow_local_targets:
                raise UnsafeTargetURLError(
                    f"Local/private target '{hostname}' is blocked "
                    "(set ALLOW_LOCAL_TARGETS=true to permit)."
                )
            return url.strip()

        # Resolve DNS and fail-closed on metadata IPs (always) or private IPs / DNS error (!local)
        try:
            resolved = socket.getaddrinfo(hostname, None)
        except OSError as exc:
            if not self._allow_local_targets:
                raise UnsafeTargetURLError(
                    f"Unable to safely resolve target host '{hostname}'."
                ) from exc
            return url.strip()

        for info in resolved:
            addr_str = info[4][0]
            try:
                ip = ipaddress.ip_address(addr_str)
            except ValueError:
                continue
            if _is_metadata_ip(ip):
                raise UnsafeTargetURLError(
                    f"Target host '{hostname}' resolves to a blocked metadata/link-local IP."
                )
            if _is_non_public_ip(ip) and not self._allow_local_targets:
                raise UnsafeTargetURLError(
                    f"Target host '{hostname}' resolves to a non-public IP and is blocked."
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
