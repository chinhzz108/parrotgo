"""Count actual HTTP attempts (including SDK retries), record and replay exactly."""
import hashlib
import json
import threading
import time
from urllib.parse import urlsplit, parse_qsl, urlencode, urlunsplit
from unittest.mock import patch


class BudgetExceeded(BaseException):
    """Must pass through provider fallback/retry handlers, including SDK wrappers."""


class CassetteMismatch(BaseException):
    pass


class Transport:
    def __init__(self, mode, requests=1000, seconds=1800, cassette=None):
        self.mode, self.limit = mode, requests
        self.started, self.deadline = time.monotonic(), time.monotonic() + seconds
        self.lock = threading.Lock()
        self.records, self.used, self.cursor = [], 0, 0
        self.recorded = json.loads(cassette.read_text(encoding='utf-8')) if cassette else []

    def check_time(self):
        if time.monotonic() >= self.deadline: raise BudgetExceeded('time_budget')

    @staticmethod
    def key(request):
        url = urlsplit(str(request.url))
        query = [(k, v) for k,v in parse_qsl(url.query) if k.lower() not in {'apikey','api_key','key','token'}]
        safe_url = urlunsplit((url.scheme, url.netloc, url.path, urlencode(sorted(query)), ''))
        # Body is hashed, never printed: exact prompt/utterance matching matters.
        digest = hashlib.sha256(request.content).hexdigest()
        return f'{request.method} {safe_url} {digest}'

    def send(self, original, client, request, *args, **kwargs):
        import httpx
        key = self.key(request)
        with self.lock:
            self.check_time()
            if self.mode == 'offline': raise AssertionError('Offline HTTP blocked')
            if self.mode == 'replay':
                if self.cursor >= len(self.recorded) or self.recorded[self.cursor]['key'] != key:
                    raise CassetteMismatch(f'exact_request_mismatch_at_{self.cursor}')
                record = self.recorded[self.cursor]
                self.cursor += 1
                if record.get('error'): raise httpx.TransportError(record['error'])
                return httpx.Response(record['status'], headers=record.get('headers', {}),
                                      content=record['body'].encode(), request=request)
            if self.used >= self.limit: raise BudgetExceeded('request_budget')
            self.used += 1
            record = {'key': key}
            self.records.append(record)
        try:
            response = original(client, request, *args, **kwargs)
            response.read()
            record.update(status=response.status_code, body=response.text,
                          headers={k:v for k,v in response.headers.items() if k.lower() in {'content-type','retry-after'}})
            return response
        except Exception as exc:
            record['error'] = type(exc).__name__
            raise

    def install(self, stack):
        import httpx
        import socket
        original = httpx.Client._send_single_request
        def send(client, request, *args, **kwargs):
            return self.send(original, client, request, *args, **kwargs)
        stack.enter_context(patch.object(httpx.Client, '_send_single_request', send))
        async def no_async(*args, **kwargs):
            raise AssertionError('Async HTTP is not supported by the synchronous text harness')
        stack.enter_context(patch.object(httpx.AsyncClient, '_send_single_request', no_async))
        if self.mode in {'offline','replay'}:
            connect, connect_ex = socket.socket.connect, socket.socket.connect_ex
            def gate(original):
                def blocked(sock, address):
                    # Windows asyncio creates an internal loopback socketpair.
                    # HTTP remains blocked independently, including localhost.
                    if isinstance(address,tuple) and address[0] in {'127.0.0.1','::1'}:
                        return original(sock,address)
                    raise AssertionError('Network blocked in offline/replay')
                return blocked
            stack.enter_context(patch.object(socket.socket, 'connect', gate(connect)))
            stack.enter_context(patch.object(socket.socket, 'connect_ex', gate(connect_ex)))
        else:
            # Reject an unsupported transport rather than silently bypass request accounting.
            import urllib.request
            stack.enter_context(patch.object(urllib.request, 'urlopen', side_effect=AssertionError('Unmetered HTTP blocked')))
