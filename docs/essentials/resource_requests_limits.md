---
date: "2026-07-19 09:00"
title: "Kubernetes Resource Requests vs Limits Explained"
description: "Requests and limits explained the way they behave in the kernel, including why CPU limits throttle Pods whose average usage graph looks perfectly fine."
---
# Resource Requests and Limits: What You're Actually Promising

<!-- PATHWAY_ROADMAP:START -->
<div class="pathway-pills" markdown>
:material-map-marker-path: <span class="pathway-pills__label">Part of a deep dive and a pathway:</span> [Workloads](deployments.md){: .pathway-pill } [How Modern Software Really Runs on a CPU](https://bradpenney.io/pathways/cpu-to-cluster){: .pathway-pill }
</div>

??? abstract ":material-map-legend: Consult the map"

    <div class="grid cards two-col" markdown>

    -   :material-rocket-launch-outline: __Workloads__ — step 4 of 5

        ---

        ← [Jobs and CronJobs](jobs_cronjobs.md) · **you are here** · [Health Checks and Probes](probes.md) →

        [Start the deep dive →](deployments.md)

    -   :material-chip: __How Modern Software Really Runs on a CPU__ — step 14 of 17

        ---

        ← [The Kubernetes Scheduler](https://k8s.bradpenney.io/efficiency/scheduler/) · **you are here** · [Diagnosing Pod Failure States](https://k8s.bradpenney.io/essentials/pod_failure_states/) →

        [Start the pathway →](https://bradpenney.io/pathways/cpu-to-cluster)

    </div>
<!-- PATHWAY_ROADMAP:END -->

A common production puzzle: a service's CPU graph is a calm, flat line at 40% of its limit, yet latency dashboards show periodic spikes, and a request that should take 10 ms sometimes takes 400 ms. Nothing in `kubectl top` explains it, and nothing in `kubectl describe pod` either. The cause is in the kernel's own counters: the container is being **throttled**.

The Pod was never close to its limit *on average*. That distinction is the most misunderstood thing about Kubernetes resource settings, and it's worth understanding precisely, because "raise the limit" is usually not the fix.

!!! info "What You'll Learn"
    - What `requests` control (scheduling, and your share under contention) and what `limits` control (runtime enforcement)
    - Why CPU and memory fail in completely different ways when a container hits its ceiling
    - **The throttling gotcha**: why low *average* CPU usage doesn't mean you're safe from a CPU limit
    - How the two settings together decide which Pods are evicted first when a node runs short
    - A defensible starting point for setting both

---

<figure markdown>
![Two panels. Requests are what the scheduler books: Node A has 3.5 of its 4 CPU booked and Node B has 1.5, so a new Pod requesting 1.5 CPU fits on Node B only; bookings count, not actual use. Limits are what the kernel enforces: a container over its CPU limit is throttled, slowed down with no error, restart or status change; a container over its memory limit is OOMKilled and restarts, and repeated kills become CrashLoopBackOff. CPU can be slowed; memory can't be taken back.](../images/essentials_resource_requests_limits/booking_and_ceiling.svg){ width="900" }
<figcaption>Requests decide where a Pod can go. Limits decide what happens when it gets greedy, and CPU and memory answer differently.</figcaption>
</figure>

---

## Requests and Limits Are Two Different Promises

<div class="grid cards two-col" markdown>

-   :material-hand-extended: **Requests: a scheduling promise**

    ---

    **What it does:** the scheduler only places the Pod on a node whose unbooked capacity covers these amounts. Bookings count, not actual use.

    ``` yaml title="deployment-with-requests.yaml" linenums="1"
    spec:
      containers:
      - name: nginx
        image: nginx:1.21
        resources:
          requests:
            cpu: "250m"        # (1)!
            memory: "256Mi"    # (2)!
    ```

    1. 250 millicores: a quarter of one CPU core.
    2. 256 mebibytes.

    **What it is not:** a walled-off slice of CPU. Under contention, the CPU request becomes the container's *relative weight* when the kernel divides CPU time, closer to "shares" than a reservation; if nothing else on the node wants the CPU, the container can use far more than its request. A memory request isn't enforced at runtime at all, but it matters later: a Pod using more memory than it requested is among the first evicted when the node runs short.

-   :material-speedometer: **Limits: a runtime ceiling**

    ---

    **What it does:** caps how much of the resource the container may use while it runs, enforced by the kernel, not the scheduler.

    ``` yaml title="deployment-with-limits.yaml" linenums="1"
    spec:
      containers:
      - name: nginx
        image: nginx:1.21
        resources:
          requests:
            cpu: "250m"
            memory: "256Mi"
          limits:
            cpu: "500m"        # (1)!
            memory: "512Mi"    # (2)!
    ```

    1. Hard CPU ceiling. Reaching it slows the container down; see below.
    2. Hard memory ceiling. Exceeding it kills the container.

    **The asymmetry that matters:** CPU and memory are enforced completely differently, because one is *compressible* and the other isn't.

</div>

---

## CPU and Memory Fail Differently

The asymmetry has a concrete consequence when a container reaches its ceiling: CPU and memory fail differently, and knowing which one you're looking at changes how you debug it.

=== "CPU: throttled, not killed"
    CPU is **compressible**: the kernel can give a process less of it, moment to moment, without destroying anything. A container that reaches its CPU limit isn't killed; it's throttled, meaning the kernel refuses it CPU time until the next accounting window. The process is alive, just waiting.

    - `100m` = 0.1 of a core
    - `500m` = half a core
    - `1000m` or `1` = one full core

    **What throttling looks like from the outside:** requests get slower, not rejected. No error, no restart, nothing in the Pod's status or events. You have to look for it, in the container's cgroup counters (`nr_throttled` and `throttled_usec` in `cpu.stat`) or in the metric built from them, `container_cpu_cfs_throttled_periods_total`.

=== "Memory: OOMKilled, not throttled"
    Memory is **incompressible**: the kernel can't ask a process to slow down and use less RAM. A container that exceeds its memory limit is killed outright by the kernel's out-of-memory (OOM) killer: `OOMKilled`, exit code 137 (128 + signal 9, `SIGKILL`).

    - `256Mi` = roughly 268 MB
    - `1Gi` = roughly 1.07 GB

    **What it looks like from the outside:** a hard, visible failure. The container restarts (if `restartPolicy` allows), and `kubectl describe pod` shows `Last State: Terminated, Reason: OOMKilled`. Unlike throttling, it's loud, which makes it the easier of the two to diagnose.

---

## The Part That Actually Confuses People: CPU Throttling With Room to Spare

This is the mechanism behind the opening scenario, and it's worth understanding precisely rather than memorizing "CPU limits can be bad."

None of it is specific to Kubernetes. A `resources.limits.cpu` value configures the Linux [cgroups](https://linux.bradpenney.io/efficiency/namespaces_cgroups/) CPU controller underneath the container, through its `cpu.max` setting: a **quota per fixed period**, by default 100 milliseconds. A `500m` limit doesn't mean "never exceed half a core, smoothly." It means "in each 100 ms window, this container gets 50 ms of CPU time in total, across however many threads it runs, then it's stopped until the next window starts."

That's fine for a single-threaded process using CPU evenly. It's a trap for anything multi-threaded, including Go and Java runtimes that spread work across cores. If the container briefly runs 4 threads at once (a request handler, a garbage-collection pass, a background task and a log flush, all landing in the same few milliseconds), the 4 threads together spend the *whole 50 ms quota in 12.5 ms of wall-clock time*, then sit throttled for the remaining 87.5 ms of the window. A few of those a second produce exactly the opening scenario: a CPU graph, averaged over a minute, nowhere near the limit, and repeated latency spikes the average hides.

<figure markdown>
![Three 100-millisecond periods for a container with a 500m CPU limit, which allows 50 milliseconds of CPU per period. Four threads run at once and each uses 12.5 milliseconds, spending the whole 50 millisecond quota in the first 12.5 milliseconds of wall-clock time; all four are then throttled for the remaining 87.5 milliseconds of every period. Below, the 1-minute average on a dashboard is a calm line well under the limit. Every request that lands in a throttled gap waits up to 87.5 milliseconds, and the average never shows it.](../images/essentials_resource_requests_limits/cfs_quota.svg){ width="900" }
<figcaption>The quota is per period, not per second. Spend it in a burst and the container waits out the rest of the window, which no averaged graph will show.</figcaption>
</figure>

!!! warning "Averages Hide This On Purpose"
    `kubectl top` and most dashboards report CPU as a time-averaged percentage. Throttling happens in bursts far shorter than any sampling interval you're likely watching, so **a flat CPU graph is not evidence that a container isn't throttled**. Check the throttling counters directly.

**What this means in practice:**

- **Set CPU `requests` honestly, at what the service typically uses**: they decide where the Pod fits and its share under contention, and spare capacity on the node is still available above them.
- **Think hard before setting a CPU `limit` at all**, especially on latency-sensitive, multi-threaded, or multi-core-aware services. Many production teams deliberately request CPU but leave it unlimited, accepting that a runaway process could consume free node capacity, and defend against that at the namespace level instead with a [`ResourceQuota`](namespaces.md).
- **Always set a memory `limit`.** Memory has no throttling to fall back on: an unbounded container can consume everything the node has and push its neighbors into eviction or the node into an out-of-memory kill.
- If you *do* need a CPU limit (multi-tenant clusters where a noisy neighbor is a real risk, cost-control mandates), set it well above your actual steady-state usage rather than tight against it, and watch throttling metrics, not just usage, to know if it's biting.

---

## Recognizing OOMKilled

CPU throttling hides; a memory limit does the opposite. A container killed repeatedly for memory looks like this:

✅ **Safe (Read-Only):**

```bash title="A Pod that keeps hitting its memory limit"
kubectl get pods
# NAME                       READY   STATUS             RESTARTS      AGE
# web-app-7c5ddbdf54-2xkqn   0/1     CrashLoopBackOff   3 (20s ago)   5m

kubectl describe pod web-app-7c5ddbdf54-2xkqn
# Last State:     Terminated
#   Reason:       OOMKilled
#   Exit Code:    137
```

`STATUS` shows `OOMKilled` only for the moment after a kill; once the restarts repeat, the `kubelet` waits longer between them and shows `CrashLoopBackOff`, so the reason is in `Last State`. The three usual causes: a memory leak (usage climbs steadily and the kills come at roughly the same uptime), a limit too low for legitimate peaks (the kills line up with traffic or particular operations), or a startup spike, where initialization briefly needs more than steady running does. `kubectl logs --previous` shows what the container printed before the last kill.

A namespace can enforce all of this from above: a [`ResourceQuota` caps the namespace's total, and a `LimitRange` supplies per-container defaults](namespaces.md), so one namespace can't starve the rest of a shared cluster.

### Who Gets Evicted First

A memory limit protects the node from one container. A node can still run short when many containers use more than they requested, and then the `kubelet` **evicts** Pods (stops them so their controllers recreate them elsewhere). The `kubelet` evicts first the Pods whose usage exceeds their requests, then by Pod priority, then by how far usage exceeds the request. Kubernetes also sorts every Pod into a quality-of-service (QoS) class from its settings, and because of how the classes are defined, they line up with that order:

| QoS class | When a Pod gets it | Under memory pressure |
| :--- | :--- | :--- |
| **Guaranteed** | Every container sets CPU and memory limits equal to its requests | Last to go |
| **Burstable** | At least one request or limit set, but not Guaranteed | Evicted by how far usage exceeds requests |
| **BestEffort** | No requests or limits on any container | First to go |

So the memory request is the line that matters under pressure: a service whose memory request matches its real usage, or whose memory request equals its limit, is near the back of the queue. `kubectl get pod <name> -o jsonpath='{.status.qosClass}'` shows a Pod's class.

---

## Setting Sane Starting Values

The goal on day one isn't perfect numbers; it's not leaving them blank.

1. **Never ship `resources: {}`.** With no requests, the scheduler treats the Pod as needing nothing, and with no limits nothing caps it at runtime. The Pod is also BestEffort: first to be evicted when the node runs short. It's the noisy neighbor *and* the first casualty.
2. **Run it under realistic load, then read `kubectl top pod`** (which needs the cluster's metrics-server). Numbers chosen before seeing real usage either starve the Pod or book capacity nobody uses.
3. **Set `requests` near typical usage, and `limits.memory` above the observed peak with real headroom** (20 to 30% is a reasonable starting buffer, not a rule). Setting the memory request equal to the limit buys the most protection from eviction, at the cost of booking the peak.
4. **For CPU, request what the service needs and skip the limit** unless you have a specific reason (see above), then revisit once you have throttling data.

---

## Practice Exercises

??? question "Exercise 1: Diagnose the Opening Scenario"
    A service shows a steady 35% CPU on its dashboard (limit `1000m`, so about 350m on average), but users report intermittent slow requests with no errors in the logs. What's the most likely cause, and how would you confirm it (confirm, not fix)?

    ??? tip "Solution"
        **Most likely cause:** CPU throttling in short bursts that a time-averaged graph doesn't show. The service is probably multi-threaded, or runs a runtime with background threads, and sometimes works on several threads at once, spending its 100 ms quota in a few milliseconds and then waiting out the rest of the window.

        **To confirm:**

        ```bash title="Read the throttling counters"
        kubectl top pod <pod-name>  # (1)!
        kubectl exec <pod-name> -- cat /sys/fs/cgroup/cpu.stat  # (2)!
        # usage_usec 81234567
        # nr_periods 52310
        # nr_throttled 4127
        # throttled_usec 190245881
        ```

        1. Confirms the average really is well under the limit, which rules out "the limit is too low overall."
        2. The container's own cgroup counters (cgroup v2, which current distributions use). `nr_throttled` is how many 100 ms periods ended with the container stopped; if it keeps climbing between two reads while the average stays low, that's the throttling. (Minimal images without `cat` need the metric instead.)

        With cluster metrics, `container_cpu_cfs_throttled_periods_total` rising while CPU usage stays flat is the same evidence, on a graph.

??? question "Exercise 2: Choose Requests and Limits"
    You're deploying a new API service. Load testing shows it steady-state uses about 150m CPU and 180Mi memory, with brief startup spikes to 300Mi while it warms an in-memory cache. What would you set, and why?

    ??? tip "Solution"
        ```yaml
        resources:
          requests:
            cpu: "150m"      # the observed steady state: an honest booking
            memory: "256Mi"  # a little above steady state, not the startup peak
          limits:
            memory: "384Mi"  # above the 300Mi startup spike, with headroom
            # no CPU limit: a single API service isn't the noisy-neighbor case
            # that justifies the throttling risk described above
        ```

        The memory limit has to clear the *startup* peak, not just the steady state, or the Pod is OOMKilled every time it starts. The missing CPU limit is deliberate: requesting honestly and skipping the limit avoids a real throttling risk in exchange for a noisy-neighbor problem this workload doesn't present. The Pod is Burstable; during its startup spike it's using more memory than it requested, which is a brief window of higher eviction risk if the node is short.

---

## Quick Recap

| Concept | What to Know |
|---------|---------------|
| **Requests** | What the scheduler books, plus the CPU share under contention; not a hard reservation |
| **Limits** | A runtime ceiling enforced by the kernel |
| **CPU over limit** | Throttled: slowed, not killed, and invisible on averaged graphs; check `cpu.stat` |
| **Memory over limit** | OOMKilled: killed immediately, exit code `137` |
| **Quota per period** | CPU limits apply per 100 ms window, so bursty multi-threaded apps are throttled well under their average |
| **QoS class** | Guaranteed, Burstable or BestEffort; decides eviction order with usage above requests |
| **`resources: {}`** | BestEffort: no booking, no ceiling, first evicted |

## What's Next?

Resources cover what the kernel and scheduler need to know about a container. The other half of a production-ready container spec is what Kubernetes needs to know about the application: whether it has started, and whether it's ready for traffic.

**Next:** [Health Checks and Probes](probes.md): how Kubernetes decides a Pod is ready to receive requests, not just running.

---

## Further Reading

### Official Documentation

- [Kubernetes Docs: Managing Resources for Containers](https://kubernetes.io/docs/concepts/configuration/manage-resources-containers/) - Comprehensive requests/limits reference
- [Kubernetes Docs: CPU Management Policies](https://kubernetes.io/docs/tasks/administer-cluster/cpu-management-policies/) - CPU pinning and isolation for Guaranteed Pods
- [Pod Quality of Service Classes](https://kubernetes.io/docs/concepts/workloads/pods/pod-qos/) - How the three classes are assigned
- [Node-pressure Eviction](https://kubernetes.io/docs/concepts/scheduling-eviction/node-pressure-eviction/) - How the `kubelet` chooses which Pods to evict

### Related Articles

- [Deployments](deployments.md) - Where `resources` lives in a real Pod spec
- [Health Checks and Probes](probes.md) - The other half of a production-ready Pod spec
- [Diagnosing Pod Failure States](pod_failure_states.md) - What `OOMKilled`, `CrashLoopBackOff` and `Pending` look like and how to trace each
