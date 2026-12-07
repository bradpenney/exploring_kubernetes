#!/usr/bin/env python3
"""Lead figures for the published Efficiency articles.

Every claim is taken from the article the figure sits in:

- container_runtime.md: kubelet calls the CRI (gRPC: RunPodSandbox,
  CreateContainer, ...); containerd or CRI-O hands an OCI runtime spec to runc
  or crun, which sets up Linux namespaces and cgroups and starts the process.
- scheduler.md: filtering (resources, taints, nodeSelector/affinity, port
  conflicts) leaves the feasible nodes; scoring ranks them; bind writes
  nodeName. Scores in the figure are illustrative.
- gateway_api.md: GatewayClass (cluster-scoped, which implementation),
  Gateway web-gateway in ns infra (platform team: listeners, hostnames, TLS),
  HTTPRoutes in team namespaces attach by parentRef, and only from namespaces
  labelled gateway-access: "granted" (allowedRoutes from: Selector).
- cert_manager.md: the Gateway listener references Secret example-com-tls and
  carries the cert-manager annotation; cert-manager reconciles using the
  ClusterIssuer letsencrypt-prod, proves control over ACME challenges, and
  writes and rewrites the Secret on every renewal.
- external_dns.md: external-dns reads the HTTPRoute's hostnames and the
  Gateway's status address and maintains the record plus a TXT ownership
  record (--txt-owner-id=prod-cluster), so it never deletes records it didn't
  create.

Usage:
    python3 illustrations/efficiency_figs.py
"""

import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from style3d import (AMBER, AMBER_LIGHT, GREEN, MUTED, RED, TEXT, box3d,  # noqa: E402
                     common_defs, panel, render_all, shade, svg, text)

BLUE = "#4299e1"
PURPLE = "#9f7aea"
TEAL = "#38b2ac"
YELLOW = "#d69e2e"
MONO = "JetBrains Mono, Consolas, monospace"
IMG = HERE.parent / "docs" / "images"


def code(x, y, s, fill=AMBER_LIGHT, size=12, anchor="middle"):
    return text(x, y, s, size, fill, anchor).replace("<text ", f'<text font-family="{MONO}" xml:space="preserve" ', 1)


def arrow(x1, y1, x2, y2, color=AMBER, dash="", wdt=3):
    d = f' stroke-dasharray="{dash}"' if dash else ""
    return (f'<line x1="{x1}" y1="{y1}" x2="{x2}" y2="{y2}" stroke="{color}" stroke-width="{wdt}"{d} '
            f'marker-end="url(#arrow)"/>')


def card(x, y, w, h, color, title, lines=(), mono=True):
    out = [f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="10" fill="#1a202c" stroke="{color}" stroke-width="2"/>',
           text(x + w / 2, y + 22, title, 13, color, weight="bold")]
    for i, s in enumerate(lines):
        out.append(code(x + w / 2, y + 44 + i * 18, s, TEXT, 11) if mono
                   else text(x + w / 2, y + 44 + i * 18, s, 11, MUTED, italic=True))
    return out


