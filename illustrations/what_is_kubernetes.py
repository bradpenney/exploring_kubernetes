#!/usr/bin/env python3
"""Figures for docs/day_one/what_is_kubernetes.md.

Numbers come from the article itself: 50 frontend, 30 backend and 10 database
containers across 100 servers. The server grids show a sample of those servers,
and the figure says so.

Usage:
    python3 illustrations/what_is_kubernetes.py
"""

import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from style3d import (AMBER, AMBER_LIGHT, GREEN, MUTED, RED, SLATE, TEXT, box3d,  # noqa: E402
                     common_defs, panel, pill, render_all, shade, svg, text)

OUT = HERE.parent / "docs" / "images" / "what_is_kubernetes"
BLUE = "#4299e1"
GREY = "#4a5568"


def server(x, y, cubes, dead=False):
    """A small server with container cubes on top. cubes: list of colours."""
    out = box3d(x, y, 50, 22, 16, "#2d3748" if dead else "#718096")
    for i, c in enumerate(cubes):
        out += box3d(x + 5 + i * 14, y - 16, 10, 8, 10, c, shadow=False)
    if dead:
        out.append(f'<line x1="{x + 8}" y1="{y - 28}" x2="{x + 44}" y2="{y + 2}" stroke="{RED}" stroke-width="4" stroke-linecap="round"/>')
        out.append(f'<line x1="{x + 44}" y1="{y - 28}" x2="{x + 8}" y2="{y + 2}" stroke="{RED}" stroke-width="4" stroke-linecap="round"/>')
    return out


GRID = [(x, y) for y in (250, 310, 370) for x in (0, 64, 128, 192)]


# 1. One laptop is easy; 100 servers by hand is not; Kubernetes runs the fleet -----------------------------------------
def scale():
    w, h = 900, 500
    parts = [common_defs()]
    titles = (("On your laptop", GREEN), ("100 servers, by hand", RED), ("100 servers, with Kubernetes", GREEN))
    for i, (t, c) in enumerate(titles):
        x0 = 15 + i * 295
        parts.append(panel(x0, 15, 280, h - 30))
        parts.append(text(x0 + 140, 50, t, 16, c, weight="bold"))

    # Laptop: one machine, four containers (the article's frontend, backend, cache, queue)
    parts += box3d(80, 330, 120, 60, 18, "#718096")
    for i, (c, lab) in enumerate(((BLUE, "frontend"), (GREEN, "backend"), ("#9f7aea", "cache"), (AMBER, "queue"))):
        parts += box3d(90 + i * 27, 312, 18, 14, 18, c, shadow=False)
    parts.append(text(155, 370, "4 containers, 1 machine", 13, TEXT))
    parts.append(text(155, 135, "docker compose up", 15, AMBER_LIGHT, weight="bold"))
    parts.append(text(155, 158, "and everything runs", 13, MUTED))
    parts += pill(155, 440, "easy", shade(GREEN, -0.35), wpx=120)

    # By hand: a sample of servers, some containers crashed, one server dead
    crashed = {1: [GREEN, RED, BLUE], 4: [RED, GREEN], 6: [BLUE, BLUE, RED], 9: [GREEN, RED, GREEN]}
    for k, (gx, gy) in enumerate(GRID):
        cubes = crashed.get(k, [BLUE, GREEN, BLUE] if k % 2 else [GREEN, BLUE, GREEN])
        parts += server(330 + gx, gy, cubes, dead=(k == 7))
    for j, q in enumerate(("Which containers crashed?", "Where do their replacements go?",
                           "Who notices the dead server at 3 AM?")):
        parts.append(text(455, 100 + j * 22, q, 13, RED, italic=True))
    parts.append(text(455, 405, "12 of the 100 servers shown", 11, MUTED, italic=True))
    parts += pill(455, 440, "impossible by hand", shade(RED, -0.45), wpx=190)

    # With Kubernetes: a control plane watches every server and keeps the desired count
    hx, hy = 750, 158
    for gx, gy in GRID:
        parts.append(f'<line x1="{hx}" y1="{hy}" x2="{625 + gx + 30}" y2="{gy - 26}" stroke="{AMBER}" '
                     f'stroke-opacity="0.45" stroke-width="2"/>')
    for k, (gx, gy) in enumerate(GRID):
        parts += server(625 + gx, gy, [GREEN, BLUE, GREEN] if k % 2 else [BLUE, GREEN, BLUE])
    parts.append(f'<circle cx="{hx}" cy="{hy}" r="52" fill="url(#glow)"/>')
    parts.append(f'<circle cx="{hx}" cy="{hy}" r="26" fill="url(#vball)"/>')
    parts.append(text(hx, hy - 38, "Kubernetes", 14, AMBER_LIGHT, weight="bold"))
    parts.append(text(750, 80, "desired: 90 containers  ·  running: 90", 12, TEXT))
    parts.append(text(750, 405, "crash → restarted · dead server → moved", 11, MUTED, italic=True))
    parts += pill(750, 440, "automated", shade(GREEN, -0.35), wpx=150)

    return svg(w, h, "\n".join(parts),
               "Three panels. On your laptop, four containers run on one machine and docker compose up starts them "
               "all: easy. With 100 servers managed by hand, a sample of 12 servers shows crashed containers in red "
               "and one dead server, with the questions nobody can answer fast enough: which containers crashed, "
               "where their replacements go, and who notices at 3 AM. With Kubernetes, a control plane is connected "
               "to every server, keeps 90 containers running out of 90 desired, restarts crashes and moves work off "
               "dead servers automatically.")


