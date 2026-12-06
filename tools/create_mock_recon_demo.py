"""Create a clearly marked, offline-only UI/integration PCAP fixture.

This writes static Ethernet frames to a local file. It opens no sockets, sends
no traffic, performs no scan, and is not a real attack capture or dataset.
"""

from __future__ import annotations

import argparse
import socket
from pathlib import Path

import dpkt


def tcp_frame(
    source: str,
    destination: str,
    source_port: int,
    destination_port: int,
    payload: bytes,
    *,
    reverse: bool,
) -> bytes:
    sender, receiver = (destination, source) if reverse else (source, destination)
    sender_port, receiver_port = (
        (destination_port, source_port) if reverse else (source_port, destination_port)
    )
    tcp = dpkt.tcp.TCP(sport=sender_port, dport=receiver_port, flags=dpkt.tcp.TH_ACK, data=payload)
    tcp.off = 5
    ip = dpkt.ip.IP(
        src=socket.inet_aton(sender),
        dst=socket.inet_aton(receiver),
        p=dpkt.ip.IP_PROTO_TCP,
        ttl=64,
        data=tcp,
    )
    ip.len = len(ip)
    return bytes(
        dpkt.ethernet.Ethernet(
            src=b"\x02\x00\x00\x00\x00\x01",
            dst=b"\x02\x00\x00\x00\x00\x02",
            type=dpkt.ethernet.ETH_TYPE_IP,
            data=ip,
        )
    )


def create_capture(
    output: Path,
    *,
    flow_count: int = 15,
    duration_seconds: float = 12.0,
    replace: bool = False,
) -> None:
    """Emit a paced, offline-only RECON-shaped UI fixture.

    The three repeating pattern families are static data only: a port inventory,
    a host sweep, and a service-exposure survey. They are not emitted on a
    network and do not represent a real scan or a real intrusion capture.
    """
    output.parent.mkdir(parents=True, exist_ok=True)
    if output.exists() and not replace:
        raise FileExistsError(f"refusing to overwrite fixture: {output}")
    source, started = "198.51.100.10", 1_700_000_000.0
    patterns = (
        # Static documentation-range tuples for dashboard variety only.
        ("port-inventory", "203.0.113.10", (21, 22, 80, 443, 445)),
        ("host-sweep", None, (445,)),
        ("service-exposure", "203.0.113.50", (8080, 8443, 3306, 5432, 9200)),
    )
    mode = "wb" if replace else "xb"
    with output.open(mode) as stream:
        writer = dpkt.pcap.Writer(stream)
        for index in range(flow_count):
            family, fixed_destination, ports = patterns[index % len(patterns)]
            cycle = index // len(patterns)
            if family == "host-sweep":
                destination = f"203.0.113.{21 + cycle}"
            else:
                destination = fixed_destination
            port = ports[cycle % len(ports)]
            source_port = 49152 + index
            # Spread the complete fixture evenly across 12 seconds by default.
            # This makes paced replay visibly animate without long idle gaps.
            at = started + (duration_seconds * index / max(flow_count - 1, 1))
            # This three-packet static pattern mirrors a real training-feature
            # shape selected from the retained RECON rows. It is a mock only.
            writer.writepkt(
                tcp_frame(source, destination, source_port, port, b"ab", reverse=False), ts=at
            )
            writer.writepkt(
                tcp_frame(source, destination, source_port, port, b"xy", reverse=True),
                ts=at + 0.0003,
            )
            writer.writepkt(
                tcp_frame(
                    source, destination, source_port, port, b"123456", reverse=False
                ),
                ts=at + 0.0006,
            )


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--flow-count", type=int, default=15)
    parser.add_argument(
        "--duration-seconds",
        type=float,
        default=12.0,
        help="capture duration; defaults to 12 seconds for paced dashboard replay",
    )
    parser.add_argument(
        "--replace", action="store_true", help="replace this generated mock fixture only"
    )
    args = parser.parse_args()
    if args.flow_count < 9 or args.flow_count > 100:
        parser.error("flow-count must be between 9 and 100 for this local UI fixture")
    if args.duration_seconds < 10 or args.duration_seconds > 120:
        parser.error("duration-seconds must be between 10 and 120 for this local UI fixture")
    create_capture(
        args.output,
        flow_count=args.flow_count,
        duration_seconds=args.duration_seconds,
        replace=args.replace,
    )
    print(f"Created offline mock fixture: {args.output}")


if __name__ == "__main__":
    main()
