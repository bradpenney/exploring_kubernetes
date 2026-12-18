#!/usr/bin/env python3
"""Figures for the Day One Helm path (docs/day_one/helm/*.md).

1. shared_kubeconfig.svg (access.md): helm and kubectl both read the same
   kubeconfig directly (Helm 3 has no in-cluster component and does not call
   kubectl), so Helm needs no new credentials.
2. which_command.svg (commands.md): what you are trying to do picks the command
   group, as in the article's diagram and sections.
3. two_sources.svg (first_deploy.md): your app's chart from CI or a vendor's
   chart, a values file either way, then helm install and verify.
4. render.svg (understanding.md): a template with blanks plus your values,
   rendered on your machine into plain YAML that the cluster receives.
5. release.svg (understanding.md): a release groups the resources it created;
   its revision history lives in sh.helm.release.v1.<name>.v<N> Secrets.
6. layers.svg (understanding.md): the article's troubleshooting table, layer by
   layer, with the command for each; values-schema and template errors stop before the cluster.

Usage:
    python3 illustrations/helm_day_one.py
"""

import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from style3d import (AMBER, AMBER_LIGHT, GREEN, MUTED, RED, TEXT, _ball, box3d,  # noqa: E402
                     common_defs, panel, pill, render_all, shade, svg, text)

BLUE = "#4299e1"
PURPLE = "#9f7aea"
TEAL = "#38b2ac"
MONO = "JetBrains Mono, Consolas, monospace"
IMG = HERE.parent / "docs" / "images"


def code(x, y, s, fill=AMBER_LIGHT, size=12, anchor="middle"):
    return text(x, y, s, size, fill, anchor).replace("<text ", f'<text font-family="{MONO}" xml:space="preserve" ', 1)


def arrow(x1, y1, x2, y2, color=AMBER, dash="", wdt=3):
    d = f' stroke-dasharray="{dash}"' if dash else ""
    return (f'<line x1="{x1}" y1="{y1}" x2="{x2}" y2="{y2}" stroke="{color}" stroke-width="{wdt}"{d} '
            f'marker-end="url(#arrow)"/>')


def chip(cx, cy, s, color, size=13):
    wpx = 30 + len(s) * size * 0.62
    return [f'<rect x="{cx - wpx / 2}" y="{cy - 17}" width="{wpx}" height="34" rx="8" fill="#1a202c" '
            f'stroke="{color}" stroke-width="2"/>', code(cx, cy + 5, s, color, size)]


def codecard(x, y, w, title, lines, color, hl=()):
    h = 44 + 20 * len(lines)
    out = [f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="10" fill="#1a202c" stroke="{color}" stroke-width="2"/>',
           text(x + 14, y + 24, title, 12, color, "start", weight="bold")]
    for i, s in enumerate(lines):
        out.append(code(x + 14, y + 48 + i * 20, s, AMBER_LIGHT if i in hl else TEXT, 12, "start"))
    return out


def pods_block(cx, y, n=2):
    out = []
    for k in range(n):
        px = cx + (k - (n - 1) / 2) * 120
        out += box3d(px - 45, y, 90, 30, 36, shade(GREEN, -0.4))
        out += box3d(px - 12, y - 16, 24, 14, 22, AMBER, shadow=False)
    return out


