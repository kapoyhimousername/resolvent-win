"""DNS transports with honest timing.

Every transport times only the query itself on an already-open connection ("reuse"), and reports
separately whether it had to (re)connect. A "fresh" query opens a brand-new connection for one query
and times the whole thing, handshake included.

udp  : new UDP socket per query, as Windows does. If no answer comes within udp_retry_s (1 s), the
       same query is sent once more, and the lookup gives up at the timeout (5 s). A lookup that needed
       the second send is timed from the first send, because that is the wait an app sees.
       Falls back to TCP when the answer is truncated.
tcp  : new TCP connection per query (how plain TCP DNS is normally used).
dot  : one persistent TLS connection per unit (RFC 7858), several lookups at once by message ID,
       reconnects if the server closes it.
doh  : one persistent HTTP/2 (or 1.1) connection per unit via httpx, POST, id 0 (RFC 8484).
doh3 : HTTP/3 over QUIC (aioquic), connection reused, POST, id 0.
doq  : DNS over QUIC (RFC 9250, dnspython + aioquic), connection reused.

Lookups can be sent several at a time to one server, as a browser does when it opens a page. Each is timed from
its own send. When the connection has to be opened first, every lookup that waited for it is marked.

Connections go to the configured IP (IPv4 or IPv6). For encrypted protocols the configured host is
sent as SNI and the certificate must be valid for it. TCP-based protocols trust the Windows certificate
store. QUIC-based protocols trust the Mozilla list that ships with certifi.
"""

from __future__ import annotations

import asyncio
import errno
import ipaddress
import os
import random
import socket
import ssl
import struct
import time
from dataclasses import dataclass, field
from typing import Any

import dns.asyncquery
import dns.exception
import dns.message
import dns.query
import dns.quic
import httpx
from aioquic.asyncio.protocol import QuicConnectionProtocol
from aioquic.h3.connection import H3_ALPN, H3Connection
from aioquic.h3.events import DataReceived, HeadersReceived
from aioquic.quic.configuration import QuicConfiguration
from aioquic.quic.connection import QuicConnection
from aioquic.quic.events import ConnectionTerminated, QuicEvent, StreamReset
from dns.quic._common import UnexpectedEOF

from .dnsmsg import Parsed, make_query, parse_response

# Windows error codes that arrive as OSError.winerror (Winsock and the overlapped I/O used by asyncio).
_WIN_UNREACHABLE = {10051, 10065, 1231, 1232}      # WSAENETUNREACH, WSAEHOSTUNREACH, ERROR_NETWORK/HOST_UNREACHABLE
_WIN_REFUSED = {10061, 1225}                      # WSAECONNREFUSED, ERROR_CONNECTION_REFUSED
_WIN_TIMEOUT = {10060, 121}                       # WSAETIMEDOUT, ERROR_SEM_TIMEOUT
_WIN_EOF = {10053, 10054, 64, 1236}               # WSAECONNABORTED, WSAECONNRESET, ERROR_NETNAME_DELETED, ..._ABORTED
_WIN_NOFAMILY = {10047, 10049}                    # WSAEAFNOSUPPORT, WSAEADDRNOTAVAIL (no IPv6 route or address)


def ms_since(t0: float) -> float:
    return (time.perf_counter() - t0) * 1000.0


def hostport(ip: str, port: int) -> str:
    """'1.1.1.1:443' or '[2606:4700::1111]:443' for URLs."""
    try:
        v6 = ipaddress.ip_address(ip).version == 6
    except ValueError:
        v6 = False
    return f"[{ip}]:{port}" if v6 else f"{ip}:{port}"


def family(ip: str) -> socket.AddressFamily:
    try:
        return socket.AF_INET6 if ipaddress.ip_address(ip).version == 6 else socket.AF_INET
    except ValueError:
        return socket.AF_INET


@dataclass
class QResult:
    ok: bool                       # a DNS response was received and parsed
    elapsed_ms: float | None
    parsed: Parsed | None = None
    error: str = ""                # timeout | refused | unreachable | no-route | tls | http-NNN | eof | bad-response | error
    detail: str = ""
    reconnected: bool = False      # this query had to open a new connection first
    connect_ms: float | None = None
    tc_retry: bool = False
    http_version: str = ""
    extra: dict[str, Any] = field(default_factory=dict)
    conn: Any = None               # the connection a failed lookup used, so only that one is replaced


def ssl_ctx() -> ssl.SSLContext:
    """The Windows certificate store (loaded by Python's default context), plus RESOLVENT_EXTRA_CA when set."""
    ctx = ssl.create_default_context()
    ctx.minimum_version = ssl.TLSVersion.TLSv1_2
    # Python 3.13 adds strict X.509 checks that Windows itself does not apply. Without this, a server that
    # Windows apps accept could fail here and look like a broken resolver.
    ctx.verify_flags &= ~getattr(ssl, "VERIFY_X509_STRICT", 0)
    extra = os.environ.get("RESOLVENT_EXTRA_CA")  # tests or a private CA. The system store stays trusted too
    if extra:
        ctx.load_verify_locations(cafile=extra)
    return ctx