# container_runtime.md ----------------------------------------------------------------------------------------------
def runtime_stack():
    w, h = 900, 680
    parts = [common_defs(), panel(15, 15, w - 30, h - 30)]
    parts.append(text(w / 2, 48, "From kubelet to your process: each layer speaks one interface to the next",
                      16, AMBER_LIGHT, weight="bold"))
    layers = (("kubelet", "the node agent", BLUE),
              ("containerd or CRI-O", "the container runtime", TEAL),
              ("runc or crun", "the OCI runtime", PURPLE),
              ("Linux namespaces + cgroups", "the kernel does the isolating", YELLOW))
    links = (("CRI: gRPC calls", "RunPodSandbox, CreateContainer, …"),
             ("OCI runtime spec", "a bundle: config.json + root filesystem"),
             ("system calls", "clone(), cgroup writes"))
    for i, (name, sub, col) in enumerate(layers):
        y = 130 + i * 135
        parts += box3d(200, y, 300, 50, 40, shade(col, -0.45))
        parts.append(text(360, y - 14, name, 14, TEXT, weight="bold"))
        parts.append(text(560, y - 18, sub, 12, MUTED, "start", italic=True))
        if i < 3:
            parts.append(arrow(350, y + 14, 350, y + 72, AMBER))
            parts.append(text(380, y + 34, links[i][0], 12, AMBER, "start", weight="bold"))
            parts.append(code(380, y + 50, links[i][1], MUTED, 11, "start"))
    # process
    parts.append(arrow(350, 549, 350, 590, AMBER))
    parts.append(f'<circle cx="350" cy="620" r="40" fill="url(#glow)"/>')
    parts += box3d(325, 630, 50, 26, 30, AMBER, shadow=False)
    parts.append(text(400, 625, "your container's process", 13, AMBER_LIGHT, "start", weight="bold"))
    # boundaries
    parts.append(f'<line x1="60" y1="194" x2="840" y2="194" stroke="{BLUE}" stroke-dasharray="8 6" stroke-opacity="0.7"/>')
    parts.append(text(60, 187, "Kubernetes ends here", 11, BLUE, "start", italic=True))
    parts.append(f'<line x1="60" y1="464" x2="840" y2="464" stroke="{YELLOW}" stroke-dasharray="8 6" stroke-opacity="0.7"/>')
    parts.append(text(60, 457, "the kernel takes over", 11, YELLOW, "start", italic=True))
    parts.append(text(840, 187, "swappable: any CRI runtime works", 11, MUTED, "end", italic=True))
    return svg(w, h, "\n".join(parts),
               "A stack of four layers, each speaking one interface to the next. The kubelet, the node agent, makes "
               "CRI gRPC calls such as RunPodSandbox and CreateContainer to the container runtime, containerd or "
               "CRI-O; Kubernetes ends there, and any CRI runtime can be swapped in. The runtime hands an OCI "
               "runtime spec, a bundle of config.json and a root filesystem, to the OCI runtime, runc or crun. That "
               "makes system calls such as clone() and cgroup writes, and the kernel takes over: Linux namespaces "
               "and cgroups isolate your container's process.")


# scheduler.md -------------------------------------------------------------------------------------------------------
def funnel():
    w, h = 900, 500
    parts = [common_defs(), panel(15, 15, w - 30, h - 30)]
    parts.append(text(w / 2, 48, "Filter out who can't, score who can, bind the winner", 16, AMBER_LIGHT, weight="bold"))
    stages = ((110, "Every node", 6), (330, "Filtering", 3), (560, "Scoring", 3), (780, "Bind", 1))
    reasons = ("not enough CPU left", "a taint it doesn't tolerate", "nodeSelector doesn't match")
    feasible = (1, 3, 4)
    scores = {1: 64, 3: 87, 4: 52}
    for k in range(6):
        y = 100 + k * 58
        parts += box3d(65, y + 36, 90, 26, 26, "#718096" if k in feasible else "#4a5568", shadow=False)
        parts.append(code(172, y + 28, f"node-{k + 1}", TEXT, 11, "start"))
    parts.append(text(110, 90, "Every node", 13, TEXT, weight="bold"))
    # filtering column
    parts.append(text(330, 90, "1 · Filtering", 13, RED, weight="bold"))
    parts.append(text(330, 106, "which nodes CAN run it?", 11, MUTED, italic=True))
    r = 0
    for k in range(6):
        y = 100 + k * 58 + 24
        if k in feasible:
            parts.append(arrow(235, y, 430, y, GREEN, wdt=2))
        else:
            parts.append(f'<line x1="235" y1="{y}" x2="300" y2="{y}" stroke="{RED}" stroke-width="2"/>')
            parts.append(f'<path d="M300,{y - 8} l16,16 M316,{y - 8} l-16,16" stroke="{RED}" stroke-width="3"/>')
            parts.append(text(325, y + 4, reasons[r], 11, RED, "start", italic=True))
            r += 1
    # scoring
    parts.append(text(560, 90, "2 · Scoring", 13, YELLOW, weight="bold"))
    parts.append(text(560, 106, "which feasible node is BEST?", 11, MUTED, italic=True))
    for k in feasible:
        y = 100 + k * 58 + 24
        sc = scores[k]
        parts.append(f'<rect x="440" y="{y - 12}" width="{sc * 2}" height="24" rx="4" '
                     f'fill="{GREEN if sc == 87 else shade(YELLOW, -0.3)}"/>')
        parts.append(code(440 + sc * 2 + 8, y + 4, f"node-{k + 1}: {sc}", TEXT, 11, "start"))
    # bind
    parts.append(text(780, 90, "3 · Bind", 13, GREEN, weight="bold"))
    parts.append(arrow(690, 100 + 3 * 58 + 24, 720, 100 + 3 * 58 + 24, GREEN))
    parts.append(f'<rect x="725" y="{100 + 3 * 58 - 6}" width="135" height="60" rx="10" fill="#1a202c" stroke="{GREEN}" stroke-width="2"/>')
    parts.append(code(792, 100 + 3 * 58 + 18, "nodeName:", MUTED, 11))
    parts.append(code(792, 100 + 3 * 58 + 38, "node-4", GREEN, 13))
    parts.append(text(w / 2, 470 - 20, "No feasible node at all? The Pod stays Pending: a scheduling failure, not a mystery. "
                      "(Scores here are illustrative.)", 11, MUTED, italic=True))
    return svg(w, h, "\n".join(parts),
               "A Pod is placed in three steps. Filtering starts from all six nodes and removes the three that "
               "cannot run it: one without enough CPU left, one with a taint the Pod doesn't tolerate, and one whose "
               "labels don't match its nodeSelector. Scoring ranks the three feasible nodes, here 87, 64 and 52. Bind "
               "writes the winner, node-4, into the Pod's nodeName. If no node survives filtering, the Pod stays "
               "Pending. The scores are illustrative.")


