# Custodian — Concerns, Safety Boundaries, and Next-Phase Plan

> **Purpose:** This document records the questions, risks, decisions, and next steps for evolving Custodian from a passive PCAP-replay MVP into a controlled pilot. It is deliberately candid: an MVP demonstration is not a production security product.

## 1. Current position

Custodian is a local-first, passive network-threat-detection MVP. It reads an **authorized local** `.cap`, `.pcap`, or `.pcapng` file, extracts observable metadata, reconstructs flows, evaluates four model families, applies evidence gates, and shows alerts and measured runtime telemetry in a local dashboard.

It does **not** currently perform live network capture. It does not scan hosts, inject or retransmit packets, block traffic, execute captured content, reconstruct downloaded files, or decrypt TLS/QUIC application payloads.

### What is available now

| Area | Current state |
|---|---|
| Passive PCAP replay | Implemented; capture is read locally and never retransmitted |
| Behaviour model | Integrated MVP model package |
| DNS tunnelling model | Integrated MVP model package |
| DNS DGA model | Integrated MVP model package |
| TLS/QUIC metadata model | Integrated MVP model package |
| Evidence, confidence, severity and alert lifecycle | Implemented |
| Local dashboard/API | Implemented; intended for `127.0.0.1` |
| Default persistence | SQLite |
| PostgreSQL + Redis controlled-pilot layer | Designed/implemented as optional pilot infrastructure; requires separate local service setup |
| Kafka | Planned only; not required for the one-laptop demo |
| Grafana | Planned only; not required for the one-laptop demo |
| Passive live capture | Deliberately disabled/pending explicit implementation and safety review |

## 2. Core safety position

No software setup can provide a literal **100% security guarantee**. Custodian is designed to reduce risk through isolation, passive handling, bounded inputs, and clear trust boundaries.

The main principle is:

```text
Observe authorized traffic → extract only needed metadata → make local decisions
Never scan, inject, replay onto a network, block, decrypt payloads, or execute content.
```

### Safety boundaries already expected by Custodian

- PCAP replay is passive and read-only.
- Capture files are confined to an approved local directory and checked for extension, path escape, symbolic links, size, capture header and supported link type.
- Captured traffic is never sent to its original destination.
- Training is gated away from an everyday local environment.
- PostgreSQL/Redis pilot examples are loopback-only (`127.0.0.1`) by default.
- Model packages are checked against recorded SHA-256 manifests before loading.
- The default runtime does not enable a live capture interface.

### Remaining trust boundaries

- A crafted PCAP could target a flaw in an outdated parser. Keep the OS and parsing dependencies patched.
- A generic serialized Python model (`.joblib`) must be treated as trusted code-adjacent input. Only use reviewed artifacts produced by the project workflow; do not load arbitrary model files.
- A dataset can contain malformed data or be accompanied by unsafe files. The dataset itself must never be treated as executable content.
- A future live sensor requires administrator/capture privileges and must be isolated from the management/UI processes.

## 3. Model-training concerns

### Why training is not done on the normal laptop

Network-security datasets may contain raw captures, malformed records, archive files, or content that stresses parsers. A CSV or PCAP does not normally execute automatically, but risk exists through unsafe companion files, extraction mistakes, parser bugs, accidental replay, or outdated tooling.

Training should therefore be separated from normal daily work and from the eventual deployed runtime.

### Approved training approach

Use one of these isolated paths:

1. **Hosted Google Colab** for reviewed CSV/flow-feature training.
2. **Disposable VM** for controlled PCAP parsing, validation, or training that cannot use Colab.

Recommended workflow:

```text
Official dataset source
        ↓
Isolated Colab runtime or disposable VM
        ↓
Download only documented files
        ↓
Check file type, size, schema, checksum/provenance where available
        ↓
Train only from structured rows / approved metadata
        ↓
Evaluate, package model, metrics and provenance
        ↓
Export only reviewed model artifacts and reports
        ↓
Load only hash-verified artifacts into Custodian
```

### Training rules

- Prefer structured CSV/Parquet flow datasets over raw PCAPs.
- Do not execute scripts, binaries, Office macros, payloads, or extracted transferred files from a dataset.
- Do not replay raw PCAPs onto a live network.
- Use an updated non-administrator Python environment inside the isolated runtime.
- Do not mount the entire host drive into a VM.
- Keep raw datasets read-only when practical.
- Store raw datasets, temporary features and experiment outputs outside Git.
- Export only reviewed model artifacts, metrics, manifests and documentation.
- Record source URL, dataset version, file hashes if available, row counts, labels, feature schema, split method, random seed, model parameters, thresholds, calibration method, and limitations.