# 2. Image, container, Pod ---------------------------------------------------------------------------------------------
def image_container_pod():
    w, h = 900, 380
    parts = [common_defs(), panel(15, 15, w - 30, h - 30)]

    # Image: inert stacked layers, sitting in a registry
    for i in range(3):
        parts += box3d(90, 250 - i * 22, 130, 60, 18, shade(GREY, 0.15 * i), shadow=(i == 0))
    parts.append(text(170, 100, "Container image", 16, TEXT, weight="bold"))
    parts.append(text(170, 122, "nginx:1.21", 13, AMBER_LIGHT))
    parts.append(text(170, 300, "packaged layers in a registry", 12, MUTED))
    parts.append(text(170, 318, "not running: just the package", 12, MUTED, italic=True))

    # Arrow: started from the image
    parts.append(f'<line x1="290" y1="205" x2="455" y2="205" stroke="{AMBER}" stroke-width="3" marker-end="url(#arrow)"/>')
    parts.append(text(372, 190, "pulled and started", 12, AMBER, weight="bold"))
    parts.append(text(372, 228, "(the container runtime does it)", 11, MUTED, italic=True))

    # Pod: a glassy shell around the running container
    px, py, pw, ph = 480, 80, 360, 260
    parts.append(f'<rect x="{px}" y="{py}" width="{pw}" height="{ph}" rx="28" fill="{GREEN}" fill-opacity="0.10" '
                 f'stroke="{GREEN}" stroke-width="2.5"/>')
    parts.append(f'<rect x="{px + 10}" y="{py + 8}" width="{pw - 20}" height="70" rx="22" fill="url(#gloss)" opacity="0.25"/>')
    parts.append(text(px + pw / 2, py + 34, "Pod", 18, GREEN, weight="bold"))
    parts.append(text(px + pw / 2, py + 56, "what Kubernetes schedules, restarts and gives an IP address", 12, TEXT))
    parts.append(f'<circle cx="660" cy="215" r="70" fill="url(#glow)"/>')
    parts += box3d(615, 250, 80, 40, 70, AMBER, shadow=True)
    parts.append(text(px + pw / 2, 300, "Container: the running nginx process", 13, AMBER_LIGHT, weight="bold"))
    parts.append(text(px + pw / 2, 320, "usually one per Pod", 12, MUTED, italic=True))

    return svg(w, h, "\n".join(parts),
               "On the left, the container image nginx:1.21: packaged layers stored in a registry, not running. An "
               "arrow labelled pulled and started, done by the container runtime, leads to the right, where the "
               "running container, a glowing amber block, sits inside a green Pod. The Pod is what Kubernetes "
               "schedules, restarts and gives an IP address; there is usually one container per Pod.")


FIGURES = {"scale.svg": scale, "image_container_pod.svg": image_container_pod}

if __name__ == "__main__":
    render_all(FIGURES, OUT)
