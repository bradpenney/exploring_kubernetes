#!/usr/bin/env python3
"""Figures for docs/day_one/kubectl/access.md.

1. connecting.svg: kubectl reads your kubeconfig, your identity is checked, and
   requests land in your namespace; other teams' namespaces are only reachable
   where RBAC grants it.
2. which_method.svg: what the platform team handed you decides which tab of the
   article applies (the article's four tabs: Cloud Provider, OIDC/SSO,
   Certificate, Shared Config File). Microsoft renamed Azure AD to Microsoft
   Entra ID in 2023.

Usage:
    python3 illustrations/kubectl_access.py
"""

import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from style3d import (AMBER, AMBER_LIGHT, GREEN, MUTED, RED, TEXT, box3d,  # noqa: E402
                     common_defs, panel, pill, render_all, shade, svg, text)

OUT = HERE.parent / "docs" / "images" / "kubectl_access"
BLUE = "#4299e1"
PURPLE = "#9f7aea"
MONO = "JetBrains Mono, Consolas, monospace"


def code(x, y, s, fill=AMBER_LIGHT, size=12, anchor="middle"):
    return text(x, y, s, size, fill, anchor).replace("<text ", f'<text font-family="{MONO}" ', 1)


def arrow(x1, y1, x2, y2, color=AMBER, dash=""):
    d = f' stroke-dasharray="{dash}"' if dash else ""
    return (f'<line x1="{x1}" y1="{y1}" x2="{x2}" y2="{y2}" stroke="{color}" stroke-width="3"{d} '
            f'marker-end="url(#arrow)"/>')


# 1. What you're connecting to --------------------------------------------------------------------------------------
def connecting():
    w, h = 900, 470
    parts = [common_defs(), panel(15, 15, w - 30, h - 30)]
    parts.append(text(w / 2, 50, "Your kubectl reaches one namespace in a shared cluster", 16, AMBER_LIGHT, weight="bold"))

    # laptop + kubeconfig
    parts += box3d(45, 300, 140, 70, 14, "#718096")
    parts.append(f'<rect x="62" y="176" width="112" height="100" rx="8" fill="#1a202c" stroke="#718096" stroke-width="3"/>')
    parts.append(code(118, 210, "$ kubectl", GREEN, 13))
    parts.append(code(118, 232, "get pods", GREEN, 13))
    parts.append(text(118, 330, "You, running kubectl", 13, TEXT, weight="bold"))
    parts.append(code(118, 350, "~/.kube/config", AMBER_LIGHT, 12))
    parts.append(text(118, 368, "says which cluster and who you are", 11, MUTED))

    # identity check
    parts.append(arrow(200, 230, 268, 230))
    parts.append(f'<circle cx="320" cy="230" r="58" fill="url(#glow)"/>')
    parts.append(f'<path d="M320,182 L360,198 L360,236 Q360,268 320,284 Q280,268 280,236 L280,198 Z" '
                 f'fill="{shade(PURPLE, -0.3)}" stroke="{PURPLE}" stroke-width="3"/>')
    parts.append(f'<path d="M300,232 L314,248 L342,214" fill="none" stroke="{TEXT}" stroke-width="6" '
                 f'stroke-linecap="round" stroke-linejoin="round"/>')
    parts.append(text(320, 318, "Identity check", 13, TEXT, weight="bold"))
    for i, s in enumerate(("cloud IAM, Entra ID,", "OIDC, or a certificate")):
        parts.append(text(320, 338 + i * 17, s, 11, MUTED))
    parts.append(arrow(372, 230, 452, 230))

    # cluster with namespaces
    parts.append(f'<rect x="465" y="95" width="405" height="320" rx="18" fill="#2d3748" fill-opacity="0.35" '
                 f'stroke="#a0aec0" stroke-opacity="0.6" stroke-width="2"/>')
    parts.append(text(667, 122, "Your company's cluster", 14, TEXT, weight="bold"))
    rooms = (("dev-yourteam", 485, 145, True), ("team-payments", 680, 145, False),
             ("team-search", 485, 285, False), ("kube-system", 680, 285, False))
    for name, x, y, mine in rooms:
        col = GREEN if mine else "#718096"
        parts.append(f'<rect x="{x}" y="{y}" width="170" height="115" rx="12" fill="{col}" '
                     f'fill-opacity="{0.16 if mine else 0.06}" stroke="{col}" stroke-width="{2.5 if mine else 1.5}" '
                     f'stroke-dasharray="{"" if mine else "6 5"}"/>')
        parts.append(code(x + 85, y + 24, name, GREEN if mine else MUTED, 12))
        for k in range(3):
            c = (BLUE, GREEN, BLUE)[k] if mine else "#4a5568"
            parts += box3d(x + 28 + k * 42, y + 88, 26, 16, 24, c, shadow=mine)
        if not mine:
            parts.append(f'<rect x="{x}" y="{y}" width="170" height="115" rx="12" fill="#1a202c" fill-opacity="0.45"/>')
    parts.append(text(570, 272, "your namespace", 12, GREEN, weight="bold"))
    parts.append(text(667, 432, "Other teams' namespaces: reachable only where RBAC grants access", 12, MUTED, italic=True))

    return svg(w, h, "\n".join(parts),
               "On the left, you run kubectl on your laptop; your kubeconfig file says which cluster to reach and "
               "who you are. The request passes an identity check, done by cloud IAM, Microsoft Entra ID, OIDC or "
               "a certificate. On the right, your company's cluster holds four namespaces: dev-yourteam is lit and "
               "holds your Pods, while team-payments, team-search and kube-system are dimmed, reachable only where "
               "role-based access control grants access.")


