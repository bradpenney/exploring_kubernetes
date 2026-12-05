#!/usr/bin/env python3
"""Figures for docs/day_one/kubectl/first_deploy.md.

The manifest in the article: a Deployment named nginx-deployment, replicas: 2,
image nginx:1.21, label app: nginx; a Service selecting app: nginx.

1. what_apply_creates.svg: kubectl apply creates one object; the Deployment
   creates a ReplicaSet, which creates the Pods (ownership levels).
2. labels_glue.svg: the Deployment's selector and the Service's selector both
   match the Pods' app: nginx label; a Pod labelled app: redis is matched by
   neither (added to show what selection excludes).

Usage:
    python3 illustrations/kubectl_first_deploy.py
"""

import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from style3d import (AMBER, AMBER_LIGHT, GREEN, MUTED, TEXT, box3d,  # noqa: E402
                     common_defs, panel, render_all, shade, svg, text)

OUT = HERE.parent / "docs" / "images" / "kubectl_first_deploy"
BLUE = "#4299e1"
PURPLE = "#9f7aea"
SLATE_MID = "#4a5568"
MONO = "JetBrains Mono, Consolas, monospace"


def code(x, y, s, fill=AMBER_LIGHT, size=12, anchor="middle"):
    return text(x, y, s, size, fill, anchor).replace("<text ", f'<text font-family="{MONO}" ', 1)


def slab(cx, y, w, label, sub, color):
    """A labelled platform slab centred on cx; y is its front-bottom edge."""
    out = box3d(cx - w / 2, y, w, 50, 22, color)
    out.append(text(cx + 10, y - 30, label, 14, TEXT, weight="bold"))
    out.append(code(cx + 10, y + 22, sub, MUTED, 11))
    return out


def owns(x1, y1, x2, y2):
    return (f'<line x1="{x1}" y1="{y1}" x2="{x2}" y2="{y2}" stroke="{AMBER}" stroke-width="3" '
            f'stroke-dasharray="7 5" marker-end="url(#arrow)"/>')


# 1. What kubectl apply creates -----------------------------------------------------------------------------------
def what_apply_creates():
    w, h = 900, 540
    parts = [common_defs(), panel(15, 15, w - 30, h - 30)]
    parts.append(text(w / 2, 50, "You create one object; Kubernetes creates the rest", 16, AMBER_LIGHT, weight="bold"))

    # you
    parts.append(f'<rect x="50" y="95" width="200" height="56" rx="10" fill="#1a202c" stroke="{GREEN}" stroke-width="2"/>')
    parts.append(code(150, 128, "kubectl apply -f", GREEN, 13))
    parts.append(text(150, 175, "you send one file", 12, MUTED, italic=True))
    parts.append(f'<line x1="255" y1="123" x2="350" y2="123" stroke="{AMBER}" stroke-width="3" marker-end="url(#arrow)"/>')

    parts += slab(470, 160, 200, "Deployment", "nginx-deployment", SLATE_MID)
    parts.append(text(720, 125, "keeps 2 replicas of nginx:1.21", 12, MUTED, italic=True))
    parts.append(owns(470, 180, 470, 238))
    parts.append(text(480, 216, "creates", 11, AMBER, "start"))
    parts += slab(470, 300, 200, "ReplicaSet", "nginx-deployment-7c5ddbdf54", "#2d3748")
    parts.append(text(720, 265, "keeps the Pod count at 2", 12, MUTED, italic=True))

    for k, px in enumerate((330, 610)):
        parts.append(owns(470 + (k * 2 - 1) * 40, 322, px + (k * 2 - 1) * -30, 382))
        parts += box3d(px - 75, 460, 150, 50, 22, shade(GREEN, -0.45))
        parts += box3d(px - 22, 440, 40, 26, 36, AMBER, shadow=False)
        parts.append(text(px + 10, 484, f"Pod {k + 1}", 13, TEXT, weight="bold"))
        parts.append(text(px + 10, 501, "running one nginx container", 11, MUTED, italic=True))
    parts.append(text(470, 360, "creates", 11, AMBER))

    return svg(w, h, "\n".join(parts),
               "kubectl apply sends one file. It creates a Deployment named nginx-deployment, which keeps 2 replicas "
               "of nginx:1.21. The Deployment creates a ReplicaSet, which keeps the Pod count at 2, and the "
               "ReplicaSet creates Pod 1 and Pod 2, each running an nginx container.")


