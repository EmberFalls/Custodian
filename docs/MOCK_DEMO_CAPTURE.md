# Offline mock replay fixture

`mock_recon_demo.pcap` is an explicitly synthetic local UI/integration fixture. It is created by `tools/create_mock_recon_demo.py` and stays ignored by Git under `data/demo/`.

It contains 15 static Ethernet/IP/TCP flow records across 12 seconds by default.
They model three dashboard-only patterns: a port inventory, a host sweep, and a
service-exposure survey. The generator opens no sockets, transmits no packets,
performs no scan, and does not represent a real intrusion, real PCAP, dataset,
benchmark, or model-evaluation result.

Its purpose is to exercise this prototype's complete local path: passive parser → incremental flow state → trained Behaviour model → Evidence Gate → alert UI. It must not be used to claim that the model detects real reconnaissance or any real-world attack.

Create it once from the repository root:

```powershell
& 'E:\Python\python.exe' tools/create_mock_recon_demo.py --output data/demo/mock_recon_demo.pcap
```

Then enter `mock_recon_demo.pcap` in the dashboard and select FAST. Use `--replace` only to regenerate that same clearly named mock file. The fixture is intentionally separate from `http.cap`, which remains an unmodified ordinary HTTP replay sample.

For the clearest live-style presentation, select **PACED** at **1×**. The
capture has no gaps greater than one second between flow starts. Custodian may
show evidence-backed `RECON` alerts when the currently installed Behaviour
model accepts the observed flow features; the fixture must not be presented as
proof of detection performance against real reconnaissance tools.

## Mixed-traffic fixture

For a more realistic dashboard, create a second, broader fixture:

```powershell
& 'E:\Python\python.exe' tools/create_mock_mixed_traffic_demo.py --output data/demo/mock_mixed_traffic_demo.pcap
```

It contains static normal DNS, HTTPS, HTTP, and database-style traffic, plus a
short recon-shaped segment and a high-volume transfer-shaped segment. Its
timestamps are proportionally spread across 12 seconds with no long gaps. The
capture is synthetic and unlabelled: the dashboard's alert output is a model
result, not a claim that every section is malicious or that it represents a
real incident.

To keep the earlier mixed fixture and create a separate multi-class run, choose
a different output name:

```powershell
& 'E:\Python\python.exe' tools/create_mock_mixed_traffic_demo.py --output data/demo/mock_multiclass_traffic_demo.pcap
```

The generator also includes inert `.invalid` DNS names selected to exercise the
integrated DNS candidates. They are serialized into the PCAP only and are never
resolved. Always verify the emitted classes against the current model packages;
do not treat generator intent as measured model output.

The current generator deliberately uses separate documentation-only DNS source
and destination pairs so alert deduplication does not hide most DNS findings.
It also limits the recon-shaped subset to nine flows. This yields a more balanced
multi-class dashboard while retaining a much larger body of non-alert background
traffic. Exact alert counts remain model outputs and must be verified after any
artifact or threshold change.