class QueryFailed(Exception):
    """Raised by callers that want a failed QResult to behave like an exception."""

    def __init__(self, cls: str, detail: str = ""):
        super().__init__(cls)
        self.cls, self.detail = cls, detail


def _oserror_class(e: OSError) -> tuple[str, str] | None:
    w = getattr(e, "winerror", None)
    if w in _WIN_UNREACHABLE or e.errno in (errno.ENETUNREACH, errno.EHOSTUNREACH):
        return "unreachable", ""
    if w in _WIN_REFUSED or e.errno == errno.ECONNREFUSED:
        return "refused", ""
    if w in _WIN_TIMEOUT or e.errno == errno.ETIMEDOUT:
        return "timeout", ""
    if w in _WIN_EOF or e.errno in (errno.ECONNRESET, errno.ECONNABORTED, errno.EPIPE):
        return "eof", type(e).__name__
    if w in _WIN_NOFAMILY or e.errno in (errno.EAFNOSUPPORT, errno.EADDRNOTAVAIL):
        return "no-route", "this PC has no route for this address family"
    return None


ERROR_WORDS = {
    "timeout": "no answer in time", "refused": "connection refused", "unreachable": "server unreachable",
    "no-route": "no route to the server", "tls": "TLS error", "eof": "connection closed by the server",
    "bad-response": "malformed answer", "connect": "could not connect", "error": "error",
}


def describe_error(code: str) -> str:
    """An error code (timeout, refused, http-503...) in words, for event and reason texts."""
    if code.startswith("http-"):
        return f"HTTP status {code[5:]}"
    return ERROR_WORDS.get(code, code)


def classify_exc(e: BaseException) -> tuple[str, str]:
    if isinstance(e, QueryFailed):
        return e.cls, e.detail
    if isinstance(e, (asyncio.TimeoutError, TimeoutError, dns.exception.Timeout, httpx.TimeoutException)):
        return "timeout", ""
    if isinstance(e, ssl.SSLCertVerificationError):
        return "tls", f"certificate: {e.verify_message}"
    if isinstance(e, ssl.SSLError):
        return "tls", str(e)[:160]
    if isinstance(e, ConnectionRefusedError):
        return "refused", ""
    if isinstance(e, httpx.ConnectError):
        s = str(e)
        if "CERTIFICATE_VERIFY_FAILED" in s or "certificate" in s.lower():
            return "tls", s[:160]
        cause = e.__cause__ or e.__context__
        if isinstance(cause, OSError):
            c = _oserror_class(cause)
            if c:
                return c
        low = s.lower()
        if "refused" in low:
            return "refused", ""
        if "unreachable" in low:
            return "unreachable", ""
        return "connect", s[:160]
    if isinstance(e, (ConnectionResetError, BrokenPipeError, ConnectionAbortedError, asyncio.IncompleteReadError,
                      EOFError, httpx.RemoteProtocolError, httpx.ReadError, UnexpectedEOF)):
        return "eof", type(e).__name__
    if isinstance(e, OSError):
        c = _oserror_class(e)
        if c:
            return c
        return "error", f"{type(e).__name__}: {e}"[:160]
    if isinstance(e, (dns.message.BadEDNS, dns.exception.FormError, dns.query.BadResponse)):
        return "bad-response", type(e).__name__
    s = f"{type(e).__name__}: {e}"
    if "certificate" in s.lower() or "tls" in s.lower():
        return "tls", s[:160]
    return "error", s[:160]


class Transport:
    protocol = "?"

    def __init__(self, ip: str, port: int, host: str = "", path: str = "/dns-query", timeout: float = 5.0,
                 retry_s: float | None = 1.0):
        self.ip, self.port, self.host, self.path, self.timeout = ip, port, host, path, timeout
        self.retry_s = retry_s

    async def open(self) -> None:
        """Warm up: open the persistent connection (not measured)."""

    async def query(self, qname: str, rdtype: str = "A") -> QResult:
        raise NotImplementedError

    async def fresh(self, qname: str, rdtype: str = "A") -> QResult:
        """Brand-new connection for one query. Default: same as query (connectionless)."""
        return await self.query(qname, rdtype)

    @property
    def parallel(self) -> bool:
        """Whether several lookups can be sent at the same moment (all but HTTP/1.1, which answers in turn)."""
        return True

    async def reset(self, conn: Any) -> None:
        """Replace the connection a failed lookup used. Lookups sent with it may have replaced it already, so
        nothing is closed unless it is still the one in use."""
        await self.close()

    async def close(self) -> None:
        pass


# ---------------------------------------------------------------- UDP / TCP