# 1. helm and kubectl share one kubeconfig ---------------------------------------------------------------------------
def shared_kubeconfig():
    w, h = 900, 400
    parts = [common_defs(), panel(15, 15, w - 30, h - 30)]
    parts.append(text(w / 2, 50, "Helm reads the same kubeconfig as kubectl: no new credentials", 16, AMBER_LIGHT, weight="bold"))
    parts += chip(130, 150, "kubectl", GREEN, 15)
    parts += chip(130, 280, "helm", PURPLE, 15)
    parts.append(text(130, 315, "a separate CLI;", 11, MUTED, italic=True))
    parts.append(text(130, 331, "it doesn't call kubectl", 11, MUTED, italic=True))
    fx, fy = 300, 130
    parts.append(f'<path d="M{fx},{fy} h130 l26,26 v140 h-156 Z" fill="#2d3748" stroke="{AMBER}" stroke-width="2.5"/>')
    parts.append(code(fx + 78, fy + 30, "~/.kube/config", AMBER_LIGHT, 12))
    for i, s in enumerate(("cluster: dev", "user: you", "namespace:", "  dev-yourteam")):
        parts.append(code(fx + 16, fy + 66 + i * 22, s, MUTED, 12, "start"))
    parts.append(arrow(185, 150, 292, 175, GREEN))
    parts.append(arrow(170, 280, 292, 255, PURPLE))
    parts.append(text(240, 215, "both read it", 12, TEXT, weight="bold"))
    parts.append(arrow(465, 215, 585, 215))
    parts.append(text(525, 200, "same identity", 11, AMBER))
    parts.append(f'<rect x="600" y="110" width="250" height="210" rx="16" fill="#2d3748" fill-opacity="0.35" '
                 f'stroke="#a0aec0" stroke-opacity="0.6" stroke-width="2"/>')
    parts.append(text(725, 138, "The cluster", 14, TEXT, weight="bold"))
    parts.append(f'<rect x="625" y="155" width="200" height="140" rx="12" fill="{GREEN}" fill-opacity="0.14" '
                 f'stroke="{GREEN}" stroke-width="2"/>')
    parts.append(code(725, 178, "dev-yourteam", GREEN, 12))
    for px in (680, 770):
        parts += box3d(px - 30, 272, 56, 24, 30, shade(GREEN, -0.4))
        parts += box3d(px - 9, 258, 18, 12, 18, AMBER, shadow=False)
    parts.append(text(w / 2, 365, "Whatever kubectl can do in your namespace, helm can too, and nothing more.",
                      12, MUTED, italic=True))
    return svg(w, h, "\n".join(parts),
               "Two command-line tools, kubectl and helm, both read the same kubeconfig file, which names your "
               "cluster, your user and your namespace, dev-yourteam. Helm is a separate tool and does not call "
               "kubectl. With the same identity, both reach the same namespace in the cluster: whatever kubectl can "
               "do there, helm can too, and nothing more.")


# 2. Which Helm command -----------------------------------------------------------------------------------------------
def which_command():
    w, h = 900, 480
    parts = [common_defs(), panel(15, 15, w - 30, h - 30)]
    parts.append(text(w / 2, 50, "What are you trying to do? That picks the command", 16, AMBER_LIGHT, weight="bold"))
    hx, hy = 140, 265
    parts.append(f'<circle cx="{hx}" cy="{hy}" r="70" fill="url(#glow)"/>')
    parts.append(f'<circle cx="{hx}" cy="{hy}" r="32" fill="url(#vball)"/>')
    rows = ((115, "See what's running", "helm list · status · get values", "read-only", GREEN),
            (215, "Change a release", "helm upgrade · rollback · uninstall", "changes the cluster", AMBER),
            (315, "Find what Helm did", "helm history · get manifest", "read-only", BLUE),
            (415, "Debug the app itself", "kubectl logs · describe · port-forward", "back to kubectl", PURPLE))
    for y, goal, cmds, note, col in rows:
        parts.append(f'<path d="M{hx + 32},{hy} C{hx + 110},{hy} {hx + 100},{y} 300,{y}" fill="none" '
                     f'stroke="{col}" stroke-opacity="0.75" stroke-width="3"/>')
        parts.append(text(312, y - 6, goal, 14, TEXT, "start", weight="bold"))
        parts.append(text(312, y + 14, note, 11, col, "start", italic=True))
        parts.append(arrow(505, y, 535, y, col))
        parts += chip(700, y, cmds, col, 12)
    return svg(w, h, "\n".join(parts),
               "A decision fan with four branches. To see what's running, use the read-only helm list, helm status "
               "and helm get values. To change a release, use helm upgrade, helm rollback or helm uninstall, which "
               "change the cluster. To find what Helm did, use the read-only helm history and helm get manifest. To "
               "debug the application itself, go back to kubectl: logs, describe and port-forward.")


