---
date: "2026-07-26 10:45"
title: "Diagnosing Pod Failure States in Kubernetes"
description: "What CrashLoopBackOff, Pending, ImagePullBackOff and OOMKilled mean in kubectl get pods, and the command that takes each one from symptom to cause."
---
# Diagnosing Pod Failure States

<!-- PATHWAY_ROADMAP:START -->
<div class="pathway-pills" markdown>
:material-map-marker-path: <span class="pathway-pills__label">Part of a pathway:</span> [How Modern Software Really Runs on a CPU](https://bradpenney.io/pathways/cpu-to-cluster){: .pathway-pill }
</div>

??? abstract ":material-map-legend: Consult the map"

    <div class="grid cards" markdown>

    -   :material-chip: __How Modern Software Really Runs on a CPU__ — step 15 of 17

        ---

        ← [Resource Requests and Limits](https://k8s.bradpenney.io/essentials/resource_requests_limits/) · **you are here** · [Your Flux Workflow](https://gitops.bradpenney.io/day_one/your_flux_workflow/) →

        [Start the pathway →](https://bradpenney.io/pathways/cpu-to-cluster)

    </div>
<!-- PATHWAY_ROADMAP:END -->

Most Pod problems announce themselves in the `STATUS` column of `kubectl get pods`, as one of a handful of words. Each maps to a small set of causes and one command that tells them apart, so reading the status correctly is most of the diagnosis.

The column mixes two things. Sometimes it shows the Pod's *phase* (`Pending`, `Running`; see [Pods](pods.md) for the lifecycle); more often, when something's wrong, it shows the *reason* one container is waiting or last stopped (`CrashLoopBackOff`, `ImagePullBackOff`, `OOMKilled`). Keeping those apart is what makes the table below work.

<figure markdown>
![kubectl get pods, then read the STATUS column. CrashLoopBackOff: the container started, then crashed; run kubectl logs --previous to read its last output, and check whether its Last State is OOMKilled: if yes, the memory limit killed it; if not, it is the app's own error. Pending: the scheduler rejected every node; run kubectl describe pod and read the Events. ImagePullBackOff: a registry or image problem, such as the name, tag or credentials; run kubectl describe pod. Running but unresponsive: an application problem, not a Kubernetes one; use kubectl logs or kubectl exec.](../images/essentials_pod_failure_states/status_triage.svg){ width="900" }
<figcaption>The status is a pointer, not a diagnosis. Each one tells you which command to run next.</figcaption>
</figure>

| Status | What Actually Failed | First Command |
|---|---|---|
| `CrashLoopBackOff` | The container starts, then exits, again and again | `kubectl logs <pod> --previous` |
| `Pending` | The scheduler couldn't find a Node that qualifies | `kubectl describe pod <pod>` (Events) |
| `ImagePullBackOff` / `ErrImagePull` | The Pod has a Node, but the image can't be pulled | `kubectl describe pod <pod>` (Events) |
| `CreateContainerConfigError` | A ConfigMap or Secret the container references is missing | `kubectl describe pod <pod>` (Events) |
| `OOMKilled` | The container exceeded its memory limit | `kubectl describe pod <pod>` (Last State) |
| Running, but unresponsive | The container is alive; the application inside it isn't answering | `kubectl logs` / `kubectl exec` |

## CrashLoopBackOff

`CrashLoopBackOff` is not a Pod phase. It's a container's waiting reason: the container started, exited, was restarted, exited again, and the `kubelet` is now waiting before the next attempt.

**What it tells you:**

- The image was pulled and the container started, so the problem is inside it, or in what it was given
- It keeps exiting, whether in a second (a bad command or a missing setting) or after minutes (a crash under load, a failing liveness probe, a memory limit)
- The `kubelet` waits longer between restarts each time (the "BackOff" part), up to five minutes, so a loop that's been going a while restarts slowly

**What to do:**

```bash title="Investigate CrashLoopBackOff"
kubectl get pods  # (1)!
kubectl describe pod <pod-name>  # (2)!
kubectl logs <pod-name>  # (3)!
kubectl logs <pod-name> --previous  # (4)!
```

1. See the status and the restart count.
2. Read `Last State` (its `Reason` and `Exit Code`) and the Events, which also record liveness probe failures.
3. The current run's output, which may be empty if it only just restarted.
4. The previous run's output, up to the crash. Usually the most useful of the four.

The exit code narrows it down. `1` (or another small number) is the application exiting with its own error; `137` means the container was killed with `SIGKILL`, by the memory limit (the `Reason` says `OOMKilled`) or by the `kubelet` after a failed liveness probe or a shutdown that ran past its grace period; `143` means it exited on `SIGTERM`. The most common causes: a missing or wrong environment variable, a wrong command or entrypoint, a configuration file the application expected that isn't mounted, or a dependency it refuses to start without.

## Pending: The Pod Won't Schedule

A Pod stuck in `Pending` hasn't been placed on a Node yet: the scheduler looked at every Node in the cluster and found none that qualified. **[The Kubernetes Scheduler](../efficiency/scheduler.md)** covers the two-phase filtering/scoring decision behind this; here, the diagnosis is simpler than the mechanism.

**Possible causes:**

- No Node has enough unbooked CPU or memory for the Pod's requests (`Insufficient cpu`, `Insufficient memory`)
- Every eligible Node has a taint this Pod doesn't tolerate (`untolerated taint`)
- A `nodeSelector` or required affinity rule matches no Node
- A PersistentVolumeClaim the Pod mounts doesn't exist, or isn't bound to a volume yet

An image problem is *not* on this list: images are pulled after scheduling, by the Node's `kubelet`, so a bad image shows up as `ImagePullBackOff` instead (below).

```bash title="Diagnose scheduling failure"
kubectl describe pod <pod-name>  # (1)!
```

1. Look at the `Events:` section at the bottom: for scheduling failures specifically, it lists exactly how many Nodes were rejected and why (e.g. `0/6 nodes are available: 4 Insufficient memory, 2 node(s) had untolerated taint`).

## ImagePullBackOff

The Pod was scheduled, but its Node's `kubelet` couldn't pull the container image. The status first reads `ErrImagePull` (the attempt failed), then `ImagePullBackOff` (waiting before retrying). The Pod's phase is still `Pending`, because no container has started, which is why the two are easy to confuse; the `STATUS` column shows the more specific reason.

**Possible causes:** a wrong image name or tag, a private registry without pull credentials (an `imagePullSecrets` entry, or one on the Pod's service account), a policy that blocks the registry, or a Node that can't reach it.

```bash title="Diagnose ImagePullBackOff"
kubectl describe pod <pod-name>  # (1)!
```

1. The Events at the bottom show the pull error. Its wording varies by registry and runtime, but "not found" points to the name or tag, and "unauthorized" or "403 Forbidden" points to credentials.

A close relative is `CreateContainerConfigError`: the image is fine, but the container references a ConfigMap or Secret (or a key in one) that doesn't exist in the namespace. The Events name the missing object.

## OOMKilled

`kubectl get pods` shows `RESTARTS` climbing (and `STATUS` showing `OOMKilled` briefly, then `CrashLoopBackOff`), and `kubectl describe pod` shows `Reason: OOMKilled` under the container's `Last State`. The container tried to use more memory than its `resources.limits.memory` allows, and the kernel's out-of-memory (OOM) killer, the mechanism from [Swap and the OOM Killer](https://linux.bradpenney.io/efficiency/memory_swap_oom/) applied to one container's cgroup instead of the whole Node, killed it.

It's the `Reason` that proves an OOM kill, not the exit code: `137` only says the process got `SIGKILL`, which a failed liveness probe or an overrun shutdown also produce.

```bash title="Confirm and Investigate an OOM Kill"
kubectl describe pod <pod-name>  # (1)!
kubectl top pod <pod-name>       # (2)!
```

```text title="What You're Looking For"
Last State:     Terminated
  Reason:       OOMKilled
  Exit Code:    137
```

1. Look at `Last State` under the specific container, not the Pod's Events: `OOMKilled` is a reason recorded per container.
2. Compare current usage with the limit, remembering that `kubectl top` shows a recent average; the short spike that triggered the kill can be invisible in it, the same trap [Resource Requests and Limits](resource_requests_limits.md) covers for CPU.

**Possible causes:** a limit too low for legitimate peak usage, a memory leak that grows over the container's lifetime, or a startup or batch step that briefly needs far more than the steady state. Confirm which before raising the limit: on a leak, a higher limit only delays the same kill.

A Pod can also be **evicted** for memory, which is different: the Node as a whole ran short, and the `kubelet` stopped whole Pods (status `Evicted`), rather than the kernel killing one container at its limit. [Resource Requests and Limits](resource_requests_limits.md#who-gets-evicted-first) covers who goes first.

## Running, but the App Doesn't Respond

`kubectl get pods` shows `Running` and `1/1` ready, but requests to the application fail.

**This means:** the container is alive and, as far as Kubernetes can tell, ready. Without a readiness probe, "ready" means only "the process started", so the application may not be listening on the expected port yet, may be listening on a different one, or may be answering with errors. ([Health Checks and Probes](probes.md) is how to make "ready" mean more.)

```bash title="Diagnose an unresponsive app"
kubectl logs <pod-name>  # (1)!
kubectl exec -it <pod-name> -- sh  # (2)!
```

1. Look for startup errors, and for the port the application says it's listening on.
2. Look around inside: is the process running, and does it answer locally? Minimal images often have no shell; `kubectl debug` attaches a temporary container with tools instead ([Debug Running Pods](https://kubernetes.io/docs/tasks/debug/debug-application/debug-running-pod/)).

If the application answers inside the Pod but not through its Service, the problem has moved to the Service; [Services](services.md#practice-exercises) walks through that case.

## Why This Matters for Platform Work

Each status points at a different part of the system, which is why the first command matters more than the first guess.

- **The `STATUS` column is a starting point, not a diagnosis.** `Pending` and `OOMKilled` look alike in a table, but point to different subsystems (the scheduler's placement decision, the kernel's memory enforcement) with different fixes.
- **The Events and `Last State` in `kubectl describe pod` beat guessing.** Every status here has a specific, readable explanation waiting there. Events are kept for only about an hour by default, so read them early.
- **"Give it more resources" fixes exactly one of these (an undersized memory limit).** A `CrashLoopBackOff` from a missing environment variable, or a `Pending` from an untolerated taint, won't move no matter how much CPU or memory it gets.

## Practice Exercises

??? question "Exercise 1: OOMKilled or CrashLoopBackOff?"

    A Pod shows `RESTARTS: 12` and status `CrashLoopBackOff`. `kubectl describe pod` shows `Last State: Terminated, Reason: OOMKilled, Exit Code: 137`. Which failure is this, actually?

    ??? tip "Solution"
        Both, in sequence, and it's a common point of confusion. `OOMKilled` is *why* the container stopped; `CrashLoopBackOff` describes the *pattern* of it stopping repeatedly, whatever the reason. The container is killed at its memory limit, restarted, reaches the same limit, and is killed again. `CrashLoopBackOff` is true of any container that keeps dying, from an application bug or a memory limit alike, so the `Reason` under `Last State` is where the root cause is.

??? question "Exercise 2: Reading a Scheduling Failure vs. an OOM Kill"

    Two Pods are unhealthy. Pod A: `STATUS: Pending`. Pod B: `STATUS: CrashLoopBackOff`, `Last State: OOMKilled`. A teammate proposes raising memory requests and limits for both. Is that the right fix for either one?

    ??? tip "Solution"
        For Pod B, maybe: if its usage history shows legitimate peaks above the current limit (rather than a leak), raising the limit is right. For Pod A, almost certainly not: `Pending` means the scheduler rejected every Node, and *raising* a request makes that harder to satisfy, because fewer Nodes have that much unbooked capacity. If Pod A's Events say `Insufficient memory`, the fix is more or bigger Nodes, or a request that matches real usage; if they say `untolerated taint`, memory has nothing to do with it.

## Quick Recap

- `CrashLoopBackOff` describes a repeating pattern, not a root cause: always check `Last State`'s `Reason` underneath it.
- `Pending` is the scheduler reporting zero feasible Nodes: Events names exactly which filter rejected each one.
- `ImagePullBackOff` means the Pod has a Node but not its image: name, tag, credentials or reachability, named in Events. `CreateContainerConfigError` is a missing ConfigMap or Secret.
- `OOMKilled` is the kernel enforcing a memory limit, the same mechanism as a Linux host running out of memory, scoped to one container. Exit code `137` alone only means `SIGKILL`.
- `Running` with no response means the failure has moved from what Kubernetes can see into the application: `kubectl logs` and `kubectl exec` from here.

## What's Next

Most of the fixes above end in a change to a Pod's spec: a request, a limit, an environment variable, an image tag. In production that change goes through Git, not `kubectl edit`.

**Next:** [Your Flux Workflow](https://gitops.bradpenney.io/day_one/your_flux_workflow/), on Exploring GitOps: how a spec change travels from a commit to the cluster.

---

## Further Reading

### Official Documentation

- [Debug Pods](https://kubernetes.io/docs/tasks/debug/debug-application/debug-pods/) - The official walkthrough for Pending, waiting and crashing Pods
- [Determine the Reason for Pod Failure](https://kubernetes.io/docs/tasks/debug/debug-application/determine-reason-pod-failure/) - Termination messages and reasons, including `OOMKilled`
- [Debug Running Pods](https://kubernetes.io/docs/tasks/debug/debug-application/debug-running-pod/) - `kubectl debug` and ephemeral containers for images without a shell

### Related Articles

- [The Kubernetes Scheduler](../efficiency/scheduler.md) - The filtering and scoring decision behind every `Pending` Pod
- [Resource Requests and Limits](resource_requests_limits.md) - What a memory limit promises, eviction order, and CPU throttling
- [Swap and the OOM Killer](https://linux.bradpenney.io/efficiency/memory_swap_oom/) - The kernel mechanism behind `OOMKilled`, at the level of a whole host