# gateway_api.md -----------------------------------------------------------------------------------------------------
def ownership():
    w, h = 900, 570
    parts = [common_defs(), panel(15, 15, w - 30, h - 30)]
    parts.append(text(w / 2, 48, "Each team owns its own layer; routes attach only where they're allowed",
                      16, AMBER_LIGHT, weight="bold"))
    bands = ((80, "Platform team · cluster-scoped", BLUE), (205, "Platform team · namespace infra", PURPLE),
             (345, "", GREEN))
    for y, lab, col in bands:
        parts.append(f'<rect x="40" y="{y}" width="820" height="{110 if y < 300 else 190}" rx="12" fill="{col}" '
                     f'fill-opacity="0.07" stroke="{col}" stroke-opacity="0.5"/>')
        parts.append(text(56, y + 20, lab, 12, col, "start", weight="bold"))
    parts += card(330, 100, 240, 75, BLUE, "GatewayClass: traefik", ("which implementation",), mono=False)
    parts.append(arrow(450, 177, 450, 222, BLUE))
    parts += card(290, 225, 320, 95, PURPLE, "Gateway: web-gateway",
                  ("listeners: ports, hostnames, TLS", "allowedRoutes: from: Selector", 'gateway-access: "granted"'))
    routes = ((170, "team-shop", "shop", "shop-svc", True), (450, "team-api", "api", "api-svc", True),
              (730, "team-sandbox", "test", "test-svc", False))
    for x, ns, name, svc, ok in routes:
        col = GREEN if ok else RED
        parts.append(f'<rect x="{x - 120}" y="375" width="240" height="125" rx="10" fill="#1a202c" fill-opacity="0.6" '
                     f'stroke="{col}" stroke-dasharray="{"" if ok else "6 5"}"/>')
        parts.append(code(x, 395, f"ns: {ns}", col, 11))
        parts.append(code(x, 413, 'gateway-access: "granted"' if ok else "(no label)", MUTED, 10))
        parts.append(f'<rect x="{x - 90}" y="425" width="180" height="30" rx="6" fill="{shade(col, -0.55)}" stroke="{col}"/>')
        parts.append(code(x, 445, f"HTTPRoute: {name}", TEXT, 11))
        parts.append(code(x, 485, f"→ Service: {svc}", MUTED, 11))
        if ok:
            parts.append(arrow(x, 373, 450 + (x - 450) * 0.35, 324, GREEN, "7 5", 2.5))
        else:
            parts.append(f'<line x1="{x}" y1="373" x2="{x - 70}" y2="345" stroke="{RED}" stroke-width="2.5" stroke-dasharray="7 5"/>')
            parts.append(f'<path d="M{x - 82},{334} l22,22 M{x - 60},{334} l-22,22" stroke="{RED}" stroke-width="3"/>')
            parts.append(text(x + 12, 363, "not allowed: never attaches", 11, RED, "start", italic=True))
    parts.append(text(300, 358, "parentRef", 11, GREEN, "start", italic=True))
    parts.append(text(56, 524, "App teams · their own namespaces", 12, GREEN, "start", weight="bold"))
    return svg(w, h, "\n".join(parts),
               "Three ownership bands. The platform team owns the cluster-scoped GatewayClass traefik, which says "
               "which implementation runs, and the Gateway web-gateway in the infra namespace, which holds the "
               "listeners, hostnames and TLS and allows routes only from namespaces labelled gateway-access: "
               "granted. App teams own HTTPRoutes in their own namespaces: shop in team-shop and api in team-api "
               "carry the label and attach to the Gateway by parentRef, sending traffic to shop-svc and api-svc. A "
               "route in team-sandbox has no label, so it never attaches.")


