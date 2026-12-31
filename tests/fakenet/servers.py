"""Fake resolvers that answer over UDP, TCP, DoT, DoH, DoH3, and DoQ on 127.0.0.1.

Each FakeResolver applies one Behavior to all six protocols, so a test can check how the engine
classifies a slow, lossy, rate-limited, lying, or intercepted resolver over every protocol.
"""

from __future__ import annotations

import asyncio
import base64
import socket
import ssl
import struct
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from aioquic.asyncio import QuicConnectionProtocol
from aioquic.asyncio import serve as quic_serve
from aioquic.quic.configuration import QuicConfiguration
from aioquic.quic.events import QuicEvent, StreamDataReceived

from .behavior import Behavior, ResolverState
from .certs import CertSet

HOST = "127.0.0.1"


def free_port(kind: int) -> int:
    with socket.socket(socket.AF_INET, kind) as s:
        s.bind((HOST, 0))
        return int(s.getsockname()[1])


@dataclass
class Endpoints:
    udp: int
    tcp: int
    dot: int
    doh: int      # HTTPS over TCP (HTTP/2), path /dns-query
    doh3: int     # HTTPS over QUIC (HTTP/3), same port number on UDP
    doq: int
    ca_path: Path  # the authority a client should trust for this resolver

    def doh_url(self) -> str:
        return f"https://{HOST}:{self.doh}/dns-query"

    def doh3_url(self) -> str:
        return f"https://{HOST}:{self.doh3}/dns-query"


class _Udp(asyncio.DatagramProtocol):
    def __init__(self, state: ResolverState) -> None:
        self.state = state
        self.transport: asyncio.DatagramTransport | None = None

    def connection_made(self, transport: asyncio.BaseTransport) -> None:
        assert isinstance(transport, asyncio.DatagramTransport)
        self.transport = transport

    def datagram_received(self, data: bytes, addr: Any) -> None:
        decision = self.state.decide(data, "udp")
        if decision.drop or decision.response is None:
            return
        response = decision.response

        def _send() -> None:
            if self.transport is not None:
                self.transport.sendto(response, addr)

        asyncio.get_running_loop().call_later(decision.delay_s, _send)


async def _framed_session(state: ResolverState, reader: asyncio.StreamReader,
                          writer: asyncio.StreamWriter, transport: str) -> None:
    try:
        while True:
            header = await reader.readexactly(2)
            (length,) = struct.unpack("!H", header)
            wire = await reader.readexactly(length)
            decision = state.decide(wire, transport)
            if decision.drop or decision.response is None:
                continue
            frame = struct.pack("!H", len(decision.response)) + decision.response
            if state.behavior.in_order:
                await asyncio.sleep(decision.delay_s)
                writer.write(frame)
            else:
                asyncio.get_running_loop().call_later(
                    decision.delay_s, lambda f=frame: None if writer.is_closing() else writer.write(f))
    except (asyncio.IncompleteReadError, ConnectionError):
        pass
    finally:
        writer.close()


def _doq_protocol_factory(state: ResolverState) -> type[QuicConnectionProtocol]:
    class _DoQ(QuicConnectionProtocol):
        def __init__(self, *args: Any, **kwargs: Any) -> None:
            super().__init__(*args, **kwargs)
            self._buffers: dict[int, bytes] = {}

        def quic_event_received(self, event: QuicEvent) -> None:
            if not isinstance(event, StreamDataReceived):
                return
            buf = self._buffers.get(event.stream_id, b"") + event.data
            self._buffers[event.stream_id] = buf
            if not event.end_stream:
                return
            del self._buffers[event.stream_id]
            if len(buf) < 2:
                return
            (length,) = struct.unpack("!H", buf[:2])
            decision = state.decide(buf[2:2 + length], "doq")
            if decision.drop or decision.response is None:
                return
            response = decision.response
            stream_id = event.stream_id

            def _send() -> None:
                self._quic.send_stream_data(stream_id, struct.pack("!H", len(response)) + response,
                                            end_stream=True)
                self.transmit()

            asyncio.get_running_loop().call_later(decision.delay_s, _send)

    return _DoQ


