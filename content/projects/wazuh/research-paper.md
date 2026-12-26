---
title: "SetChain: Integrated SIEM/XDR, 5-Layer AI & Blockchain Autonomous Threat Detection"
date: 2026-06-15
slug: research-paper
description: "Academic graduation research paper synthesizing Wazuh + Suricata NIDS, endpoint malware defense, and SetChain's 5-layer AI + IPFS + Hyperledger Fabric autonomous response pipeline."
draft: false
tags:
  - research-paper
  - wazuh
  - siem
  - suricata
  - ai
  - blockchain
  - hyperledger
  - ipfs
  - graduation-project
ShowToc: true
TocOpen: true
layout: research-paper
author: "Karim Abdelaziz"
affiliation: "Department of Cybersecurity, Faculty of Computer and Data Science, Alexandria National University, Alexandria, Egypt"
paper_id: PREPRINT-2026-SETCHAIN
subjects: "Cryptography and Security (cs.CR); Artificial Intelligence (cs.AI)"
abstract: "Modern Security Operations Centers (SOCs) face three compounding challenges: overwhelming alert fatigue from noisy network sensors, fragmented visibility between perimeter intrusion detection and endpoint telemetry, and mutable audit logs that can be tampered with after a breach. This paper presents SetChain, an end-to-end automated threat detection, triage, and immutable response architecture built atop Wazuh SIEM/XDR and Suricata NIDS. Across three progressive implementation phases—network intrusion detection, multi-layered endpoint malware defense, and autonomous AI-blockchain orchestration—SetChain filters low-value telemetry at the Wazuh Manager, evaluates high-signal events through a 5-layer AI pipeline (Isolation Forest anomaly detection, XGBoost classification, MITRE/CVE enrichment, LLM playbook synthesis, and a RAG-enabled SOC analyst assistant), packages indicators in STIX 2.1, stores forensic artifacts on IPFS, anchors cryptographic hashes onto a Hyperledger Fabric permissioned ledger, and triggers automated Wazuh Active Response containment."
keywords:
  - "Wazuh SIEM/XDR"
  - "Suricata NIDS"
  - "SOAR (n8n)"
  - "5-Layer AI"
  - "STIX 2.1"
  - IPFS
  - "Hyperledger Fabric"
  - "Active Response"
---

## I. Introduction

Enterprise security monitoring frequently suffers from disconnected tooling: network intrusion detection systems (NIDS) emit thousands of alerts per hour without host context, while endpoint agents record file and process events in isolation. Moreover, traditional centralized SIEM databases remain vulnerable to privileged log alteration, undermining forensic provenance during incident response.

SetChain addresses four concrete operational gaps observed in real SOC deployments:

1. **Alert Fatigue:** High-volume Suricata rules (such as `ET INFO` HTTP parameter rules) flood analysts unless rate-limited before orchestration.
2. **Perimeter–Endpoint Blindness:** Network alerts must be correlated with host-level File Integrity Monitoring (FIM), Sysmon process trees, and malware hash lookups.
3. **Slow Manual Triage:** Translating raw JSON alerts into actionable containment commands introduces critical dwell time.
4. **Log Mutability:** Security teams need tamper-evident provenance proving when an indicator was observed and what automated action was executed.

## II. System Architecture & Testbed Topology

SetChain unifies network sensing, endpoint telemetry, SOAR workflow automation, AI triage, and permissioned blockchain immutability into a single closed-loop pipeline. Telemetry from Suricata NIDS and Wazuh Agents converges at the Wazuh Manager, where a custom Smart Alert Filter enforces rate limits before forwarding high-signal events to n8n.

<figure class="paper-figure">

