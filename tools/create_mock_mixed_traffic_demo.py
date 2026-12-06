"""Create a paced, synthetic mixed-traffic PCAP for the local dashboard.

This tool generates static packet bytes and writes them to a local PCAP. It
never opens a network socket, transmits traffic, performs a scan, or includes
an executable payload.
"""

from __future__ import annotations

import argparse
import socket
from pathlib import Path

import dpkt
from create_mock_recon_demo import create_capture as create_recon_capture
from generate_sample_pcap import create_sample_pcap


def dns_query_frame(source: str, destination: str, source_port: int, name: str, query_id: int) -> bytes:
    """Build one inert DNS query frame; the `.invalid` name is never resolved."""
    dns = dpkt.dns.DNS(
        id=query_id,
        qr=0,
        opcode=0,
        qd=[dpkt.dns.DNS.Q(name=name, type=dpkt.dns.DNS_TXT)],
    )
    udp = dpkt.udp.UDP(sport=source_port, dport=53, data=bytes(dns))
    udp.ulen = len(udp)
    ip = dpkt.ip.IP(
        src=socket.inet_aton(source),
        dst=socket.inet_aton(destination),
        p=dpkt.ip.IP_PROTO_UDP,
        ttl=64,
        data=udp,
    )
    ip.len = len(ip)
    return bytes(
        dpkt.ethernet.Ethernet(
            src=b"\x02\x00\x00\x00\x00\x11",
            dst=b"\x02\x00\x00\x00\x00\x12",
            type=dpkt.ethernet.ETH_TYPE_IP,
            data=ip,
        )
    )


def create_capture(output: Path, *, duration_seconds: float = 12.0, replace: bool = False) -> int:
    """Create varied, static traffic and stretch its timestamps for paced replay."""
    output.parent.mkdir(parents=True, exist_ok=True)
    if output.exists() and not replace:
        raise FileExistsError(f"refusing to overwrite fixture: {output}")

    mixed_source = output.with_name(f".{output.stem}.mixed.source.pcap")
    recon_source = output.with_name(f".{output.stem}.recon.source.pcap")
    if mixed_source.exists() or recon_source.exists():
        raise FileExistsError("a temporary fixture path already exists")

    try:
        create_sample_pcap(mixed_source)
        create_recon_capture(recon_source, flow_count=9, duration_seconds=duration_seconds)
        with mixed_source.open("rb") as stream:
            mixed_frames = list(dpkt.pcap.Reader(stream))
        with recon_source.open("rb") as stream:
            recon_frames = list(dpkt.pcap.Reader(stream))
        if len(mixed_frames) < 2 or len(recon_frames) < 2:
            raise ValueError("source fixtures must contain at least two frames")

        started = mixed_frames[0][0]
        mixed_duration = mixed_frames[-1][0] - started
        recon_started = recon_frames[0][0]
        if mixed_duration <= 0:
            raise ValueError("mixed source fixture must have increasing timestamps")
        scale = duration_seconds / mixed_duration
        timed_frames = [
            (started + ((timestamp - started) * scale), frame)
            for timestamp, frame in mixed_frames
        ]
        # Add a limited, already-marked RECON-shaped subset so the screen has
        # mostly ordinary-looking activity plus a visible investigation path.
        timed_frames.extend(
            (started + (timestamp - recon_started), frame) for timestamp, frame in recon_frames
        )
        dns_observations = (
            ("www.example.invalid", 40),
            ("api.service.invalid", 41),
            ("aj39dk2la9s8d7f6g5h4.invalid", 42),
            ("aj39dk2la9s8d7f6g5h4.invalid", 43),
            ("x7q2m9v4k8p1z6n3b5c0d.invalid", 44),
            ("x7q2m9v4k8p1z6n3b5c0d.invalid", 45),
            ("0123456789abcdef0123456789abcdef0123456789abcdef.tunnel.invalid", 46),
            ("0123456789abcdef0123456789abcdef0123456789abcdef.tunnel.invalid", 47),
            ("chunk01-abcdef0123456789.chunk02-fedcba9876543210.invalid", 48),
            ("chunk01-abcdef0123456789.chunk02-fedcba9876543210.invalid", 49),
        )
        for index, (name, host_octet) in enumerate(dns_observations):
            timed_frames.append(
                (
                    started + 0.8 + (index * 1.1),
                    dns_query_frame(
                        f"198.51.100.{host_octet}",
                        f"203.0.113.{53 + index}",
                        53000 + index,
                        name,
                        0x4500 + index,
                    ),
                )
            )
        timed_frames.sort(key=lambda item: item[0])
        mode = "wb" if replace else "xb"
        with output.open(mode) as stream:
            writer = dpkt.pcap.Writer(stream)
            for timestamp, frame in timed_frames:
                writer.writepkt(frame, ts=timestamp)
        return len(timed_frames)
    finally:
        mixed_source.unlink(missing_ok=True)
        recon_source.unlink(missing_ok=True)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument(
        "--duration-seconds",
        type=float,
        default=12.0,
        help="capture duration; defaults to 12 seconds for paced dashboard replay",
    )
    parser.add_argument("--replace", action="store_true", help="replace this generated fixture")
    args = parser.parse_args()
    if args.duration_seconds < 10 or args.duration_seconds > 120:
        parser.error("duration-seconds must be between 10 and 120")
    count = create_capture(args.output, duration_seconds=args.duration_seconds, replace=args.replace)
    print(f"Created offline mixed mock fixture: {args.output} ({count} packets)")


if __name__ == "__main__":
    main()
