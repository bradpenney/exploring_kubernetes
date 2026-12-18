---
date: "2026-02-08 15:51"
title: "Kubernetes Essentials: Primitives, Workloads & Networking"
description: "The Kubernetes objects every practitioner uses: Pods, Services, configuration, namespaces, labels and Deployments, with the design behind each and its effect on a shared cluster."
---
# Essentials

!!! tip "Building on Day One"
    Day One got an application running. Essentials covers what each object behind it actually *is*, why it's designed the way it is, and what it affects on a cluster shared with other teams.

Every Kubernetes object is a record of what someone wants, and a controller works continuously to make the cluster match it. Each object in this tier is a particular case of that pattern: a Pod records which containers should run together, a Service records which Pods should share an address, a Deployment records which version should be running and how many copies. Once the pattern is familiar, the more advanced objects (StatefulSets, Gateways, operators) read as combinations of these.

The articles assume you've deployed something and want to know how it works underneath, and they include the operational side: what each object costs the cluster, and what a mistake with it breaks.

## Start Here: Core Primitives

These five objects are the ones everything else is built from. Read them in order: each article uses the ones before it.

<div class="grid cards two-col" markdown>

-   :material-cube: **[Pods](pods.md)**

    ---

    What actually runs your container, and why Kubernetes schedules Pods rather than containers.

-   :material-lan: **[Services](services.md)**

    ---

    A stable address for Pods that come and go, and how a selector keeps it pointed at the current ones.

-   :material-file-cog: **[ConfigMaps & Secrets](config_and_secrets.md)**

    ---

    Configuration and credentials kept out of the image, and what a Secret does and doesn't protect.

-   :material-fence: **[Namespaces](namespaces.md)**

    ---

    How a cluster is divided between teams, with quotas and default resource limits.

-   :material-tag-multiple: **[Labels & Selectors](labels_selectors.md)**

    ---

    The query layer that connects Services, controllers and policies to the right Pods.

</div>

## The Rest of Essentials

Four more groups build on the primitives:

<div class="grid cards two-col" markdown>

-   :material-sitemap: **[Architecture](architecture.md)**: the control plane and the nodes, and the reconcile loop that connects them

-   :material-lan: **[Networking](loadbalancer_services.md)**: LoadBalancer Services, in the cloud and on your own hardware, and reading the Ingress you inherited

-   :material-cog-sync: **[Workloads](deployments.md)**: Deployments, ReplicaSets, Jobs and CronJobs, resource requests and limits, and health probes

-   :material-stethoscope: **[Troubleshooting](pod_failure_states.md)**: reading a Pod's failure state and finding its cause

</div>

---

## What You'll Take Away

The goal is a model of the system that makes its behavior predictable, so that `kubectl apply` does what you expected and you can say why when it doesn't. By the end you'll be able to:

- Explain why Kubernetes wraps containers in Pods, and what that costs and buys you
- Debug Service networking down to endpoints and DNS when it breaks
- Keep configuration and credentials out of your images, and know what a Secret does and doesn't protect
- Use namespaces, quotas and limits as the multi-tenancy controls they are
- Use labels and selectors as the query layer that connects the whole system

---

## A Note on Shared Clusters

On a shared cluster, your namespace sits beside other teams' namespaces, and all of their Pods run on the same nodes. That changes how to think about every object here.

!!! info "Blast radius, not reassurance"
    Most of what you create is scoped to one namespace, so most mistakes stay inside it. Some don't:

    - **Resource requests are shared-node arithmetic.** The scheduler places Pods by what they request. A Pod that requests nothing is placed as if it uses nothing, and when a node runs short of memory, the node evicts Pods to recover: first those using more than they requested, which can include other teams' Pods.
    - **Deleting a namespace deletes everything in it**, with no undo.
    - **Selectors match by label, not by owner.** A selector that's too broad sends traffic to, or counts, Pods that belong to something else.

    Throughout Essentials, safety is described this way: what breaks, who it affects, and how to recover.

---

## What's Next?

Start with the object everything else exists to run.

**Next:** **[Pods](pods.md)**: what a Pod actually is, why Kubernetes schedules Pods instead of containers, what containers share inside one, the Pod lifecycle, and the commands for inspecting Pods.