class _UDPProto(asyncio.DatagramProtocol):
    def __init__(self, qid: int, fut: asyncio.Future):
        self.qid, self.fut = qid, fut

    def datagram_received(self, data: bytes, addr: Any) -> None:
        if self.fut.done() or len(data) < 2:
            return
        if struct.unpack("!H", data[:2])[0] == self.qid:
            self.fut.set_result((data, time.perf_counter()))

    def error_received(self, exc: Exception) -> None:
        # Windows reports an ICMP "port unreachable" as WSAECONNRESET on the next receive.
        if isinstance(exc, ConnectionResetError):
            exc = ConnectionRefusedError(errno.ECONNREFUSED, "port unreachable")
        if not self.fut.done():
            self.fut.set_exception(exc)

    def connection_lost(self, exc: Exception | None) -> None:
        if exc and not self.fut.done():
            self.fut.set_exception(exc)


async def _stream_query(reader: asyncio.StreamReader, writer: asyncio.StreamWriter, wire: bytes,
                        timeout: float) -> bytes:
    writer.write(struct.pack("!H", len(wire)) + wire)
    await writer.drain()
    hdr = await asyncio.wait_for(reader.readexactly(2), timeout)
    (n,) = struct.unpack("!H", hdr)
    return await asyncio.wait_for(reader.readexactly(n), timeout)


async def udp_exchange(ip: str, port: int, wire: bytes, qid: int, timeout: float,
                       retry_s: float | None) -> tuple[bytes, float, int]:
    """Send a query over UDP the way the Windows DNS client does for one server: send, wait retry_s,
    send again, give up at timeout. Returns (reply, ms from the first send, sends)."""
    loop = asyncio.get_running_loop()
    fut: asyncio.Future = loop.create_future()
    tr, _ = await loop.create_datagram_endpoint(lambda: _UDPProto(qid, fut), remote_addr=(ip, port),
                                                family=family(ip))
    sends = 1
    try:
        t0 = time.perf_counter()
        tr.sendto(wire)
        if retry_s and retry_s < timeout:
            done, _ = await asyncio.wait({fut}, timeout=retry_s)
            if not done:
                tr.sendto(wire)
                sends = 2
        data, t1 = await asyncio.wait_for(fut, max(0.05, timeout - (time.perf_counter() - t0)))
        return data, (t1 - t0) * 1000.0, sends
    finally:
        tr.close()


class UDP(Transport):
    protocol = "udp"

    async def query(self, qname: str, rdtype: str = "A") -> QResult:
        q = make_query(qname, rdtype)
        try:
            data, elapsed, sends = await udp_exchange(self.ip, self.port, q.to_wire(), q.id, self.timeout,
                                                      self.retry_s)
        except asyncio.CancelledError:
            raise
        except BaseException as e:  # noqa: BLE001
            c, d = classify_exc(e)
            return QResult(False, None, error=c, detail=d)
        extra = {"resent": True} if sends > 1 else {}
        try:
            r = dns.message.from_wire(data)
        except Exception as e:  # noqa: BLE001
            return QResult(False, elapsed, error="bad-response", detail=type(e).__name__, extra=extra)
        p = parse_response(r, rdtype)
        if p.tc:
            t = TCP(self.ip, self.port, timeout=self.timeout)
            tr2 = await t.query(qname, rdtype)
            tr2.tc_retry = True
            if tr2.elapsed_ms is not None:
                tr2.elapsed_ms += elapsed
            return tr2
        return QResult(True, elapsed, p, extra=extra)


class TCP(Transport):
    protocol = "tcp"

    async def query(self, qname: str, rdtype: str = "A") -> QResult:
        q = make_query(qname, rdtype)
        t0 = time.perf_counter()
        try:
            reader, writer = await asyncio.wait_for(asyncio.open_connection(self.ip, self.port), self.timeout)
        except asyncio.CancelledError:
            raise
        except BaseException as e:  # noqa: BLE001
            c, d = classify_exc(e)
            return QResult(False, None, error=c, detail=d)
        cms = ms_since(t0)
        try:
            data = await _stream_query(reader, writer, q.to_wire(), max(0.1, self.timeout - cms / 1000))
            elapsed = ms_since(t0)
        except asyncio.CancelledError:
            raise
        except BaseException as e:  # noqa: BLE001
            c, d = classify_exc(e)
            return QResult(False, None, error=c, detail=d, reconnected=True, connect_ms=cms)
        finally:
            writer.close()
        try:
            r = dns.message.from_wire(data)
        except Exception as e:  # noqa: BLE001
            return QResult(False, elapsed, error="bad-response", detail=type(e).__name__)
        return QResult(True, elapsed, parse_response(r, rdtype), reconnected=True, connect_ms=cms)


# ---------------------------------------------------------------- DoT

