#!/usr/bin/env python3
"""Figures for docs/day_one/kubectl/understanding.md.

hierarchy.svg: the article's "Pods are the centre, two flows connect to them".
From above, nginx-deployment.yaml creates a Deployment, which creates a ReplicaSet,
which creates 3 Pods (app: nginx). From below, nginx-service.yaml creates a Service
(selector app=nginx) that takes traffic and routes it to those Pods by label.

Usage:
    python3 illustrations/kubectl_understanding.py
"""

import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from style3d import (AMBER, AMBER_LIGHT, GREEN, MUTED, TEXT, box3d,  # noqa: E402
                     common_defs, panel, render_all, shade, svg, text)

OUT = HERE.parent / "docs" / "images" / "kubectl_understanding"
BLUE = "#4299e1"
PURPLE = "#9f7aea"
MONO = "JetBrains Mono, Consolas, monospace"


def code(x, y, s, fill=AMBER_LIGHT, size=12, anchor="middle"):
    return text(x, y, s, size, fill, anchor).replace("<text ", f'<text font-family="{MONO}" xml:space="preserve" ', 1)


def chip(cx, cy, s, color):
    wpx = 30 + len(s) * 8
    return [f'<rect x="{cx - wpx / 2}" y="{cy - 17}" width="{wpx}" height="34" rx="8" fill="#1a202c" '
            f'stroke="{color}" stroke-width="2"/>', code(cx, cy + 5, s, color, 13)]


def down(x, y1, y2, color, dash=""):
    d = f' stroke-dasharray="{dash}"' if dash else ""
    return (f'<line x1="{x}" y1="{y1}" x2="{x}" y2="{y2}" stroke="{color}" stroke-width="3"{d} '
            f'marker-end="url(#arrow)"/>')


def hierarchy():
    w, h = 900, 660
    parts = [common_defs(), panel(15, 15, w - 30, h - 30)]
    parts.append(text(w / 2, 50, "Pods are the center: one file manages them, another routes traffic to them",
                      16, AMBER_LIGHT, weight="bold"))
    cx = 420

    # From above: management flow (blue)
    parts.append(text(80, 98, "from above", 13, BLUE, "start", weight="bold"))
    parts.append(text(80, 116, "manages the Pods", 11, MUTED, "start", italic=True))
    parts += chip(cx, 100, "kubectl apply -f nginx-deployment.yaml", BLUE)
    parts.append(down(cx, 118, 150, BLUE))
    parts += box3d(cx - 95, 200, 190, 44, 34, shade(BLUE, -0.45))
    parts.append(text(cx + 14, 185, "Deployment", 14, TEXT, weight="bold"))
    parts.append(text(cx + 260, 180, "manages desired state", 12, MUTED, italic=True))
    parts.append(down(cx, 205, 240, BLUE))
    parts += box3d(cx - 95, 290, 190, 44, 34, shade(BLUE, -0.6))
    parts.append(text(cx + 14, 275, "ReplicaSet", 14, TEXT, weight="bold"))
    parts.append(text(cx + 260, 270, "keeps the Pod count at 3", 12, MUTED, italic=True))
    for px in (cx - 190, cx, cx + 190):
        parts.append(f'<line x1="{cx}" y1="296" x2="{px}" y2="338" stroke="{BLUE}" stroke-width="3" '
                     f'marker-end="url(#arrow)"/>')

    # The centre band: three Pods
    parts.append(f'<rect x="60" y="345" width="780" height="110" rx="16" fill="{GREEN}" fill-opacity="0.08" '
                 f'stroke="{GREEN}" stroke-opacity="0.6" stroke-width="2"/>')
    for k, px in enumerate((cx - 190, cx, cx + 190)):
        parts += box3d(px - 55, 430, 110, 36, 46, shade(GREEN, -0.4))
        parts += box3d(px - 15, 412, 30, 18, 26, AMBER, shadow=False)
        parts.append(code(px + 12, 448, f"Pod {k + 1} · app: nginx", TEXT, 11))
    parts.append(text(800, 372, "Pods", 13, GREEN, "end", weight="bold"))

    # From below: traffic flow (purple)
    for px in (cx - 190, cx, cx + 190):
        parts.append(f'<line x1="{cx}" y1="520" x2="{px}" y2="462" stroke="{PURPLE}" stroke-width="3" '
                     f'stroke-dasharray="7 5" marker-end="url(#arrow)"/>')
    parts += box3d(cx - 95, 565, 190, 44, 34, shade(PURPLE, -0.45))
    parts.append(text(cx + 14, 550, "Service", 14, TEXT, weight="bold"))
    parts.append(code(cx + 14, 585, "selector: app=nginx", PURPLE, 11))
    parts.append(text(cx + 260, 545, "a stable address while Pods come and go", 12, MUTED, italic=True))
    parts += chip(cx, 625, "kubectl apply -f nginx-service.yaml", PURPLE)
    parts.append(text(80, 600, "from below", 13, PURPLE, "start", weight="bold"))
    parts.append(text(80, 618, "routes traffic to them", 11, MUTED, "start", italic=True))

    # traffic into the Service
    parts.append(f'<line x1="820" y1="580" x2="{cx + 125}" y2="580" stroke="{AMBER}" stroke-width="3" '
                 f'marker-end="url(#arrow)"/>')
    parts.append(text(760, 604, "other apps in the cluster;", 11, AMBER, weight="bold"))
    parts.append(text(760, 620, "outside traffic via Ingress", 11, AMBER, weight="bold"))

    return svg(w, h, "\n".join(parts),
               "Three Pods labeled app: nginx sit in the center. From above, kubectl apply of nginx-deployment.yaml "
               "creates a Deployment, which manages desired state and creates a ReplicaSet, which keeps the Pod "
               "count at 3 and creates the Pods. From below, kubectl apply of nginx-service.yaml creates a Service with "
               "selector app=nginx: a stable address that takes traffic from other apps in the cluster, and from "
               "outside through an Ingress, and routes it to the Pods by label.")


FIGURES = {"hierarchy.svg": hierarchy}

if __name__ == "__main__":
    render_all(FIGURES, OUT)
