---
date: "2026-02-08 15:51"
title: "Kubernetes Pods: The Atomic Unit That Runs Containers"
description: "What a Kubernetes Pod is and why it wraps containers: what they share, sidecars and init containers, the Pod lifecycle, and the kubectl commands to inspect them."
---
# Pods: What Actually Runs Your Application

<!-- PATHWAY_ROADMAP:START -->
<div class="pathway-pills" markdown>
:material-map-marker-path: <span class="pathway-pills__label">Part of a deep dive:</span> [Core Primitives](pods.md){: .pathway-pill }
</div>

??? abstract ":material-map-legend: Consult the map"

    <div class="grid cards" markdown>

    -   :material-cube-outline: __Core Primitives__ — step 1 of 5

        ---

        ← *(first step)* · **you are here** · [Services - Stable Networking for Pods](services.md) →

        [Start the deep dive →](pods.md)

    </div>
<!-- PATHWAY_ROADMAP:END -->

!!! tip "Prerequisites"
    New to Kubernetes? Start with [Day One: Getting Started](../day_one/overview.md) first.

Every application on Kubernetes runs in Pods. A Deployment creates Pods, `kubectl logs` reads from a Pod, `CrashLoopBackOff` describes a container in a Pod, and scaling means more Pods. The Pod is the smallest thing Kubernetes schedules, and most of what's confusing about running containers on Kubernetes (why they get new IP addresses, why local files vanish, why two containers can talk over `localhost`) follows from what a Pod is.

This article covers what a Pod contains, what its containers share, the patterns that put more than one container in a Pod, and the lifecycle a Pod goes through.

!!! info "What You'll Learn"
    By the end of this article, you'll understand:

    - **What a Pod is** and why Kubernetes uses them instead of raw containers
    - **What containers share** inside a Pod (network, storage, lifecycle)
    - **When to use multiple containers** in one Pod (and when not to)
    - **Sidecars and init containers**: helpers that run beside your app, and setup steps that run before it
    - **The Pod lifecycle**: the phases, what each one means, and which statuses signal trouble
    - **The essential `kubectl` commands** for creating, inspecting, and debugging Pods

---

