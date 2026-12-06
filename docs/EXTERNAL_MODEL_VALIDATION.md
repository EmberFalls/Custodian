# Custodian External Model Validation

> Lightweight, cross-source validation report for the Custodian MVP  
> Evaluation date: **8 September 2026**  
> Evaluated repository commit: `0350519810f41212b5e9a381b66580bef88d7a6b`

## Validation status

| Detector family | Trained artifact available | Runtime integrated | External sanity check | Current assessment |
|---|:---:|:---:|:---:|---|
| DNS DGA | ✅ | ✅ | ✅ | Strong external recall; false-positive rate still needs improvement |
| DNS tunnelling | ✅ | ✅ | ✅ | Low false-positive rate; external tunnel recall needs improvement |
| TLS/QUIC metadata | ✅ | ✅ | ✅ | Moderate cross-dataset transfer; not validated as a broad encrypted-threat detector |
| Behaviour v2 | ✅ | ✅ | ⬜ | Retrained after the v1 failure; independent v2 evaluation remains pending |

These checks demonstrate that real trained artifacts can be loaded and evaluated through Custodian's runtime-compatible feature definitions. They are **MVP sanity checks**, not production certification.

## Completed evaluation checks

- [x] Evaluations ran in a Google-hosted Colab runtime.
- [x] Google Drive remained unmounted.
- [x] Dataset files remained inside the disposable Colab environment.
- [x] No evaluation dataset was downloaded to the local laptop.
- [x] No domain name was resolved or contacted.
- [x] No packet capture was transmitted onto a network.
- [x] No traffic injection or active scanning was performed.
- [x] No captured payload was executed.
- [x] PCAP processing was passive and read-only.
- [x] Models were evaluated with shared, runtime-reproducible feature definitions.
- [x] Deployed model artifacts and decision policies were used.
- [x] Dataset revisions and downloaded-file hashes were recorded.
- [x] Accuracy, precision, recall, F1, FPR and confusion matrices were measured.
- [x] Limitations and label mismatches are disclosed below.
- [ ] Production acceptance testing is complete.
- [x] All detector families have completed a lightweight external sanity check.

## Results at a glance

| Detector | Evaluation rows | Accuracy | Precision | Recall | F1 | False-positive rate | Balanced accuracy |
|---|---:|---:|---:|---:|---:|---:|---:|
| DNS DGA | 40,000 | **95.93%** | **92.60%** | **99.85%** | **96.09%** | ⚠️ **7.99%** | **95.93%** |
| DNS tunnelling | 20,104 | 99.62%¹ | **93.55%** | ⚠️ **27.88%** | 42.96% | **0.01%** | 63.94% |
| TLS/QUIC metadata | 20,000 | 72.12% | 70.96% | 74.88% | 72.87% | ⚠️ **30.64%** | 72.12% |
| Behaviour v1, now archived (4-class macro) | 1,600 | ⚠️ **25.00%** | ⚠️ **6.25%** | ⚠️ **25.00%** | ⚠️ **10.00%** | See per-class results | ⚠️ **25.00%** |

¹ DNS-tunnelling accuracy is inflated by the evaluation distribution of 20,000 benign domains and 104 tunnel queries. Recall, FPR and balanced accuracy are more informative for this check.

## 1. DNS DGA detector

### Evaluation design