# 3. Two sources of charts --------------------------------------------------------------------------------------------
def route(points, color):
    d = "M" + " L".join(f"{x},{y}" for x, y in points)
    return (f'<path d="{d}" fill="none" stroke="{color}" stroke-opacity="0.25" stroke-width="18" stroke-linejoin="round" '
            f'stroke-linecap="round"/><path d="{d}" fill="none" stroke="{color}" stroke-width="7" '
            f'stroke-linejoin="round" stroke-linecap="round"/>')


def station(x, y, grad, r=14):
    return (f'<circle cx="{x}" cy="{y + 4}" r="{r + 2}" fill="#000" fill-opacity="0.35"/>'
            f'<circle cx="{x}" cy="{y}" r="{r}" fill="url(#{grad})" stroke="#1a202c" stroke-width="2"/>')


def two_sources():
    w, h = 900, 460
    extra = (_ball("bball", "#e6f2ff", BLUE, "#1c4f80") + _ball("tball", "#e0fffb", TEAL, "#14504c")
             + _ball("gball", "#e6fff0", GREEN, "#1f5c38"))
    parts = [common_defs(extra), panel(15, 15, w - 30, h - 30)]
    parts.append(text(w / 2, 50, "Two places a chart comes from; one way it gets installed", 16, AMBER_LIGHT, weight="bold"))
    ty, ay, vy = 240, 140, 340
    parts.append(route([(70, ty), (180, ty)], AMBER))
    parts.append(route([(180, ty), (230, ay), (500, ay), (550, ty)], BLUE))
    parts.append(route([(180, ty), (230, vy), (500, vy), (550, ty)], TEAL))
    parts.append(route([(550, ty), (840, ty)], AMBER))
    parts.append(station(80, ty, "vball"))
    parts.append(text(80, ty + 40, "You need to", 12, TEXT, weight="bold"))
    parts.append(text(80, ty + 56, "deploy something", 12, TEXT, weight="bold"))
    parts.append(text(365, ay - 56, "Your own app", 14, BLUE, weight="bold"))
    for x, t, sub in ((290, "Chart from CI", "a directory or .tgz"), (440, "Set your values", "image tag, replicas")):
        parts.append(station(x, ay, "bball"))
        parts.append(text(x, ay - 26, t, 12, TEXT, weight="bold"))
        parts.append(text(x, ay + 34, sub, 11, BLUE, italic=True))
    parts.append(text(365, vy + 74, "A third-party tool", 14, TEAL, weight="bold"))
    for x, t, sub in ((290, "Vendor's chart", "from their repository"), (440, "Export, then edit", "helm show values")):
        parts.append(station(x, vy, "tball"))
        parts.append(text(x, vy - 26, t, 12, TEXT, weight="bold"))
        if sub.startswith("helm"):
            parts.append(code(x, vy + 34, sub, TEAL, 11))
        else:
            parts.append(text(x, vy + 34, sub, 11, TEAL, italic=True))
    parts.append(station(640, ty, "vball"))
    parts.append(text(670, ty - 50, "Install", 13, TEXT, weight="bold"))
    parts.append(code(670, ty - 32, "helm install -f values.yaml"))
    parts.append(station(750, ty, "vball"))
    parts.append(text(750, ty + 40, "Verify", 13, TEXT, weight="bold"))
    parts.append(code(750, ty + 58, "helm list · kubectl get all"))
    parts.append(f'<circle cx="845" cy="{ty}" r="32" fill="url(#glow)"/>')
    parts.append(station(845, ty, "gball", r=17))
    parts.append(text(845, ty - 32, "Running", 13, GREEN, weight="bold"))
    return svg(w, h, "\n".join(parts),
               "A route map. You need to deploy something, and the route forks by where the chart comes from. For "
               "your own app, the chart comes from your CI pipeline as a directory or .tgz file, and you set your "
               "values such as the image tag and replica count. For a third-party tool, the chart comes from the "
               "vendor's repository; you export its default values with helm show values and edit them. Both routes "
               "rejoin at helm install with your values file, then verify with helm list and kubectl get all, ending "
               "at a running release.")


