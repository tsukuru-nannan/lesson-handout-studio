"""Find private LAN addresses."""
import ipaddress
import socket


def addresses():
    try: values={v[4][0] for v in socket.getaddrinfo(socket.gethostname(),None,socket.AF_INET)}
    except OSError: return []
    return sorted(v for v in values if ipaddress.ip_address(v).is_private and not ipaddress.ip_address(v).is_loopback and not ipaddress.ip_address(v).is_link_local)