class _StreamConn:
    """One open TLS connection that carries several DNS questions at once. Answers may come back in any order
    (RFC 7766, section 6.2.1.1), so a reader task hands each to its question by message ID and notes when it
    arrived."""

    def __init__(self, reader: asyncio.StreamReader, writer: asyncio.StreamWriter):
        self.writer = writer
        self.waiting: dict[int, asyncio.Future] = {}
        self.closed = False
        self._task = asyncio.create_task(self._read(reader))

    async def _read(self, reader: asyncio.StreamReader) -> None:
        exc: BaseException = EOFError("connection closed")
        try:
            while True:
                (n,) = struct.unpack("!H", await reader.readexactly(2))
                data = await reader.readexactly(n)
                t = time.perf_counter()
                fut = self.waiting.pop(struct.unpack("!H", data[:2])[0], None) if n >= 2 else None
                if fut is not None and not fut.done():
                    fut.set_result((data, t))
        except asyncio.CancelledError:
            raise
        except Exception as e:  # noqa: BLE001
            exc = e
        finally:
            self.closed = True
            for fut in self.waiting.values():
                if not fut.done():
                    fut.set_exception(exc)
            self.waiting.clear()

    async def ask(self, q: dns.message.Message, timeout: float) -> tuple[bytes, float]:
        """Send one question. Returns the answer and the ms from sending to receiving it."""
        if self.closed:
            raise EOFError("connection closed")
        while q.id in self.waiting:
            q.id = random.randrange(0x10000)
        fut: asyncio.Future = asyncio.get_running_loop().create_future()
        self.waiting[q.id] = fut
        wire = q.to_wire()
        try:
            t0 = time.perf_counter()
            self.writer.write(struct.pack("!H", len(wire)) + wire)
            data, t1 = await asyncio.wait_for(fut, timeout)
            return data, (t1 - t0) * 1000.0
        finally:
            self.waiting.pop(q.id, None)

    def close(self) -> None:
        self.closed = True
        self._task.cancel()
        for fut in self.waiting.values():
            if not fut.done():
                fut.set_exception(EOFError("connection closed"))
        self.waiting.clear()
        try:
            self.writer.close()
        except Exception:  # noqa: BLE001
            pass


class DoT(Transport):
    protocol = "dot"

    def __init__(self, *a: Any, **kw: Any):
        super().__init__(*a, **kw)
        self._conn: _StreamConn | None = None
        self._lock = asyncio.Lock()
        self._ctx = ssl_ctx()

    async def _connect(self) -> tuple[tuple[asyncio.StreamReader, asyncio.StreamWriter], float]:
        t0 = time.perf_counter()
        r, w = await asyncio.wait_for(
            asyncio.open_connection(self.ip, self.port, ssl=self._ctx, server_hostname=self.host), self.timeout)
        return (r, w), ms_since(t0)

    async def _ready(self) -> tuple[_StreamConn, bool, float | None]:
        """The open connection, whether this lookup had to wait for a new one, and the connect time if it
        opened it."""
        conn = self._conn
        if conn is not None and not conn.closed:
            return conn, False, None
        async with self._lock:      # lookups sent together share one new connection
            conn = self._conn
            if conn is not None and not conn.closed:
                return conn, True, None
            (r, w), cms = await self._connect()
            self._conn = conn = _StreamConn(r, w)
            return conn, True, cms

    async def open(self) -> None:
        await self._ready()

    async def query(self, qname: str, rdtype: str = "A") -> QResult:
        q = make_query(qname, rdtype)
        reconnected, cms = False, None
        data = b""
        elapsed = 0.0
        for attempt in (1, 2):
            try:
                conn, waited, connect = await self._ready()
            except asyncio.CancelledError:
                raise
            except BaseException as e:  # noqa: BLE001
                c, d = classify_exc(e)
                return QResult(False, None, error=c, detail=d, reconnected=True)
            reconnected, cms = reconnected or waited, cms if connect is None else connect
            try:
                data, elapsed = await conn.ask(q, self.timeout)
                break
            except asyncio.CancelledError:
                raise
            except BaseException as e:  # noqa: BLE001
                c, d = classify_exc(e)
                conn.close()
                if c == "eof" and attempt == 1:
                    continue  # server closed an idle connection: reconnect once
                return QResult(False, None, error=c, detail=d, reconnected=reconnected, connect_ms=cms, conn=conn)
        try:
            r = dns.message.from_wire(data)
        except Exception as e:  # noqa: BLE001
            return QResult(False, elapsed, error="bad-response", detail=type(e).__name__)
        return QResult(True, elapsed, parse_response(r, rdtype), reconnected=reconnected, connect_ms=cms)

    async def fresh(self, qname: str, rdtype: str = "A") -> QResult:
        q = make_query(qname, rdtype)
        t0 = time.perf_counter()
        try:
            (reader, writer), cms = await self._connect()
        except asyncio.CancelledError:
            raise
        except BaseException as e:  # noqa: BLE001
            c, d = classify_exc(e)
            return QResult(False, None, error=c, detail=d, reconnected=True)
        try:
            data = await _stream_query(reader, writer, q.to_wire(), self.timeout)
            elapsed = ms_since(t0)
        except asyncio.CancelledError:
            raise
        except BaseException as e:  # noqa: BLE001
            c, d = classify_exc(e)
            return QResult(False, None, error=c, detail=d, reconnected=True, connect_ms=cms)
        finally:
            writer.close()
        try:
            r = dns.message.from_wire(data)
        except Exception as e:  # noqa: BLE001
            return QResult(False, elapsed, error="bad-response", detail=type(e).__name__)
        return QResult(True, elapsed, parse_response(r, rdtype), reconnected=True, connect_ms=cms)

    async def reset(self, conn: Any) -> None:
        if conn is not None:
            conn.close()

    async def close(self) -> None:
        if self._conn is not None:
            self._conn.close()
        self._conn = None