# 4. Rendering: template + values -> plain YAML ---------------------------------------------------------------------
def render():
    w, h = 900, 470
    parts = [common_defs(), panel(15, 15, w - 30, h - 30)]
    parts.append(text(w / 2, 50, "Helm fills in the blanks on your machine; the cluster only sees plain YAML",
                      16, AMBER_LIGHT, weight="bold"))
    parts += codecard(40, 90, 330, "Chart template (the blueprint)",
                      ("kind: Deployment", "spec:", "  replicas: {{ .Values.replicaCount }}",
                       "  image: {{ .Values.image.tag }}"), BLUE, hl=(2, 3))
    parts += codecard(40, 290, 330, "Your values.yaml (your settings)", ("replicaCount: 2", "image:", '  tag: "1.21"'),
                      PURPLE, hl=(0, 2))
    parts.append(arrow(375, 160, 425, 215, BLUE))
    parts.append(arrow(375, 330, 425, 265, PURPLE))
    parts.append(f'<circle cx="460" cy="240" r="64" fill="url(#glow)"/>')
    parts.append(f'<circle cx="460" cy="240" r="30" fill="url(#vball)"/>')
    parts.append(text(460, 300, "helm renders", 13, TEXT, weight="bold"))
    parts.append(text(460, 318, "on your machine", 11, MUTED, italic=True))
    parts.append(arrow(495, 240, 535, 240))
    parts += codecard(545, 160, 210, "Plain Kubernetes YAML", ("kind: Deployment", "spec:", "  replicas: 2",
                                                                '  image: …:1.21'), GREEN, hl=(2, 3))
    parts.append(arrow(650, 290, 650, 345, GREEN))
    parts += pods_block(650, 420)
    parts.append(text(800, 400, "2 Pods", 13, GREEN, weight="bold"))
    parts.append(text(800, 418, "in the cluster", 11, MUTED, italic=True))
    return svg(w, h, "\n".join(parts),
               "A chart template has blanks such as replicas: {{ .Values.replicaCount }} and image: {{ "
               ".Values.image.tag }}. Your values.yaml sets replicaCount: 2 and image tag 1.21. Helm renders the two "
               "together on your machine into plain Kubernetes YAML, replicas: 2 and the 1.21 image, and that plain "
               "YAML is what reaches the cluster, which runs 2 Pods.")


# 5. A release groups what it created --------------------------------------------------------------------------------
def release():
    w, h = 900, 500
    parts = [common_defs(), panel(15, 15, w - 30, h - 30)]
    parts.append(text(w / 2, 50, "A release is Helm's record of everything one install created", 16, AMBER_LIGHT, weight="bold"))
    parts.append(f'<rect x="50" y="80" width="560" height="390" rx="22" fill="{PURPLE}" fill-opacity="0.07" '
                 f'stroke="{PURPLE}" stroke-width="2.5" stroke-dasharray="10 6"/>')
    parts.append(code(80, 110, "Helm release: my-app", PURPLE, 14, "start"))
    parts += box3d(230, 190, 170, 40, 30, shade(BLUE, -0.45))
    parts.append(text(325, 175, "Deployment", 13, TEXT, weight="bold"))
    parts.append(arrow(315, 195, 315, 235, AMBER, "7 5"))
    parts += box3d(230, 285, 170, 40, 30, shade(BLUE, -0.6))
    parts.append(text(325, 270, "ReplicaSet", 13, TEXT, weight="bold"))
    parts.append(arrow(290, 292, 245, 345, AMBER, "7 5"))
    parts.append(arrow(345, 292, 390, 345, AMBER, "7 5"))
    parts += pods_block(315, 410)
    parts.append(text(325, 445, "Pods", 13, TEXT, weight="bold"))
    parts += box3d(470, 410, 110, 36, 34, shade(PURPLE, -0.45))
    parts.append(text(533, 392, "Service", 13, TEXT, weight="bold"))
    parts.append(f'<line x1="470" y1="400" x2="415" y2="395" stroke="{PURPLE}" stroke-width="2.5" stroke-dasharray="6 5"/>')
    parts.append(text(533, 455, "routes to the Pods", 11, MUTED, italic=True))
    # history secrets
    parts.append(text(750, 150, "Its history lives in", 13, TEXT, weight="bold"))
    parts.append(text(750, 168, "Secrets, one per revision", 13, TEXT, weight="bold"))
    for i in range(3):
        y = 200 + i * 62
        parts += box3d(660, y + 30, 180, 30, 26, "#4a5568")
        parts.append(code(758, y + 22, f"sh.helm.release.v1.my-app.v{i + 1}", TEXT, 10))
    parts.append(text(750, 410, "helm upgrade, rollback and", 11, MUTED, italic=True))
    parts.append(text(750, 426, "uninstall all read these:", 11, MUTED, italic=True))
    parts.append(text(750, 442, "never edit or delete them", 11, RED, weight="bold"))
    return svg(w, h, "\n".join(parts),
               "A dashed boundary marks the Helm release my-app. Inside it, the same objects you would write by "
               "hand: a Deployment that creates a ReplicaSet, which creates two Pods, and a Service that routes to "
               "them. Beside it, the release's history: one Secret per revision, named sh.helm.release.v1.my-app.v1, "
               "v2 and v3. helm upgrade, rollback and uninstall all read these Secrets, so never edit or delete them.")