### Dataset provenance and safety

The models used by the MVP were trained through the reviewed hosted/isolated workflows using structured security-data sources. That substantially reduces risk to the local laptop because model training and data handling were not performed through a raw-PCAP workflow on the laptop.

This should not be overstated as proof that every source file is harmless. The correct statement is:

> The workflow uses documented sources, structured data validation, isolated training, no payload execution, and controlled export of model artifacts. It reduces risk substantially but does not provide an absolute guarantee.

## 4. Model-quality concerns

### Accuracy is not enough

A security model can appear accurate while missing attacks or producing too many false alarms. Every model should be reported with at least:

| Metric | Why it matters |
|---|---|
| Accuracy | Overall fraction of correct predictions; misleading for imbalanced data |
| Precision | Of flagged events, how many were actually positive |
| Recall / TPR | Of real positives, how many were found |
| False-positive rate (FPR) | How often benign events are incorrectly flagged |
| F1 / macro F1 | Balance between precision and recall, including class imbalance |
| PR-AUC / ROC-AUC | Threshold-independent ranking quality where appropriate |
| Calibration | Whether a reported confidence behaves like a probability |
| Per-class results | Critical for Behaviour’s multi-class outputs |

### Known MVP limitations

- Model metrics from an internal split are not the same as independent real-world performance.
- Dataset labels may be imperfect, synthetic, imbalanced, or capture a narrow environment.
- A model can generalize poorly to a dataset, network, device type, protocol distribution, or attack family not represented during training.
- DNS tunnelling and DGA results must be interpreted alongside evidence rules and feature availability.
- TLS/QUIC metadata analysis cannot inspect encrypted application payloads and must not claim payload-level visibility.
- Behaviour detection depends on flow visibility and can be affected by NAT, sampling, incomplete directionality, encrypted DNS, or short captures.

### Required model-governance standard before a pilot

For each detector family:

- [ ] Preserve the exact training manifest and feature schema.
- [ ] Keep a held-out evaluation split separate from development.
- [ ] Run an external test on a source not used to train or tune the model.
- [ ] Publish accuracy, precision, recall, FPR, F1 and class-level confusion matrix.
- [ ] Select thresholds on validation data, not on the final external test set.
- [ ] Record model version, dependency versions and artifact SHA-256 hash.
- [ ] Define known blind spots and supported input capabilities.
- [ ] Keep a rollback model package if a newer candidate regresses.

## 5. Model speed and pipeline performance

### What affects speed

Custodian’s throughput is not determined only by model inference. The complete path is:

```text
capture read → packet parsing → flow update → temporal state → feature extraction
→ model inference → calibration → evidence gate → alert/storage/API update
```

Likely bottlenecks vary by input:

- High packet rate: capture parsing and flow-state updates.
- High connection churn: flow construction, timeouts and temporal windows.
- DNS-heavy traffic: DNS feature generation and model batches.
- TLS/QUIC-heavy traffic: metadata parsing and TLS/QUIC feature availability.
- Many alerts: persistence, deduplication and UI updates.

### Speed principles

- Keep inference batched where shared feature vectors exist.
- Bound active flows, events, alerts, capture size and stored history.
- Measure p50 and p95 total pipeline latency, not only model prediction time.
- Keep current PCAP demo mode as **paced** for presentation; use fast/benchmark mode only for controlled performance checks.
- Do not claim live-network throughput based only on a small replay benchmark.
- Do not disable evidence or integrity checks merely to improve throughput.

### Performance work for a later phase

1. Profile parser, flow, feature, inference and storage stages separately.
2. Use realistic, authorized replay workloads.
3. Add bounded worker queues and back-pressure before parallelizing everything.
4. Benchmark one detector and all four detectors enabled.
5. Document hardware, input size, mode and exact configuration for every benchmark.
6. Scale using separate workers/Kafka only when measured demand justifies it.

## 6. Live-network monitoring concerns

### Current status

Custodian does **not** currently capture traffic from a network interface. The existing project is PCAP-replay based. Kafka, Redis and Grafana do not enable live capture.