# ---------------------------------------------------------------- DoH (HTTP/2, HTTP/1.1)

class _Wire:
    """When a request was sent and when its answer had arrived, noted by the HTTP client itself. The work
    around it (building the request, waking up) takes a few ms in Python and would count against DoH only."""

    def __init__(self) -> None:
        self.sent = self.done = 0.0

    async def note(self, name: str, info: Any) -> None:
        if name.endswith("send_request_headers.started"):
            self.sent = time.perf_counter()
        elif name.endswith("receive_response_body.complete"):
            self.done = time.perf_counter()

    def ms(self, fallback: float) -> float:
        return (self.done - self.sent) * 1000.0 if self.done > self.sent > 0 else fallback


class DoH(Transport):
    protocol = "doh"

    def __init__(self, *a: Any, http2: bool = True, **kw: Any):
        super().__init__(*a, **kw)
        self.http2 = http2
        self._client: httpx.AsyncClient | None = None
        self._stream_obj: Any = None
        self._seen = False
        self._version = ""
        self._ctx = ssl_ctx()

    def _new_client(self) -> httpx.AsyncClient:
        return httpx.AsyncClient(
            http2=self.http2, http1=True, verify=self._ctx, trust_env=False, follow_redirects=False,
            timeout=httpx.Timeout(self.timeout),
            limits=httpx.Limits(max_connections=1, max_keepalive_connections=1, keepalive_expiry=300))

    def _url(self) -> str:
        return f"https://{hostport(self.ip, self.port)}{self.path}"

    def _headers(self) -> dict[str, str]:
        h = self.host if self.port == 443 else f"{self.host}:{self.port}"
        return {"host": h, "content-type": "application/dns-message", "accept": "application/dns-message"}

    async def _post(self, client: httpx.AsyncClient, wire: bytes, times: _Wire | None = None) -> httpx.Response:
        ext: dict[str, Any] = {"sni_hostname": self.host}
        if times is not None:
            ext["trace"] = times.note
        return await client.post(self._url(), content=wire, headers=self._headers(), extensions=ext)

    async def open(self) -> None:
        if self._client is None:
            self._client = self._new_client()
        q = make_query("example.com", "A", msg_id=0)
        r = await self._post(self._client, q.to_wire())
        self._stream_obj = r.extensions.get("network_stream")
        self._seen = True
        self._version = r.http_version

    @property
    def parallel(self) -> bool:
        return self._version == "HTTP/2"

    async def reset(self, conn: Any) -> None:
        if conn is self._client:
            await self.close()

    async def query(self, qname: str, rdtype: str = "A") -> QResult:
        if self._client is None:
            self._client = self._new_client()
        q = make_query(qname, rdtype, msg_id=0)
        client, before, seen = self._client, self._stream_obj, self._seen
        times = _Wire()
        t0 = time.perf_counter()
        try:
            r = await self._post(client, q.to_wire(), times)
            elapsed = times.ms(ms_since(t0))
        except asyncio.CancelledError:
            raise
        except BaseException as e:  # noqa: BLE001
            c, d = classify_exc(e)
            return QResult(False, None, error=c, detail=d, conn=client)
        stream = r.extensions.get("network_stream")
        reconnected = (not seen) or (stream is not before)     # compared with the connection open when it was sent
        self._stream_obj, self._seen, self._version = stream, True, r.http_version
        return self._finish(r, elapsed, rdtype, reconnected)

    def _finish(self, r: httpx.Response, elapsed: float, rdtype: str, reconnected: bool) -> QResult:
        hv = r.http_version
        if r.status_code != 200:
            return QResult(False, elapsed, error=f"http-{r.status_code}", reconnected=reconnected, http_version=hv)
        try:
            m = dns.message.from_wire(r.content)
        except Exception as e:  # noqa: BLE001
            return QResult(False, elapsed, error="bad-response", detail=type(e).__name__, http_version=hv)
        return QResult(True, elapsed, parse_response(m, rdtype), reconnected=reconnected, http_version=hv)

    async def fresh(self, qname: str, rdtype: str = "A") -> QResult:
        q = make_query(qname, rdtype, msg_id=0)
        async with self._new_client() as c:
            t0 = time.perf_counter()
            try:
                r = await self._post(c, q.to_wire())
                elapsed = ms_since(t0)
            except asyncio.CancelledError:
                raise
            except BaseException as e:  # noqa: BLE001
                cl, d = classify_exc(e)
                return QResult(False, None, error=cl, detail=d, reconnected=True)
            return self._finish(r, elapsed, rdtype, True)

    async def close(self) -> None:
        client, self._client = self._client, None
        if client:
            await client.aclose()


