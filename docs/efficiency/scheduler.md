---
date: "2026-07-26 10:30"
title: "Kubernetes Scheduler Explained: Filtering & Scoring"
description: "How kube-scheduler picks a Node: filtering, scoring, taints, affinity and preemption, and how to read the Events of a Pod stuck in Pending."
---
# The Kubernetes Scheduler: How a Pod Picks a Node

<!-- PATHWAY_ROADMAP:START -->
<div class="pathway-pills" markdown>
:material-map-marker-path: <span class="pathway-pills__label">Part of a deep dive and a pathway:</span> [Architecture](../essentials/architecture.md){: .pathway-pill } [How Modern Software Really Runs on a CPU](https://bradpenney.io/pathways/cpu-to-cluster){: .pathway-pill }
</div>

??? abstract ":material-map-legend: Consult the map"

    <div class="grid cards two-col" markdown>

    -   :material-sitemap: __Architecture__ — step 3 of 3

        ---

        ← [The CRI: How kubelet Talks to Container Runtimes](container_runtime.md) · **you are here** · *(last step)* →

        [Start the deep dive →](../essentials/architecture.md)

    -   :material-chip: __How Modern Software Really Runs on a CPU__ — step 13 of 16

        ---

        ← [The CRI: How kubelet Talks to Container Runtimes](https://k8s.bradpenney.io/efficiency/container_runtime/) · **you are here** · [Resource Requests and Limits](https://k8s.bradpenney.io/essentials/resource_requests_limits/) →

        [Start the pathway →](https://bradpenney.io/pathways/cpu-to-cluster)

    </div>
<!-- PATHWAY_ROADMAP:END -->

!!! tip "Prerequisites"
    This builds on [Essentials: Architecture](../essentials/architecture.md). The control-plane component named there gets its full mechanics here.

A Pod that stays in `Pending` after a rollout has no logs and no crash to read, because no container has started. The explanation is in one place: the `Events` section of `kubectl describe pod`, written by the component that failed to make a decision. That component is the scheduler, and its decisions follow rules precise enough to predict.

## Where You Might Have Seen This

The scheduler is visible from the outside in a few familiar places:

- **A Pod stuck in `Pending` with an event like `0/5 nodes are available: 3 Insufficient cpu, 2 node(s) had untolerated taint`:** the scheduler telling you, precisely, why every candidate was rejected.
- **Taints on dedicated node pools** (GPU nodes, spot instances): deliberately narrowing which Pods may land there.
- **A StatefulSet or Deployment whose Pods always seem to spread across availability zones:** a scoring preference doing exactly what it's configured to do.
- **`nodeSelector: kubernetes.io/os: linux`**, present in many published manifests and charts: the simplest scheduling constraint, common enough to stop noticing.

## Same Problem, Cluster Altitude

An operating system's scheduler ([How the OS Scheduler Actually Decides](https://cs.bradpenney.io/efficiency/systems/os_scheduler/)) handles one shape of problem: many contenders, a shared resource (a CPU core), and a decision about who goes next. **`kube-scheduler`** handles the same shape one level up: many Pods, a fleet of Nodes, and a decision about which Pod belongs on which machine. Neither the `kubelet` nor the Pod makes this call. It's a dedicated control-plane component that watches the API server for Pods with no Node assigned and decides, one Pod at a time, where each goes.

<figure markdown>
![A Pod is placed in three steps. Filtering starts from all six nodes and removes the three that cannot run it: one without enough CPU left, one with a taint the Pod doesn't tolerate, and one whose labels don't match its nodeSelector. Scoring ranks the three feasible nodes, here 87, 64 and 52. Bind writes the winner, node-4, into the Pod's nodeName. If no node survives filtering, the Pod stays Pending. The scores are illustrative.](../images/efficiency_scheduler/funnel.svg){ width="900" }
<figcaption>Filtering is pass or fail; scoring only ranks what survived. A Pod that stays Pending never got past the first step.</figcaption>
</figure>

Every unscheduled Pod goes through the same two phases:

1. **Filtering:** starting from every Node, discard any that *cannot* run this Pod: not enough unrequested CPU or memory for its requests, a taint it doesn't tolerate, a `nodeSelector` or required affinity rule that doesn't match, a port conflict, a volume it can't reach. What's left are the *feasible* Nodes.
2. **Scoring:** rank the feasible Nodes (each scoring plugin gives 0 to 100, and the scores are summed with weights) and pick the highest. This is where the best of several valid choices is decided: balancing resource use, spreading replicas across failure domains, and any preferences in the Pod spec.

The winner is then written into the Pod's `spec.nodeName` (the **bind** step), and that Node's `kubelet` takes over. If filtering leaves zero feasible Nodes, the Pod stays `Pending`, correctly reporting that no legal placement exists right now.

## Filtering: Taints, Tolerations, and Affinity

**Taints** go on a Node and repel Pods; **tolerations** go on a Pod and permit a specific taint. This is the mechanism behind dedicated node pools: taint the GPU nodes, and only Pods that tolerate that taint are eligible to land there. A toleration only *permits*; to make the Pod *go* there, it also needs affinity (or a `nodeSelector`), which is why the example below has both.

```yaml title="Toleration and Node Affinity" linenums="1"
apiVersion: v1
kind: Pod
metadata:
  name: gpu-training-job
spec:
  tolerations:
  - key: "workload-type"      # (1)!
    operator: "Equal"
    value: "gpu"
    effect: "NoSchedule"
  affinity:
    nodeAffinity:
      requiredDuringSchedulingIgnoredDuringExecution:  # (2)!
        nodeSelectorTerms:
        - matchExpressions:
          - key: "gpu-type"
            operator: In
            values: ["a100"]
  containers:
  - name: trainer
    image: registry.example.com/ml/training-job:2.4.1
    resources:
      limits:
        nvidia.com/gpu: 1  # (3)!
```

1. Matches a taint of `workload-type=gpu:NoSchedule` on the GPU node pool. Without it, filtering rejects those Nodes outright.
2. "Required" makes this a hard filter, not a preference: with no matching Node, the Pod stays `Pending` rather than landing somewhere else. `IgnoredDuringExecution` means a label change on the Node *after* the Pod is running doesn't evict it.
3. The GPU itself is an *extended resource*, advertised by the GPU vendor's device plugin on each node, and filtered like CPU and memory: a Node with no free GPU is infeasible.

Each entry under `tolerations` is a [`Toleration`, core/v1/types.go](https://github.com/kubernetes/api/blob/v0.36.2/core/v1/types.go#L4091-L4117) in the Kubernetes API source. The `affinity` field is an [`Affinity`, core/v1/types.go](https://github.com/kubernetes/api/blob/v0.36.2/core/v1/types.go#L3855-L3865): a small struct holding pointers to three much larger ones (`NodeAffinity`, `PodAffinity`, `PodAntiAffinity`), one per kind of rule.

Taints have three effects: `NoSchedule` (new Pods without a matching toleration don't land here; running ones are unaffected), `PreferNoSchedule` (the scheduler avoids the Node if it can), and `NoExecute` (also evicts running Pods that don't tolerate it, optionally after a `tolerationSeconds` grace).

A taint controls placement, not security. Any Pod can carry any toleration, so a taint keeps out only the Pods that don't ask; a team that wants GPU nodes can add the toleration to its own manifests. Reserving nodes for one tenant takes an admission policy that rejects the toleration (or the affinity) from everyone else, and even then the tenants' workloads still share the cluster's control plane and network.

!!! danger "Node Affinity Targets a Type of Node, Never a Specific Node"
    Affinity should match a label describing a *class* of machine, carried by every interchangeable Node of that class: `gpu-type: a100`, `disk: nvme-ssd`, `topology.kubernetes.io/zone: us-east-1a`. Pinning a Pod to one Node's identity (`kubernetes.io/hostname: ip-10-0-1-42`) is a production anti-pattern. That Node is a replaceable instance in a pool; the moment it's drained, rebooted or replaced, the Pod has nowhere to go and sits `Pending` indefinitely. If a workload needs specific hardware, give every Node of that type the same label and match the label, so any Node of the class, including one provisioned tomorrow, is a valid place to land.

## Scoring: Bin-Packing vs. Spreading

Among the Nodes that survive filtering, scoring plugins rank them. For resources, the `NodeResourcesFit` plugin has two strategies that pull in opposite directions; a cluster's scheduler configuration picks one:

- **`LeastAllocated`** (the default): favors the Nodes with the most unrequested capacity, spreading load evenly and leaving headroom on every machine.
- **`MostAllocated`:** favors Nodes that are already busier, packing workloads tightly and leaving other Nodes empty, so an autoscaler can remove them: better bin-packing, lower cost, less headroom.

The strategy is set in the scheduler's own configuration file, which self-managed clusters control and managed services mostly don't (some expose a profile instead, such as GKE's `optimize-utilization`).

A separate mechanism, **Pod topology spread constraints**, serves a different goal: not balancing resource use, but putting replicas of the *same* workload in different failure domains (Nodes, zones), so one failure doesn't take out every replica. The scheduler applies a soft default (spread across Nodes and zones when it's cheap), but it's one score among several and never prevents two replicas sharing a Node. A `topologySpreadConstraints` entry with `whenUnsatisfiable: DoNotSchedule` makes it a hard rule; the older pod anti-affinity can do the same, at more cost to the scheduler.

## When Nothing Fits: Priority and Preemption

Filtering can leave zero feasible Nodes and the Pod can still run, if it matters more than something already running. Every Pod has a priority, a number taken from the `PriorityClass` it names (`priorityClassName`), or 0 by default. When a Pod can't be placed, the scheduler looks for a Node where evicting lower-priority Pods would make room, and **preempts** them: they're deleted with their normal grace period, and the waiting Pod gets that Node.

``` yaml title="A PriorityClass for critical services" linenums="1"
apiVersion: scheduling.k8s.io/v1
kind: PriorityClass
metadata:
  name: business-critical
value: 100000  # (1)!
globalDefault: false
preemptionPolicy: PreemptLowerPriority  # (2)!
description: "Customer-facing services; may preempt batch work."
```

1. Higher numbers win. Values above one billion are reserved for the cluster's own `system-cluster-critical` and `system-node-critical` classes.
2. The default. `Never` gives a Pod priority in the scheduling queue without letting it evict anything.

Preemption is a cluster-wide power: any team that can name a high `PriorityClass` can evict another team's Pods. Platform teams therefore keep the classes few and restrict their use with a `ResourceQuota` scoped by priority class, per namespace. A preempted Pod's events say so, which turns a puzzling disappearance into a readable one.

## Why This Matters for Platform Work

Each of these mechanisms shows up in day-to-day operation:

- **`Pending` is the scheduler stating what it couldn't satisfy: read the Events.** "Insufficient cpu" means the Node's allocatable CPU is already booked by requests (see [Resource Requests and Limits](../essentials/resource_requests_limits.md)), however idle the Node looks; "untolerated taint" is a placement rule, not a shortage. Same symptom, different fixes.
- **Taints keep general workloads off dedicated capacity.** GPU, high-memory and spot pools are usually tainted, because a `nodeSelector` only attracts the Pods that set it, while a taint repels every Pod that doesn't tolerate it. It's placement policy, not isolation (see above).
- **Replicas on the same Node are allowed unless something forbids it.** The default spreading is a preference; a hard `topologySpreadConstraints` rule is what guarantees a single Node failure can't take every replica.
- **A cluster autoscaler and the scheduler solve related but separate problems.** The scheduler chooses only among *existing* Nodes; a Pod `Pending` for lack of room is the signal an autoscaler watches for, and adding a Node is its own control loop.

## Practice Exercises

??? question "Exercise 1: Reading a Scheduling Failure"

    `kubectl describe pod` shows: `0/6 nodes are available: 4 Insufficient memory, 2 node(s) had untolerated taint {dedicated: ml-only}`. What does this tell you, and what are your two real options?

    ??? tip "Solution"
        Filtering rejected all six Nodes for two reasons: four don't have enough unrequested memory for this Pod's request, and two carry a taint it doesn't tolerate (capacity reserved for machine-learning work). The options: lower the Pod's memory request if it's oversized, add capacity (more Nodes, or bigger ones), or, only if this workload belongs on the reserved Nodes, add the matching toleration. If it's more important than what's running, a higher `PriorityClass` would let it preempt, which is a decision for the platform team, not a fix. Re-applying the manifest changes nothing, since no constraint changed.

??? question "Exercise 2: MostAllocated vs. LeastAllocated"

    An autoscaled cloud cluster uses `LeastAllocated` scoring (the default). After a traffic peak, load drops by half, but the Node count barely falls. Why might the scoring strategy be part of the cause, and what's the trade-off in changing it?

    ??? tip "Solution"
        `LeastAllocated` places each new Pod on the emptiest Node, so load stays spread thinly across all of them. An autoscaler removes a Node only when it's lightly used *and* its Pods fit elsewhere; with every Node half full, none stands out as removable, and the cluster stays large. `MostAllocated` fills busy Nodes first, so quiet periods leave some Nodes nearly empty, and those can be removed. The trade: lower Node count and cost, against less headroom per Node for bursts. On a managed service, the change is usually a provider setting (such as GKE's `optimize-utilization` profile) rather than the scheduler's own configuration.

## Quick Recap

- `kube-scheduler` solves the operating system scheduler's problem one level up: many contenders, limited capacity, a decision about what runs where.
- Every unscheduled Pod goes through **filtering** (which Nodes can run it), then **scoring** (which of those is best), then **bind**.
- Taints repel; tolerations permit; affinity attracts. A taint is placement policy, not isolation.
- `Pending` is readable: the Events name the filter that rejected each Node.
- **Preemption** lets a higher-priority Pod evict lower-priority ones when nothing fits, so `PriorityClass` use belongs under quota.
- Scoring strategy (`LeastAllocated` or `MostAllocated`) and spread constraints are opposing levers over cost, headroom and blast radius.

## What's Next

The scheduler places Pods by what they request, so the requests have to be honest. [Resource Requests and Limits](../essentials/resource_requests_limits.md) covers what "insufficient CPU" and "insufficient memory" mean in terms the kernel enforces.

**Next:** [Gateway API with Traefik](networking/gateway_api.md): with Pods placed and running, the next problem is getting real traffic to them.

---

## Further Reading

### Official Documentation

- [Kubernetes Scheduler](https://kubernetes.io/docs/concepts/scheduling-eviction/kube-scheduler/) - Filtering, scoring and binding
- [Taints and Tolerations](https://kubernetes.io/docs/concepts/scheduling-eviction/taint-and-toleration/) - Effects, `tolerationSeconds` and built-in taints
- [Assigning Pods to Nodes](https://kubernetes.io/docs/concepts/scheduling-eviction/assign-pod-node/) - `nodeSelector`, affinity and anti-affinity
- [Pod Topology Spread Constraints](https://kubernetes.io/docs/concepts/scheduling-eviction/topology-spread-constraints/) - Hard and soft spreading, and the cluster defaults
- [Pod Priority and Preemption](https://kubernetes.io/docs/concepts/scheduling-eviction/pod-priority-preemption/) - PriorityClasses, preemption, and limiting them with quotas

### Related Learning

- [How the OS Scheduler Actually Decides](https://cs.bradpenney.io/efficiency/systems/os_scheduler/) - The same shape of problem, one machine at a time instead of a fleet
- [Resource Requests and Limits](../essentials/resource_requests_limits.md) - What filtering checks when it says "insufficient CPU"
- [Diagnosing Pod Failure States](../essentials/pod_failure_states.md) - Reading `Pending` and the other statuses end to end

### Related Articles

- [Essentials: Architecture](../essentials/architecture.md) - Where `kube-scheduler` sits among the other control-plane components