# cert_manager.md ----------------------------------------------------------------------------------------------------
def renewal_loop():
    w, h = 900, 500
    parts = [common_defs(), panel(15, 15, w - 30, h - 30)]
    parts.append(text(w / 2, 48, "A certificate becomes desired state: declared once, issued and renewed forever",
                      16, AMBER_LIGHT, weight="bold"))
    parts += card(40, 90, 260, 95, PURPLE, "Gateway listener",
                  ("certificateRefs: example-com-tls", "+ cert-manager annotation"))
    parts += card(40, 340, 260, 80, BLUE, "ClusterIssuer", ("letsencrypt-prod",))
    parts.append(text(170, 440, "platform policy: who issues", 11, MUTED, italic=True))
    cx, cy = 450, 260
    parts.append(f'<circle cx="{cx}" cy="{cy}" r="78" fill="url(#glow)"/>')
    parts.append(f'<circle cx="{cx}" cy="{cy}" r="36" fill="url(#vball)"/>')
    parts.append(text(cx, cy - 52, "cert-manager", 14, AMBER_LIGHT, weight="bold"))
    parts.append(text(cx, cy + 62, "reconcile loop", 11, MUTED, italic=True))
    parts.append(arrow(300, 150, 415, 228, PURPLE, "7 5"))
    parts.append(text(345, 170, "watched by", 11, PURPLE, "start"))
    parts.append(arrow(300, 380, 415, 292, BLUE, "7 5"))
    parts.append(text(345, 365, "how to issue", 11, BLUE, "start"))
    parts += card(610, 90, 250, 95, TEAL, "Let's Encrypt (ACME)", ("prove you control the name,", "receive a certificate"),
                  mono=False)
    parts.append(f'<line x1="487" y1="240" x2="605" y2="150" stroke="{TEAL}" stroke-width="3" marker-start="url(#arrow)" '
                 f'marker-end="url(#arrow)"/>')
    parts += card(610, 330, 250, 95, GREEN, "Secret: example-com-tls", ("kubernetes.io/tls",))
    parts.append(text(735, 408, "filled, then refilled each renewal", 11, MUTED, italic=True))
    parts.append(arrow(487, 282, 605, 360, GREEN))
    parts.append(text(560, 305, "writes", 11, GREEN, "start"))
    parts.append(f'<path d="M735,428 C735,480 170,485 170,195" fill="none" stroke="{GREEN}" stroke-width="2.5" '
                 f'stroke-dasharray="7 5" marker-end="url(#arrow)"/>')
    parts.append(text(450, 474, "the listener serves whatever is in the Secret: renewals need no one", 11, GREEN, italic=True))
    return svg(w, h, "\n".join(parts),
               "A Gateway listener references the Secret example-com-tls and carries the cert-manager annotation. "
               "cert-manager watches it, reads how to issue from the ClusterIssuer letsencrypt-prod, which is "
               "platform policy, and proves control of the name to Let's Encrypt over ACME to receive a certificate. "
               "It writes the certificate into the kubernetes.io/tls Secret, and refills it at every renewal. The "
               "listener serves whatever is in the Secret, so renewals need no one.")