# ---------------------------------------------------------------- QUIC based (DoQ, DoH3)

def _quic_verify() -> Any:
    extra = os.environ.get("RESOLVENT_EXTRA_CA")
    return extra if extra else ssl.CERT_REQUIRED


class _QuicBase(Transport):
    h3 = False

    def __init__(self, *a: Any, **kw: Any):
        super().__init__(*a, **kw)
        self._mgr: Any = None
        self._conn: Any = None

    def _manager(self) -> Any:
        return dns.quic.AsyncioQuicManager(verify_mode=_quic_verify(), server_name=self.host, h3=self.h3)

    async def _send(self, q: dns.message.Message, conn: Any) -> dns.message.Message:
        raise NotImplementedError

    async def open(self) -> None:
        if self._conn is None:
            self._mgr = self._manager()
            self._conn = self._mgr.connect(self.ip, self.port)
        await self._send(make_query("example.com", "A", msg_id=0), self._conn)

    async def reset(self, conn: Any) -> None:
        if conn is None or conn is not self._conn:
            return
        self._mgr = self._conn = None
        try:
            await conn.close()
        except Exception:  # noqa: BLE001
            pass

    async def query(self, qname: str, rdtype: str = "A") -> QResult:
        reconnected = False
        q = make_query(qname, rdtype, msg_id=0)
        r: dns.message.Message | None = None
        elapsed = 0.0
        for attempt in (1, 2):
            fresh_conn = self._conn is None
            if fresh_conn:
                self._mgr = self._manager()
                self._conn = self._mgr.connect(self.ip, self.port)
                reconnected = True
            conn = self._conn
            t0 = time.perf_counter()
            try:
                r = await asyncio.wait_for(self._send(q, conn), self.timeout + 0.5)
                elapsed = ms_since(t0)
                break
            except asyncio.CancelledError:
                raise
            except BaseException as e:  # noqa: BLE001
                await self.reset(conn)
                c, d = classify_exc(e)
                if attempt == 1 and not fresh_conn and c != "timeout":
                    continue  # the server closed an idle QUIC connection: reconnect once
                return QResult(False, None, error=c, detail=d, reconnected=reconnected, conn=conn)
        assert r is not None
        return QResult(True, elapsed, parse_response(r, rdtype), reconnected=reconnected,
                       http_version="HTTP/3" if self.h3 else "")

    async def fresh(self, qname: str, rdtype: str = "A") -> QResult:
        mgr = self._manager()
        q = make_query(qname, rdtype, msg_id=0)
        t0 = time.perf_counter()
        conn = mgr.connect(self.ip, self.port, want_session_ticket=False)
        try:
            r = await asyncio.wait_for(self._send(q, conn), self.timeout + 0.5)
            elapsed = ms_since(t0)
        except asyncio.CancelledError:
            raise
        except BaseException as e:  # noqa: BLE001
            c, d = classify_exc(e)
            return QResult(False, None, error=c, detail=d, reconnected=True)
        finally:
            try:
                await conn.close()
            except Exception:  # noqa: BLE001
                pass
        return QResult(True, elapsed, parse_response(r, rdtype), reconnected=True)

    async def close(self) -> None:
        await self.reset(self._conn)


class DoQ(_QuicBase):
    protocol = "doq"

    async def _send(self, q: dns.message.Message, conn: Any) -> dns.message.Message:
        return await dns.asyncquery.quic(q, self.ip, timeout=self.timeout, port=self.port, connection=conn,
                                         server_hostname=self.host)