# 6. Troubleshooting layers -------------------------------------------------------------------------------------------
def layers():
    w, h = 900, 520
    parts = [common_defs(), panel(15, 15, w - 30, h - 30)]
    parts.append(text(w / 2, 50, "When it breaks, start at the bottom and work up", 16, AMBER_LIGHT, weight="bold"))
    rows = (("Template logic", "What does the chart expect?", "helm show values <chart>", BLUE),
            ("Applied values", "What configuration was used?", "helm get values <release>", PURPLE),
            ("Rendered YAML", "What did Helm actually apply?", "helm get manifest <release>", TEAL),
            ("Running resources", "Are the Pods actually running?", "kubectl get pods / describe pod", GREEN))
    for i, (name, q, cmd, col) in enumerate(rows):
        y = 150 + i * 95
        parts += box3d(110, y, 300, 50, 40, shade(col, -0.45))
        parts.append(text(275, y - 16, name, 14, TEXT, weight="bold"))
        parts.append(text(500, y - 30, q, 13, TEXT, "start"))
        parts.append(code(500, y - 8, cmd, col, 12, "start"))
    parts.append(f'<line x1="70" y1="{445}" x2="70" y2="105" stroke="{AMBER}" stroke-width="4" marker-end="url(#arrow)"/>')
    parts.append(text(56, 290, "trace upwards", 12, AMBER, weight="bold").replace("<text ", '<text transform="rotate(-90 56 290)" ', 1))
    parts.append(f'<line x1="100" y1="262" x2="872" y2="262" stroke="{RED}" stroke-width="2" stroke-dasharray="8 6"/>')
    parts.append(text(872, 282, "a schema or template error stops here: nothing renders, nothing reaches the cluster",
                      11, RED, "end", italic=True))
    parts.append(text(w / 2, 490, "Start where you see the symptom, then go up one layer at a time.", 12, MUTED, italic=True))
    return svg(w, h, "\n".join(parts),
               "Four stacked layers, with the command that checks each. Template logic: what does the chart expect? "
               "helm show values. Applied values: what configuration was used? helm get values. Rendered YAML: what "
               "did Helm actually apply? helm get manifest. Running resources: are the Pods running? kubectl get "
               "pods and describe pod. An arrow says to trace upwards from the bottom. A dashed line between "
               "applied values and rendered YAML marks where a values-schema or template error stops: nothing renders, so nothing "
               "reaches the cluster.")


FIGURES = {
    "helm_access": {"shared_kubeconfig.svg": shared_kubeconfig},
    "helm_commands": {"which_command.svg": which_command},
    "helm_first_deploy": {"two_sources.svg": two_sources},
    "helm_understanding": {"render.svg": render, "release.svg": release, "layers.svg": layers},
}

if __name__ == "__main__":
    for folder, figs in FIGURES.items():
        render_all(figs, IMG / folder)
