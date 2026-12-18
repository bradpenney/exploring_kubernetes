---
date: "2025-07-13 07:55"
title: Developer to Platform Engineer Guide
description: A practical journey through Kubernetes for developers and platform engineers. Learn core concepts, kubectl, and Helm through real-world scenarios.
---
<img src="images/exploring_kubernetes.png" alt="Exploring Kubernetes" class="img-responsive-right" width="300">

# Exploring Kubernetes

**From first deployment to production operations.**

Kubernetes usually reaches a developer as the platform their code is about to be deployed to. This site starts at "what is this?", goes through deploying a first application, and continues into how clusters work and how they're run in production. Each tier builds on the one before, so start at the level that matches what you already know.

---

## 🏥 Day One: Getting Started

**Start here if Kubernetes is new to you.** Two articles set the foundation, then you choose the deployment path that matches how your team works:

- [Day One Overview](day_one/overview.md) — your roadmap and what to expect
- [What Is Kubernetes?](day_one/what_is_kubernetes.md) — the problem it solves and why companies adopt it

<div class="grid cards" markdown>

-   :material-code-braces: **Path 1: From Scratch (`kubectl`)**

    ---

    You're learning the fundamentals, or your team deploys plain YAML manifests. Write Deployment and Service manifests, apply them with `kubectl`, and understand Pods and Services from first principles.

    [:octicons-arrow-right-24: Start the kubectl path](day_one/kubectl/access.md)

-   :material-package-variant: **Path 2: Using Helm**

    ---

    Your pipeline deploys with Helm (a package manager whose packages, called charts, bundle Kubernetes manifests), or you're installing vendor software such as Prometheus or Grafana from its published chart. Deploy and customize with `values.yaml`, and see what Helm creates underneath.

    [:octicons-arrow-right-24: Start the Helm path](day_one/helm/access.md)

</div>

!!! tip "Both paths converge at Essentials"
    Whether you start with plain `kubectl` or with Helm, you end in the same place: running Pods, stable Services, and the skills to deploy and debug them.

---

## How It's Organized

Three tiers follow Day One. Essentials and Efficiency each have an overview page describing exactly what's inside.

<div class="grid cards two-col" markdown>

-   :material-package-variant: **[Essentials](essentials/overview.md)**

    ---

    What each building block *is* and why it's built this way: Cluster Architecture, Core Primitives (Pods, Services, ConfigMaps, Namespaces, Labels), Networking, Workloads, and Troubleshooting.

-   :material-lightning-bolt: **[Efficiency](efficiency/overview.md)**

    ---

    The platform underneath: the Container Runtime Interface (CRI, how Kubernetes hands containers to the software that runs them), the scheduler, and putting a cluster app on the real internet with Gateway API (routing traffic in), cert-manager (certificates) and external-dns (DNS records).

-   :material-target: **Mastery** *(in progress)*

    ---

    Production Kubernetes: Storage & State, Scheduling & Security, and Production Operations, for running clusters that other teams depend on.

</div>

## Deep Dives

A Deep Dive follows one topic from its first article to its last without leaving this site:

<div class="grid cards" markdown>

-   :material-map-marker-path: **[Deep Dives](https://bradpenney.io/deep-dives#kubernetes)**

    ---

    Ordered reading series for Core Primitives, Networking, Workloads and Architecture. The list lives on bradpenney.io, and every step in these series is an article on this site.

</div>

---

**Ready to start?** Begin with the **[Day One Overview](day_one/overview.md)** to pick your deployment path, or jump straight to **[Essentials](essentials/overview.md)** if you're already comfortable with `kubectl`.

## Part of the BradPenney.io Network

This site is part of a family of progressive technical learning resources:

- [Exploring Containers](https://containers.bradpenney.io) — what a container is, before Kubernetes schedules it
- [Exploring GitOps](https://gitops.bradpenney.io) — how changes reach a production cluster from Git
- [Exploring Linux](https://linux.bradpenney.io) — the kernel features (namespaces, cgroups) every container runs on
- [Exploring Networking](https://networking.bradpenney.io) — how traffic reaches Services and Ingress on the wire

## Subscribe by RSS

New articles publish straight to the [RSS feed](https://k8s.bradpenney.io/feed_rss_created.xml) — no algorithm, no email required.

<a href="https://iheartrss.com/"><img src="https://iheartrss.com/iheartrss-dark.svg" alt="I ♥ RSS" width="88" height="31"></a>