### What live monitoring would mean

Live monitoring is **not active scanning**. It means observing traffic that an authorized network device intentionally mirrors to Custodian.

```text
Managed switch mirror/SPAN port or network TAP
        ↓ copied traffic only
Custodian passive capture interface
        ↓ metadata / flow features only
Custodian engine → models → evidence → alerts
```

A standard computer attached to an office switch normally sees only its own traffic. To observe a network segment, Custodian needs authorized passive visibility through one of:

- Managed-switch SPAN/mirror port.
- Network TAP.
- Authorized wireless monitor-mode setup with compatible hardware.
- Dedicated test network intentionally configured to mirror traffic.

### Safe single-machine deployment design

For a future office deployment, one dedicated Custodian appliance/server can host the capture sensor, processing, model inference, storage, API and dashboard.

It should use two separate interfaces:

| Interface | Role | Required safety boundary |
|---|---|---|
| Monitoring NIC | Receives traffic copied by a SPAN port/TAP | No IP address, no default gateway, no DNS, no outbound route; never sends traffic |
| Management NIC | Allows authorized dashboard/API administration | Segmented management network, strict firewall rules, authenticated access, HTTPS in a real deployment |

This prevents the monitoring interface from becoming a route into or out of the business network.

### Live-monitoring non-negotiables

- Written authorization from the network owner.
- Start on a controlled test VLAN, lab, or limited segment.
- Use a dedicated machine or VM where practical; do not begin on an everyday personal laptop.
- Capture only from an explicit interface allow-list.
- Reject/avoid virtual, VPN and unknown interfaces by default.
- Capture process has only the minimum privilege needed to open the chosen interface.
- API, UI, PostgreSQL, Redis and Grafana do not run with capture privileges.
- Never run active scanning, port probing, packet injection, blocking, mitigation, or traffic replay.
- Never execute captured content or reconstruct and open transferred files.
- Do not decrypt TLS/QUIC payloads.
- Apply raw-capture retention limits; prefer retaining flow metadata and alerts rather than payloads.
- Provide an immediate stop/kill switch that closes the capture handle.
- Firewall-block outbound network access for Custodian components after setup where compatible with deployment requirements.

### Safe rollout sequence

1. PCAP replay on localhost.
2. Test with known authorized captures in an isolated lab.
3. Passive capture from a limited test segment with no production dependence.
4. Validate visibility, false positives, storage growth and CPU/RAM.
5. Expand to a small authorized VLAN.
6. Only then consider wider office coverage.

## 7. Storage and database concerns

### Database roles

```text
PostgreSQL = durable source of truth
Redis      = temporary, fast live state
Kafka      = optional event transport between components
Grafana    = optional visualisation of existing data
```

| Component | Intended responsibility | Must not be used for |
|---|---|---|
| SQLite | Default one-laptop MVP persistence | Scalable multi-sensor deployment |
| PostgreSQL | Durable users, captures, flow summaries, alerts, evidence, audit records, reports | Raw packet payload storage by default |
| Redis | Expiring replay status, current telemetry, recent events/alerts, UI cache | Long-term evidence, secrets, model binaries, raw PCAPs |
| Kafka | Optional validated metadata-event transport between stages/sensors | Capturing packets or detecting threats itself |
| Grafana | Operational/observability dashboards | Replacing Custodian’s analyst UI or affecting detection |

### Controlled-pilot data-layer requirements

- PostgreSQL is the durable system of record.
- Redis remains optional; Redis failure must not stop analysis.
- Bind pilot services to `127.0.0.1` unless a separately reviewed deployment design authorizes a management network.
- Keep secrets in environment-managed configuration, never Git.
- Use migrations, retention jobs, backup/restore tests and database size limits.
- Do not store raw PCAP payloads in PostgreSQL/Redis/Kafka by default.
- Implement privacy and retention policy before processing real organizational traffic.

## 8. Kafka, Redis and Grafana expansion plan

### Redis first

Use Redis to make local live state efficient without changing the detection path:

```text
Custodian runtime → latest telemetry/replay state/recent alerts → Redis → dashboard/API
```

Redis is optional. The in-memory runtime and durable database remain safe fallbacks.

### Kafka second

Kafka becomes useful only when there are multiple sensors, independent processors, queue pressure, or a need for durable event transport.

