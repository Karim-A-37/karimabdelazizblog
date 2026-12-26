---
title: "Research Paper — SetChain: Integrated SIEM/XDR, 5-Layer AI & Blockchain Threat Detection"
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
---

<div class="research-paper-header">
  <div class="research-paper-badge">GRADUATION RESEARCH PAPER · 2026</div>
  <div class="research-paper-meta">
    <strong>Author:</strong> Karim Abdelaziz &nbsp;·&nbsp;
    <strong>Affiliation:</strong> Dept. of Cybersecurity, Alexandria National University &nbsp;·&nbsp;
    <strong>Repository:</strong> <a href="https://github.com/Karim-A-37/Wazuh" target="_blank" rel="noopener">github.com/Karim-A-37/Wazuh</a>
  </div>
  <div class="research-paper-actions">
    <button type="button" class="research-print-btn" onclick="window.print()">🖨️ Print / Save Paper PDF</button>
    <a class="research-back-btn" href="/projects/wazuh/">← All Wazuh Labs</a>
  </div>
</div>

<div class="obs-callout obs-callout-abstract">
<div class="obs-callout-title"><span class="obs-callout-icon">📋</span>Abstract</div>
<div class="obs-callout-body">

Modern Security Operations Centers (SOCs) face three compounding challenges: overwhelming alert fatigue from noisy network sensors, fragmented visibility between perimeter intrusion detection and endpoint telemetry, and mutable audit logs that can be tampered with after a breach. This paper presents **SetChain**, an end-to-end automated threat detection, triage, and immutable response architecture built atop **Wazuh SIEM/XDR** and **Suricata NIDS**. Across three progressive implementation phases—network intrusion detection, multi-layered endpoint malware defense, and autonomous AI-blockchain orchestration—SetChain filters low-value telemetry at the Wazuh Manager, evaluates high-signal events through a **5-layer AI pipeline** (Isolation Forest anomaly detection, XGBoost classification, MITRE/CVE enrichment, LLM playbook synthesis, and a RAG-enabled SOC analyst assistant), packages indicators in **STIX 2.1**, stores forensic artifacts on **IPFS**, anchors cryptographic hashes onto a **Hyperledger Fabric** permissioned ledger, and triggers automated **Wazuh Active Response** containment.

**Keywords:** `Wazuh SIEM/XDR`, `Suricata NIDS`, `SOAR (n8n)`, `5-Layer AI`, `STIX 2.1`, `IPFS`, `Hyperledger Fabric`, `Active Response`

</div></div>

---

## 1. Introduction & Problem Statement

Enterprise security monitoring often suffers from disconnected tooling: network IDS engines generate thousands of alerts per hour without host context, while endpoint agents log file and process events in silos. Furthermore, traditional SIEM databases remain vulnerable to privileged log alteration, undermining forensic integrity during incident response.

SetChain addresses four concrete operational gaps:

1. **Alert Fatigue:** High-volume Suricata rules (such as `ET INFO` HTTP parameter rules) flood analysts unless rate-limited before orchestration.
2. **Perimeter–Endpoint Blindness:** Network alerts must be correlated with host-level File Integrity Monitoring (FIM), Sysmon process trees, and malware hash lookups.
3. **Slow Manual Triage:** Translating raw JSON alerts into actionable containment commands introduces critical dwell time.
4. **Log Mutability:** Security teams need tamper-evident provenance proving when an indicator was observed and what automated action was executed.

---

## 2. End-to-End Architecture & Testbed Topology

SetChain unifies network sensing, endpoint telemetry, SOAR workflow automation, AI triage, and blockchain immutability in a single closed-loop pipeline.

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

### Multi-VM Laboratory Testbed

| Node | Operating System | Primary Role |
|---|---|---|
| **Wazuh Server** | Rocky Linux / Ubuntu | Wazuh Manager, Indexer, Dashboard, Smart Alert Filter |
| **Monitored Sensor & AI Host** | Ubuntu Linux | Suricata NIDS (`eve.json`), Docker (`n8n`, IPFS), Fabric Peer, FastAPI AI Engine |
| **Endpoint Target** | Windows 10 | Wazuh Agent, Sysmon, Windows Defender, APTSimulator evaluation |
| **Adversary Node** | Kali Linux | Nmap port scans, DVWA SQLi/XSS, `tmNIDS`, SSH brute-force |

---

## 3. Phase I — Perimeter & Network Intrusion Detection

The first phase establishes network visibility by coupling **Suricata NIDS** (Emerging Threats Open ruleset) with **Wazuh Manager** ingestion via `eve.json`.

- **Web Attack Detection (DVWA):** Controlled SQL Injection (`' OR '1'='1`) and Reflected/Stored Cross-Site Scripting (XSS) payloads from Kali Linux triggered Suricata HTTP signature rules, which were decoded and surfaced in the Wazuh Dashboard.
- **Automated NIDS Validation (`tmNIDS`):** Executed standardized network test cases including malicious User-Agent detection (Test ID 3) and Tor exit-node connection detection (Test ID 5), confirming end-to-end packet-to-SIEM alerting.

<div class="obs-callout obs-callout-info">
<div class="obs-callout-title"><span class="obs-callout-icon">ℹ️</span>Companion Implementation</div>
<div class="obs-callout-body">

Full installation commands, Suricata RPM configuration, and DVWA/`tmNIDS` test logs are documented in [Lab 1 — Wazuh + Suricata IDS Setup](/projects/wazuh/wazuh-lab-1-ids-setup/).

