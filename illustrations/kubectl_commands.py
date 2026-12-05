#!/usr/bin/env python3
"""Figures for docs/day_one/kubectl/commands.md.

One colour code across all three: green = read-only, amber = changes the
cluster, red = destroys.

1. read_only.svg: four read-only lenses on the same Pod (get, describe, logs,
   explain), each with the kind of output it gives.
2. file_is_truth.svg: the YAML file is the source of truth. kubectl apply makes
   the cluster match it; kubectl scale changes the cluster only, so the next
   apply resets it (the article's break-glass tip); kubectl delete removes.
3. triage.svg: the troubleshooting commands as a triage tree: did the rollout
   finish (rollout status), does the app answer directly (port-forward), and
   what each answer points to.

Usage:
    python3 illustrations/kubectl_commands.py
"""

import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from style3d import (AMBER, AMBER_LIGHT, GREEN, MUTED, RED, TEXT, box3d,  # noqa: E402
                     common_defs, panel, render_all, shade, svg, text)

OUT = HERE.parent / "docs" / "images" / "kubectl_commands"
BLUE = "#4299e1"
MONO = "JetBrains Mono, Consolas, monospace"


def code(x, y, s, fill=AMBER_LIGHT, size=12, anchor="middle"):
    return text(x, y, s, size, fill, anchor).replace("<text ", f'<text font-family="{MONO}" xml:space="preserve" ', 1)


def card(x, y, w, h, color, title, lines, mono=True):
    out = [f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="12" fill="#1a202c" fill-opacity="0.85" '
           f'stroke="{color}" stroke-width="2"/>',
           code(x + 14, y + 26, title, color, 13, "start")]
    for i, s in enumerate(lines):
        out.append((code(x + 14, y + 50 + i * 17, s, MUTED, 11, "start") if mono
                    else text(x + 14, y + 50 + i * 17, s, 11, MUTED, "start")))
    return out


def pod(cx, cy, color=GREEN, label="my-app Pod"):
    out = box3d(cx - 60, cy + 30, 120, 50, 50, shade(color, -0.4))
    out += box3d(cx - 18, cy + 8, 36, 24, 34, AMBER, shadow=False)
    out.append(text(cx + 12, cy + 56, label, 12, TEXT, weight="bold"))
    return out


# 1. Read-only lenses ---------------------------------------------------------------------------------------------
def read_only():
    w, h = 900, 470
    parts = [common_defs(), panel(15, 15, w - 30, h - 30)]
    parts.append(text(w / 2, 50, "Four read-only views of the same Pod: none of them change anything",
                      16, AMBER_LIGHT, weight="bold"))
    cx, cy = 450, 235
    for x2, y2 in ((235, 130), (665, 130), (235, 350), (665, 350)):
        parts.append(f'<line x1="{cx}" y1="{cy + 20}" x2="{x2}" y2="{y2}" stroke="{GREEN}" stroke-opacity="0.5" '
                     f'stroke-width="2" stroke-dasharray="5 5"/>')
    parts.append(f'<circle cx="{cx}" cy="{cy + 25}" r="85" fill="url(#glow)" opacity="0.6"/>')
    parts += pod(cx, cy)
    parts += card(40, 80, 300, 105, GREEN, "kubectl get", ("NAME            READY  STATUS", "my-app-7c5d…   1/1    Running"))
    parts.append(text(54, 172, "a list: what exists, is it running?", 11, TEXT, "start", italic=True))
    parts += card(560, 80, 300, 105, GREEN, "kubectl describe", ("Image:   nginx:1.21", "Events:  Pulled, Started"))
    parts.append(text(574, 172, "the detail, plus recent events", 11, TEXT, "start", italic=True))
    parts += card(40, 300, 300, 105, GREEN, "kubectl logs", ('GET / 200', 'GET /health 200'))
    parts.append(text(54, 392, "what the app itself printed", 11, TEXT, "start", italic=True))
    parts += card(560, 300, 300, 105, GREEN, "kubectl explain", ("FIELD: replicas <integer>", "number of desired pods"))
    parts.append(text(574, 392, "built-in docs for any field", 11, TEXT, "start", italic=True))
    parts.append(text(cx, 435, "Safe to run as often as you like", 12, GREEN, weight="bold"))
    return svg(w, h, "\n".join(parts),
               "A Pod in the centre with four read-only commands around it. kubectl get lists what exists and "
               "whether it is running. kubectl describe shows the detail plus recent events. kubectl logs shows "
               "what the application printed. kubectl explain gives built-in documentation for any field. None of "
               "them change anything, so they are safe to run as often as you like.")