```text
sensor or replay → packet/flow metadata event → Kafka → processor
→ feature/model/evidence event → storage/API
```

Kafka does not capture traffic and does not perform model inference. It carries already-created, validated metadata events. It must not carry raw payloads, secrets or model binaries.

### Grafana third

Grafana comes last because it visualizes data already produced by the runtime and data layer. Prometheus is intentionally not part of this plan.

Grafana should show real data only:

- Pipeline throughput and p50/p95 latency.
- CPU and memory trends.
- Replay status and progress.
- Detector readiness.
- Alert count by severity, detector and threat class.
- PostgreSQL/Redis health and retention.
- Kafka consumer health/lag only when Kafka is enabled.

Grafana must be optional. Its failure must not affect replay, model inference, alert generation or storage.

## 9. Deployment and scalability concerns

### One-laptop demonstration

The current local configuration is appropriate for demonstration:

- PCAP replay rather than live capture.
- SQLite by default.
- Local FastAPI and React dashboard.
- Four packaged model artifacts.
- Bounded runtime state and capture size.

### Controlled pilot

The pilot should add:

- PostgreSQL for durable records.
- Redis for expiring live state.
- Optional Kafka only if the measured load or multiple components need it.
- Grafana for operator visibility.
- A test VLAN/SPAN/TAP only after live-capture implementation and safety review.

### Larger deployment

For multiple office segments or sensors:

```text
Multiple passive sensors
        ↓ metadata only
Kafka / secure event transport
        ↓
Independent flow, feature and inference workers
        ↓
PostgreSQL + Redis
        ↓
Custodian API/dashboard + Grafana
```

Scaling must preserve:

- Feature-schema parity between training and runtime.
- Idempotent event processing and alert deduplication.
- Back-pressure and queue limits.
- Model/version provenance.
- Data minimization and retention controls.
- A clear safe fallback when one optional component is unavailable.

## 10. What must not be claimed

Do not claim that Custodian:

- Guarantees detection of all threats.
- Has production-grade accuracy without independent validation.
- Has zero false positives or zero false negatives.
- Performs live monitoring before the passive sensor is implemented and tested.
- Sees all office traffic merely by connecting a laptop to a normal switch port.
- Inspects encrypted TLS/QUIC payload content.
- Provides absolute security or eliminates all dataset/parser/model risks.
- Actively protects a network by blocking attacks; it is currently an observation and alerting system.

## 11. Immediate priority checklist

### Before any new model training

- [ ] Confirm isolated Colab/VM environment.
- [ ] Confirm documented dataset source and expected files.
- [ ] Keep host/VM tools and Python libraries updated.
- [ ] Use CSV/flow data first; treat PCAPs as untrusted.
- [ ] Record provenance, hashes and model configuration.
- [ ] Run internal and independent external evaluation.
- [ ] Review FPR and recall, not accuracy alone.
- [ ] Export only reviewed model artifacts and reports.

### Before enabling a controlled live pilot

- [ ] Obtain explicit written network authorization.
- [ ] Use a dedicated appliance or isolated test environment.
- [ ] Configure a SPAN/mirror port or TAP; do not make Custodian a router/gateway.
- [ ] Configure the monitoring NIC with no address, gateway or outbound route.
- [ ] Limit management access with firewall rules.
- [ ] Set metadata-only retention and storage caps.
- [ ] Add a tested capture stop switch.
- [ ] Test with a limited segment first.
- [ ] Document expected blind spots and escalation procedure.

### Before calling it production-ready

- [ ] Replace demonstration credentials and default secrets.
- [ ] Complete independent model validation and drift monitoring.
- [ ] Implement authenticated/encrypted sensor-to-platform transport where sensors are separate.
- [ ] Complete database backups, restore exercises and retention policy.
- [ ] Complete load, failure and security testing.
- [ ] Define incident response, access control, audit and privacy procedures.
- [ ] Complete a separate production security review.

## 12. Final principle

Custodian should grow in this order:

```text
Passive PCAP MVP
→ controlled data layer
→ validated models
→ isolated passive live pilot
→ measured scaling with Kafka/Redis/Grafana
→ production security and operations hardening
```

Every expansion must preserve the same promise: **observe authorized traffic safely and passively, make evidence-backed decisions, and never turn the monitoring system into a source of network risk.**
