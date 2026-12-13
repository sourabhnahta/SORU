"""Bounded retries for transient upstream network errors only."""
import errno
import http.client
import socket
import ssl
import time
import urllib.error

_RETRY_HTTP = {408, 429, 500, 502, 503, 504}
_RETRY_ERRNO = {errno.ECONNRESET, errno.ECONNABORTED, errno.ETIMEDOUT,
                errno.ECONNREFUSED, errno.ENETUNREACH, errno.EHOSTUNREACH,
                10053, 10054, 10060, 10061, 10051, 10065}

def transient(exc):
    if isinstance(exc, urllib.error.HTTPError):
        return exc.code in _RETRY_HTTP
    if isinstance(exc, urllib.error.URLError):
        return transient(exc.reason)
    if isinstance(exc, ssl.SSLError):
        return False
    if isinstance(exc, socket.gaierror):
        return exc.errno == socket.EAI_AGAIN
    if isinstance(exc, (TimeoutError, ConnectionError, http.client.IncompleteRead,
                        http.client.RemoteDisconnected)):
        return True
    return isinstance(exc, OSError) and exc.errno in _RETRY_ERRNO

def retry(operation, label):
    for attempt in range(3):
        try:
            return operation()
        except Exception as exc:
            if attempt == 2 or not transient(exc):
                raise
            delay = (5, 20)[attempt]
            print(f'{label}: transient {type(exc).__name__}; retry {attempt + 2}/3 in {delay}s', flush=True)
            time.sleep(delay)