# 2. The file is the source of truth --------------------------------------------------------------------------------
def file_is_truth():
    w, h = 900, 480
    parts = [common_defs(), panel(15, 15, w - 30, h - 30)]
    parts.append(text(w / 2, 50, "Your YAML file is the source of truth; the cluster follows it",
                      16, AMBER_LIGHT, weight="bold"))

    # file
    fx, fy = 70, 130
    parts.append(f'<path d="M{fx},{fy} h150 l30,30 v190 h-180 Z" fill="#2d3748" stroke="{AMBER}" stroke-width="2.5"/>')
    parts.append(f'<path d="M{fx + 150},{fy} v30 h30" fill="none" stroke="{AMBER}" stroke-width="2.5"/>')
    parts.append(code(fx + 90, fy + 22, "deployment.yaml", AMBER_LIGHT, 12))
    for i, s in enumerate(("kind: Deployment", "spec:", "  replicas: 3", "  template: …")):
        parts.append(code(fx + 16, fy + 62 + i * 22, s, TEXT if "replicas" in s else MUTED, 12, "start"))
    parts.append(text(fx + 90, fy + 245, "in Git, reviewed", 12, MUTED, italic=True))

    # cluster with three pods
    parts.append(f'<rect x="560" y="110" width="300" height="250" rx="18" fill="#2d3748" fill-opacity="0.35" '
                 f'stroke="#a0aec0" stroke-opacity="0.6" stroke-width="2"/>')
    parts.append(text(710, 138, "The cluster", 14, TEXT, weight="bold"))
    for k in range(3):
        parts += box3d(578 + k * 88, 300, 66, 30, 40, shade(GREEN, -0.4))
        parts += box3d(596 + k * 88, 282, 24, 16, 24, AMBER, shadow=False)
    parts.append(text(710, 335, "3 Pods, matching the file", 12, GREEN))

    # apply
    parts.append(f'<line x1="265" y1="190" x2="545" y2="190" stroke="{AMBER}" stroke-width="4" marker-end="url(#arrow)"/>')
    parts.append(code(405, 178, "kubectl apply -f", AMBER_LIGHT, 13))
    parts.append(text(405, 210, "make the cluster match the file", 11, MUTED, italic=True))

    # scale: bypass, drifts
    parts.append(f'<path d="M405,395 C470,395 520,380 560,345" fill="none" stroke="{AMBER}" stroke-width="3" '
                 f'stroke-dasharray="7 5" marker-end="url(#arrow)"/>')
    parts.append(code(335, 400, "kubectl scale", AMBER_LIGHT, 12))
    parts.append(text(335, 420, "changes the cluster, not the file:", 11, MUTED, italic=True))
    parts.append(text(335, 437, "the next apply resets it (break-glass only)", 11, MUTED, italic=True))

    # delete
    parts.append(f'<line x1="710" y1="420" x2="710" y2="375" stroke="{RED}" stroke-width="3" marker-end="url(#arrow)"/>')
    parts.append(code(710, 440, "kubectl delete", RED, 12))
    parts.append(text(710, 458, "removes it, no confirmation", 11, RED, italic=True))

    return svg(w, h, "\n".join(parts),
               "On the left, deployment.yaml, kept in Git, says replicas: 3. kubectl apply "
               "makes the cluster on the right match the file: 3 Pods. kubectl scale changes the cluster but not "
               "the file, so the next apply resets it; it is break-glass only. kubectl delete removes resources "
               "with no confirmation.")


# 3. Troubleshooting triage ---------------------------------------------------------------------------------------
def node(x, y, w, title, sub, color):
    return [f'<rect x="{x - w / 2}" y="{y - 30}" width="{w}" height="60" rx="12" fill="#1a202c" '
            f'stroke="{color}" stroke-width="2.5"/>',
            code(x, y - 5, title, color, 13),
            text(x, y + 16, sub, 11, MUTED, italic=True)]


def edge(x1, y1, x2, y2, label, color=MUTED):
    mx, my = (x1 + x2) / 2, (y1 + y2) / 2
    return [f'<line x1="{x1}" y1="{y1}" x2="{x2}" y2="{y2}" stroke="{color}" stroke-width="2.5" marker-end="url(#arrow)"/>',
            f'<rect x="{mx - 22}" y="{my - 11}" width="44" height="20" rx="10" fill="#1a202c"/>',
            text(mx, my + 4, label, 11, color, weight="bold")]


def triage():
    w, h = 900, 500
    parts = [common_defs(), panel(15, 15, w - 30, h - 30)]
    parts.append(text(w / 2, 50, "Something's broken: two questions narrow it down", 16, AMBER_LIGHT, weight="bold"))

    parts += node(450, 110, 300, "kubectl rollout status", "did the latest release finish?", GREEN)
    parts += edge(330, 140, 190, 225, "no", RED)
    parts += node(190, 260, 300, "kubectl rollout undo", "bad release: roll back, then fix the YAML", AMBER)
    parts += edge(560, 140, 640, 225, "yes", GREEN)
    parts += node(640, 260, 300, "kubectl port-forward", "does the app answer directly?", GREEN)
    parts += edge(560, 290, 470, 375, "no", RED)
    parts += node(430, 410, 300, "kubectl logs / exec", "the app itself is failing: look inside", GREEN)
    parts += edge(720, 290, 760, 375, "yes", GREEN)
    parts.append(f'<rect x="640" y="380" width="230" height="60" rx="12" fill="#1a202c" stroke="{BLUE}" stroke-width="2.5"/>')
    parts.append(text(755, 405, "The app is fine:", 12, BLUE, weight="bold"))
    parts.append(text(755, 425, "look in front of it (Service, Ingress)", 11, MUTED, italic=True))
    parts.append(text(w / 2, 470, "Green: investigate. Amber: changes the cluster, so commit the fix to your YAML afterwards.",
                      11, MUTED, italic=True))
    return svg(w, h, "\n".join(parts),
               "A triage tree. First, kubectl rollout status: did the latest release finish? If not, it is a bad "
               "release: kubectl rollout undo rolls back, then fix the YAML. If it finished, kubectl port-forward "
               "tests whether the app answers directly. If it does not, the app itself is failing: look inside with "
               "kubectl logs or kubectl exec. If it does, the app is fine and the problem is in front of it, in the "
               "Service or Ingress. Investigation commands are green; rollout undo is amber because it changes the "
               "cluster, so commit the fix to your YAML afterwards.")


FIGURES = {"read_only.svg": read_only, "file_is_truth.svg": file_is_truth, "triage.svg": triage}

if __name__ == "__main__":
    render_all(FIGURES, OUT)