# 2. Labels are the glue ------------------------------------------------------------------------------------------
def tag(x, y, s, color=AMBER):
    wpx = 18 + len(s) * 7.6
    return [f'<path d="M{x},{y} L{x + 12},{y - 13} L{x + wpx},{y - 13} L{x + wpx},{y + 13} L{x + 12},{y + 13} Z" '
            f'fill="{shade(color, -0.55)}" stroke="{color}" stroke-width="2"/>',
            f'<circle cx="{x + 10}" cy="{y}" r="3" fill="{color}"/>',
            code(x + 16 + (wpx - 16) / 2, y + 4, s, color, 12)]


def labels_glue():
    w, h = 900, 500
    parts = [common_defs(), panel(15, 15, w - 30, h - 30)]
    parts.append(text(w / 2, 50, "Selectors find Pods by label, not by name", 16, AMBER_LIGHT, weight="bold"))

    pods = ((250, "app: nginx", True), (450, "app: nginx", True), (650, "app: redis", False))
    # selector lines (behind)
    for x, _, ok in pods:
        if ok:
            parts.append(f'<line x1="212" y1="210" x2="{x}" y2="318" stroke="{BLUE}" stroke-width="2.5" stroke-dasharray="6 5"/>')
            parts.append(f'<line x1="712" y1="210" x2="{x}" y2="318" stroke="{PURPLE}" stroke-width="2.5" stroke-dasharray="6 5"/>')

    # Deployment and Service
    for cx, name, col, note in ((200, "Deployment", BLUE, "manages Pods with this label"),
                                (700, "Service", PURPLE, "sends traffic to Pods with this label")):
        parts += box3d(cx - 85, 140, 170, 40, 46, shade(col, -0.45))
        parts.append(text(cx + 8, 120, name, 14, TEXT, weight="bold"))
        parts += tag(cx - 70, 172, "selector: app: nginx", col)
        parts.append(text(cx + 12, 205, note, 11, MUTED, italic=True))

    # traffic into the Service
    parts.append(f'<line x1="860" y1="118" x2="800" y2="118" stroke="{AMBER}" stroke-width="3" marker-end="url(#arrow)"/>')
    parts.append(text(845, 100, "traffic", 11, AMBER, weight="bold"))

    for x, lab, ok in pods:
        col = GREEN if ok else "#718096"
        parts += box3d(x - 60, 390, 120, 40, 60, shade(col, -0.35))
        parts += box3d(x - 18, 370, 34, 20, 30, AMBER if ok else "#a0aec0", shadow=False)
        parts += tag(x - 62, 420, lab, AMBER if ok else MUTED)
        if not ok:
            parts.append(text(x + 8, 465, "no selector matches: ignored", 11, MUTED, italic=True))
    parts.append(text(350, 465, "both selectors match these two Pods", 11, GREEN, italic=True))

    return svg(w, h, "\n".join(parts),
               "Two Pods wear the label app: nginx and a third wears app: redis. The Deployment's selector app: "
               "nginx and the Service's selector app: nginx both point to the two nginx Pods: the Deployment "
               "manages them and the Service sends incoming traffic to them. No selector matches the redis Pod, "
               "so both ignore it.")


FIGURES = {"what_apply_creates.svg": what_apply_creates, "labels_glue.svg": labels_glue}

if __name__ == "__main__":
    render_all(FIGURES, OUT)