The deployed DNS DGA artifact was evaluated against a deterministic sample from the external [Harpomaxx DGA Detection dataset](https://huggingface.co/datasets/harpomaxx/dga-detection). This source contains normal domains and domains attributed to 51 DGA families.

| Item | Value |
|---|---|
| Dataset revision | `26ab213089edd0fc30f5418bfce4188e454360dd` |
| Benign rows | 20,000 |
| DGA rows | 20,000 |
| Total rows | 40,000 |
| Label adaptation | Labels containing `normal` → `BENIGN`; all other family labels → `DGA` |
| Deployed DGA threshold | `0.5739183019306983` |
| Decision policy | Positive-threshold binary decision |

### Measured results

| Metric | Result |
|---|---:|
| Accuracy | 95.9325% |
| Balanced accuracy | 95.9325% |
| DGA precision | 92.5952% |
| DGA recall | 99.8500% |
| DGA F1 | 96.0858% |
| False-positive rate | 7.9850% |
| False-negative rate | 0.1500% |
| Specificity | 92.0150% |
| ROC-AUC | 99.9328% |
| Average precision | 99.9321% |
| Matthews correlation coefficient | 0.9215 |

### Confusion matrix

| Actual / Predicted | Benign | DGA |
|---|---:|---:|
| Benign | **18,403** | **1,597** |
| DGA | **30** | **19,970** |

### Assessment

- [x] Excellent external DGA recall.
- [x] Strong precision and ranking performance.
- [x] Very few externally sampled DGA domains were missed.
- [ ] False-positive rate is suitable for production use.
- [ ] Exact row independence from every historical public source has been proven.

The detector is suitable as a real trained **MVP candidate**. Before production use, its benign-domain calibration and false-positive rate must be improved using newer, independently curated benign traffic.

## 2. DNS tunnelling detector

### Evaluation design

Tunnel queries came from the independent [Korving DNS Tunnelling Dataset](https://github.com/Korving-F/dns-tunnel-dataset), specifically its DNS2TCP C2 Bind9 query log. Benign domains came from rows labelled normal in the Harpomaxx dataset.

| Item | Value |
|---|---|
| Benign domains | 20,000 |
| Unique tunnel queries | 104 |
| Total rows | 20,104 |
| Runtime decision policy | Calibrated-probability `argmax` |
| Training-selected threshold checked separately | `0.8039048173317539` |

### Measured deployed-runtime results

| Metric | Result |
|---|---:|
| Accuracy | 99.6170% |
| Balanced accuracy | 63.9373% |
| Tunnel precision | 93.5484% |
| Tunnel recall | 27.8846% |
| Tunnel F1 | 42.9630% |
| False-positive rate | 0.0100% |
| False-negative rate | 72.1154% |
| Specificity | 99.9900% |
| ROC-AUC | 80.1718% |
| Average precision | 29.1655% |
| Matthews correlation coefficient | 0.5096 |

### Confusion matrix

| Actual / Predicted | Benign DNS | DNS tunnel |
|---|---:|---:|
| Benign DNS | **19,998** | **2** |
| DNS tunnel | **75** | **29** |

### Threshold comparison

| Decision rule | Precision | Recall | FPR | Detected tunnel queries |
|---|---:|---:|---:|---:|
| Deployed runtime `argmax` | 93.55% | **27.88%** | 0.01% | **29 / 104** |
| Training threshold `0.8039048` | 93.33% | 26.92% | 0.01% | 28 / 104 |

The training-selected threshold did not improve external recall, so threshold-only adjustment is unlikely to solve the underlying cross-source generalisation problem.

### Assessment

- [x] Very low false-positive rate on the external benign sample.
- [x] Alerts produced by the detector are usually precise.
- [x] Independent tunnel queries were detected using a real model artifact.
- [ ] External tunnel recall meets the planned 80% target.
- [ ] A single small attack scenario is sufficient for broad tunnel validation.

The detector is usable for an **MVP demonstration**, but its limited external recall must not be presented as production-grade tunnelling coverage. Improvement requires additional tunnel tools, encodings and temporal behaviour—not merely a lower threshold.

## 3. TLS/QUIC metadata detector

### Evaluation design

The TLS/QUIC artifact was trained on BCCC-CIRA-CIC-DoHBrw-2020. Its external stress test instead used six captures from [USTC-TFC2016](https://github.com/yungshenglu/USTC-TFC2016), an independently published benign-versus-malware traffic corpus.

Selected benign captures:

- FaceTime
- Skype
- BitTorrent

Selected malware captures:

- Tinba
- Zeus
- Miuref

The PCAPs were parsed passively in Colab. Bidirectional flows were reconstructed, and only metadata reproducible by Custodian's `tls_quic.v1` feature extractor was supplied to the model.

| Item | Value |
|---|---|
| Dataset revision | `4bc9683b996f582c3843815b68da8e4dce9c7e1e` |
| Benign flows evaluated | 10,000 |
| Malware-capture flows evaluated | 10,000 |
| Total flows | 20,000 |
| Runtime decision policy | Calibrated-probability `argmax` |
| Training-selected threshold | `0.5676423194264345` |
| scikit-learn evaluation version | `1.7.2` |

### Measured results

| Metric | Result |
|---|---:|
| Accuracy | 72.1200% |
| Balanced accuracy | 72.1200% |
| Malicious-session precision | 70.9629% |
| Malicious-session recall | 74.8800% |
| F1 | 72.8688% |
| False-positive rate | 30.6400% |
| False-negative rate | 25.1200% |
| Specificity | 69.3600% |
| ROC-AUC | 57.6376% |
| Average precision | 55.8644% |
| Matthews correlation coefficient | 0.4431 |

### Confusion matrix

| Actual / Predicted | Benign encrypted | Malicious encrypted session |
|---|---:|---:|
| Benign capture | **6,936** | **3,064** |
| Malware capture | **2,512** | **7,488** |

### Assessment

- [x] The external PCAPs were parsed successfully and passively.
- [x] The exported artifact loaded with its matching library version.
- [x] The model demonstrated measurable transfer outside DoHBrw.
- [ ] External recall meets the planned 80% target.
- [ ] External false-positive rate meets the planned 5% ceiling.
- [ ] USTC capture-level labels provide verified per-flow DoH/TLS ground truth.

This model's strongest supported claim remains **DoH-tunnelling metadata detection on its original task domain**. USTC-TFC2016 provides a useful transfer stress test, but its capture-level malware labels do not turn every reconstructed flow into a verified malicious TLS or QUIC session.

## 4. Behaviour v1 detector — archived external result

### Evaluation design

The four-class Behaviour artifact was trained on selected CICIDS2017 Friday flows. Its external stress test used [CIC-UNSW-NB15](https://www.unb.ca/cic/datasets/cic-unsw-nb15.html), obtained from the revision-pinned [Hugging Face mirror](https://huggingface.co/datasets/bencorn/CIC-UNSW-NB15). The test used only CICFlowMeter summary columns that Custodian's shared `cicids2017-payload-flow-v1` feature definition can reproduce.

Because the two datasets do not have identical taxonomies, this mapping is deliberately labelled as a proxy:

| External label | Custodian class | Mapping quality |
|---|---|---|
| Benign | `BENIGN` | Direct semantic mapping |
| Reconnaissance | `RECON` | Direct semantic mapping |
| DoS | `DDOS` | Proxy only; DoS is not necessarily distributed |
| Backdoor | `BOT_OR_C2_LIKE` | Proxy only; not verified bot/C2 beaconing |

The primary result uses 400 deterministic, unique clean rows per mapped class. Identical selected-feature vectors and contradictory labels were removed before scoring. The deployed calibrated `argmax` policy was used unchanged.

| Item | Value |
|---|---|
| Dataset mirror revision | `8b5e371bf1cfb32683a958f62acacc6be19b5c58` |
| Rows per mapped class | 400 |
| Total balanced rows | 1,600 |
| Model artifact | `model_artifacts/behaviour-colab-v1` |
| Model version | `behaviour_candidate` |
| XGBoost version | `3.0.2` |
| scikit-learn version | `1.7.2` |

### Measured balanced-sample results

| Metric | Result |
|---|---:|
| Accuracy | 25.0000% |
| Balanced accuracy / macro recall | 25.0000% |
| Macro precision | 6.2500% |
| Macro F1 | 10.0000% |

| Class | Precision | Recall | F1 | One-vs-rest FPR |
|---|---:|---:|---:|---:|
| `BENIGN` | 25.00% | 100.00% | 40.00% | 100.00% |
| `DDOS` | 0.00% | 0.00% | 0.00% | 0.00% |
| `RECON` | 0.00% | 0.00% | 0.00% | 0.00% |
| `BOT_OR_C2_LIKE` | 0.00% | 0.00% | 0.00% | 0.00% |

### Confusion matrix

| Actual / Predicted | Benign | DDOS | Recon | Bot/C2-like |
|---|---:|---:|---:|---:|
| Benign | **400** | 0 | 0 | 0 |
| DoS proxy | **400** | 0 | 0 | 0 |
| Reconnaissance | **400** | 0 | 0 | 0 |
| Backdoor proxy | **400** | 0 | 0 | 0 |

### Assessment

- [x] The deployed model and calibrator loaded successfully with matching library versions.
- [x] External rows were transformed through the shared training/runtime feature mathematics.
- [x] The test used a class-balanced sample and reports per-class results.
- [ ] The model demonstrated useful cross-dataset threat detection.
- [ ] External attack-class recall meets the planned 80% target.
- [ ] Proxy DoS and Backdoor labels provide exact DDOS and bot/C2 ground truth.

The v1 model predicted every external sample as `BENIGN`. This severe domain-shift failure showed that its strong CICIDS2017 internal score did not generalise to this corpus. V1 has now been retained only as a rollback artifact and replaced in the local demo configuration by `behaviour-cic-unsw-candidate-v2`. Because CIC-UNSW-NB15 became v2 development data, this result is not an external evaluation of v2.

A diagnostic comparison confirmed that calibration was not the root cause: the raw XGBoost model already predicted 10,166 of 10,284 expanded-sample rows as benign and only 118 as reconnaissance; calibration moved all 10,284 to benign. The underlying trees therefore exhibit the dominant domain-shift failure, with calibration making the collapse complete.

## Security and isolation evidence

| Control | Status |
|---|:---:|
| Hosted Colab runtime used | ✅ |
| Google Drive left unmounted | ✅ |
| Dataset retained only in disposable runtime | ✅ |
| Read-only/passive PCAP parsing | ✅ |
| Live network interface opened | ❌ No |
| Packet traffic replayed | ❌ No |
| Traffic injected | ❌ No |

Public cybersecurity datasets are still treated as untrusted input. The tests verify file type and size, pin source revisions where available, record SHA-256 hashes, use updated parsing libraries, avoid administrator access and never execute captured content.

## What these results prove

- [x] Custodian uses genuine trained model artifacts rather than hard-coded verdict rules.
- [x] The DNS and TLS/QUIC artifacts can process runtime-compatible features from external sources.
- [x] The evaluation produces reproducible confusion matrices and operational metrics.
- [x] The project records weaknesses instead of fabricating passing benchmark results.
- [x] Model integration is sufficient for an MVP demonstration.

## What these results do not prove

- [ ] Production readiness.
- [ ] Guaranteed performance on a live organisation's traffic.
- [ ] Coverage of every DGA family, DNS tunnel tool or encrypted threat.
- [ ] Per-flow malicious TLS ground truth in USTC-TFC2016.
- [ ] Safety of enabling automated blocking or mitigation.
- [ ] Independent cross-dataset generalisation for the active Behaviour v2 model.

## Recommended next validation work

1. Reduce DGA false positives using a recent, organisation-independent benign-domain evaluation set.
2. Expand DNS-tunnel training and testing across DNS2TCP, Iodine, DNScat2 and multiple encodings.
3. Add temporal query behaviour to DNS tunnelling while keeping training and runtime extraction identical.
4. Validate TLS/QUIC against a dataset with verified per-flow encrypted malicious-session labels.
5. Diagnose Behaviour feature drift and retrain on source-diverse, label-compatible flows before repeating the external test.
6. Repeat all final evaluations once on untouched data after model and threshold choices are frozen.

## Machine-readable reports

- [`reports/dns_external_sanity_2026-09-08.json`](../reports/dns_external_sanity_2026-09-08.json)
- [`reports/tls_quic_external_sanity_2026-09-08.json`](../reports/tls_quic_external_sanity_2026-09-08.json)
- [`reports/behaviour_external_sanity_2026-09-08.json`](../reports/behaviour_external_sanity_2026-09-08.json)

---

**Recommended demonstration wording:** Custodian is a passive, evidence-aware network security MVP with four integrated trained detector families. External sanity checks confirm that its model pipeline operates on source-disjoint data, while also identifying the calibration and generalisation work required before production deployment.