def _doh_app(state: ResolverState) -> Any:
    async def app(scope: dict[str, Any], receive: Any, send: Any) -> None:
        if scope["type"] == "lifespan":
            while True:
                message = await receive()
                if message["type"] == "lifespan.startup":
                    await send({"type": "lifespan.startup.complete"})
                elif message["type"] == "lifespan.shutdown":
                    await send({"type": "lifespan.shutdown.complete"})
                    return
        if scope["type"] != "http" or scope["path"] != "/dns-query":
            await send({"type": "http.response.start", "status": 404, "headers": []})
            await send({"type": "http.response.body", "body": b""})
            return
        if scope["method"] == "GET":
            query = dict(p.split(b"=", 1) for p in scope["query_string"].split(b"&") if b"=" in p)
            raw = query.get(b"dns", b"")
            wire = base64.urlsafe_b64decode(raw + b"=" * (-len(raw) % 4))
        else:
            wire = b""
            more = True
            while more:
                message = await receive()
                wire += message.get("body", b"")
                more = message.get("more_body", False)
        transport = "doh3" if scope.get("http_version") == "3" else "doh"
        decision = state.decide(wire, transport)
        if decision.drop or decision.response is None:
            await asyncio.sleep(3600)  # never answer; the client's timeout decides
            return
        await asyncio.sleep(decision.delay_s)
        await send({"type": "http.response.start", "status": 200,
                    "headers": [(b"content-type", b"application/dns-message"),
                                (b"content-length", str(len(decision.response)).encode())]})
        await send({"type": "http.response.body", "body": decision.response})

    return app


class FakeResolver:
    def __init__(self, behavior: Behavior, certs: CertSet, trust_ca: Path) -> None:
        """`certs` is what the server presents. `trust_ca` is what a client should trust."""
        self.state = ResolverState(behavior)
        self.certs = certs
        self.trust_ca = trust_ca
        self._closers: list[Any] = []
        self._tasks: list[asyncio.Task[Any]] = []
        self._shutdown = asyncio.Event()
        self.endpoints: Endpoints | None = None

    def _tls_context(self, alpn: list[str]) -> ssl.SSLContext:
        ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
        ctx.load_cert_chain(str(self.certs.cert_path), str(self.certs.key_path))
        ctx.set_alpn_protocols(alpn)
        return ctx

    async def start(self) -> Endpoints:
        loop = asyncio.get_running_loop()
        udp_port = free_port(socket.SOCK_DGRAM)
        transport, _ = await loop.create_datagram_endpoint(lambda: _Udp(self.state), local_addr=(HOST, udp_port))
        self._closers.append(transport)

        tcp = await asyncio.start_server(
            lambda r, w: _framed_session(self.state, r, w, "tcp"), HOST, 0)
        dot = await asyncio.start_server(
            lambda r, w: _framed_session(self.state, r, w, "dot"), HOST, 0, ssl=self._tls_context(["dot"]))
        self._closers += [tcp, dot]

        doq_port = free_port(socket.SOCK_DGRAM)
        doq_config = QuicConfiguration(is_client=False, alpn_protocols=["doq"])
        doq_config.load_cert_chain(str(self.certs.cert_path), str(self.certs.key_path))
        doq_server = await quic_serve(HOST, doq_port, configuration=doq_config,
                                      create_protocol=_doq_protocol_factory(self.state))
        self._closers.append(doq_server)

        for _ in range(10):     # DoH and DoH3 share one number, which has to be free for TCP and for UDP
            doh_port = free_port(socket.SOCK_STREAM)
            if await self._start_doh(doh_port):
                break
        else:
            raise RuntimeError("the fake DoH server did not start")

        self.endpoints = Endpoints(
            udp=udp_port, tcp=tcp.sockets[0].getsockname()[1], dot=dot.sockets[0].getsockname()[1],
            doh=doh_port, doh3=doh_port, doq=doq_port, ca_path=self.trust_ca)
        return self.endpoints

    async def _start_doh(self, port: int) -> bool:
        """False when another program holds this port."""
        from hypercorn.asyncio import serve
        from hypercorn.config import Config

        config = Config()
        config.bind = [f"{HOST}:{port}"]
        config.quic_bind = [f"{HOST}:{port}"]
        config.certfile = str(self.certs.cert_path)
        config.keyfile = str(self.certs.key_path)
        config.loglevel = "WARNING"
        config.accesslog = None
        config.errorlog = None
        config.graceful_timeout = 0.2
        task = asyncio.create_task(serve(_doh_app(self.state), config, shutdown_trigger=self._shutdown.wait))
        for _ in range(100):        # until the TCP side accepts connections
            if task.done():         # it could not take its ports
                task.exception()
                return False
            try:
                _, writer = await asyncio.wait_for(asyncio.open_connection(HOST, port), 0.5)
            except OSError:         # a TimeoutError is one too. Windows takes 2 seconds to say "refused"
                await asyncio.sleep(0.05)
                continue
            writer.close()
            await writer.wait_closed()
            self._tasks.append(task)
            return True
        task.cancel()
        return False

    async def stop(self) -> None:
        self._shutdown.set()
        for closer in self._closers:
            closer.close()
        for task in self._tasks:
            try:
                await asyncio.wait_for(task, 5)
            except (TimeoutError, asyncio.CancelledError):
                task.cancel()