```mermaid
flowchart TB
    A["Suricata NIDS + Wazuh Agents (Rocky Linux / Ubuntu / Windows 10)"] --> B["Wazuh Manager + Smart Alert Filter"]
    B -->|Filtered High-Signal Alerts| C["n8n SOAR Webhook Orchestrator"]
    C --> D["5-Layer AI Engine (Isolation Forest + XGBoost + LLM Playbook + RAG)"]
    D -->|IGNORE| E["Log & Archive"]
    D -->|ACTION_REQUIRED| F["STIX 2.1 Bundle + Threat Intel"]
    F --> G["IPFS Off-Chain Forensic Storage"]
    F --> H["Hyperledger Fabric ThreatIntel Chaincode"]
    F --> I["Wazuh Active Response (Host Containment)"]
```

<figcaption><strong>Fig. 1.</strong> End-to-end SetChain closed-loop detection, 5-layer AI triage, STIX 2.1 / IPFS / Hyperledger Fabric immutability, and Active Response pipeline.</figcaption>
</figure>

**TABLE I.** Multi-VM Laboratory Testbed Topology

| Node | Operating System | Primary Role & Services |
|---|---|---|
| **Wazuh Server** | Rocky Linux / Ubuntu | Wazuh Manager, Indexer, Dashboard, Smart Alert Filter (`custom-n8n-smart`) |
| **Sensor & AI Host** | Ubuntu Linux | Suricata NIDS (`eve.json`), Docker (`n8n`, IPFS), Fabric Peers, FastAPI AI API |
| **Endpoint Target** | Windows 10 | Wazuh Agent, Sysmon, Windows Defender, APTSimulator evaluation |
| **Adversary Node** | Kali Linux | Nmap port scans, DVWA SQLi/XSS, `tmNIDS`, SSH brute-force |

## III. Phase I: Network Intrusion Detection

The first phase establishes perimeter visibility by coupling **Suricata NIDS** (Emerging Threats Open ruleset) with **Wazuh Manager** ingestion via `eve.json`.

- **Web Attack Detection (DVWA):** Controlled SQL Injection (`' OR '1'='1`) and Reflected/Stored Cross-Site Scripting (XSS) payloads from Kali Linux triggered Suricata HTTP signature rules decoded by Wazuh.
- **Automated NIDS Validation (`tmNIDS`):** Executed standardized network test cases including malicious User-Agent detection (Test ID 3) and Tor exit-node connection detection (Test ID 5), confirming end-to-end packet-to-SIEM alerting. Full implementation: [Lab 1 — Wazuh + Suricata IDS Setup](/projects/wazuh/wazuh-lab-1-ids-setup/).

## IV. Phase II: Endpoint & Fileless Malware Defense

Phase II extends visibility inside the host operating system using four complementary defense layers:

1. **File Integrity Monitoring (FIM):** Real-time `syscheck` tracking on sensitive web and system directories, detecting unauthorized PHP webshells and configuration tampering.
2. **CDB Hash Lists:** Custom Wazuh Constant Database lists matching known-malicious MD5/SHA256 digests at alert evaluation time.
3. **VirusTotal API Integration:** Automated hash enrichment directly from Wazuh FIM alerts to distinguish benign updates from known malware.
4. **Windows Defender + Sysmon Telemetry:** Forwarding Windows Defender detections and granular Sysmon process-creation events to catch **fileless malware** and simulated adversary TTPs (`APTSimulator`). Full implementation: [Lab 2 — Malware Detection with Wazuh](/projects/wazuh/wazuh-lab-2-malware-detection/).

## V. Phase III: SetChain AI & Blockchain Pipeline

### A. Pre-SOAR Smart Alert Filter
A custom Wazuh integration (`custom-n8n-smart`) prevents webhook storms using per-rule sliding windows (`max_count`, `window_seconds`, `silence_seconds`), an always-forward critical rule list, and suppression of known low-value noise.

### B. 5-Layer AI Triage & RAG Assistant
- **Layer 1 & 2 (ML Triage):** Isolation Forest anomaly scoring combined with XGBoost supervised classification to separate benign noise from `ACTION_REQUIRED` threats.
- **Layer 3 & 4 (Context & Playbook):** Threat intelligence correlation and LLM playbook generation (`llama3-70b-8192` via Groq) producing structured containment guidance.
- **Layer 5 (RAG SOC Assistant):** `/n8n-log` and `/chat` endpoints grounding analyst Q&A in live n8n execution history.