# external_dns.md ----------------------------------------------------------------------------------------------------
def dns_records():
    w, h = 900, 460
    parts = [common_defs(), panel(15, 15, w - 30, h - 30)]
    parts.append(text(w / 2, 48, "Two facts from the cluster become two records in your DNS zone",
                      16, AMBER_LIGHT, weight="bold"))
    parts += card(40, 95, 260, 85, GREEN, "HTTPRoute: pay", ("hostnames:", "pay.example.com"))
    parts += card(40, 260, 260, 85, PURPLE, "Gateway: web-gateway", ("status.addresses:", "203.0.113.42"))
    parts.append(text(170, 200, "the name", 12, GREEN, weight="bold"))
    parts.append(text(170, 365, "the address", 12, PURPLE, weight="bold"))
    cx, cy = 430, 220
    parts.append(arrow(300, 140, 395, 205, GREEN))
    parts.append(arrow(300, 300, 395, 238, PURPLE))
    parts.append(f'<circle cx="{cx}" cy="{cy}" r="70" fill="url(#glow)"/>')
    parts.append(f'<circle cx="{cx}" cy="{cy}" r="32" fill="url(#vball)"/>')
    parts.append(text(cx, cy - 46, "external-dns", 14, AMBER_LIGHT, weight="bold"))
    parts.append(text(cx, cy + 56, "reconcile loop", 11, MUTED, italic=True))
    parts.append(arrow(465, 220, 510, 220))
    parts.append(f'<rect x="520" y="110" width="350" height="230" rx="12" fill="#1a202c" stroke="{TEAL}" stroke-width="2"/>')
    parts.append(text(702, 135, "Your DNS zone", 14, TEAL, weight="bold"))
    rows = (("pay.example.com", "A", "203.0.113.42", TEXT), ("pay.example.com", "TXT", "owner=prod-cluster", AMBER_LIGHT),
            ("mail.example.com", "MX", "(not ours)", MUTED))
    for i, (n, t, v, col) in enumerate(rows):
        y = 172 + i * 46
        parts.append(f'<rect x="533" y="{y - 20}" width="324" height="34" rx="6" fill="#2d3748" fill-opacity="0.6"/>')
        parts.append(code(543, y, n, col, 11, "start"))
        parts.append(code(680, y, t, col, 11, "start"))
        parts.append(code(718, y, v, col, 11, "start"))
    parts.append(text(702, 322, "no TXT record of ours: never touched", 11, MUTED, italic=True))
    parts.append(text(w / 2, 410, "The TXT record is how external-dns knows which records it owns, so it never deletes "
                      "one it didn't create.", 12, TEXT))
    parts.append(code(w / 2, 432, "--txt-owner-id=prod-cluster", AMBER_LIGHT, 11))
    return svg(w, h, "\n".join(parts),
               "external-dns takes two facts from the cluster: the name pay.example.com from the HTTPRoute pay, and "
               "the address 203.0.113.42 from the Gateway web-gateway's status. It writes them into your DNS zone as "
               "an A record, plus a TXT record marking the owner as prod-cluster. A record it did not create, such "
               "as mail.example.com's MX record, has no TXT record of ours and is never touched. The TXT record is "
               "how external-dns knows which records it owns: --txt-owner-id=prod-cluster.")


FIGURES = {
    "efficiency_container_runtime": {"runtime_stack.svg": runtime_stack},
    "efficiency_scheduler": {"funnel.svg": funnel},
    "efficiency_gateway_api": {"ownership.svg": ownership},
    "efficiency_cert_manager": {"renewal_loop.svg": renewal_loop},
    "efficiency_external_dns": {"dns_records.svg": dns_records},
}

if __name__ == "__main__":
    for folder, figs in FIGURES.items():
        render_all(figs, IMG / folder)