class _H3Protocol(QuicConnectionProtocol):
    """HTTP/3 on one QUIC connection, for DoH3. Built on aioquic directly: dnspython 2.9's HTTP/3 path lost
    answers on a reused connection after a short idle gap, which would have made every DoH3 server look
    unreliable."""

    def __init__(self, *a: Any, **kw: Any) -> None:
        super().__init__(*a, **kw)
        self.h3 = H3Connection(self._quic)
        self.waiters: dict[int, asyncio.Future] = {}
        self.bufs: dict[int, list[bytes]] = {}
        self.status: dict[int, int] = {}
        self.terminated = False

    def _fail_all(self, exc: BaseException) -> None:
        for f in self.waiters.values():
            if not f.done():
                f.set_exception(exc)
        self.waiters.clear()

    def quic_event_received(self, event: QuicEvent) -> None:
        if isinstance(event, ConnectionTerminated):
            self.terminated = True
            self._fail_all(ConnectionResetError(f"connection closed by the server ({event.reason_phrase or event.error_code})"))
            return
        if isinstance(event, StreamReset) and event.stream_id in self.waiters:
            f = self.waiters.pop(event.stream_id)
            if not f.done():
                f.set_exception(ConnectionResetError("stream reset by the server"))
        for h in self.h3.handle_event(event):
            sid = getattr(h, "stream_id", -1)
            if isinstance(h, HeadersReceived):
                for k, v in h.headers:
                    if k == b":status":
                        self.status[sid] = int(v)
            elif isinstance(h, DataReceived):
                self.bufs.setdefault(sid, []).append(h.data)
            if getattr(h, "stream_ended", False) and sid in self.waiters:
                f = self.waiters.pop(sid)
                if not f.done():
                    f.set_result((self.status.pop(sid, 0), b"".join(self.bufs.pop(sid, []))))

    async def post(self, authority: str, path: str, body: bytes, timeout: float) -> tuple[int, bytes]:
        if self.terminated:
            raise ConnectionResetError("connection already closed")
        sid = self._quic.get_next_available_stream_id()
        fut = asyncio.get_running_loop().create_future()
        self.waiters[sid] = fut
        self.h3.send_headers(sid, [
            (b":method", b"POST"), (b":scheme", b"https"), (b":authority", authority.encode()),
            (b":path", path.encode()), (b"content-type", b"application/dns-message"),
            (b"accept", b"application/dns-message"), (b"content-length", str(len(body)).encode())])
        self.h3.send_data(sid, body, end_stream=True)
        self.transmit()
        try:
            return await asyncio.wait_for(fut, timeout)
        finally:
            self.waiters.pop(sid, None)


def _h3_config(host: str) -> QuicConfiguration:
    cfg = QuicConfiguration(is_client=True, alpn_protocols=H3_ALPN, server_name=host, verify_mode=ssl.CERT_REQUIRED)
    extra = os.environ.get("RESOLVENT_EXTRA_CA")
    try:
        import certifi

        cfg.load_verify_locations(certifi.where())
    except ImportError:
        pass
    if extra:
        cfg.load_verify_locations(extra)
    return cfg


async def _h3_connect(ip: str, port: int, host: str, timeout: float) -> tuple[asyncio.DatagramTransport, _H3Protocol]:
    loop = asyncio.get_running_loop()
    fam = family(ip)
    conn = QuicConnection(configuration=_h3_config(host))
    local = ("::", 0) if fam == socket.AF_INET6 else ("0.0.0.0", 0)
    tr, proto = await loop.create_datagram_endpoint(lambda: _H3Protocol(conn), local_addr=local, family=fam)
    try:
        proto.connect((ip, port))
        await asyncio.wait_for(proto.wait_connected(), timeout)
    except BaseException:
        tr.close()
        raise
    return tr, proto  # type: ignore[return-value]


async def _h3_close(tr: asyncio.DatagramTransport | None, proto: _H3Protocol | None) -> None:
    try:
        if proto is not None:
            proto.close()
            await asyncio.wait_for(proto.wait_closed(), 1.0)
    except BaseException:  # noqa: BLE001
        pass
    finally:
        if tr is not None:
            tr.close()


class DoH3(Transport):
    protocol = "doh3"

    def __init__(self, *a: Any, **kw: Any):
        super().__init__(*a, **kw)
        self._tr: asyncio.DatagramTransport | None = None
        self._proto: _H3Protocol | None = None
        self._lock = asyncio.Lock()

    def _authority(self) -> str:
        return self.host if self.port == 443 else f"{self.host}:{self.port}"

    async def _drop(self) -> None:
        tr, proto = self._tr, self._proto
        self._tr = self._proto = None
        await _h3_close(tr, proto)

    async def reset(self, conn: Any) -> None:
        if conn is not None and conn is self._proto:
            await self._drop()

    async def _ready(self) -> tuple[_H3Protocol, bool, float | None]:
        """As in DoT: the open connection, whether this lookup waited for a new one, and its connect time."""
        p = self._proto
        if p is not None and not p.terminated:
            return p, False, None
        async with self._lock:
            p = self._proto
            if p is not None and not p.terminated:
                return p, True, None
            await self._drop()
            t0 = time.perf_counter()
            self._tr, self._proto = await _h3_connect(self.ip, self.port, self.host, self.timeout)
            return self._proto, True, ms_since(t0)

    async def open(self) -> None:
        p, _, _ = await self._ready()
        await p.post(self._authority(), self.path, make_query("example.com", "A", msg_id=0).to_wire(),
                               self.timeout)

    def _finish(self, status: int, body: bytes, elapsed: float, rdtype: str, reconnected: bool,
                cms: float | None) -> QResult:
        if status != 200:
            return QResult(False, elapsed, error=f"http-{status}", reconnected=reconnected, http_version="HTTP/3")
        try:
            m = dns.message.from_wire(body)
        except Exception as e:  # noqa: BLE001
            return QResult(False, elapsed, error="bad-response", detail=type(e).__name__, http_version="HTTP/3")
        return QResult(True, elapsed, parse_response(m, rdtype), reconnected=reconnected, connect_ms=cms,
                       http_version="HTTP/3")

    async def query(self, qname: str, rdtype: str = "A") -> QResult:
        wire = make_query(qname, rdtype, msg_id=0).to_wire()
        reconnected, cms = False, None
        for attempt in (1, 2):
            try:
                p, waited, connect = await self._ready()
            except asyncio.CancelledError:
                raise
            except BaseException as e:  # noqa: BLE001
                c, d = classify_exc(e)
                return QResult(False, None, error=c, detail=d, reconnected=True)
            reconnected, cms = reconnected or waited, cms if connect is None else connect
            t0 = time.perf_counter()
            try:
                status, body = await p.post(self._authority(), self.path, wire, self.timeout)
                return self._finish(status, body, ms_since(t0), rdtype, reconnected, cms)
            except asyncio.CancelledError:
                raise
            except BaseException as e:  # noqa: BLE001
                c, d = classify_exc(e)
                if c == "eof" and attempt == 1 and not reconnected:
                    await self.reset(p)
                    continue   # the server closed an idle connection: reconnect once
                if c != "timeout":
                    await self.reset(p)
                return QResult(False, None, error=c, detail=d, reconnected=reconnected, connect_ms=cms, conn=p)
        return QResult(False, None, error="eof", reconnected=True)

    async def fresh(self, qname: str, rdtype: str = "A") -> QResult:
        wire = make_query(qname, rdtype, msg_id=0).to_wire()
        t0 = time.perf_counter()
        tr = proto = None
        try:
            tr, proto = await _h3_connect(self.ip, self.port, self.host, self.timeout)
            cms = ms_since(t0)
            status, body = await proto.post(self._authority(), self.path, wire, self.timeout)
            return self._finish(status, body, ms_since(t0), rdtype, True, cms)
        except asyncio.CancelledError:
            raise
        except BaseException as e:  # noqa: BLE001
            c, d = classify_exc(e)
            return QResult(False, None, error=c, detail=d, reconnected=True)
        finally:
            await _h3_close(tr, proto)

    async def close(self) -> None:
        await self._drop()


