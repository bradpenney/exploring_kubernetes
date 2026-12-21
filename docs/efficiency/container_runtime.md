---
date: "2026-07-14 09:00"
title: "The CRI: How kubelet Talks to Container Runtimes"
description: "How kubelet talks to containerd or CRI-O through the CRI: the interface, the dockershim history, and the full path from apply to a running container."
---
# The CRI: How kubelet Actually Talks to Container Runtimes

<!-- PATHWAY_ROADMAP:START -->
<div class="pathway-pills" markdown>
:material-map-marker-path: <span class="pathway-pills__label">Part of a deep dive and a pathway:</span> [Architecture](../essentials/architecture.md){: .pathway-pill } [How Modern Software Really Runs on a CPU](https://bradpenney.io/pathways/cpu-to-cluster){: .pathway-pill }
</div>

??? abstract ":material-map-legend: Consult the map"

    <div class="grid cards two-col" markdown>

    -   :material-sitemap: __Architecture__ — step 2 of 3

        ---

        ← [How a Kubernetes Cluster Is Built](../essentials/architecture.md) · **you are here** · [The Kubernetes Scheduler: How a Pod Picks a Node](scheduler.md) →

        [Start the deep dive →](../essentials/architecture.md)

    -   :material-chip: __How Modern Software Really Runs on a CPU__ — step 12 of 16

        ---

        ← [Kubernetes Architecture](https://k8s.bradpenney.io/essentials/architecture/) · **you are here** · [The Kubernetes Scheduler](https://k8s.bradpenney.io/efficiency/scheduler/) →

        [Start the pathway →](https://bradpenney.io/pathways/cpu-to-cluster)

    </div>
<!-- PATHWAY_ROADMAP:END -->

!!! tip "Prerequisites"
    This builds on [Essentials: Architecture](../essentials/architecture.md); read that first if "control plane," "node," and "`kubelet`" aren't solid ground yet. It picks up where that article's runtime callout left off.

When Kubernetes 1.24 removed "Docker support" in 2022, many teams braced for broken clusters, and almost nothing broke. Most clusters run on `containerd`, some on `CRI-O`, a few on sandboxed runtimes, and the `kubelet` doesn't need to know which: it talks to all of them through one interface. That interface, and what sits below it, is the subject here.

!!! info "What You'll Learn"
    - **What the CRI specifies:** the two services the `kubelet` calls, not a vague "runtime API"
    - **Why it exists:** the history of Docker built into the `kubelet`, and what forced the boundary
    - **The dockershim story:** how Kubernetes kept running on Docker for years, and why that shim was removed
    - **The full path from `kubectl apply` to a running process:** `kubelet` → CRI → runtime → OCI runtime → kernel
    - **The runtimes you'll meet:** `containerd`, `CRI-O`, and sandboxed runtimes like gVisor and Kata
    - **How to inspect the runtime layer directly** with `crictl`, and why its access is root on the node

---

<figure markdown>
![A stack of four layers, each speaking one interface to the next. The kubelet, the node agent, makes CRI gRPC calls such as RunPodSandbox and CreateContainer to the container runtime, containerd or CRI-O; Kubernetes ends there, and any CRI runtime can be swapped in. The runtime hands an OCI runtime spec, a bundle of config.json and a root filesystem, to the OCI runtime, runc or crun. That makes system calls such as clone() and cgroup writes, and the kernel takes over: Linux namespaces and cgroups isolate your container's process.](../images/efficiency_container_runtime/runtime_stack.svg){ width="900" }
<figcaption>Kubernetes stops at the CRI. Below it, any conforming runtime can do the work, and the kernel does the actual isolating.</figcaption>
</figure>

---

## The Interface, Not the Implementation

The **Container Runtime Interface (CRI)** is an API defined in gRPC (a remote procedure call framework: typed requests and responses over HTTP/2), served on a Unix socket on each node. It has two services:

- **`RuntimeService`:** the Pod and container lifecycle: create a Pod sandbox, create, start, stop and remove containers, run `exec` sessions, report status.
- **`ImageService`:** pulling, listing and removing container images on the node.

That's the whole contract. The `kubelet` is written against these two services and nothing else, so whatever process implements them (`containerd`, `CRI-O`, or something else) is a valid Kubernetes container runtime. The `kubelet` never links a runtime's libraries or shells out to its command line; it makes gRPC calls and gets structured answers back.

Kubernetes uses the same pattern elsewhere: the Container Network Interface (CNI) for Pod networking, and the Container Storage Interface (CSI) for volumes. Each is a hard boundary, with competing implementations behind it.

## Why This Existed: The Docker Problem

It wasn't always this clean. Early Kubernetes had Docker's control logic **built directly into the `kubelet`**: no interface, just calls to the Docker daemon. That worked while Docker was the only serious container runtime.

Then **`rkt`** (CoreOS's container runtime) arrived wanting first-class support, and was wired into the `kubelet` as a second special case. Rather than add one runtime after another, the project drew a boundary: the **CRI arrived in Kubernetes 1.5** (December 2016), and every runtime, Docker included, was expected to sit behind it from then on.

Docker didn't speak the CRI itself, so Kubernetes shipped **`dockershim`**: a translation layer built into the `kubelet` that spoke the CRI on one side and the Docker API on the other, so existing Docker-based clusters kept working. The shim outlived every plan for it: it was deprecated in 1.20 and not removed until **Kubernetes 1.24** (May 2022), more than five years after the CRI arrived, because a compatibility layer most of the world's clusters depended on isn't something to rip out in a hurry.

!!! warning "What the dockershim removal actually broke"
    Nothing that used the CRI. What broke were tools that reached *past* Kubernetes to the Docker daemon on a node: continuous integration (CI) pipelines that built images by mounting the Docker socket, some monitoring agents, and `docker ps` habits when debugging a node. Images built with Docker kept working, since they're standard OCI images. The lesson generalizes: at the node level, know which layer you're touching.

## The Full Path From `kubectl apply` to a Running Process

Joined to the control-plane picture from [Architecture](../essentials/architecture.md) and [Pods](../essentials/pods.md), the whole chain is:

1. `kubectl apply` sends the manifest to the **API server**, which stores it in `etcd` as desired state.
2. The **scheduler** assigns the Pod to a node.
3. The **`kubelet`** on that node, watching the API server for Pods assigned to it, calls `RunPodSandbox` over the CRI.
4. The **runtime** (`containerd` or `CRI-O`) creates the sandbox: the Pod's shared network namespace, usually held open by the small "pause" container from the [Pods article](../essentials/pods.md#what-containers-share-inside-a-pod).
5. For each container, the `kubelet` makes sure the image is present (`PullImage` on the `ImageService`), then calls `CreateContainer` and `StartContainer`.
6. The runtime hands off to an **OCI runtime** (usually `runc`, sometimes `crun`), which does the low-level work: creating [Linux namespaces and cgroups](https://linux.bradpenney.io/efficiency/namespaces_cgroups/), setting up the root filesystem, and starting the container's entrypoint.
7. Status flows back up the chain; the `kubelet` reports it to the API server, which is what `kubectl get pods` reads.

Every "container runtime" you'll hear named (`containerd`, `CRI-O`) does steps 4 to 6: implementing the CRI above, and driving an OCI runtime below. OCI is the Open Container Initiative, whose runtime specification is a separate standard from the CRI, for a separate problem. The CRI answers "how does an orchestrator talk to a runtime?"; the OCI runtime specification answers "how does a runtime build a container?"

## Runtimes You'll Actually See

=== "containerd"

    The **default runtime** on the major managed services (Google's GKE, Amazon's EKS, Microsoft's AKS) and on most on-prem distributions, including k0s and k3s. A graduated Cloud Native Computing Foundation (CNCF) project, originally extracted from Docker itself. Without a specific reason to choose something else, it's the default to choose.

=== "CRI-O"

    Built to implement the CRI and nothing more: no image building, no command line meant for people, just the surface Kubernetes needs. The default on OpenShift. Its scope is deliberately small, which means a smaller attack surface, and means it isn't a general-purpose container tool outside Kubernetes (that's what Podman, from the same ecosystem, is for).

=== "Sandboxed runtimes (gVisor, Kata)"

    For workloads that need stronger isolation than a shared kernel gives, such as untrusted code from many tenants. gVisor answers the container's system calls with its own kernel written in Go, running in user space, so the host kernel sees far fewer of them; Kata runs each Pod inside a lightweight virtual machine with its own kernel. Both plug in below `containerd` or `CRI-O`, so the `kubelet` drives them through the same CRI. A Pod selects one with `runtimeClassName`, naming a `RuntimeClass` object, without reconfiguring the node.

## Debugging at the Runtime Layer

`kubectl` answers "what does the cluster think is happening?" Sometimes the question is "what does this node's runtime actually have?", and a Pod stuck in `ContainerCreating` with vague events is the classic case. `crictl` is a command-line client that speaks the CRI directly, the same calls the `kubelet` makes, run on the node itself (usually with `sudo`, since the socket belongs to root):

⚠️ **Caution (Read-Only, but Root on the Node):** these commands change nothing, but the access they need is full control of the node; see the danger box below.

```bash title="Inspect containers directly through the runtime"
sudo crictl pods                     # Pod sandboxes on this node
sudo crictl ps -a                    # containers, including exited ones
sudo crictl images                   # images present on this node
sudo crictl logs <container-id>
sudo crictl inspect <container-id>   # low-level state: mounts, namespaces, OCI config
```

What it shows can disagree with `kubectl get pods`, and the disagreement is the clue: a sandbox the API server never heard of, or a container that exited with an error the events summarized away.

!!! danger "The CRI socket is root on the node"
    Nothing guards the CRI socket except file permissions. Anyone who can reach it can start a privileged container with the host's filesystem mounted, which is full control of the node and every Pod on it, with no Kubernetes role-based access control (RBAC) or admission policy in the way. Treat node access, and any Pod that mounts the runtime socket through a `hostPath` volume, as granting root. `kubectl debug node/<name>` opens a shell on a node for exactly this kind of work, and its permission belongs only to the platform team.

## Practice Exercises

??? question "Exercise 1: Which Layer Broke?"
    A Pod is stuck in `ContainerCreating`. `kubectl describe pod` shows an event beginning "failed to create containerd task". Which layer does that error come from: the API server, the scheduler, the `kubelet`, or the container runtime?

    ??? tip "Solution"
        **The container runtime**, and often the layer below it. The scheduler placed the Pod and the `kubelet` made its CRI call; the failure is inside `containerd` as it builds the container. The full message usually continues with "OCI runtime create failed" and `runc`'s own error (a missing entrypoint binary, a bad mount), which places it one step further down. `crictl ps -a` and `crictl inspect` on the node show the detail that the event cuts short.

??? question "Exercise 2: Two Standards, Not One"
    A colleague says "containerd implements the OCI spec so Kubernetes can talk to it." What's imprecise about that sentence?

    ??? tip "Solution"
        It conflates two separate standards. `containerd` implements the **CRI** so the *`kubelet`* can talk to it: the orchestrator-facing interface. `containerd` then *drives* `runc`, which implements the **OCI runtime specification**, a lower-level standard for how a container is built. `containerd` sits in the middle, speaking one standard upward and using another downward.

## Quick Recap

| Concept | What to Know |
|---|---|
| **CRI** | The gRPC interface (`RuntimeService` and `ImageService`) the `kubelet` uses to talk to any runtime |
| **Why it exists** | Kubernetes 1.5 drew a boundary instead of building runtimes into the `kubelet` one by one |
| **`dockershim`** | The Docker-to-CRI translation layer that let Docker clusters keep working; removed in 1.24 |
| **OCI runtime spec** | A separate standard for how a runtime actually builds a container (namespaces, cgroups) |
| **`containerd` / `CRI-O`** | Implement the CRI, then drive an OCI runtime like `runc` underneath |
| **RuntimeClass** | How you select a non-default runtime (e.g., a sandboxed one) per Pod |
| **`crictl`** | Talks to the runtime directly on a node; access to the CRI socket is root on that node |

## What's Next?

That's the full chain from a manifest to a running Linux process. Step 6 is also where a container's `resources` become kernel settings: [Resource Requests and Limits](../essentials/resource_requests_limits.md) covers what the runtime writes into those cgroups, and what the kernel does with them.

**Next:** [The Kubernetes Scheduler](scheduler.md): step 2 of the chain, and how it decides which node a Pod lands on.

---

## Further Reading

### Official Documentation

- [Container Runtime Interface (CRI)](https://kubernetes.io/docs/concepts/architecture/cri/) - The official CRI overview
- [Dockershim Removal FAQ](https://kubernetes.io/blog/2022/02/17/dockershim-faq/) - What changed in 1.24 and why
- [RuntimeClass](https://kubernetes.io/docs/concepts/containers/runtime-class/) - Selecting a runtime per Pod

### Deep Dives

- [containerd](https://containerd.io/) - The CNCF graduated runtime used by most managed Kubernetes
- [crictl user guide](https://kubernetes.io/docs/tasks/debug/debug-cluster/crictl/) - Debugging Kubernetes nodes with `crictl`
- [CRI-O](https://cri-o.io/) - The minimal, Kubernetes-only runtime used by OpenShift
- [OCI Runtime Specification](https://github.com/opencontainers/runtime-spec) - The standard `runc` and `crun` implement

### Related Learning

- [Namespaces and cgroups: How Linux Isolates a Process](https://linux.bradpenney.io/efficiency/namespaces_cgroups/) - What `runc` is actually building when it constructs a container, explained from first principles
- [What Is a Container, Really?](https://containers.bradpenney.io/day_one/what_is_a_container/) - The container concept itself, independent of Kubernetes

### Related Articles

- [Essentials: Architecture](../essentials/architecture.md) - Control plane, nodes, and where the runtime fits
- [Pods Deep Dive](../essentials/pods.md) - The shared-namespace mechanics this article's "pause container" reference builds on
