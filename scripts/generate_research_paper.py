#!/usr/bin/env python3
r"""
generate_research_paper.py
Generates:
  1. d:\Projects\Blog\static\files\setchain-research-paper.pdf (IEEE 2-column via headless Edge/Chrome)
  2. d:\Projects\Blog\static\files\setchain-research-paper.docx (valid OOXML Word document via stdlib zipfile)
"""
import subprocess
import sys
import zipfile
from pathlib import Path
from xml.sax.saxutils import escape

BLOG_ROOT = Path(r"d:\Projects\Blog")
HTML_PATH = BLOG_ROOT / "scripts" / "paper_ieee.html"
PDF_PATH = BLOG_ROOT / "static" / "files" / "setchain-research-paper.pdf"
DOCX_PATH = BLOG_ROOT / "static" / "files" / "setchain-research-paper.docx"

BROWSERS = [
    Path(r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"),
    Path(r"C:\Program Files\Google\Chrome\Application\chrome.exe"),
]


def generate_pdf() -> bool:
    browser = next((b for b in BROWSERS if b.is_file()), None)
    if not browser:
        print("ERROR: Neither Microsoft Edge nor Chrome found.")
        return False

    PDF_PATH.parent.mkdir(parents=True, exist_ok=True)
    if PDF_PATH.exists():
        PDF_PATH.unlink()

    cmd = [
        str(browser),
        "--headless=new",
        "--disable-gpu",
        "--no-sandbox",
        "--no-pdf-header-footer",
        f"--print-to-pdf={PDF_PATH}",
        HTML_PATH.as_uri(),
    ]
    res = subprocess.run(cmd, capture_output=True, text=True)
    if res.returncode != 0 or not PDF_PATH.is_file():
        print("ERROR generating PDF:", res.stderr or res.stdout)
        return False
    print(f"Generated PDF: {PDF_PATH} ({PDF_PATH.stat().st_size} bytes)")
    return True


def _p(text: str, bold: bool = False, italic: bool = False, size_half_pt: int = 22, align: str = "both", space_after: int = 120) -> str:
    rpr = f'<w:rPr><w:rFonts w:ascii="Times New Roman" w:hAnsi="Times New Roman"/><w:sz w:val="{size_half_pt}"/><w:szCs w:val="{size_half_pt}"/>'
    if bold:
        rpr += "<w:b/>"
    if italic:
        rpr += "<w:i/>"
    rpr += "</w:rPr>"
    ppr = f'<w:pPr><w:jc w:val="{align}"/><w:spacing w:after="{space_after}" w:line="260" w:lineRule="auto"/></w:pPr>'
    return f"<w:p>{ppr}<w:r>{rpr}<w:t xml:space=\"preserve\">{escape(text)}</w:t></w:r></w:p>"


def _h(text: str) -> str:
    return (
        '<w:p><w:pPr><w:jc w:val="left"/><w:spacing w:before="180" w:after="80"/></w:pPr>'
        '<w:r><w:rPr><w:rFonts w:ascii="Times New Roman" w:hAnsi="Times New Roman"/><w:b/><w:sz w:val="24"/><w:szCs w:val="24"/></w:rPr>'
        f'<w:t xml:space="preserve">{escape(text)}</w:t></w:r></w:p>'
    )


def _table(headers: list[str], rows: list[list[str]]) -> str:
    def cell(txt: str, bold: bool = False, shade: str | None = None) -> str:
        tcpr = '<w:tcPr><w:tcBorders><w:top w:val="single" w:sz="6" w:color="999999"/><w:bottom w:val="single" w:sz="6" w:color="999999"/></w:tcBorders>'
        if shade:
            tcpr += f'<w:shd w:val="clear" w:color="auto" w:fill="{shade}"/>'
        tcpr += "</w:tcPr>"
        return f"<w:tc>{tcpr}{_p(txt, bold=bold, size_half_pt=19, align='left', space_after=40)}</w:tc>"

    tr_head = "<w:tr>" + "".join(cell(h, bold=True, shade="EFEFEF") for h in headers) + "</w:tr>"
    tr_rows = "".join("<w:tr>" + "".join(cell(c) for c in r) + "</w:tr>" for r in rows)
    return (
        '<w:tbl><w:tblPr><w:tblW w:w="9360" w:type="dxa"/>'
        '<w:tblBorders><w:top w:val="single" w:sz="8" w:color="111111"/><w:bottom w:val="single" w:sz="8" w:color="111111"/></w:tblBorders>'
        f"</w:tblPr>{tr_head}{tr_rows}</w:tbl>"
    )


def generate_docx() -> bool:
    DOCX_PATH.parent.mkdir(parents=True, exist_ok=True)
    if DOCX_PATH.exists():
        DOCX_PATH.unlink()

    body_parts = [
        _p("PREPRINT · cs.CR (Cryptography and Security) · June 2026", italic=True, size_half_pt=18, align="center", space_after=80),
        _p("SetChain: Integrated SIEM/XDR, 5-Layer AI & Blockchain Autonomous Threat Detection", bold=True, size_half_pt=32, align="center", space_after=100),
        _p("Karim Abdelaziz", bold=True, size_half_pt=22, align="center", space_after=40),
        _p("Department of Cybersecurity, Faculty of Computer and Data Science, Alexandria National University, Alexandria, Egypt", italic=True, size_half_pt=19, align="center", space_after=40),
        _p("karemabdelaziz082@gmail.com  |  github.com/Karim-A-37/Wazuh  |  karimabdelazizblog.tech/projects/wazuh/research-paper/", size_half_pt=18, align="center", space_after=180),
        _p(
            "Abstract — Modern Security Operations Centers (SOCs) face three compounding challenges: overwhelming alert fatigue from noisy network sensors, fragmented visibility between perimeter intrusion detection and endpoint telemetry, and mutable audit logs that can be tampered with after a breach. This paper presents SetChain, an end-to-end automated threat detection, triage, and immutable response architecture built atop Wazuh SIEM/XDR and Suricata NIDS. Across three progressive implementation phases—network intrusion detection, multi-layered endpoint malware defense, and autonomous AI-blockchain orchestration—SetChain filters low-value telemetry at the Wazuh Manager, evaluates high-signal events through a 5-layer AI pipeline (Isolation Forest, XGBoost, MITRE/CVE enrichment, LLM playbook synthesis, and a RAG SOC assistant), packages indicators in STIX 2.1, stores forensic artifacts on IPFS, anchors cryptographic hashes onto Hyperledger Fabric, and triggers automated Wazuh Active Response containment.",
            bold=False,
            italic=True,
            size_half_pt=20,
            space_after=100,
        ),
        _p("Index Terms — Wazuh SIEM/XDR, Suricata NIDS, SOAR (n8n), 5-Layer AI, STIX 2.1, IPFS, Hyperledger Fabric, Active Response.", bold=True, size_half_pt=19, space_after=180),
        _h("I. Introduction"),
        _p("Enterprise security monitoring frequently suffers from disconnected tooling: network intrusion detection systems (NIDS) emit thousands of alerts per hour without host context, while endpoint agents record file and process events in isolation. Moreover, traditional centralized SIEM databases remain exposed to privileged log alteration, undermining forensic provenance during incident response."),
        _p("SetChain addresses four operational gaps observed in real SOC deployments: (1) Alert Fatigue caused by high-frequency rules such as ET INFO HTTP triggers; (2) Perimeter-Endpoint Blindness between network flows and host Sysmon/FIM telemetry; (3) Slow Manual Triage from raw JSON alerts to host containment; and (4) Log Mutability lacking cryptographic proof of when an indicator was observed and remediated."),
        _h("II. System Architecture & Multi-VM Testbed"),
        _p("SetChain unifies network sensing, endpoint telemetry, SOAR workflow orchestration, multi-layer AI triage, and permissioned blockchain immutability into a single closed-loop pipeline: Suricata + Wazuh Agents -> Wazuh Manager (Smart Alert Filter) -> n8n SOAR -> 5-Layer AI Engine -> IPFS + Hyperledger Fabric + Wazuh Active Response."),
        _p("TABLE I. Multi-VM Laboratory Testbed Topology", bold=True, size_half_pt=19, align="center", space_after=60),
        _table(
            ["Node", "Operating System", "Primary Role & Services"],
            [
                ["Wazuh Server", "Rocky Linux / Ubuntu", "Wazuh Manager, Indexer, Dashboard, Smart Alert Filter (custom-n8n-smart)"],
                ["Sensor & AI Host", "Ubuntu Linux", "Suricata NIDS (eve.json), Docker (n8n, IPFS), Fabric Peers, FastAPI AI API"],
                ["Endpoint Target", "Windows 10", "Wazuh Agent, Sysmon, Windows Defender, APTSimulator evaluation"],
                ["Adversary Node", "Kali Linux", "Nmap port scans, DVWA SQLi/XSS, tmNIDS, SSH brute-force"],
            ],
        ),
        _h("III. Phase I: Network Intrusion Detection (Lab 1)"),
        _p("Phase I establishes perimeter visibility by deploying Suricata NIDS with the Emerging Threats Open ruleset and ingesting eve.json into the Wazuh Manager. Controlled SQL Injection and XSS payloads against DVWA from Kali Linux triggered HTTP signature rules decoded by Wazuh. Automated tmNIDS validation (malicious User-Agent and Tor exit-node traffic) confirmed real-time packet-to-SIEM alerting."),
        _h("IV. Phase II: Endpoint & Fileless Malware Defense (Lab 2)"),
        _p("Phase II adds four host-level defense layers: (1) File Integrity Monitoring (syscheck) detecting unauthorized PHP webshells; (2) Constant Database (CDB) hash lists matching known-bad MD5/SHA256 digests; (3) VirusTotal API enrichment on FIM events; and (4) Windows Defender + Sysmon telemetry forwarding to detect fileless execution and simulated adversary TTPs via APTSimulator."),
        _h("V. Phase III: SetChain AI & Blockchain Pipeline (Lab 3)"),
        _p("A custom Wazuh integration (custom-n8n-smart) prevents webhook storms using per-rule sliding windows. Forwarded alerts are evaluated by a FastAPI 5-Layer AI Engine (Isolation Forest anomaly scoring, XGBoost classification, threat-intel correlation, Groq llama3-70b-8192 playbook generation, and a RAG chatbot). For ACTION_REQUIRED events, n8n builds a STIX 2.1 bundle, pins artifacts to IPFS, commits the record and CID to Hyperledger Fabric ThreatIntel chaincode across org1 and org2 peers, and triggers Wazuh Active Response."),
        _h("VI. Experimental Validation & Engineering Mitigations"),
        _p("TABLE II. End-to-End Validation & Key Engineering Mitigations", bold=True, size_half_pt=19, align="center", space_after=60),
        _table(
            ["Validation Scenario / Issue", "Mechanism / Root Cause", "Verified Outcome / Fix"],
            [
                ["Real SSH Brute-Force -> Full Pipeline", "Suricata + Wazuh -> n8n -> AI -> IPFS/Fabric", "Classified ACTION_REQUIRED; CID anchored; Active Response executed"],
                ["Low-Severity / Noisy Event", "Smart Alert Filter + AI Classifier", "Suppressed or classified IGNORE with zero false containment"],
                ["n8n Code Node HTTP & Cookie Errors", "Missing fetch / N8N_SECURE_COOKIE", "Replaced with this.helpers.httpRequest & lab HTTP cookie config"],
                ["Wazuh API Active Response Error 1652", "Nested JSON & command name prefix", "Formatted {\"command\": \"!...\"} matching ossec.conf"],
                ["Fabric Peer Endorsement Mismatch", "Single-peer endorsement policy", "Configured PEER_TLS endorsement across org1 and org2"],
            ],
        ),
        _h("VII. Conclusion & Future Work"),
        _p("SetChain demonstrates that open-source SIEM/XDR tooling (Wazuh + Suricata) can be elevated into an autonomous, tamper-evident SOC platform without proprietary licensing. Future work includes multi-tenant Fabric channels, automated STIX/TAXII feed sharing, and continuous XGBoost retraining on analyst feedback."),
        _h("References"),
        _p("[1] Wazuh, Inc., \"Wazuh Open Source Security Platform Documentation,\" v4.x, 2025.", size_half_pt=19, space_after=50),
        _p("[2] Open Information Security Foundation (OISF), \"Suricata User Guide & Emerging Threats Open Ruleset,\" 2025.", size_half_pt=19, space_after=50),
        _p("[3] OASIS CTI TC, \"STIX Version 2.1 Specification,\" OASIS Standard, 2021.", size_half_pt=19, space_after=50),
        _p("[4] E. Androulaki et al., \"Hyperledger Fabric: A Distributed Operating System for Permissioned Blockchains,\" Proc. EuroSys, 2018.", size_half_pt=19, space_after=50),
        _p("[5] J. Benet, \"IPFS - Content Addressed, Versioned, P2P File System,\" arXiv:1407.3561, 2014.", size_half_pt=19, space_after=50),
        _p("[6] F. T. Liu, K. M. Ting, and Z.-H. Zhou, \"Isolation Forest,\" Proc. IEEE ICDM, 2008.", size_half_pt=19, space_after=50),
        _p("[7] T. Chen and C. Guestrin, \"XGBoost: A Scalable Tree Boosting System,\" Proc. ACM SIGKDD, 2016.", size_half_pt=19, space_after=50),
        _p("[8] K. Abdelaziz, \"Wazuh & SetChain Implementation Labs (Lab 1-3) & Source Repository,\" github.com/Karim-A-37/Wazuh, 2026.", size_half_pt=19, space_after=50),
    ]

    document_xml = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">'
        "<w:body>"
        + "".join(body_parts)
        + '<w:sectPr><w:pgSz w:w="12240" w:h="15840"/><w:pgMar w:top="1080" w:right="1080" w:bottom="1080" w:left="1080"/></w:sectPr>'
        "</w:body></w:document>"
    )

    content_types_xml = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
        '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
        '<Default Extension="xml" ContentType="application/xml"/>'
        '<Override PartName="/word/document.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/>'
        "</Types>"
    )

    rels_xml = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
        '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="word/document.xml"/>'
        "</Relationships>"
    )

    with zipfile.ZipFile(DOCX_PATH, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("[Content_Types].xml", content_types_xml)
        zf.writestr("_rels/.rels", rels_xml)
        zf.writestr("word/document.xml", document_xml)

    print(f"Generated DOCX: {DOCX_PATH} ({DOCX_PATH.stat().st_size} bytes)")
    return True


def main() -> int:
    ok_pdf = generate_pdf()
    ok_docx = generate_docx()
    return 0 if (ok_pdf and ok_docx) else 1


if __name__ == "__main__":
    sys.exit(main())