CLASSES: dict[str, type[Transport]] = {"udp": UDP, "tcp": TCP, "dot": DoT, "doh": DoH, "doh3": DoH3, "doq": DoQ}


def make(protocol: str, ip: str, port: int, host: str, path: str, timeout: float, retry_s: float = 1.0) -> Transport:
    return CLASSES[protocol](ip, port, host=host, path=path, timeout=timeout, retry_s=retry_s)


async def tcp_connect_ms(ip: str, port: int = 443, timeout: float = 2.0) -> float | None:
    """One TCP handshake to an answer IP. Returns ms or None."""
    t0 = time.perf_counter()
    try:
        _, w = await asyncio.wait_for(asyncio.open_connection(ip, port), timeout)
    except asyncio.CancelledError:
        raise
    except BaseException:  # noqa: BLE001
        return None
    ms = ms_since(t0)
    w.close()
    return ms


async def https_ttfb(ip: str, host: str, path: str, timeout: float = 6.0) -> tuple[float | None, int | None, str]:
    """TCP + TLS + request until response headers, on a new connection, no redirects."""
    ctx = ssl_ctx()
    t0 = time.perf_counter()
    try:
        async with httpx.AsyncClient(http2=True, verify=ctx, trust_env=False, follow_redirects=False,
                                     timeout=httpx.Timeout(timeout)) as c:
            req = c.build_request("GET", f"https://{hostport(ip, 443)}{path}",
                                  headers={"host": host, "user-agent": "Resolvent/2.0"},
                                  extensions={"sni_hostname": host})
            r = await c.send(req, stream=True)
            ms = ms_since(t0)
            status = r.status_code
            await r.aclose()
        return ms, status, ""
    except asyncio.CancelledError:
        raise
    except BaseException as e:  # noqa: BLE001
        c2, _ = classify_exc(e)
        return None, None, c2


def preflight_socket(ip: str, port: int, proto: str, timeout: float = 2.0) -> str:
    """Quick reachability check: 'open', 'refused', 'timeout'/'no-icmp', 'unreachable', 'no-route', 'error'."""
    kind = socket.SOCK_STREAM if proto == "tcp" else socket.SOCK_DGRAM
    if proto not in ("tcp", "udp"):
        raise ValueError(proto)
    s = socket.socket(family(ip), kind)
    s.settimeout(timeout)
    try:
        s.connect((ip, port))
        if proto == "udp":
            # A refused UDP port shows up as ICMP port-unreachable on a connected socket.
            s.send(b"\x00" * 64)
            s.recv(2048)
        return "open"
    except ConnectionRefusedError:
        return "refused"
    except ConnectionResetError:
        return "refused"   # Windows: ICMP port unreachable on a UDP socket
    except TimeoutError:
        return "timeout" if proto == "tcp" else "no-icmp"
    except OSError as e:
        c = _oserror_class(e)
        return c[0] if c and c[0] in ("unreachable", "no-route") else "error"
    finally:
        s.close()