<figure markdown>
![A cluster holds two nodes, each a server, VM or bare metal. Node 1 runs two Pods and Node 2 runs two. Each Pod has its own IP address, such as 10.42.0.5, and holds its containers: one Pod on Node 1 holds two, the app container and a sidecar, which share the Pod's single IP. The Pod is the unit Kubernetes schedules; the node is where the kubelet runs Pods; the cluster is every node under one control plane.](../images/essentials_pods/nesting.svg){ width="900" }
<figcaption>Kubernetes never schedules a bare container. The Pod is the smallest unit it places, and everything in one Pod shares its IP.</figcaption>
</figure>

---

## What Is a Pod?

Outside Kubernetes, with `podman run` or `docker run`, the container is the smallest thing you manage. Kubernetes puts a wrapper around containers, called a **Pod**, and manages that instead.

**The relationship:**

- Your container is your application (the code, the runtime, the dependencies)
- A Pod is the box that holds your container, plus network configuration, storage, and metadata
- Kubernetes schedules, manages, and monitors Pods (not containers directly)

**Think of it like a Linux process:** processes are the unit the operating system manages. Pods are the atomic unit Kubernetes manages. Just like you use `ps` to list running processes, you use `kubectl get pods` to list running Pods. If the Linux side feels unfamiliar, [Processes](https://linux.bradpenney.io/essentials/processes/) on the Linux site covers listing and managing them with `ps`, `top`, and signals.

A Pod can hold one container (most common) or several containers that must run together on the same node.

---

## Why Not Just Manage Containers Directly?

Kubernetes adds the Pod wrapper for one critical reason: **co-location guarantees**.

Imagine you have two containers that must run on the same physical machine to work correctly: a web server and a log collector that reads the web server's log files directly from disk. If Kubernetes managed containers individually, it might schedule them on different nodes. The log collector couldn't find the log files.

A Pod solves this by **guaranteeing all its containers run on the same node**, every time. The scheduler treats the Pod as a single unit and places all of its containers together.

---

## What Containers Share Inside a Pod

Containers inside a Pod share three things:

<div class="grid cards" markdown>

-   :material-lan: **Shared Network**

    ---

    **Why it matters:** The Pod gets one IP address. Every container inside uses `localhost` to talk to the others.

    A web server on port 8080 and a sidecar on port 9090 can communicate on `localhost:8080` and `localhost:9090`, as if they're running on the same machine, because from a network perspective they are.

    **Implication:** No two containers in the same Pod can bind to the same port number.

-   :material-harddisk: **Shared Storage (Volumes)**

    ---

    **Why it matters:** You can attach a volume to a Pod and all containers can read and write to it.

    This is how the sidecar log pattern works: the main container writes logs to `/var/log/app`, the sidecar container reads from the same path. One volume, both containers, same node.

-   :material-timer: **Shared Lifecycle**

    ---

    **Why it matters:** The Pod lives and dies as a unit.

    A Pod is created on one node and stays there until it's deleted; it never moves. Deleting it stops every container in it. Containers inside can restart individually (the `kubelet` restarts one that crashes, in place, without touching the others), but the Pod is created and removed as a whole.

</div>

!!! info "How this actually works under the hood"
    The shared network, and optionally shared inter-process communication (IPC), come from **shared Linux namespaces**: the kernel mechanism covered in [Namespaces and cgroups: How Linux Isolates a Process](https://linux.bradpenney.io/efficiency/namespaces_cgroups/) on the Linux site. When the `kubelet` starts a Pod, the container runtime first creates a tiny `pause` container that holds the Pod's network namespace open; every application container then *joins* that namespace instead of creating its own. That's the mechanism behind "one IP, talk over `localhost`": the containers are in the same network namespace. Shared volumes are mounted into each container's filesystem. Containers don't share a process namespace by default, so `ps` in one won't show the other's processes, unless the Pod sets `shareProcessNamespace: true`.

---

## Pods Are Cattle, Not Pets

Pods are **disposable by design**, and Kubernetes leans on that fact constantly:

- A node fails → its Pods are lost, and their controllers create replacements on healthy nodes
- You roll out a new version → old Pods are deleted, and new Pods with the new code start
- A node runs short of memory, or a higher-priority Pod needs the room → a Pod is evicted, and its controller creates a replacement elsewhere
- Each replacement is a **new Pod**, with a new name and a **new IP address**

That's the property self-healing and rolling updates are built on. Controllers replace Pods rather than repairing them: a Deployment update is "create new Pods, delete old ones", with ordering rules on top.

**The consequence for anything you build:** never address a Pod by its IP, and never keep anything in a Pod you can't afford to lose. Traffic goes through a **Service** ([next article](services.md)), which tracks the current, ready Pods. Files written inside a Pod disappear with it, so anything durable belongs in a volume backed by real storage, a PersistentVolume, or outside the cluster.

!!! warning "Why this matters on a shared cluster"
    Disposable Pods are also what let a shared cluster pack many teams' workloads onto the same nodes, drain a node for maintenance, and evict Pods under pressure. A Pod treated as a pet (fixed by hand with `kubectl exec`, reached by its IP, holding important data on its local disk) breaks the first time a node is drained or a Pod is evicted, and the fix made by hand is lost with it.

---

## Pod Lifecycle

Every Pod is in exactly one **phase**, shown in its `status.phase` field:

| Phase | Meaning | What to Do |
|-------|---------|-----------|
| **Pending** | Pod accepted by cluster, but containers not yet running | Normal during scheduling; wait and watch |
| **Running** | Bound to a node, all containers created, at least one running (or starting, or restarting) | Expected steady state |
| **Succeeded** | All containers exited successfully, and won't be restarted | Normal for Jobs and batch tasks |
| **Failed** | All containers have stopped, at least one in failure, and none will be restarted | Check logs with `kubectl logs --previous` |
| **Unknown** | The Pod's state can't be read, usually because its node isn't responding | Possible node failure; check node status |

A Pod in a crash loop is usually still `Running`: its container keeps restarting, so it never reaches `Failed`.

!!! info "Statuses that aren't phases"
    Much of what appears in the `STATUS` column of `kubectl get pods` (`CrashLoopBackOff`, `ImagePullBackOff`, `ContainerCreating`) isn't a phase. These are *reasons* attached to a container's state, and `kubectl` shows the most telling one in place of the phase. Reading each and finding its cause is covered in [Diagnosing Pod Failure States](pod_failure_states.md).

---

## Creating Pods

You never tell Kubernetes *how* to build a Pod step by step. You write down the Pod you want, a **manifest**, and hand it to the cluster with `kubectl apply`. Kubernetes compares what you asked for against what's actually running and makes reality match. The manifest is a description you keep in Git, so it can be reviewed, reapplied and rolled back. Applying the same file a hundred times gives the same Pod.

!!! warning "`kubectl run` is for experimentation only"
    There *is* an imperative shortcut: `kubectl run nginx --image=nginx:1.21` creates a Pod in a single line. **Use it for nothing but throwaway experiments.** It leaves no manifest behind: nothing in Git, nothing to review, nothing to re-apply, nothing to roll back to. Production runs off committed YAML, not shell history. Everything here is declarative: edit YAML, `kubectl apply`, commit.

### Single-Container Pod

Every Kubernetes manifest (a Pod, a Service, a Deployment, a Secret) is built from the same four top-level keys, so every resource you write is a variation on one skeleton:

- `apiVersion`: which part of the Kubernetes API you're addressing. Core objects such as Pods are in `v1`; others are in named groups such as `apps/v1` (Deployments) or `batch/v1` (Jobs).
- `kind`: *what* you're creating.
- `metadata`: the object's identity: its `name`, its `namespace`, and the `labels` other resources use to find it.
- `spec`: the desired state. Everything specific to this kind of object goes here. (ConfigMaps and Secrets are the exception: they hold `data` instead.)

The simplest Pod worth running is a single `nginx` container:

```yaml title="nginx-pod.yaml" linenums="1"
apiVersion: v1  # (1)!
kind: Pod  # (2)!
metadata:
  name: nginx-pod  # (3)!
  labels:
    app: nginx  # (4)!
spec:
  containers:
  - name: nginx  # (5)!
    image: nginx:1.21  # (6)!
    ports:
    - containerPort: 80  # (7)!
```

1. `v1` is the core API group, home of Pods and Services
2. Tells Kubernetes to create a Pod (not a Deployment or Service)
3. Pod names must be unique within a namespace
4. Labels are how Services and controllers find this Pod
5. Container names must be unique within the Pod
6. Pin a specific version; with `:latest`, two Pods from the same manifest can run different code
7. Records the port the application listens on. It's informational: leaving it out doesn't block traffic, but naming it lets a Service refer to the port by name

`apiVersion`, `kind` and `metadata` are generic: every Kubernetes object has them. What's Pod-specific is each entry in `containers:`, and that maps to one real Go struct: [`Container`, core/v1/types.go](https://github.com/kubernetes/api/blob/v0.36.2/core/v1/types.go#L2908-L3114) in the Kubernetes API source. `name`, `image` and `ports` are three of dozens of fields on it.

A Pod spec for production sets more of them. Two matter on every workload: `resources`, which tells the scheduler what the container needs ([Resource Requests and Limits](resource_requests_limits.md)), and `securityContext`, which sets the user the container runs as and what it's allowed to do ([Configure a Security Context](https://kubernetes.io/docs/tasks/configure-pod-container/security-context/)). This example leaves them out so the four keys stay visible.

Hand it to the cluster:

```bash title="Apply and verify"
kubectl apply -f nginx-pod.yaml
# pod/nginx-pod created

kubectl get pods
# NAME        READY   STATUS    RESTARTS   AGE
# nginx-pod   1/1     Running   0          10s
```

`READY 1/1` means one of the Pod's one containers is ready. A two-container Pod reads `2/2` when healthy; `1/2` means one container is in trouble while the other carries on.

!!! warning "Use Deployments in practice"
    Real workloads don't run as naked Pods, created on their own. A naked Pod has no controller watching it: if it's deleted, evicted, or its node fails, nothing recreates it. A [Deployment](deployments.md) adds that reconcile loop, which is why workloads are always managed by a controller.

---

## Multi-Container Patterns

Co-location is the whole reason a Pod can safely hold more than one container: two processes that must share a filesystem or a network namespace can only get that guarantee from being in the same Pod, not from being scheduled onto the same node by luck.

### Sidecar Pattern

A **sidecar** is a helper container that supports the main application without being part of it: shipping its logs, proxying its traffic, reloading its configuration.

Kubernetes has a dedicated form for this, stable since version 1.33: a sidecar is declared under `initContainers` with `restartPolicy: Always`. That one setting changes how the container behaves. An ordinary init container runs to completion before the app starts; a sidecar starts before the app and then **keeps running** beside it for the life of the Pod. It's also stopped *after* the app on shutdown, so it can still ship the app's last log lines, and it doesn't keep a Job's Pod alive once the main work is done.

In the manifest below, each container's definition begins with a `- name:` line (highlighted): everything indented beneath it belongs to that container.

```yaml title="web-with-log-sidecar.yaml" linenums="1" hl_lines="9 17"
apiVersion: v1
kind: Pod
metadata:
  name: web-with-logger
  labels:
    app: web
spec:
  initContainers:
  - name: log-sidecar  # (1)!
    image: busybox:1.37
    restartPolicy: Always  # (2)!
    command: ['sh', '-c', 'tail -F /logs/access.log']  # (3)!
    volumeMounts:
    - name: shared-logs
      mountPath: /logs
  containers:
  - name: web-server  # (4)!
    image: nginx:1.21
    ports:
    - containerPort: 80
    volumeMounts:
    - name: shared-logs
      mountPath: /var/log/nginx  # (5)!
  volumes:
  - name: shared-logs  # (6)!
    emptyDir: {}
```

1. The sidecar: declared as an init container, so it starts first
2. `Always` is what makes it a sidecar rather than a one-off setup step: it keeps running, and is restarted if it exits
3. `tail -F` waits for the file to appear, then prints each new line; `kubectl logs web-with-logger -c log-sidecar` shows them
4. The main container, which runs the application
5. Mounting the volume here hides the image's own `/var/log/nginx`, which sends logs straight to the container's output, so `nginx` writes real log files into the shared volume instead
6. `emptyDir` is a temporary directory that exists for the lifetime of the Pod; both containers can read and write it

**Key insight:** the two containers only share a directory. The web server doesn't know the sidecar exists, and the sidecar doesn't need to understand `nginx`: it follows a file.

**When to use sidecars:** log shipping, metrics collection, configuration reloading, and network proxies such as the Envoy proxies a service mesh adds to every Pod. Older manifests put sidecars in `containers:` alongside the app; that still works, but without the start-first, stop-last ordering.

---

## Init Containers

Ordinary init containers, the ones without `restartPolicy: Always`, are setup steps. They run **before** the application containers, one at a time, in order; each must exit successfully before the next starts, and the application containers start only after all of them have. If one fails, the `kubelet` retries it (unless the Pod's `restartPolicy` is `Never`, in which case the Pod fails), and the application doesn't start until it succeeds.

**Common use cases:**

- Wait for a dependency (a cache, a message broker, a backend API) to exist
- Prepare a file the application needs at startup: fetch a certificate bundle, or render a configuration file into a shared volume
- Fix up a shared volume before the application uses it, such as setting its permissions

One job that looks like a fit isn't: running a database schema migration. Every replica runs its own init containers, so three replicas would run the migration three times at once. Migrations belong in a single Job, run once per release.

```yaml title="app-with-init.yaml" linenums="1"
apiVersion: v1
kind: Pod
metadata:
  name: app-with-init
spec:
  initContainers:
  - name: wait-for-cache  # (1)!
    image: busybox:1.37
    command: ['sh', '-c', 'until nslookup redis-svc; do echo waiting for cache; sleep 2; done']  # (2)!

  containers:
  - name: my-app  # (3)!
    image: registry.example.com/my-team/my-app:1.0.0
```

1. This init container runs first, before `my-app` starts
2. Loops until the name `redis-svc` resolves in DNS, which happens once a Service of that name exists. It doesn't prove the cache is answering, only that its Service is there
3. Starts only after every init container has exited successfully

**In `kubectl get pods`:** while init containers run, `STATUS` shows `Init:0/1` (none of one finished) instead of `Running`. A Pod that stays there is waiting on its init container, and `kubectl logs app-with-init -c wait-for-cache` shows what it's waiting for.

An application that retries its own connections on startup doesn't need a wait-for init container at all, and copes better when the dependency goes away later too.

---

## Working with Pods: Essential kubectl Commands

Four groups of commands cover daily work with Pods, ordered by how much each can affect:

<div class="grid cards" markdown>

-   :material-eye: **Viewing Pods**

    ---

    ✅ **Safe (Read-Only)**

    ```bash title="List and inspect pods"
    kubectl get pods  # (1)!
    kubectl get pods -o wide  # (2)!
    kubectl describe pod nginx-pod  # (3)!
    kubectl get pods --watch  # (4)!
    ```

    1. List the Pods in the current namespace.
    2. Adds each Pod's IP address and node.
    3. Everything about one Pod: containers, resources, conditions, and recent events.
    4. Keeps running, printing a new line whenever a Pod changes.

-   :material-text-box-outline: **Reading Logs**

    ---

    ✅ **Safe (Read-Only)**

    ```bash title="View container logs"
    kubectl logs nginx-pod  # (1)!
    kubectl logs nginx-pod --follow  # (2)!
    kubectl logs nginx-pod --previous  # (3)!
    kubectl logs web-with-logger -c web-server  # (4)!
    kubectl logs web-with-logger -c log-sidecar
    ```

    1. Current logs.
    2. Follow (stream in real time, like `tail -f`).
    3. Logs from the container's previous run, the one that crashed (for `CrashLoopBackOff`).
    4. A specific container in a multi-container pod.

-   :material-console: **Executing Commands**

    ---

    ⚠️ **Caution: you're running commands inside a live container**

    ```bash title="Execute commands in a running pod"
    kubectl exec nginx-pod -- ls /usr/share/nginx/html  # (1)!
    kubectl exec -it nginx-pod -- /bin/bash  # (2)!
    exit  # (3)!
    ```

    1. Run a one-off command.
    2. Open an interactive shell (if the container has `bash`/`sh`).
    3. Exit the shell.

    !!! tip "Not all containers have a shell"
        Minimal images (distroless, or built `FROM scratch`) may have no `bash` or `sh`. Try `/bin/sh` if `/bin/bash` fails. For an image with neither, `kubectl debug` attaches a temporary container that brings its own tools, an *ephemeral container*; the official [Debug Running Pods](https://kubernetes.io/docs/tasks/debug/debug-application/debug-running-pod/) guide shows how.

-   :material-delete-outline: **Deleting Pods**

    ---

    🚨 **DANGER (Destructive): the Pod and its local data are gone**

    ```bash title="Delete a pod"
    kubectl delete pod nginx-pod  # (1)!
    kubectl delete -f nginx-pod.yaml  # (2)!
    ```

    1. Delete by name.
    2. Delete using the file you applied.

    !!! info "Managed pods recreate automatically"
        If a Deployment or ReplicaSet created the Pod, a replacement starts immediately, with a new name. To remove the workload, delete (or scale down) its controller instead.

</div>

---

## The One-Container-Per-Pod Rule

A Pod can hold several containers, but the default is one application container per Pod, plus any sidecars the platform adds.

Put more than one application container in a Pod only when:

- The containers must run on the same node (shared filesystem, inter-process communication)
- They have the same lifecycle: one shouldn't run without the other
- They're so tightly coupled that deploying them separately would be operationally painful

**Scaling means more Pods.** To handle more traffic, run more copies of the Pod, not more containers inside one. A second web server container in the same Pod would share the first one's node and IP address, and couldn't even listen on the same port. Running more copies is what a Deployment's replica count is for.

---

## Practice Exercises

??? question "Exercise 1: Shared Network, Containers Talking to Each Other"
    Container A runs your web server on port 8080. Container B is a health-check sidecar. Both are in the same Pod. How does Container B send an HTTP request to Container A?

    ??? tip "Solution"
        Container B sends the request to `localhost:8080`.

        All containers in a Pod share one network namespace, so they reach each other on `localhost`, as two processes on the same machine would. No Service or Pod IP is involved.

??? question "Exercise 2: Scaling, Pod or Container?"
    Your web server Pod is receiving too much traffic. You want to handle more requests. Should you:

    A. Add a second web server container inside the same Pod
    B. Create a second Pod running the same web server

    ??? tip "Solution"
        **B. Create a second Pod.**

        Kubernetes scales horizontally, by adding Pods: each one can land on a different node and gets its own IP address. A second container in the same Pod would share the first one's node and IP, couldn't listen on the same port, and would fail together with it.

        Running and maintaining a number of identical Pods is what a [Deployment](deployments.md) does.

??? question "Exercise 3: Deploy, Inspect, and Debug"
    Create the `nginx-pod.yaml` from this article, apply it, and answer these questions using only `kubectl` commands:

    1. What node is the Pod running on?
    2. What is the Pod's IP address?
    3. What is the exact container image being used?
    4. What events occurred when the Pod started?

    ??? tip "Solution"
        ```bash title="Inspect the Pod"
        kubectl apply -f nginx-pod.yaml  # (1)!
        kubectl get pods -o wide  # (2)!
        kubectl describe pod nginx-pod  # (3)!
        ```

        1. Apply the pod.
        2. Questions 1 and 2 (node and IP): the output includes `NODE` and `IP` columns.
        3. Questions 3 and 4 (image and events): the `Containers:` section shows the image; the `Events:` section at the bottom shows the startup sequence.

        The `Events:` section of `kubectl describe` is the first place to look when a Pod misbehaves: it lists, in order, what happened to the Pod and why. Events are kept for about an hour, so look soon after the problem.

---

## Quick Recap

| Concept | What to Know |
|---------|-------------|
| **Pod** | The smallest unit Kubernetes manages; wraps one or more containers |
| **Co-location** | All containers in a Pod always run on the same node |
| **Shared network** | Containers in a Pod communicate via `localhost`; Pod gets one IP |
| **Shared storage** | Volumes mounted in a Pod are accessible by all containers |
| **Disposable** | Pods are replaced, not repaired; each replacement gets a new name and IP |
| **Sidecar** | A helper container declared under `initContainers` with `restartPolicy: Always`: starts first, runs beside the app |
| **Init containers** | Setup steps that run in order before the app; each must succeed for the app to start |

## What's Next?

Pods come and go, and their IP addresses change with them, so nothing should connect to a Pod directly. A Service gives a changing set of Pods one stable address.

**Next:** [Services: Stable Networking for Pods](services.md): how a Service finds its Pods, routes traffic to the ready ones, and lets the parts of an application find each other by name.

---

## Further Reading

### Official Documentation

- [Kubernetes Docs: Pods](https://kubernetes.io/docs/concepts/workloads/pods/) - Complete Pod reference
- [Pod Lifecycle](https://kubernetes.io/docs/concepts/workloads/pods/pod-lifecycle/) - Phases, conditions, and container states
- [Init Containers](https://kubernetes.io/docs/concepts/workloads/pods/init-containers/) - How init containers work and when to use them
- [Sidecar Containers](https://kubernetes.io/docs/concepts/workloads/pods/sidecar-containers/) - The native sidecar form, and how it starts and stops relative to the app

### Deep Dives

- [The Distributed System Toolkit: Patterns for Composite Containers](https://kubernetes.io/blog/2015/06/the-distributed-system-toolkit-patterns/) - The sidecar, ambassador, and adapter patterns from Kubernetes creator Brendan Burns
- [Resource Management for Pods and Containers](https://kubernetes.io/docs/concepts/configuration/manage-resources-containers/) - How requests and limits work, from the official docs

### Related Learning

- [Processes](https://linux.bradpenney.io/essentials/processes/) - Listing and managing Linux processes with `ps`, `top`, and signals: the operating-system parallel to managing Pods
- [Finite State Machines](https://cs.bradpenney.io/efficiency/finite_state_machines/) - Pod phases (Pending → Running → Succeeded or Failed) form a finite state machine, and the formal model explains why some transitions can't happen
- [Why HTTP APIs Forget You: Statelessness](https://cs.bradpenney.io/efficiency/web/http_statelessness/) - Why Pods can be disposable at all: a stateless app keeps no per-request memory, so any replica can serve any request and a lost Pod costs nothing

### Related Articles

- [Services: Stable Networking for Pods](services.md) - How to access Pods reliably as they come and go
- [Day One Overview](../day_one/overview.md) - The deployment skills that Pods are built on

