"""SSRF-safe URL and IP validation for outbound web requests."""

import ipaddress
import socket
from urllib.parse import urlparse

_ALLOWED_SCHEMES = frozenset({"http", "https"})
_BLOCKED_HOSTNAMES = frozenset({"localhost", "ip6-localhost", "ip6-loopback"})
_BLOCKED_SUFFIXES = (".localhost", ".local", ".internal", ".home.arpa")


def is_public_ip(ip_text: str) -> bool:
    """Return True only when ip_text parses as a globally routable public IP."""
    try:
        addr = ipaddress.ip_address(ip_text)
    except ValueError:
        return False
    if isinstance(addr, ipaddress.IPv6Address) and addr.ipv4_mapped is not None:
        addr = addr.ipv4_mapped
    return (
        addr.is_global
        and not addr.is_private
        and not addr.is_loopback
        and not addr.is_link_local
        and not addr.is_multicast
        and not addr.is_reserved
        and not addr.is_unspecified
    )


def validate_public_url(url: str) -> str:
    """Validate that url is an http/https URL resolving exclusively to public IPs."""
    if not isinstance(url, str) or not url.strip():
        raise ValueError("URL must be a non-empty string")
    cleaned = url.strip()
    parsed = urlparse(cleaned)
    if parsed.scheme.lower() not in _ALLOWED_SCHEMES:
        raise ValueError("only http and https URLs are allowed")
    if parsed.username or parsed.password:
        raise ValueError("embedded credentials in URLs are not allowed")
    host = (parsed.hostname or "").strip().lower().rstrip(".")
    if not host:
        raise ValueError("URL must include a valid hostname")
    if host in _BLOCKED_HOSTNAMES or host.endswith(_BLOCKED_SUFFIXES):
        raise ValueError("local or internal hostnames are blocked")

    # If the host is already an IP literal, reject non-public IPs immediately.
    try:
        ipaddress.ip_address(host)
    except ValueError:
        pass
    else:
        if not is_public_ip(host):
            raise ValueError("non-public IP addresses are blocked")
        return cleaned

    port = parsed.port or (443 if parsed.scheme.lower() == "https" else 80)
    try:
        records = socket.getaddrinfo(host, port, type=socket.SOCK_STREAM)
    except OSError as exc:
        raise ValueError(f"could not resolve hostname: {host}") from exc

    resolved_ips = []
    for _family, _type, _proto, _canonname, sockaddr in records:
        if sockaddr:
            resolved_ips.append(sockaddr[0].split("%", 1)[0])
    if not resolved_ips:
        raise ValueError(f"hostname resolved to no addresses: {host}")
    for ip_text in resolved_ips:
        if not is_public_ip(ip_text):
            raise ValueError("URL resolves to a non-public IP address")
    return cleaned
