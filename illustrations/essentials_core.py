#!/usr/bin/env python3
"""Lead figures for the Essentials core articles (docs/essentials/*.md).

Every claim is taken from the article the figure sits in:

- architecture.md: control plane (API server, etcd, scheduler, controllers)
  and a node (kubelet, container runtime via CRI, kube-proxy, Pods). Every
  component talks to the API server; only the API server talks to etcd.
- pods.md: containers run in Pods, Pods are scheduled on nodes, nodes make up
  the cluster. Containers in one Pod share its network identity (one IP).
- services.md: hardcoded Pod IPs break when Pods are replaced; a Service gives
  a stable name. The EndpointSlice controller keeps the live list of ready Pod
  IP:port pairs; kube-proxy on every node programs iptables or nftables rules from it; a
  Pod failing readiness stays listed, marked not ready.
- config_and_secrets.md: ConfigMaps and Secrets reach a container as env vars
  (read once at process start, so a change needs a restart) or mounted files
  (the kubelet updates them in place, eventually).
- namespaces.md: namespaced vs cluster-scoped resources (the article's lists).
- labels_selectors.md: the same labels are read by a Service (traffic), a
  ReplicaSet (which Pods count toward its replicas) and kubectl -l (your view).

Usage:
    python3 illustrations/essentials_core.py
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
MONO = "JetBrains Mono, Consolas, monospace"
IMG = HERE.parent / "docs" / "images"


def code(x, y, s, fill=AMBER_LIGHT, size=12, anchor="middle"):
    return text(x, y, s, size, fill, anchor).replace("<text ", f'<text font-family="{MONO}" xml:space="preserve" ', 1)


def arrow(x1, y1, x2, y2, color=AMBER, dash="", wdt=3, both=False):
    d = f' stroke-dasharray="{dash}"' if dash else ""
    s = ' marker-start="url(#arrow)"' if both else ""
    return (f'<line x1="{x1}" y1="{y1}" x2="{x2}" y2="{y2}" stroke="{color}" stroke-width="{wdt}"{d}{s} '
            f'marker-end="url(#arrow)"/>')


def comp(cx, cy, w, title, sub, color):
    """A component block: a lit slab with its name and a one-line job."""
    out = box3d(cx - w / 2, cy + 18, w, 30, 36, shade(color, -0.45))
    out.append(text(cx + 10, cy + 6, title, 13, TEXT, weight="bold"))
    out.append(text(cx + 10, cy + 42, sub, 11, MUTED, italic=True))
    return out


def tag(x, y, s, color=AMBER):
    wpx = 18 + len(s) * 7.4
    return [f'<path d="M{x},{y} L{x + 12},{y - 12} L{x + wpx},{y - 12} L{x + wpx},{y + 12} L{x + 12},{y + 12} Z" '
            f'fill="{shade(color, -0.55)}" stroke="{color}" stroke-width="2"/>',
            f'<circle cx="{x + 10}" cy="{y}" r="3" fill="{color}"/>',
            code(x + 16 + (wpx - 16) / 2, y + 4, s, color, 11)]


def pod(px, py, color=GREEN, w=90, cube=AMBER):
    out = box3d(px - w / 2, py, w, 30, 34, shade(color, -0.4))
    out += box3d(px - 12, py - 16, 24, 14, 22, cube, shadow=False)
    return out


def chips(x, y, items, color, per_row=3, cw=128):
    out = []
    for i, s in enumerate(items):
        cx, cy = x + (i % per_row) * (cw + 8), y + (i // per_row) * 32
        out.append(f'<rect x="{cx}" y="{cy}" width="{cw}" height="26" rx="6" fill="#1a202c" stroke="{color}" '
                   f'stroke-opacity="0.8"/>')
        out.append(text(cx + cw / 2, cy + 17, s, 11, TEXT))
    return out


# architecture.md --------------------------------------------------------------------------------------------------
def cluster():
    w, h = 900, 540
    parts = [common_defs(), panel(15, 15, w - 30, h - 30)]
    parts.append(text(w / 2, 48, "Everything talks to the API server; only the API server talks to etcd",
                      16, AMBER_LIGHT, weight="bold"))
    parts.append(f'<rect x="35" y="70" width="420" height="440" rx="18" fill="{BLUE}" fill-opacity="0.06" '
                 f'stroke="{BLUE}" stroke-opacity="0.6" stroke-width="2"/>')
    parts.append(text(245, 96, "Control plane: decides", 14, BLUE, weight="bold"))
    parts.append(f'<rect x="485" y="70" width="380" height="440" rx="18" fill="{GREEN}" fill-opacity="0.06" '
                 f'stroke="{GREEN}" stroke-opacity="0.6" stroke-width="2"/>')
    parts.append(text(675, 96, "Each node: runs your Pods", 14, GREEN, weight="bold"))

    ax, ay = 245, 290
    for x2, y2 in ((120, 175), (370, 175), (245, 420)):
        parts.append(f'<line x1="{ax}" y1="{ay}" x2="{x2}" y2="{y2}" stroke="{AMBER}" stroke-width="3" '
                     f'stroke-opacity="0.7"/>')
    parts += comp(120, 150, 150, "Scheduler", "picks a node per Pod", BLUE)
    parts += comp(370, 150, 150, "Controllers", "reconcile desired vs actual", BLUE)
    # etcd as a stack of discs
    for i in range(3):
        y = 455 - i * 16
        parts.append(f'<ellipse cx="245" cy="{y}" rx="58" ry="14" fill="{shade(PURPLE, -0.35 - i * 0.05)}" '
                     f'stroke="{PURPLE}" stroke-width="1.5"/>')
    parts.append(text(245, 412, "etcd", 13, TEXT, weight="bold"))
    parts.append(text(245, 488, "the cluster's only database", 11, MUTED, italic=True))
    parts.append(f'<circle cx="{ax}" cy="{ay}" r="62" fill="url(#glow)"/>')
    parts.append(f'<circle cx="{ax}" cy="{ay}" r="30" fill="url(#vball)"/>')
    parts.append(text(ax, ay - 42, "API server", 14, AMBER_LIGHT, weight="bold"))
    parts.append(text(ax + 40, ay + 50, "the front door", 11, MUTED, "start", italic=True))

    # node side
    parts.append(arrow(285, 280, 565, 175, AMBER, both=True))
    parts.append(text(425, 254, "watches for work,", 11, AMBER))
    parts.append(text(425, 269, "reports status", 11, AMBER))
    parts += comp(640, 150, 150, "kubelet", "the node's agent", GREEN)
    parts.append(arrow(640, 200, 640, 240, GREEN))
    parts.append(text(652, 214, "CRI", 11, GREEN, "start", weight="bold"))
    parts += comp(640, 260, 170, "Container runtime", "containerd or CRI-O", GREEN)
    parts.append(arrow(640, 310, 640, 365, GREEN))
    for px in (585, 690):
        parts += pod(px, 420)
    parts.append(text(640, 450, "your Pods", 12, TEXT, weight="bold"))
    parts += comp(800, 150, 100, "kube-proxy", "Service routing", TEAL)
    parts.append(arrow(820, 205, 745, 390, TEAL, "6 5"))
    parts.append(text(675, 492, "every node runs these (some network plugins replace kube-proxy)", 11, MUTED, italic=True))
    return svg(w, h, "\n".join(parts),
               "Two regions. The control plane decides: the scheduler picks a node for each Pod, controllers "
               "reconcile desired against actual state, and etcd is the cluster's only database. All three connect "
               "to the API server, the front door, and only the API server talks to etcd. On each node, the kubelet "
               "watches the API server for work and reports status, calls the container runtime (containerd or "
               "CRI-O) through the CRI to run your Pods, and kube-proxy programs Service routing to those Pods. "
               "Every node runs these components, though some network plugins replace kube-proxy with their own.")


# pods.md ----------------------------------------------------------------------------------------------------------
def nesting():
    w, h = 900, 470
    parts = [common_defs(), panel(15, 15, w - 30, h - 30)]
    parts.append(text(w / 2, 48, "Containers run in Pods, Pods run on nodes, nodes make the cluster",
                      16, AMBER_LIGHT, weight="bold"))
    parts.append(f'<rect x="40" y="75" width="600" height="365" rx="20" fill="#2d3748" fill-opacity="0.3" '
                 f'stroke="#a0aec0" stroke-opacity="0.6" stroke-width="2"/>')
    parts.append(text(70, 102, "Cluster", 14, TEXT, "start", weight="bold"))
    for n, nx in enumerate((70, 360)):
        parts.append(f'<rect x="{nx}" y="125" width="250" height="290" rx="14" fill="#4a5568" fill-opacity="0.25" '
                     f'stroke="#a0aec0" stroke-opacity="0.5" stroke-width="1.5"/>')
        parts.append(text(nx + 125, 150, f"Node {n + 1}", 13, TEXT, weight="bold"))
        parts.append(text(nx + 125, 167, "a server: VM or bare metal", 10, MUTED, italic=True))
        pods_here = ((1,), (1, 2)) if n == 0 else ((1,), (1,))
        for k, cs in enumerate(pods_here):
            py = 190 + k * 110
            parts.append(f'<rect x="{nx + 25}" y="{py}" width="200" height="90" rx="14" fill="{GREEN}" '
                         f'fill-opacity="0.12" stroke="{GREEN}" stroke-width="2"/>')
            parts.append(code(nx + 40, py + 20, f"Pod · 10.42.{n}.{k + 5}", GREEN, 11, "start"))
            for c in range(len(cs)):
                cx = nx + 125 + (c - (len(cs) - 1) / 2) * 60
                parts += box3d(cx - 20, py + 78, 40, 22, 36, AMBER if c == 0 else BLUE, shadow=False)
    callouts = ((660, 130, "Container", "your running app", AMBER),
                (660, 215, "Pod", "the unit Kubernetes schedules;", GREEN),
                (660, 300, "Node", "where the kubelet runs Pods", TEXT),
                (660, 375, "Cluster", "every node, one control plane", TEXT))
    for x, y, t, sub, col in callouts:
        parts.append(text(x, y, t, 14, col, "start", weight="bold"))
        parts.append(text(x, y + 18, sub, 11, MUTED, "start", italic=True))
    parts.append(text(660, 251, "its containers share one IP", 11, MUTED, "start", italic=True))
    parts.append(text(660, 270, "(the blue one is a sidecar)", 11, BLUE, "start", italic=True))
    return svg(w, h, "\n".join(parts),
               "A cluster holds two nodes, each a server, VM or bare metal. Node 1 runs two Pods and Node 2 runs "
               "two. Each Pod has its own IP address, such as 10.42.0.5, and holds its containers: one Pod on Node "
               "1 holds two, the app container and a sidecar, which share the Pod's single IP. The Pod is the unit "
               "Kubernetes schedules; the node is where the kubelet runs Pods; the cluster is every node under one "
               "control plane.")


# services.md (1) -------------------------------------------------------------------------------------------------
def stable_address():
    w, h = 900, 430
    parts = [common_defs()]
    for i, (t, c) in enumerate((("Calling a Pod by IP", RED), ("Calling a Service by name", GREEN))):
        x0 = 15 + i * 440
        parts.append(panel(x0, 15, 430, h - 30))
        parts.append(text(x0 + 215, 50, t, 15, c, weight="bold"))
    # left: hardcoded IP, pod replaced
    parts += pod(110, 250, BLUE)
    parts.append(text(110, 280, "frontend", 12, TEXT, weight="bold"))
    parts.append(arrow(165, 225, 300, 165, RED, "7 5"))
    parts.append(code(230, 175, "10.42.0.5", RED, 12))
    parts.append(f'<g opacity="0.35">{"".join(pod(330, 175))}</g>')
    parts.append(text(330, 120, "old Pod: gone", 11, MUTED, italic=True))
    parts.append(f'<line x1="305" y1="135" x2="355" y2="185" stroke="{RED}" stroke-width="4"/>'
                 f'<line x1="355" y1="135" x2="305" y2="185" stroke="{RED}" stroke-width="4"/>')
    parts += pod(330, 320)
    parts.append(code(330, 350, "new Pod: 10.42.0.17", GREEN, 11))
    parts.append(text(225, 395, "Pods are replaced all the time; their IPs change", 12, RED, italic=True))
    # right: stable service
    parts += pod(530, 250, BLUE)
    parts.append(text(530, 280, "frontend", 12, TEXT, weight="bold"))
    parts.append(arrow(585, 235, 640, 235, GREEN))
    parts += box3d(650, 260, 110, 36, 40, shade(PURPLE, -0.45))
    parts.append(code(710, 188, "backend-svc", PURPLE, 13))
    parts.append(text(710, 290, "stable name and IP", 11, MUTED, italic=True))
    for k, (py, ip) in enumerate(((150, "10.42.0.9"), (250, "10.42.0.12"), (350, "10.42.0.17"))):
        parts.append(arrow(770, 235, 800, py - 20, PURPLE, wdt=2.5))
        parts += pod(830, py, w=60)
        parts.append(code(830, py + 26, ip, MUTED, 10))
    parts.append(text(665, 395, "the name never changes; the Pods behind it can", 12, GREEN, italic=True))
    return svg(w, h, "\n".join(parts),
               "Two panels. Calling a Pod by IP: the frontend calls 10.42.0.5, but that Pod is gone and its "
               "replacement has the new address 10.42.0.17, so the hardcoded call breaks; Pods are replaced all the "
               "time and their IPs change. Calling a Service by name: the frontend calls backend-svc, which has a "
               "stable name and IP and forwards to whichever backend Pods exist now, at 10.42.0.9, 10.42.0.12 and "
               "10.42.0.17.")


# services.md (2) -------------------------------------------------------------------------------------------------
def endpoints():
    w, h = 900, 500
    parts = [common_defs(), panel(15, 15, w - 30, h - 30)]
    parts.append(text(w / 2, 48, "How a Service finds its Pods: a selector, a live list, and kernel rules",
                      16, AMBER_LIGHT, weight="bold"))
    pods_ = ((120, "app=backend", "10.42.0.5", True, True), (290, "app=backend", "10.42.0.9", True, False),
             (460, "app=backend", "10.42.0.12", True, True), (630, "app=frontend", "10.42.1.3", False, True))
    parts += box3d(330, 140, 140, 36, 40, shade(PURPLE, -0.45))
    parts.append(text(408, 92, "Service", 13, TEXT, weight="bold"))
    parts += tag(330, 162, "selector: app=backend", PURPLE)
    for x, lab, ip, match, ready in pods_:
        if match:
            parts.append(f'<line x1="400" y1="178" x2="{x}" y2="262" stroke="{PURPLE}" stroke-width="2" '
                         f'stroke-dasharray="6 5" stroke-opacity="0.8"/>')
    for x, lab, ip, match, ready in pods_:
        col = GREEN if (match and ready) else ("#d69e2e" if match else "#718096")
        parts += pod(x, 310, col)
        parts += tag(x - 60, 340, lab, AMBER if match else MUTED)
        parts.append(code(x, 372, ip, MUTED, 11))
        if match and not ready:
            parts.append(text(x, 392, "readiness failing", 11, "#d69e2e", weight="bold"))
        if not match:
            parts.append(text(x, 392, "no match: ignored", 11, MUTED, italic=True))
    # EndpointSlice
    ex, ey = 650, 95
    parts.append(f'<rect x="{ex}" y="{ey}" width="210" height="125" rx="10" fill="#1a202c" stroke="{TEAL}" stroke-width="2"/>')
    parts.append(text(ex + 105, ey + 22, "EndpointSlice", 13, TEAL, weight="bold"))
    parts.append(text(ex + 105, ey + 38, "every matching Pod, ready or not", 10, MUTED, italic=True))
    for i, s in enumerate(("10.42.0.5:8080", "10.42.0.12:8080")):
        parts.append(code(ex + 105, ey + 62 + i * 20, s, TEXT, 12))
    parts.append(code(ex + 105, ey + 104, "10.42.0.9:8080  not ready", "#d69e2e", 11))
    parts.append(arrow(480, 120, 640, 135, TEAL))
    parts.append(text(560, 92, "kept current by the", 10, TEAL))
    parts.append(text(560, 104, "EndpointSlice controller", 10, TEAL))
    # kube-proxy
    parts.append(f'<rect x="60" y="420" width="780" height="50" rx="10" fill="{TEAL}" fill-opacity="0.12" '
                 f'stroke="{TEAL}" stroke-width="2"/>')
    parts.append(text(w / 2, 441, "kube-proxy on every node reads the list and programs iptables or nftables rules for the ready Pods",
                      12, TEXT, weight="bold"))
    parts.append(text(w / 2, 459, "a packet to the Service's ClusterIP is rewritten to one ready Pod IP", 11, MUTED, italic=True))
    parts.append(f'<path d="M860,220 C890,300 880,400 842,432" fill="none" stroke="{TEAL}" stroke-width="2.5" '
                 f'marker-end="url(#arrow)"/>')
    return svg(w, h, "\n".join(parts),
               "A Service with selector app=backend matches three Pods labeled app=backend and ignores a Pod "
               "labeled app=frontend. The EndpointSlice controller lists every matching Pod in an EndpointSlice: "
               "10.42.0.5 and 10.42.0.12 on port 8080 are ready. The Pod at 10.42.0.9 matches the selector but "
               "is failing its readiness probe, so it stays listed, marked not ready. kube-proxy on every node reads the "
               "list and programs iptables or nftables rules for the ready Pods only, so a packet sent to the Service's ClusterIP is rewritten "
               "to one ready Pod IP.")


# config_and_secrets.md -------------------------------------------------------------------------------------------
def delivery():
    w, h = 900, 470
    parts = [common_defs(), panel(15, 15, w - 30, h - 30)]
    parts.append(text(w / 2, 48, "Two objects, two ways in, and they behave differently when config changes",
                      16, AMBER_LIGHT, weight="bold"))
    for (y, name, sub, col) in ((140, "ConfigMap", "non-sensitive settings", GREEN),
                                (320, "Secret", "sensitive values", PURPLE)):
        parts += box3d(50, y + 30, 150, 36, 44, shade(col, -0.45))
        parts.append(text(134, y - 40, name, 14, TEXT, weight="bold"))
        parts.append(text(134, y + 56, sub, 11, MUTED, italic=True))
        parts.append(f'<path d="M215,{y + 5} C300,{y + 5} 320,180 420,180" fill="none" stroke="{col}" stroke-width="3" '
                     f'marker-end="url(#arrow)"/>')
        parts.append(f'<path d="M215,{y + 15} C300,{y + 15} 320,330 420,330" fill="none" stroke="{col}" stroke-width="3" '
                     f'stroke-dasharray="7 5" marker-end="url(#arrow)"/>')
    # routes
    parts.append(f'<rect x="430" y="140" width="190" height="80" rx="10" fill="#1a202c" stroke="{BLUE}" stroke-width="2"/>')
    parts.append(text(525, 164, "as env vars", 13, BLUE, weight="bold"))
    parts.append(code(525, 186, "LOG_LEVEL=info", TEXT, 11))
    parts.append(code(525, 204, "DB_PASSWORD=…", TEXT, 11))
    parts.append(f'<rect x="430" y="290" width="190" height="80" rx="10" fill="#1a202c" stroke="{TEAL}" stroke-width="2"/>')
    parts.append(text(525, 314, "as mounted files", 13, TEAL, weight="bold"))
    parts.append(code(525, 336, "/etc/config/app.yaml", TEXT, 11))
    parts.append(code(525, 354, "/etc/secrets/db", TEXT, 11))
    parts.append(arrow(625, 180, 690, 235, BLUE))
    parts.append(arrow(625, 330, 690, 275, TEAL))
    parts.append(f'<circle cx="760" cy="255" r="70" fill="url(#glow)" opacity="0.6"/>')
    parts += pod(760, 290, GREEN, w=120)
    parts.append(text(770, 320, "your container", 12, TEXT, weight="bold"))
    parts.append(text(525, 240, "read once at process start:", 11, BLUE, italic=True))
    parts.append(text(525, 256, "a change needs a Pod restart", 11, BLUE, weight="bold"))
    parts.append(text(525, 390, "the kubelet updates the files in place", 11, TEAL, italic=True))
    parts.append(text(525, 406, "(eventually): no restart if the app re-reads", 11, TEAL, weight="bold"))
    return svg(w, h, "\n".join(parts),
               "A ConfigMap, for non-sensitive settings, and a Secret, for sensitive values, can each reach your "
               "container two ways. As environment variables, such as LOG_LEVEL and DB_PASSWORD, which are read once "
               "at process start, so a change needs a Pod restart. Or as mounted files, such as "
               "/etc/config/app.yaml and /etc/secrets/db, which the kubelet updates in place, eventually, so an app "
               "that re-reads its config picks up changes with no restart.")


# namespaces.md ---------------------------------------------------------------------------------------------------
def scope():
    w, h = 900, 500
    parts = [common_defs(), panel(15, 15, w - 30, h - 30)]
    parts.append(text(w / 2, 48, "Namespaces scope most objects; a few belong to the whole cluster",
                      16, AMBER_LIGHT, weight="bold"))
    parts.append(f'<rect x="40" y="75" width="820" height="400" rx="20" fill="#2d3748" fill-opacity="0.3" '
                 f'stroke="#a0aec0" stroke-opacity="0.6" stroke-width="2"/>')
    parts.append(text(60, 102, "Cluster", 14, TEXT, "start", weight="bold"))
    inside = ("Pods", "Deployments", "Services", "ConfigMaps", "Secrets", "PVCs")
    for i, (name, col, note) in enumerate((("team-a", GREEN, ""), ("team-b", BLUE, ""),
                                           ("kube-system", RED, "cluster system: hands off"))):
        x = 60 + i * 268
        parts.append(f'<rect x="{x}" y="120" width="250" height="200" rx="14" fill="{col}" fill-opacity="0.08" '
                     f'stroke="{col}" stroke-width="2"/>')
        parts.append(code(x + 125, 145, f"namespace: {name}", col, 12))
        parts += chips(x + 10, 165, inside if i < 2 else ("CoreDNS", "kube-proxy", "CNI agents"), col, per_row=2, cw=111)
        if note:
            parts.append(text(x + 125, 300, note, 11, RED, italic=True))
    parts.append(text(70, 352, "Cluster-scoped: one global copy, shared by every namespace", 13, AMBER_LIGHT, "start",
                      weight="bold"))
    parts += chips(70, 368, ("Nodes", "PersistentVolumes", "StorageClasses", "Namespaces themselves",
                             "ClusterRoles", "CRDs"), AMBER, per_row=3, cw=250)
    parts.append(code(w / 2, 458, "kubectl api-resources --namespaced=false", MUTED, 11))
    return svg(w, h, "\n".join(parts),
               "A cluster holds three namespaces. team-a and team-b each have their own Pods, Deployments, Services, "
               "ConfigMaps, Secrets and PersistentVolumeClaims. kube-system holds cluster components such as "
               "CoreDNS, kube-proxy and the network plugin's agents, and is marked hands off. Outside every "
               "namespace sit the cluster-scoped resources, one global copy shared by everyone: Nodes, "
               "PersistentVolumes, StorageClasses, the Namespaces themselves, ClusterRoles and CustomResource"
               "Definitions. kubectl api-resources --namespaced=false lists them.")


# labels_selectors.md ---------------------------------------------------------------------------------------------
def three_readers():
    w, h = 900, 480
    parts = [common_defs(), panel(15, 15, w - 30, h - 30)]
    parts.append(text(w / 2, 48, "One set of labels, read by three different things", 16, AMBER_LIGHT, weight="bold"))
    readers = ((150, "Service", "selector: app=backend", "sends traffic to them", PURPLE),
               (450, "ReplicaSet", "selector: app=backend", "counts them toward its replicas", BLUE),
               (750, "kubectl", "get pods -l app=backend", "filters what you see", TEAL))
    pods_ = ((250, "app=backend", True), (450, "app=backend", True), (650, "app=frontend", False))
    for rx, *_ in readers:
        for px, _, ok in pods_:
            if ok:
                parts.append(f'<line x1="{rx}" y1="190" x2="{px}" y2="320" stroke="{AMBER}" stroke-width="2" '
                             f'stroke-dasharray="6 5" stroke-opacity="0.55"/>')
    for rx, name, sel, job, col in readers:
        parts += box3d(rx - 75, 150, 150, 34, 40, shade(col, -0.45))
        parts.append(text(rx + 10, 102, name, 14, TEXT, weight="bold"))
        parts.append(code(rx + 8, 175, sel, col, 11))
        parts.append(text(rx + 8, 205, job, 11, MUTED, italic=True))
    for px, lab, ok in pods_:
        parts += pod(px, 380, GREEN if ok else "#718096", w=110)
        parts += tag(px - 55, 410, lab, AMBER if ok else MUTED)
        if not ok:
            parts.append(text(px, 445, "no selector matches it", 11, MUTED, italic=True))
    parts.append(text(350, 445, "every reader finds the same two Pods", 11, GREEN, italic=True))
    return svg(w, h, "\n".join(parts),
               "Three readers of the same labels. A Service with selector app=backend sends traffic to the matching "
               "Pods. A ReplicaSet with selector app=backend counts them toward its replicas. kubectl get pods -l "
               "app=backend filters what you see. All three find the same two Pods labeled app=backend; no "
               "selector matches the Pod labeled app=frontend.")


FIGURES = {
    "essentials_architecture": {"cluster.svg": cluster},
    "essentials_pods": {"nesting.svg": nesting},
    "essentials_services": {"stable_address.svg": stable_address, "endpoints.svg": endpoints},
    "essentials_config_and_secrets": {"delivery.svg": delivery},
    "essentials_namespaces": {"scope.svg": scope},
    "essentials_labels_selectors": {"three_readers.svg": three_readers},
}

if __name__ == "__main__":
    for folder, figs in FIGURES.items():
        render_all(figs, IMG / folder)