### C. STIX 2.1, IPFS & Hyperledger Fabric
When `ACTION_REQUIRED` is returned, **n8n** packages the event into a **STIX 2.1** bundle, pins forensic artifacts on **IPFS**, and invokes a Node.js Blockchain Connector API to commit the immutable record and IPFS CID to the `ThreatIntel` chaincode across `org1` and `org2` peers, while triggering **Wazuh Active Response**. Full implementation: [Lab 3 — SetChain: AI + Blockchain Threat Detection](/projects/wazuh/wazuh-lab-3-setchain/).

## VI. Experimental Validation & Mitigations

All seven end-to-end validation scenarios passed in the live testbed, covering real SSH brute-force containment, low-severity suppression, RAG chatbot recall, and direct Hyperledger Fabric ledger verification.

**TABLE II.** End-to-End Validation & Key Engineering Mitigations

| Validation Scenario / Issue | Mechanism / Root Cause | Verified Outcome / Fix |
|---|---|---|
| **Real SSH Brute-Force → Full Pipeline** | Suricata + Wazuh → n8n → AI → IPFS/Fabric | Classified `ACTION_REQUIRED`; CID anchored; Active Response executed |
| **Low-Severity / Noisy Event** | Smart Alert Filter + AI Classifier | Suppressed or classified `IGNORE` with zero false containment |
| **n8n Code Node HTTP & Cookie Errors** | Missing `fetch` / `N8N_SECURE_COOKIE` | Replaced with `this.helpers.httpRequest` & lab HTTP cookie config |
| **Wazuh API Active Response Error 1652** | Nested JSON & command name prefix | Formatted `{"command": "!..."}` matching `ossec.conf` |
| **Fabric Peer Endorsement Mismatch** | Single-peer endorsement policy | Configured `PEER_TLS` endorsement across `org1` and `org2` |

## VII. Conclusion & Future Work

SetChain demonstrates that open-source SIEM/XDR tooling (**Wazuh** + **Suricata**) can be elevated into an autonomous, tamper-evident SOC platform without proprietary licensing. Combining rate-limited alert forwarding, multi-layer ML/LLM triage, and permissioned blockchain provenance reduces analyst dwell time while preserving cryptographic auditability. Future work includes multi-tenant Fabric channels, automated STIX/TAXII feed sharing, and continuous XGBoost retraining on live SOC feedback.

## References

1. **[1]** Wazuh, Inc., "Wazuh Open Source Security Platform Documentation," v4.x, 2025. [documentation.wazuh.com](https://documentation.wazuh.com/)
2. **[2]** Open Information Security Foundation (OISF), "Suricata User Guide & Emerging Threats Open Ruleset," 2025.
3. **[3]** OASIS Cyber Threat Intelligence (CTI) TC, "STIX Version 2.1 Specification," OASIS Standard, 2021.
4. **[4]** E. Androulaki et al., "Hyperledger Fabric: A Distributed Operating System for Permissioned Blockchains," in *Proc. EuroSys*, 2018, pp. 1–15.
5. **[5]** J. Benet, "IPFS - Content Addressed, Versioned, P2P File System," *arXiv:1407.3561*, 2014.
6. **[6]** F. T. Liu, K. M. Ting, and Z.-H. Zhou, "Isolation Forest," in *Proc. IEEE ICDM*, 2008, pp. 413–422.
7. **[7]** T. Chen and C. Guestrin, "XGBoost: A Scalable Tree Boosting System," in *Proc. ACM SIGKDD*, 2016, pp. 785–794.
8. **[8]** K. Abdelaziz, "Wazuh & SetChain Implementation Labs (Lab 1–3) & Source Repository," GitHub, 2026. [github.com/Karim-A-37/Wazuh](https://github.com/Karim-A-37/Wazuh)