</div></div>

---

## 4. Phase II — Endpoint & Fileless Malware Detection

Phase II extends visibility inside the host operating system using four complementary defense layers:

1. **File Integrity Monitoring (FIM):** Real-time `syscheck` tracking on sensitive web and system directories, detecting unauthorized PHP webshells and configuration tampering.
2. **CDB Hash Lists:** Custom Wazuh Constant Database lists matching known-malicious MD5/SHA256 hashes at alert evaluation time.
3. **VirusTotal API Integration:** Automated hash enrichment directly from Wazuh FIM alerts to distinguish benign file updates from known malware.
4. **Windows Defender + Sysmon Telemetry:** Forwarding Windows Defender detections and granular Sysmon process-creation/memory events to catch **fileless malware** and simulated adversary activity (`APTSimulator`).

<div class="obs-callout obs-callout-info">
<div class="obs-callout-title"><span class="obs-callout-icon">ℹ️</span>Companion Implementation</div>
<div class="obs-callout-body">

Step-by-step `ossec.conf` XML blocks, Sysmon rules, and `APTSimulator` analysis are in [Lab 2 — Malware Detection with Wazuh](/projects/wazuh/wazuh-lab-2-malware-detection/).

</div></div>

---

## 5. Phase III — SetChain Autonomous AI & Blockchain Pipeline

Phase III integrates the **SetChain** autonomous decision and immutable audit architecture:

### 5.1 Smart Alert Filter (Pre-SOAR Rate Limiting)
A custom Wazuh integration (`custom-n8n-smart`) prevents webhook storms using per-rule rate windows (`max_count`, `window_seconds`, `silence_seconds`), an always-forward critical rule list, and suppression of known low-value noise.

### 5.2 5-Layer AI Analysis Engine (FastAPI)
- **Layer 1 & 2 (ML Triage):** Isolation Forest anomaly scoring combined with XGBoost supervised classification to separate benign noise from `ACTION_REQUIRED` threats.
- **Layer 3 & 4 (Context & Playbook):** Threat intelligence correlation and LLM playbook generation (`llama3-70b-8192` via Groq) producing structured containment guidance.
- **Layer 5 (RAG SOC Assistant):** `/n8n-log` and `/chat` endpoints grounding analyst Q&A in live n8n execution history.

### 5.3 STIX 2.1, IPFS & Hyperledger Fabric
When `ACTION_REQUIRED` is returned, **n8n** packages the event into a **STIX 2.1** bundle, persists full forensic artifacts on **IPFS**, and invokes a Node.js Blockchain Connector API to commit the immutable record and IPFS CID to the `ThreatIntel` chaincode on **Hyperledger Fabric** (`peer0.org1` / `peer0.org2`). Simultaneously, n8n calls the Wazuh API to execute **Active Response** on the affected agent.

<div class="obs-callout obs-callout-info">
<div class="obs-callout-title"><span class="obs-callout-icon">ℹ️</span>Companion Implementation</div>
<div class="obs-callout-body">

Complete Docker Compose, n8n node configurations, chaincode, and 13 production troubleshooting fixes are documented in [Lab 3 — SetChain: AI + Blockchain Threat Detection](/projects/wazuh/wazuh-lab-3-setchain/).

</div></div>

---

## 6. Experimental Validation & Engineering Mitigations

All 7 end-to-end validation scenarios passed in the live testbed:

| Validation Test | Trigger / Input | Observed Outcome |
|---|---|---|
| **Full Pipeline (`ACTION_REQUIRED`)** | High-severity alert / real SSH brute-force | Filtered → AI flagged → STIX 2.1 → IPFS + Fabric commit → Active Response |
| **Low-Severity Suppression (`IGNORE`)** | Benign / noisy rule event | Suppressed by Smart Filter or classified `IGNORE` with zero containment |
| **RAG Chatbot Context** | Analyst query on `/chat` | Accurate recall of recent n8n pipeline decisions via `/n8n-log` |
| **Ledger Immutability** | Direct Fabric chaincode query | Confirmed endorsement across `org1` & `org2` with matching IPFS CID |

Key engineering fixes resolved during integration included disabling `N8N_SECURE_COOKIE` for local lab HTTP access, replacing browser `fetch` in n8n Code nodes with `this.helpers.httpRequest`, correcting nested JSON expressions for Wazuh API Active Response (`{"command": "!..." }`), and using `PEER_TLS` endorsement across both Fabric organizations.

---

## 7. Conclusion & Future Work

SetChain demonstrates that open-source SIEM/XDR tooling (**Wazuh** + **Suricata**) can be elevated into an autonomous, tamper-evident security platform without proprietary licensing. Combining rate-limited alert forwarding, multi-layer ML/LLM triage, and permissioned blockchain provenance reduces analyst workload while preserving cryptographic auditability. Future work includes multi-tenant Fabric channels, automated STIX TAXII feed sharing, and continuous retraining of the XGBoost classifier on live SOC feedback.

---

## 8. Companion Labs & Repository

- **Lab 1:** [Wazuh + Suricata IDS Setup](/projects/wazuh/wazuh-lab-1-ids-setup/)
- **Lab 2:** [Malware Detection with Wazuh](/projects/wazuh/wazuh-lab-2-malware-detection/)
- **Lab 3:** [SetChain: AI + Blockchain Threat Detection](/projects/wazuh/wazuh-lab-3-setchain/)
- **Source Code & Documentation:** [github.com/Karim-A-37/Wazuh](https://github.com/Karim-A-37/Wazuh)
