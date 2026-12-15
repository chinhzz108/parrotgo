"""Hermetic offline test environment, applied before any test module imports src.

pytest imports this file before collecting test modules, so the environment
below is in place before src.config creates the settings singleton.
"""

import os
import re
import socket
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
TEST_ROOT = ROOT / ".tmp" / "pytest-env" / str(os.getpid())

# Credentials and live endpoints never come from the developer shell.
_SECRET = re.compile(r"(API_KEY|_SECRET|_TOKEN|PASSWORD)$|^(LIVEKIT_|AZURE_SPEECH_|GOOGLE_CLIENT_|VIETMAP_|PHOENIX_|AI_LOG_)")


def _example_keys():
    keys = set()
    for name in (".env.example", "deploy/production.env.example"):
        path = ROOT / name
        if path.is_file():
            keys.update(re.findall(r"^([A-Z][A-Z0-9_]*)=", path.read_text(encoding="utf-8"), re.MULTILINE))
    return keys


TEST_ENV = {
    "PARROTGO_DISABLE_DOTENV": "1",
    "APP_ENV": "local",
    "LLM_MODE": "mock",
    "MAP_MODE": "mock",
    # Existing address reliability tests exercise the opt-in PR-06 behavior;
    # production default is covered separately with the env override removed.
    "ADDRESS_VERIFICATION_ENABLED": "true",
    "RAG_ENABLED": "false",
    "RAG_SERVICE_URL": "",
    "DASHBOARD_ENABLED": "false",
    "CUSTOMER_AUTH_ENABLED": "false",
    "DEBUG": "false",
    "PERSISTENT_DB_PATH": str(TEST_ROOT / "bookings.sqlite3"),
    "ADMISSION_DB_PATH": str(TEST_ROOT / "admission.sqlite3"),
    "CHROMA_DATA_DIR": str(TEST_ROOT / "chroma"),
    "GEO_DATA_PATH": str(TEST_ROOT / "snapshot_places.json"),
    "ADDRESSBRIDGE_ENV_FILE": os.devnull,
}

for key in list(os.environ):
    if key in _example_keys() or _SECRET.search(key):
        del os.environ[key]
os.environ.update(TEST_ENV)
TEST_ROOT.mkdir(parents=True, exist_ok=True)


# Embedding weights are not a provider call; CI may download them once on a cold cache.
_DOWNLOAD_HOSTS = {"chroma-onnx-models.s3.amazonaws.com"}
_download_ips = set()


def _is_local(address):
    if not isinstance(address, tuple):
        return True  # Unix sockets and socketpair.
    host = str(address[0])
    return (host in {"localhost", "::1", "0.0.0.0", "::"} or host.startswith("127.")
            or host == "testserver" or host in _download_ips)


_connect = socket.socket.connect
_connect_ex = socket.socket.connect_ex
_getaddrinfo = socket.getaddrinfo


def _guarded_getaddrinfo(host, *args, **kwargs):
    result = _getaddrinfo(host, *args, **kwargs)
    if host in _DOWNLOAD_HOSTS:
        _download_ips.update(str(info[4][0]) for info in result)
    return result


def _guarded(original):
    def connect(sock, address):
        if not _is_local(address):
            raise RuntimeError(f"Offline test attempted a network connection to {address!r}")
        return original(sock, address)
    return connect


@pytest.fixture(autouse=True, scope="session")
def _block_external_network():
    """Fail loudly instead of reaching a live provider; set PARROTGO_TEST_ALLOW_NETWORK=1 to opt out."""
    if os.environ.get("PARROTGO_TEST_ALLOW_NETWORK") == "1":
        yield
        return
    socket.getaddrinfo = _guarded_getaddrinfo
    socket.socket.connect = _guarded(_connect)
    socket.socket.connect_ex = _guarded(_connect_ex)
    try:
        yield
    finally:
        socket.getaddrinfo = _getaddrinfo
        socket.socket.connect = _connect
        socket.socket.connect_ex = _connect_ex
