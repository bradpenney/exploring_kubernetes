#!/usr/bin/env python3
"""Figures for docs/day_one/overview.md.

The two Day One paths drawn as one route map: a shared start (credentials and a
kubeconfig context, which Helm reads too), a fork (YAML + kubectl apply, or a
chart + helm install), and a shared finish (kubectl get pods, kubectl logs),
because both paths end in ordinary Kubernetes objects.

Usage:
    python3 illustrations/day_one_overview.py
"""

import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from style3d import (AMBER, AMBER_LIGHT, GREEN, MUTED, TEXT, _ball,  # noqa: E402
                     common_defs, panel, render_all, svg, text)

OUT = HERE.parent / "docs" / "images" / "day_one_overview"
BLUE = "#4299e1"
PURPLE = "#9f7aea"
MONO = "JetBrains Mono, Consolas, monospace"


def code(x, y, s, fill=AMBER_LIGHT, size=12):
    return text(x, y, s, size, fill).replace("<text ", f'<text font-family="{MONO}" ', 1)


def line(points, color):
    d = "M" + " L".join(f"{x},{y}" for x, y in points)
    return (f'<path d="{d}" fill="none" stroke="{color}" stroke-opacity="0.25" stroke-width="18" '
            f'stroke-linejoin="round" stroke-linecap="round"/>'
            f'<path d="{d}" fill="none" stroke="{color}" stroke-width="7" stroke-linejoin="round" '
            f'stroke-linecap="round"/>')


def station(x, y, grad, r=14):
    return (f'<circle cx="{x}" cy="{y + 4}" r="{r + 2}" fill="#000" fill-opacity="0.35"/>'
            f'<circle cx="{x}" cy="{y}" r="{r}" fill="url(#{grad})" stroke="#1a202c" stroke-width="2"/>')


def two_paths():
    w, h = 900, 470
    extra = (_ball("bball", "#e6f2ff", BLUE, "#1c4f80") + _ball("pball", "#f1eaff", PURPLE, "#4c2a8a")
             + _ball("gball", "#e6fff0", GREEN, "#1f5c38"))
    parts = [common_defs(extra), panel(15, 15, w - 30, h - 30)]
    parts.append(text(w / 2, 50, "Two ways in, one cluster: both Day One paths share a start and a finish",
                      16, AMBER_LIGHT, weight="bold"))

    ty, ky, hy = 250, 140, 360
    # lines first, stations on top
    parts.append(line([(70, ty), (250, ty)], AMBER))
    parts.append(line([(250, ty), (300, ky), (580, ky), (630, ty)], BLUE))
    parts.append(line([(250, ty), (300, hy), (580, hy), (630, ty)], PURPLE))
    parts.append(line([(630, ty), (840, ty)], AMBER))

    # shared start
    parts.append(station(80, ty, "vball"))
    parts.append(text(80, ty + 40, "Get credentials", 13, TEXT, weight="bold"))
    parts.append(text(80, ty + 58, "from your platform team", 11, MUTED))
    parts.append(station(200, ty, "vball"))
    parts.append(text(200, ty - 50, "Connect", 13, TEXT, weight="bold"))
    parts.append(code(200, ty - 32, "kubeconfig context", MUTED, 11))
    parts.append(text(200, ty + 40, "check your namespace", 11, MUTED))
    parts.append(text(200, ty + 58, "(Helm uses it too)", 11, MUTED, italic=True))

    # kubectl lane
    parts.append(text(440, ky - 52, "kubectl path", 14, BLUE, weight="bold"))
    for x, title, cmd in ((360, "Write the YAML", "app.yaml"), (520, "Apply it", "kubectl apply -f")):
        parts.append(station(x, ky, "bball"))
        parts.append(text(x, ky - 26, title, 12, TEXT, weight="bold"))
        parts.append(code(x, ky + 34, cmd, BLUE, 11))

    # helm lane
    parts.append(text(440, hy + 74, "Helm path", 14, PURPLE, weight="bold"))
    for x, title, cmd in ((360, "Install helm", "one CLI binary"), (520, "Install the chart", "helm install")):
        parts.append(station(x, hy, "pball"))
        parts.append(text(x, hy - 26, title, 12, TEXT, weight="bold"))
        if cmd.startswith("helm"):
            parts.append(code(x, hy + 34, cmd, PURPLE, 11))
        else:
            parts.append(text(x, hy + 34, cmd, 11, PURPLE, italic=True))

    # shared finish
    parts.append(station(700, ty, "vball"))
    parts.append(text(700, ty - 50, "Watch it start", 13, TEXT, weight="bold"))
    parts.append(code(700, ty - 32, "kubectl get pods"))
    parts.append(station(790, ty, "vball"))
    parts.append(text(790, ty + 40, "Read the logs", 13, TEXT, weight="bold"))
    parts.append(code(790, ty + 58, "kubectl logs"))
    parts.append(f'<circle cx="852" cy="{ty}" r="34" fill="url(#glow)"/>')
    parts.append(station(852, ty, "gball", r=18))
    parts.append(text(852, ty - 34, "Running", 13, GREEN, weight="bold"))

    return svg(w, h, "\n".join(parts),
               "A route map of the two Day One paths. Both start the same way: get credentials from your platform "
               "team, then connect with a kubeconfig context and check your namespace, which Helm uses too. The "
               "route then forks. The kubectl path writes the YAML and runs kubectl apply. The Helm path installs "
               "the helm CLI and runs helm install with a chart. Both rejoin to watch the Pods start with kubectl "
               "get pods and read them with kubectl logs, ending at a running application.")


FIGURES = {"two_paths.svg": two_paths}

if __name__ == "__main__":
    render_all(FIGURES, OUT)
