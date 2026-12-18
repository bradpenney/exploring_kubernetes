---
date: "2026-07-30 10:00"
title: "Kubernetes Efficiency: Runtime, Networking & Scheduling"
description: "Beyond the objects: how the container runtime interface runs containers, how the scheduler picks a Node, and how a cluster app reaches the internet."
---
# Efficiency

!!! tip "Building on Essentials"
    [Essentials](../essentials/overview.md) covers the objects an application's manifests are made of. Efficiency covers the machinery underneath them: the runtime that runs the containers, the scheduler that places them, and the networking that brings real traffic to them.

Essentials treats `kubectl apply` as something that works once the objects are understood. Efficiency asks what makes it work. The `kubelet` doesn't run a container itself; it hands the job to a container runtime through a defined interface. The scheduler filters and scores every Node before picking one, weighing capacity and placement rules. And putting a Service on the internet takes a chain of independent pieces, each reconciled by its own controller: a front door, a certificate, a DNS record.

These are the systems a platform team runs for everyone else, so each article covers how to operate and debug them, not only how to use them.

## Start Here: Architecture & Scheduling

The mechanics underneath every Pod: what starts its containers, and what decides where it runs.

<div class="grid cards two-col" markdown>

-   :material-cog-sync: **[The CRI](container_runtime.md)**

    ---

    The Container Runtime Interface (CRI): how the `kubelet` talks to containerd and CRI-O, and the dockershim history behind why the interface exists.

-   :material-timer-sand: **[The Scheduler](scheduler.md)**

    ---

    Filtering and scoring: how a Pod picks a Node, and why affinity should target a *type* of Node, never one specific Node.

</div>

## Putting It on the Internet

The chain of pieces between a running Pod and a real domain name.

<div class="grid cards two-col" markdown>

-   :material-door: **[Gateway API](networking/gateway_api.md)**

    ---

    The standard front door, with Traefik as the implementation: the successor to Ingress, with separate resources for the platform team and the application teams.

-   :material-certificate: **[cert-manager](networking/cert_manager.md)**

    ---

    Certificates as cluster resources: issued and renewed automatically, with no manually copied `.pem` files.

-   :material-web: **[external-dns](networking/external_dns.md)**

    ---

    DNS records that follow the cluster: names published from Gateway routes and Services, and kept in sync as they change.

</div>

---

## What You'll Take Away

These articles build three skills:

- Tracing a container from `kubectl apply` through the `kubelet`, the CRI and the runtime to a running process
- Explaining why a Pod landed on the Node it did, and predicting where the next one will go
- Standing up a real front door for a cluster app: routing, TLS (Transport Layer Security) and DNS, each reconciled automatically

---

## What's Next?

Start with **[The CRI](container_runtime.md)**: the layer between the object you applied and the process running on a Node.