# 2. Which method does your company use? ----------------------------------------------------------------------------
def which_method():
    w, h = 900, 500
    parts = [common_defs(), panel(15, 15, w - 30, h - 30)]
    parts.append(text(w / 2, 50, "What your platform team handed you decides which tab to read", 16, AMBER_LIGHT, weight="bold"))

    hx, hy = 150, 270
    parts.append(f'<circle cx="{hx}" cy="{hy}" r="70" fill="url(#glow)"/>')
    parts.append(f'<circle cx="{hx}" cy="{hy}" r="34" fill="url(#vball)"/>')
    parts.append(text(hx, hy + 62, "Your setup", 14, TEXT, weight="bold"))
    parts.append(text(hx, hy + 80, "instructions", 14, TEXT, weight="bold"))

    groups = (
        (115, ("aws", "gcloud", "az"), "a cloud CLI to install", "Cloud Provider tab", "EKS · GKE · AKS", GREEN),
        (225, ("https://login…",), "a login page in your browser", "OIDC/SSO Login tab", "single sign-on", GREEN),
        (335, (".crt", ".key"), "certificate files", "Certificate-Based Auth tab", "a signed client cert", GREEN),
        (445, ("config",), "just a kubeconfig file", "Shared Config File tab", "anti-pattern: ask for your own", RED),
    )
    for y, chips, what, tab, sub, col in groups:
        parts.append(f'<path d="M{hx + 34},{hy} C{hx + 120},{hy} {hx + 110},{y - 8} 330,{y - 8}" fill="none" '
                     f'stroke="{col}" stroke-opacity="0.7" stroke-width="3"/>')
        cx = 345
        for c in chips:
            cw = 14 + len(c) * 8
            parts.append(f'<rect x="{cx}" y="{y - 26}" width="{cw}" height="28" rx="6" fill="#1a202c" stroke="{MUTED}"/>')
            parts.append(code(cx + cw / 2, y - 7, c, TEXT, 12))
            cx += cw + 8
        parts.append(text(345, y + 18, what, 12, MUTED, "start", italic=True))
        parts.append(arrow(cx + 10, y - 12, 590, y - 12, col))
        parts += pill(720, y - 12, tab, shade(col, -0.4), wpx=250, size=13, h=36)
        parts.append(text(720, y + 22, sub, 11, RED if col == RED else MUTED, italic=True))

    return svg(w, h, "\n".join(parts),
               "A decision fan. What your platform team's setup instructions handed you decides which tab of this "
               "article to read: a cloud CLI to install (aws, gcloud or az) leads to the Cloud Provider tab for EKS, "
               "GKE or AKS; a login page in your browser leads to the OIDC/SSO Login tab; certificate files ending "
               ".crt and .key lead to the Certificate-Based Auth tab; and just a kubeconfig file leads to the Shared "
               "Config File tab, marked red as an anti-pattern: ask for your own credentials.")


FIGURES = {"connecting.svg": connecting, "which_method.svg": which_method}

if __name__ == "__main__":
    render_all(FIGURES, OUT)
