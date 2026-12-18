#!/usr/bin/env python3
"""Figures for the Essentials networking and workload articles.

Every claim is taken from the article the figure sits in:

- loadbalancer_services.md: an external load balancer holds the external IP
  (cloud-provisioned, or MetalLB on bare metal), forwards to a NodePort on any
  node, and kube-proxy's ClusterIP rules pick a Pod, possibly on another node.
- ingress.md: Ingress objects are data (host/path rules to Services); the
  controller is the machinery, reached through its own LoadBalancer Service.
  The inherited controller is often ingress-nginx, retired in March 2026; the
  article plans the migration to Gateway API.
- deployments.md: the controller loop (desired vs current, act, repeat), with
  desired state arriving as an OCI artifact applied by a GitOps controller.
  replicasets.md: the old ReplicaSet is scaled to 0 and kept for rollback.
- replicasets.md: a ReplicaSet with desired 3 replaces a crashed Pod.
- jobs_cronjobs.md: a Deployment restarts a Pod that exits; a Job runs to
  completion, retrying a failed Pod up to backoffLimit (4 in the example).
- resource_requests_limits.md: requests are what the scheduler books; limits
  are what the kernel enforces (CPU throttled, memory OOMKilled). CFS figure:
  a 500m limit is 50 ms of CPU per 100 ms period; 4 threads burn it in 12.5 ms
  of wall-clock time, then are throttled for the remaining 87.5 ms.
- probes.md: Kubernetes documentation, "Liveness, Readiness and Startup
  Probes": while a startup probe is configured and not yet passed, liveness and
  readiness checks are held off; after that, liveness and readiness run
  independently (liveness failure restarts the container; readiness failure
  removes the Pod from Service endpoints).
- pod_failure_states.md: what each STATUS means and the command to run next.

Usage:
    python3 illustrations/essentials_workloads.py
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


def pod(px, py, color=GREEN, w=80, cube=AMBER):
    out = box3d(px - w / 2, py, w, 28, 30, shade(color, -0.4))
    out += box3d(px - 11, py - 14, 22, 12, 20, cube, shadow=False)
    return out


def block(cx, cy, w, title, color, sub="", h=36):
    out = box3d(cx - w / 2, cy + 18, w, 30, h, shade(color, -0.45))
    out.append(text(cx + 10, cy - h + 26, title, 13, TEXT, weight="bold"))
    if sub:
        out.append(text(cx + 10, cy + 42, sub, 11, MUTED, italic=True))
    return out


def box(x, y, w, h, color, fill_op=0.0):
    return (f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="12" fill="{color if fill_op else "#1a202c"}" '
            f'fill-opacity="{fill_op or 0.85}" stroke="{color}" stroke-width="2"/>')


# loadbalancer_services.md -------------------------------------------------------------------------------------------
def packet_path():
    w, h = 900, 480
    parts = [common_defs(), panel(15, 15, w - 30, h - 30)]
    parts.append(text(w / 2, 48, "A LoadBalancer Service is a NodePort Service with an external IP in front",
                      16, AMBER_LIGHT, weight="bold"))
    parts.append(f'<circle cx="80" cy="240" r="22" fill="url(#eball)"/>')
    parts.append(text(80, 285, "client on", 12, TEXT, weight="bold"))
    parts.append(text(80, 301, "the internet", 12, TEXT, weight="bold"))
    parts.append(arrow(105, 240, 170, 240))
    parts += block(240, 230, 120, "Load balancer", PURPLE, h=44)
    parts.append(code(250, 160, "203.0.113.10", PURPLE, 12))
    parts.append(text(250, 300, "the external IP lives here:", 11, MUTED, italic=True))
    parts.append(text(250, 316, "a cloud LB, or MetalLB", 11, MUTED, italic=True))
    parts.append(text(250, 332, "on bare metal", 11, MUTED, italic=True))
    for k, ny in enumerate((140, 330)):
        parts.append(arrow(320, 235, 410, ny + 20, PURPLE))
        parts.append(box(420, ny - 40, 410, 120, "#a0aec0", 0.08))
        parts.append(text(440, ny - 18, f"Node {k + 1}", 12, TEXT, "start", weight="bold"))
        parts.append(code(440, ny + 4, "NodePort 31672", BLUE, 11, "start"))
        parts.append(f'<rect x="560" y="{ny - 30}" width="110" height="100" rx="8" fill="{TEAL}" fill-opacity="0.12" '
                     f'stroke="{TEAL}" stroke-dasharray="5 4"/>')
        parts.append(text(615, ny - 12, "kube-proxy", 11, TEAL, weight="bold"))
        parts.append(text(615, ny + 4, "ClusterIP rules", 10, MUTED, italic=True))
        parts.append(arrow(520, ny + 20, 555, ny + 20, BLUE, wdt=2.5))
    parts += pod(755, 172, w=70)
    parts += pod(755, 362, w=70)
    parts.append(arrow(672, 160, 712, 160, TEAL, wdt=2.5))
    parts.append(arrow(672, 350, 712, 350, TEAL, wdt=2.5))
    parts.append(f'<path d="M672,172 C700,230 705,290 718,325" fill="none" stroke="{TEAL}" stroke-width="2.5" '
                 f'stroke-dasharray="6 5" marker-end="url(#arrow)"/>')
    parts.append(text(708, 250, "may pick a Pod", 10, TEAL, "start", italic=True))
    parts.append(text(708, 263, "on another node", 10, TEAL, "start", italic=True))
    parts.append(text(w / 2, 470 - 20, "Each layer is built on the one below: LoadBalancer → NodePort → ClusterIP",
                      12, MUTED, italic=True))
    return svg(w, h, "\n".join(parts),
               "A client on the internet sends traffic to the external IP 203.0.113.10, which lives on a load "
               "balancer outside the Pods: a cloud load balancer, or MetalLB on bare metal. The load balancer "
               "forwards to NodePort 31672 on any node. On each node, kube-proxy's ClusterIP rules pick a Pod, "
               "which may be on another node. Each layer is built on the one below: LoadBalancer, then NodePort, "
               "then ClusterIP.")


# ingress.md ---------------------------------------------------------------------------------------------------------
def data_and_machinery():
    w, h = 900, 470
    parts = [common_defs(), panel(15, 15, w - 30, h - 30)]
    parts.append(text(w / 2, 48, "Ingress objects are data; the controller is the machinery that reads them",
                      16, AMBER_LIGHT, weight="bold"))
    # stack of ingress objects
    for i in range(5):
        x, y = 60 + i * 8, 110 + i * 10
        parts.append(f'<rect x="{x}" y="{y}" width="200" height="120" rx="6" fill="#2d3748" stroke="{BLUE}" '
                     f'stroke-opacity="{0.4 + i * 0.12}"/>')
    parts.append(code(170, 180, "kind: Ingress", BLUE, 12))
    parts.append(code(170, 200, "host: shop.example.com", TEXT, 11))
    parts.append(code(170, 218, "→ shop-svc", TEXT, 11))
    parts.append(text(170, 300, "Ingress objects: rules only", 13, TEXT, weight="bold"))
    parts.append(text(170, 317, "(the 40 you inherited)", 11, MUTED, italic=True))
    parts.append(arrow(275, 180, 375, 230, BLUE, "7 5"))
    parts.append(text(318, 190, "read by", 11, BLUE, weight="bold"))
    # controller
    parts.append(f'<circle cx="440" cy="245" r="72" fill="url(#glow)"/>')
    parts.append(f'<circle cx="440" cy="245" r="34" fill="url(#vball)"/>')
    parts.append(text(440, 175, "Ingress controller", 14, AMBER_LIGHT, weight="bold"))
    parts.append(text(440, 193, "programs itself from the rules", 11, MUTED, italic=True))
    parts.append(text(170, 350, "often read by ingress-nginx:", 11, RED, italic=True))
    parts.append(text(170, 366, "retired March 2026,", 11, RED, weight="bold"))
    parts.append(text(170, 382, "plan the move to Gateway API", 11, RED, weight="bold"))
    # its own LB service, traffic in
    parts += block(440, 400, 150, "its LoadBalancer Service", PURPLE, h=30)
    parts.append(arrow(440, 382, 440, 292, PURPLE))
    parts.append(arrow(260, 418, 360, 418))
    parts.append(text(200, 422, "traffic", 12, AMBER, weight="bold"))
    # routes
    for y, host, svc in ((165, "shop.example.com", "shop-svc"), (325, "api.example.com", "api-svc")):
        parts.append(arrow(478, 245, 610, y))
        parts.append(code(560, y + (-14 if y < 245 else 22), host, AMBER_LIGHT, 11))
        parts += block(720, y, 160, f"Service: {svc}", PURPLE, h=30)
    return svg(w, h, "\n".join(parts),
               "On the left, a stack of Ingress objects, the 40 you inherited, each holding only rules such as host "
               "shop.example.com to shop-svc. The Ingress controller reads them and programs itself from the rules. "
               "Traffic reaches the controller through its own LoadBalancer Service, and the controller routes "
               "shop.example.com to the shop-svc Service and api.example.com to api-svc. In inherited clusters the "
               "controller is often ingress-nginx, retired in March 2026: plan the move to Gateway API.")


# deployments.md (1): the controller loop ----------------------------------------------------------------------------
def controller_loop():
    w, h = 900, 480
    parts = [common_defs(), panel(15, 15, w - 30, h - 30)]
    parts.append(text(w / 2, 48, "The controller loop: compare, act, repeat, forever", 16, AMBER_LIGHT, weight="bold"))
    cx, cy, r = 560, 265, 140
    parts.append(f'<circle cx="{cx}" cy="{cy}" r="{r}" fill="none" stroke="{AMBER}" stroke-opacity="0.25" stroke-width="18"/>')
    parts.append(f'<circle cx="{cx}" cy="{cy}" r="{r}" fill="none" stroke="{AMBER}" stroke-width="4" '
                 f'stroke-dasharray="14 10"/>')
    stations = ((cx, cy - r, "Observe", "current: 2 Pods running", BLUE),
                (cx + r, cy, "Compare", "desired 3 ≠ current 2", YELLOW),
                (cx, cy + r, "Act", "create 1 Pod", GREEN),
                (cx - r, cy, "Watch again", "no human involved", TEAL))
    for x, y, t, sub, col in stations:
        parts.append(f'<circle cx="{x}" cy="{y}" r="22" fill="{shade(col, -0.35)}" stroke="{col}" stroke-width="3"/>')
        dx = 0 if x == cx else (34 if x > cx else -34)
        anchor = "middle" if dx == 0 else ("start" if dx > 0 else "end")
        dy = -50 if y < cy else (46 if y > cy else -4)
        parts.append(text(x + dx, y + dy, t, 13, col, anchor, weight="bold"))
        parts.append(text(x + dx, y + dy + 17, sub, 11, MUTED, anchor, italic=True))
    parts.append(text(cx, cy - 4, "Deployment", 14, TEXT, weight="bold"))
    parts.append(text(cx, cy + 14, "controller", 14, TEXT, weight="bold"))
    # desired state source
    parts.append(f'<rect x="40" y="95" width="230" height="140" rx="12" fill="#1a202c" stroke="{PURPLE}" stroke-width="2"/>')
    parts.append(text(155, 120, "Desired state", 13, PURPLE, weight="bold"))
    parts.append(code(155, 145, "replicas: 3", TEXT, 13))
    parts.append(text(155, 175, "authored in Git, published as", 11, MUTED, italic=True))
    parts.append(text(155, 191, "an OCI artifact, applied by", 11, MUTED, italic=True))
    parts.append(text(155, 207, "a GitOps controller (Flux)", 11, MUTED, italic=True))
    parts.append(arrow(272, 170, 560 - 150, 215, PURPLE))
    parts.append(text(155, 300, "A node dies and takes a Pod", 12, TEXT, weight="bold"))
    parts.append(text(155, 318, "with it: the next Observe sees 2,", 11, MUTED, italic=True))
    parts.append(text(155, 334, "and the loop puts the third back", 11, MUTED, italic=True))
    return svg(w, h, "\n".join(parts),
               "A loop run by the Deployment controller. Observe: 2 Pods are running. Compare: desired 3 is not "
               "current 2. Act: create 1 Pod. Watch again, with no human involved, and repeat forever. Desired "
               "state, replicas: 3, is authored in Git, published as an OCI artifact and applied by a GitOps "
               "controller such as Flux. When a node dies and takes a Pod with it, the next observation sees 2 and "
               "the loop puts the third back.")


# deployments.md (2): versions ---------------------------------------------------------------------------------------
def versions():
    w, h = 900, 450
    parts = [common_defs(), panel(15, 15, w - 30, h - 30)]
    parts.append(text(w / 2, 48, "The Deployment manages versions; each ReplicaSet manages one version's Pods",
                      16, AMBER_LIGHT, weight="bold"))
    parts += block(450, 120, 200, "Deployment", BLUE, h=40)
    parts.append(code(460, 175, "image: web:1.2", BLUE, 12))
    for x, ver, n, col, note in ((220, "1.1", 0, "#718096", "scaled to 0, kept so a rollback needs no rebuild"),
                                 (680, "1.2", 3, GREEN, "the current version: 3 Pods")):
        parts.append(arrow(450, 190, x, 245, BLUE, "7 5"))
        parts += block(x, 265, 190, f"ReplicaSet · web:{ver}", col, h=34)
        parts.append(text(x + 10, 314, note, 11, MUTED, italic=True))
        for k in range(n):
            px = x + (k - 1) * 95
            parts.append(arrow(x, 322, px, 348, col, "6 5", 2.5))
            parts += pod(px, 400, GREEN, w=74)
        if n == 0:
            for k in range(3):
                parts.append(f'<rect x="{x - 130 + k * 92}" y="365" width="74" height="34" rx="4" fill="none" '
                             f'stroke="#718096" stroke-dasharray="5 4"/>')
    return svg(w, h, "\n".join(parts),
               "A Deployment with image web:1.2 manages two ReplicaSets. The ReplicaSet for web:1.1 is scaled to 0 "
               "and kept so a rollback needs no rebuild; its three Pod slots are empty. The ReplicaSet for web:1.2 is the "
               "current version and runs 3 Pods.")


# replicasets.md -----------------------------------------------------------------------------------------------------
def self_healing():
    w, h = 900, 400
    parts = [common_defs(), panel(15, 15, w - 30, h - 30)]
    parts.append(text(w / 2, 48, "A ReplicaSet has one job: make the count match", 16, AMBER_LIGHT, weight="bold"))
    frames = (("1 · Steady", "desired 3 · current 3", (GREEN, GREEN, GREEN), GREEN),
              ("2 · A Pod crashes", "desired 3 · current 2", (GREEN, None, GREEN), RED),
              ("3 · Replaced", "desired 3 · current 3", (GREEN, BLUE, GREEN), GREEN))
    for i, (t, count, pods_, col) in enumerate(frames):
        x0 = 40 + i * 285
        parts.append(box(x0, 80, 255, 230, col, 0.06))
        parts.append(text(x0 + 127, 108, t, 14, TEXT, weight="bold"))
        parts.append(code(x0 + 127, 132, count, col, 12))
        for k, c in enumerate(pods_):
            px = x0 + 50 + k * 78
            if c is None:
                parts.append(f'<rect x="{px - 30}" y="230" width="60" height="30" rx="4" fill="none" stroke="{RED}" '
                             f'stroke-dasharray="5 4"/>')
                parts.append(text(px, 285, "gone", 11, RED, weight="bold"))
            else:
                parts += pod(px, 260, c, w=60)
                if i == 2 and k == 1:
                    parts.append(text(px, 290, "new", 11, BLUE, weight="bold"))
        if i < 2:
            parts.append(arrow(x0 + 258, 215, x0 + 282, 215, MUTED, wdt=2.5))
    parts.append(text(w / 2, 345, "No one runs a command: the ReplicaSet controller notices the gap and creates a Pod.",
                      12, MUTED, italic=True))
    return svg(w, h, "\n".join(parts),
               "Three frames. Steady: desired 3, current 3. A Pod crashes: desired 3, current 2, one slot is gone. "
               "Replaced: the ReplicaSet controller notices the gap and creates a new Pod, so current is 3 again. "
               "No one runs a command.")


# jobs_cronjobs.md -----------------------------------------------------------------------------------------------------
def lifecycles():
    w, h = 900, 440
    parts = [common_defs(), panel(15, 15, w - 30, h - 30)]
    parts.append(text(w / 2, 48, "A Deployment keeps a process running; a Job runs one to completion",
                      16, AMBER_LIGHT, weight="bold"))

    def stage(x, y, t, col):
        return [box(x - 70, y - 24, 140, 48, col), text(x, y + 5, t, 13, col, weight="bold")]

    parts.append(text(60, 130, "Deployment", 15, BLUE, "start", weight="bold"))
    parts += stage(330, 125, "Pod running", GREEN)
    parts += stage(560, 125, "Pod exits", YELLOW)
    parts.append(arrow(402, 125, 486, 125, MUTED))
    parts.append(f'<path d="M560,151 C560,215 330,215 330,155" fill="none" stroke="{BLUE}" stroke-width="3" '
                 f'marker-end="url(#arrow)"/>')
    parts.append(text(445, 225, "restarted, every time: it should never stop", 11, BLUE, italic=True))

    parts.append(text(60, 300, "Job", 15, PURPLE, "start", weight="bold"))
    parts += stage(330, 295, "Pod running", GREEN)
    parts += stage(560, 295, "Succeeds", GREEN)
    parts += stage(780, 295, "Complete", PURPLE)
    parts.append(arrow(402, 295, 486, 295, MUTED))
    parts.append(arrow(632, 295, 706, 295, MUTED))
    parts.append(f'<path d="M360,321 C380,385 290,390 300,325" fill="none" stroke="{RED}" stroke-width="2.5" '
                 f'stroke-dasharray="6 5" marker-end="url(#arrow)"/>')
    parts.append(text(390, 372, "fails: a new Pod is tried, up to backoffLimit (4 here)", 11, RED, "start", italic=True))
    parts.append(text(780, 345, "the Pod stays, so you", 11, MUTED, italic=True))
    parts.append(text(780, 360, "can read its logs", 11, MUTED, italic=True))
    return svg(w, h, "\n".join(parts),
               "Two lifecycles. A Deployment's Pod runs, exits, and is restarted every time, because it should never "
               "stop. A Job's Pod runs and succeeds, and the Job is complete; the finished Pod stays so you can read "
               "its logs. If the Job's Pod fails, it is retried, up to backoffLimit, which is 4 in this example.")


# resource_requests_limits.md (1) ------------------------------------------------------------------------------------
def booking_and_ceiling():
    w, h = 900, 470
    parts = [common_defs()]
    parts.append(panel(15, 15, 430, h - 30))
    parts.append(panel(455, 15, 430, h - 30))
    parts.append(text(230, 48, "requests: what the scheduler books", 15, BLUE, weight="bold"))
    parts.append(text(670, 48, "limits: what the kernel enforces", 15, RED, weight="bold"))
    # scheduler: two node capacity bars
    for i, (name, used) in enumerate((("Node A", (1.0, 1.5, 1.0)), ("Node B", (1.0, 0.5)))):
        x = 90 + i * 170
        parts.append(f'<rect x="{x}" y="100" width="90" height="240" rx="6" fill="#1a202c" stroke="#a0aec0"/>')
        y = 340
        for k, u in enumerate(used):
            hh = u / 4 * 240
            parts.append(f'<rect x="{x + 4}" y="{y - hh}" width="82" height="{hh - 2}" rx="3" '
                         f'fill="{shade(BLUE, -0.2 - 0.12 * k)}"/>')
            parts.append(code(x + 45, y - hh / 2 + 4, f"{u:g}", TEXT, 11))
            y -= hh
        parts.append(text(x + 45, 360, name, 12, TEXT, weight="bold"))
        parts.append(text(x + 45, 376, "4 CPU", 11, MUTED, italic=True))
    parts.append(f'<rect x="270" y="155" width="82" height="{1.5 / 4 * 240 - 2}" rx="3" fill="none" stroke="{GREEN}" '
                 f'stroke-width="2.5" stroke-dasharray="5 4"/>')
    parts.append(code(311, 186, "new: 1.5", GREEN, 11))
    parts.append(text(230, 410, "A new Pod requesting 1.5 CPU fits on Node B only.", 11, MUTED, italic=True))
    parts.append(text(230, 426, "Booked, not measured: actual use doesn't matter here.", 11, MUTED, italic=True))
    # kernel: two outcomes
    parts.append(f'<rect x="490" y="95" width="360" height="135" rx="12" fill="#1a202c" stroke="{YELLOW}" stroke-width="2"/>')
    parts.append(text(670, 122, "CPU over its limit", 14, YELLOW, weight="bold"))
    parts.append(text(670, 147, "throttled: slowed down, not killed", 12, TEXT))
    parts.append(text(670, 167, "no error, no restart, no status change:", 11, MUTED, italic=True))
    parts.append(text(670, 183, "just slower requests", 11, MUTED, italic=True))
    parts.append(code(670, 210, "cpu throttled", YELLOW, 11))
    parts.append(f'<rect x="490" y="250" width="360" height="135" rx="12" fill="#1a202c" stroke="{RED}" stroke-width="2"/>')
    parts.append(text(670, 277, "Memory over its limit", 14, RED, weight="bold"))
    parts.append(text(670, 302, "OOMKilled: the process dies", 12, TEXT))
    parts.append(text(670, 322, "the container restarts; repeat it and", 11, MUTED, italic=True))
    parts.append(text(670, 338, "you get CrashLoopBackOff", 11, MUTED, italic=True))
    parts.append(code(670, 365, "Last State: OOMKilled", RED, 11))
    parts.append(text(670, 420, "CPU can be slowed; memory can't be taken back.", 11, MUTED, italic=True))
    return svg(w, h, "\n".join(parts),
               "Two panels. Requests are what the scheduler books: Node A has 3.5 of its 4 CPU booked and Node B has "
               "1.5, so a new Pod requesting 1.5 CPU fits on Node B only; bookings count, not actual use. Limits are "
               "what the kernel enforces: a container over its CPU limit is throttled, slowed down with no error, "
               "restart or status change; a container over its memory limit is OOMKilled and restarts, and "
               "repeated kills become CrashLoopBackOff. CPU can be slowed; memory can't be taken back.")


# resource_requests_limits.md (2): CFS quota --------------------------------------------------------------------------
def cfs_quota():
    w, h = 900, 470
    parts = [common_defs(), panel(15, 15, w - 30, h - 30)]
    parts.append(text(w / 2, 48, "A 500m limit is 50 ms of CPU per 100 ms window, however many threads spend it",
                      16, AMBER_LIGHT, weight="bold"))
    x0, x1 = 120, 840
    per = (x1 - x0) / 3
    ms = per / 100
    for p in range(3):
        px = x0 + p * per
        parts.append(f'<rect x="{px}" y="90" width="{per}" height="230" fill="{"#2d3748" if p % 2 else "#232b3a"}" '
                     f'fill-opacity="0.6"/>')
        parts.append(text(px + per / 2, 110, f"period {p + 1}: 100 ms", 12, MUTED))
        # 4 threads burn 12.5 ms each in parallel = 50 ms of quota
        for t in range(4):
            y = 130 + t * 38
            parts.append(f'<rect x="{px + 2}" y="{y}" width="{12.5 * ms}" height="26" rx="3" fill="{GREEN}"/>')
            parts.append(f'<rect x="{px + 2 + 12.5 * ms}" y="{y}" width="{87.5 * ms - 4}" height="26" rx="3" '
                         f'fill="{RED}" fill-opacity="0.22" stroke="{RED}" stroke-opacity="0.5" stroke-dasharray="4 4"/>')
        parts.append(text(px + 12.5 * ms + 87.5 * ms / 2, 210, "throttled", 13, RED, weight="bold"))
        parts.append(text(px + 12.5 * ms + 87.5 * ms / 2, 228, "87.5 ms", 11, RED))
    for t in range(4):
        parts.append(text(x0 - 10, 148 + t * 38, f"thread {t + 1}", 11, TEXT, "end"))
    parts.append(text(x0 + 12.5 * ms / 2 + 40, 300, "4 × 12.5 ms = the whole 50 ms quota", 11, GREEN, "start", weight="bold"))
    parts.append(arrow(x0 + 40, 296, x0 + 14, 280, GREEN, wdt=2))
    # averaged graph
    parts.append(text(x0 - 10, 368, "1-minute", 11, MUTED, "end"))
    parts.append(text(x0 - 10, 382, "average", 11, MUTED, "end"))
    parts.append(f'<rect x="{x0}" y="345" width="{x1 - x0}" height="55" rx="6" fill="#1a202c" stroke="#4a5568"/>')
    parts.append(f'<line x1="{x0}" y1="353" x2="{x1}" y2="353" stroke="{RED}" stroke-dasharray="6 4"/>')
    parts.append(text(x1 - 6, 368, "limit", 10, RED, "end"))
    parts.append(f'<line x1="{x0}" y1="378" x2="{x1}" y2="378" stroke="{BLUE}" stroke-width="3"/>')
    parts.append(text(x0 + 10, 394, "the dashboard: a calm line well under the limit", 11, BLUE, "start", italic=True))
    parts.append(text(w / 2, 432, "Every request that lands in a red gap waits up to 87.5 ms, and the average never shows it.",
                      12, TEXT, weight="bold"))
    return svg(w, h, "\n".join(parts),
               "Three 100-millisecond periods for a container with a 500m CPU limit, which allows 50 milliseconds of "
               "CPU per period. Four threads run at once and each uses 12.5 milliseconds, spending the whole 50 "
               "millisecond quota in the first 12.5 milliseconds of wall-clock time; all four are then throttled "
               "for the remaining 87.5 milliseconds of every period. Below, the 1-minute average on a dashboard is a "
               "calm line well under the limit. Every request that lands in a throttled gap waits up to 87.5 "
               "milliseconds, and the average never shows it.")


# probes.md ------------------------------------------------------------------------------------------------------------
def probes_timeline():
    w, h = 900, 460
    parts = [common_defs(), panel(15, 15, w - 30, h - 30)]
    parts.append(text(w / 2, 48, "Startup gates the others; then liveness and readiness run side by side",
                      16, AMBER_LIGHT, weight="bold"))
    parts.append(arrow(60, 400, 860, 400, MUTED, wdt=2))
    parts.append(text(860, 420, "time", 11, MUTED, "end", italic=True))
    parts.append(f'<rect x="60" y="90" width="230" height="290" rx="12" fill="{PURPLE}" fill-opacity="0.1" '
                 f'stroke="{PURPLE}" stroke-width="2"/>')
    parts.append(text(175, 118, "Startup probe", 14, PURPLE, weight="bold"))
    parts.append(text(175, 138, "slow boot? give it time", 11, MUTED, italic=True))
    for i in range(4):
        parts.append(f'<circle cx="{100 + i * 50}" cy="200" r="9" fill="{PURPLE if i == 3 else "#4a5568"}" '
                     f'stroke="{PURPLE}"/>')
    parts.append(text(175, 235, "checks until it passes once", 11, TEXT))
    parts.append(text(175, 270, "liveness and readiness", 11, MUTED, italic=True))
    parts.append(text(175, 286, "are held off meanwhile", 11, MUTED, italic=True))
    parts.append(text(175, 340, "fails for too long:", 11, RED, weight="bold"))
    parts.append(text(175, 356, "container restarted", 11, RED))
    for y, name, col, ok, bad, dots in ((150, "Liveness probe", BLUE, "alive: leave it", "fails: restart the container",
                                         "ggggrr"),
                                        (300, "Readiness probe", GREEN, "ready: in the Service", "fails: out of the Service",
                                         "ggrrgg")):
        parts.append(f'<rect x="310" y="{y - 55}" width="550" height="110" rx="12" fill="{col}" fill-opacity="0.08" '
                     f'stroke="{col}" stroke-width="2"/>')
        parts.append(text(330, y - 30, name, 14, col, "start", weight="bold"))
        for i, d in enumerate(dots):
            parts.append(f'<circle cx="{345 + i * 55}" cy="{y}" r="9" fill="{GREEN if d == "g" else RED}"/>')
        parts.append(text(330, y + 38, ok, 11, MUTED, "start", italic=True))
        parts.append(text(845, y + 38, bad, 11, RED, "end", weight="bold"))
    parts.append(f'<path d="M290,235 L310,150 M290,235 L310,300" fill="none" stroke="{PURPLE}" stroke-width="2.5"/>')
    parts.append(text(600, 380, "independent: a Pod can be alive and not ready", 12, TEXT, weight="bold"))
    return svg(w, h, "\n".join(parts),
               "A timeline. First the startup probe checks until it passes once, giving a slow-booting app time; "
               "liveness and readiness are held off meanwhile, and if startup fails for too long the container is "
               "restarted. After it passes, two probes run side by side and independently. Liveness: when it fails, "
               "the container is restarted. Readiness: when it fails, the Pod is taken out of the Service until it "
               "passes again. A Pod can be alive and not ready.")


# pod_failure_states.md -----------------------------------------------------------------------------------------------
def status_triage():
    w, h = 900, 500
    parts = [common_defs(), panel(15, 15, w - 30, h - 30)]
    parts.append(text(w / 2, 48, "Read the STATUS column; each one points to a different place to look",
                      16, AMBER_LIGHT, weight="bold"))
    parts.append(f'<rect x="300" y="72" width="300" height="44" rx="10" fill="#1a202c" stroke="{GREEN}" stroke-width="2"/>')
    parts.append(code(450, 100, "kubectl get pods", GREEN, 14))
    cols = (("CrashLoopBackOff", RED, "kubectl logs --previous", ("started, then crashed:", "read the last output")),
            ("Pending", YELLOW, "kubectl describe pod", ("the scheduler rejected", "every node: read Events")),
            ("ImagePullBackOff", PURPLE, "kubectl describe pod", ("registry or image", "problem: name, tag, auth")),
            ("Running, unresponsive", BLUE, "kubectl logs / exec", ("an app problem,", "not a Kubernetes one")))
    for i, (st, col, cmd, why) in enumerate(cols):
        x = 125 + i * 217
        parts.append(f'<path d="M450,118 C450,150 {x},140 {x},170" fill="none" stroke="{col}" stroke-width="2.5" '
                     f'marker-end="url(#arrow)"/>')
        parts.append(f'<rect x="{x - 100}" y="178" width="200" height="40" rx="20" fill="{shade(col, -0.55)}" '
                     f'stroke="{col}" stroke-width="2"/>')
        parts.append(code(x, 203, st, TEXT if len(st) < 18 else TEXT, 11 if len(st) > 16 else 12))
        parts.append(arrow(x, 222, x, 252, col, wdt=2.5))
        parts.append(f'<rect x="{x - 100}" y="258" width="200" height="36" rx="8" fill="#1a202c" stroke="{col}"/>')
        parts.append(code(x, 281, cmd, col, 11))
        for k, s in enumerate(why):
            parts.append(text(x, 318 + k * 16, s, 11, MUTED, italic=True))
    # OOMKilled branch under CrashLoopBackOff
    parts.append(arrow(125, 350, 125, 380, RED, wdt=2.5))
    parts.append(f'<rect x="25" y="386" width="420" height="62" rx="10" fill="#1a202c" stroke="{RED}" stroke-dasharray="6 4"/>')
    parts.append(code(40, 410, "Last State: OOMKilled ?", RED, 12, "start"))
    parts.append(text(40, 432, "yes: the memory limit killed it · no: the app's own error", 11, MUTED, "start", italic=True))
    return svg(w, h, "\n".join(parts),
               "kubectl get pods, then read the STATUS column. CrashLoopBackOff: the container started, then "
               "crashed; run kubectl logs --previous to read its last output, and check whether its Last State is "
               "OOMKilled: if yes, the memory limit killed it; if not, it is the app's own error. Pending: the "
               "scheduler rejected every node; run kubectl describe pod and read the Events. ImagePullBackOff: a "
               "registry or image problem, such as the name, tag or credentials; run kubectl describe pod. Running "
               "but unresponsive: an application problem, not a Kubernetes one; use kubectl logs or kubectl exec.")


FIGURES = {
    "essentials_loadbalancer_services": {"packet_path.svg": packet_path},
    "essentials_ingress": {"data_and_machinery.svg": data_and_machinery},
    "essentials_deployments": {"controller_loop.svg": controller_loop, "versions.svg": versions},
    "essentials_replicasets": {"self_healing.svg": self_healing},
    "essentials_jobs_cronjobs": {"lifecycles.svg": lifecycles},
    "essentials_resource_requests_limits": {"booking_and_ceiling.svg": booking_and_ceiling, "cfs_quota.svg": cfs_quota},
    "essentials_probes": {"probes_timeline.svg": probes_timeline},
    "essentials_pod_failure_states": {"status_triage.svg": status_triage},
}

if __name__ == "__main__":
    for folder, figs in FIGURES.items():
        render_all(figs, IMG / folder)
