"""Connection metadata; untrusted forwarding headers cannot override the peer."""
import ipaddress
from src.config import settings


def connection_metadata(request):
    peer = request.client.host if request.client else 'unknown'
    agent = request.headers.get('user-agent', '')[:512]
    try:
        address = ipaddress.ip_address(peer)
        networks = [ipaddress.ip_network(value.strip()) for value in settings.TRUSTED_PROXY_NETWORKS.split(',') if value.strip()]
        if any(address in network for network in networks):
            chain = request.headers.get('x-forwarded-for', '').split(',')
            # Walk from the trusted edge; ignore client-supplied entries to its left.
            for value in reversed(chain):
                candidate = ipaddress.ip_address(value.strip())
                address = candidate
                if not any(candidate in network for network in networks):
                    break
        peer = str(address)
    except ValueError:
        # Malformed chains are not partially trusted.
        peer = request.client.host if request.client else 'unknown'
    return peer, agent
