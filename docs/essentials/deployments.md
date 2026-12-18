---
date: "2026-07-19 09:00"
title: "Deployments: Scaling, Rolling Updates, and Self-Healing"
description: "How Kubernetes Deployments manage ReplicaSets to scale, self-heal, roll out updates and roll back, and what a GitOps controller changes about each."
---
# Deployments: Scaling and Self-Healing

<!-- PATHWAY_ROADMAP:START -->
<div class="pathway-pills" markdown>
:material-map-marker-path: <span class="pathway-pills__label">Part of a deep dive:</span> [Workloads](deployments.md){: .pathway-pill }
</div>

??? abstract ":material-map-legend: Consult the map"

    <div class="grid cards" markdown>

    -   :material-rocket-launch-outline: __Workloads__ — step 1 of 5

        ---

        ← *(first step)* · **you are here** · [ReplicaSets Under the Hood](replicasets.md) →

        [Start the deep dive →](deployments.md)

    </div>
<!-- PATHWAY_ROADMAP:END -->

In production, almost nobody creates Pods directly. They create a **Deployment**, and the Deployment creates and replaces the Pods.

That matters beyond convenience. A Deployment is what brings an application back after a node fails in the night, without anyone being paged, and what lets a new image ship without a maintenance window. Every team calling the application's Service depends on both.

---

## The Controller Loop: The Secret Sauce

Kubernetes works on a desired-state model:

1. You say: *"I want 3 copies of my web app running."* (**desired state**)
2. The Deployment controller looks at the cluster and sees 0 copies. (**current state**)
3. The controller creates 3 Pods. (**action**)

The loop never stops. If a node dies and takes a Pod with it, the count drops to 2, and a replacement starts on a healthy node with no human involved. (Strictly, it's the Deployment's ReplicaSet that counts Pods; the next section explains the layering.) This is **self-healing**, and it's why naked Pods aren't a production pattern: nothing is watching them.

<figure markdown>
![A loop run by the Deployment controller. Observe: 2 Pods are running. Compare: desired 3 is not current 2. Act: create 1 Pod. Watch again, with no human involved, and repeat forever. Desired state, replicas: 3, is authored in Git, published as an OCI artifact and applied by a GitOps controller such as Flux. When a node dies and takes a Pod with it, the next observation sees 2 and the loop puts the third back.](../images/essentials_deployments/controller_loop.svg){ width="900" }
<figcaption>Nobody tells the controller to fix things. It keeps comparing, and any gap it finds, it closes.</figcaption>
</figure>

!!! warning "In practice: GitOps applies this, and manual changes don't stick"
    Every example on this page uses `kubectl apply -f` directly, because that's the fastest way to *learn* what a Deployment does. In production, the applying is done by a controller such as Flux, reconciling on a loop. The configuration is *authored* in Git, then packaged and pushed to an OCI (Open Container Initiative) registry as an artifact, and that artifact is what the cluster pulls, so the cluster doesn't depend on a Git host being reachable. It's the same controller loop shown above; only the thing putting the manifest in front of the API server changes.

    The consequence: if a resource is under Flux's control, editing it directly (`kubectl edit`, `kubectl scale`, `kubectl set image`, any of it) only lasts until the next reconcile. Flux compares live state back to the artifact on its own schedule and overwrites the drift, silently, whether or not the change was intentional. "It reverted my fix" is expected behavior here, not a bug.

    For an emergency where a manual change has to last (a live incident, a debugging session), suspend reconciliation first:

    ```bash title="Pause Flux for a manual change"
    flux suspend kustomization <name>
    # make the manual change; it stays now
    flux resume kustomization <name>
    # Flux reconciles immediately, so land the real fix in Git (and the
    # artifact) BEFORE resuming, or the manual change disappears anyway
    ```

    A suspended Kustomization stops correcting drift in both directions: Flux won't undo your change, and it won't notice anything *else* that changes underneath you either. Treat suspension as a narrow, deliberately temporary window, and resume it the moment the incident's over. If this workflow is new to you, [Your Flux Workflow](https://gitops.bradpenney.io/day_one/your_flux_workflow/) on [Exploring GitOps](https://gitops.bradpenney.io) walks through it.

---

## Deployments, ReplicaSets, and Pods

A Deployment doesn't manage Pods directly: it manages a **ReplicaSet**, which manages the Pods.

- The **ReplicaSet's** only job is keeping the right number of Pods running.
- The **Deployment's** job is managing *which version* of those Pods should exist.

<figure markdown>
![A Deployment with image web:1.2 manages two ReplicaSets. The ReplicaSet for web:1.1 is scaled to 0 and kept so a rollback needs no rebuild; its three Pod slots are empty. The ReplicaSet for web:1.2 is the current version and runs 3 Pods.](../images/essentials_deployments/versions.svg){ width="900" }
<figcaption>A rollout makes a new ReplicaSet. The old one drops to zero but stays, so a rollback needs no rebuild.</figcaption>
</figure>

**Why the extra layer?** When the Pod template changes (a new image, say), the Deployment creates a *new* ReplicaSet for the new version and scales the old one down. Two ReplicaSets side by side, briefly, is what makes rolling updates and quick rollbacks possible; [ReplicaSets Under the Hood](replicasets.md) covers the handoff in detail.

---

## Creating a Deployment

The smallest Deployment worth running looks like this:

``` yaml title="nginx-deployment.yaml" linenums="1"
apiVersion: apps/v1  # (1)!
kind: Deployment
metadata:
  name: nginx-deployment
  labels:
    app: nginx
spec:
  replicas: 3  # (2)!
  selector:
    matchLabels:
      app: nginx  # (3)!
  template:  # (4)!
    metadata:
      labels:
        app: nginx  # (5)!
    spec:
      containers:
      - name: nginx
        image: nginx:1.21  # (6)!
        ports:
        - containerPort: 80
```

1. The API group for workload controllers (Deployments, ReplicaSets, StatefulSets).
2. The desired number of Pod replicas.
3. Which Pods this Deployment owns: the same [label selectors](labels_selectors.md) [Services](services.md) use. It can't be changed after the Deployment is created.
4. The Pod template: everything below `template` is stamped onto each Pod.
5. The template's labels must match the selector above; the API server rejects a Deployment where they don't.
6. The container image. Changing anything in the template, usually this, triggers a rolling update.

`replicas`, `selector`, `template`, and the rolling-update controls further down are all fields on one real Go struct: [`DeploymentSpec`, apps/v1/types.go](https://github.com/kubernetes/api/blob/v0.36.2/apps/v1/types.go#L378-L421) in the Kubernetes API source.

⚠️ **Caution (Modifies Resources):**

```bash title="Apply and verify"
kubectl apply -f nginx-deployment.yaml
# deployment.apps/nginx-deployment created

kubectl get deployments
# NAME               READY   UP-TO-DATE   AVAILABLE   AGE
# nginx-deployment   3/3     3            3           10s

kubectl get pods
# NAME                                READY   STATUS    RESTARTS   AGE
# nginx-deployment-7c5ddbdf54-2xkqn   1/1     Running   0          15s
# nginx-deployment-7c5ddbdf54-8mz4p   1/1     Running   0          15s
# nginx-deployment-7c5ddbdf54-x7fnw   1/1     Running   0          15s
```

A production Deployment also sets `resources` (what the scheduler books and the kernel enforces) and probes (how Kubernetes knows a Pod is ready for traffic) in the same container block. Each has its own article: [Resource Requests and Limits](resource_requests_limits.md) and [Health Checks and Probes](probes.md).

---

## Rolling Updates: Zero Downtime

Moving from `nginx:1.21` to `nginx:1.22` doesn't mean deleting everything and starting over. A Deployment performs a **rolling update**: it starts some new Pods, waits for them to become ready, removes some old ones, and repeats until only the new version remains. How many at a time is set by `maxSurge` and `maxUnavailable`, [below](#controlling-rollout-speed).

Whether callers see a gap depends on two things the Deployment can't supply itself. "Ready" only means something if the container has a **readiness probe**; without one, a Pod counts as ready the moment its container starts, before the application can answer, and traffic arrives too early. And the old Pods have to **shut down gracefully**: finish their in-flight requests when sent `SIGTERM` instead of dropping them. [Health Checks and Probes](probes.md) covers both.

**The production path is declarative**: edit the manifest and apply it. The change is in Git, reviewable and revertible:

``` yaml title="nginx-deployment.yaml (updated)"
    spec:
      containers:
      - name: nginx
        image: nginx:1.22  # changed from 1.21
```

⚠️ **Caution (Modifies Resources):**

```bash title="Apply the change and watch it roll out"
kubectl apply -f nginx-deployment.yaml
# deployment.apps/nginx-deployment configured

kubectl rollout status deployment/nginx-deployment
# Waiting for deployment "nginx-deployment" rollout to finish: 1 out of 3 new replicas have been updated...
# Waiting for deployment "nginx-deployment" rollout to finish: 2 out of 3 new replicas have been updated...
# deployment "nginx-deployment" successfully rolled out
```

⚠️ **Caution (Modifies Resources): a dev shortcut, not the production path:**

```bash title="Change the image imperatively"
kubectl set image deployment/nginx-deployment nginx=nginx:1.22
```

This does the same thing imperatively. It's fine for a quick test on a scratch cluster, but it changes nothing in Git: the next apply of the manifest, or Flux's next reconcile, quietly puts the old image back. Treat it the way you'd treat editing a file directly on a server.

### Controlling Rollout Speed

The default pace is a reasonable guess, not a rule. Two fields trade speed against capacity and availability:

``` yaml title="deployment-with-strategy.yaml" linenums="1"
apiVersion: apps/v1
kind: Deployment
metadata:
  name: web-app
spec:
  replicas: 10
  strategy:
    type: RollingUpdate  # (1)!
    rollingUpdate:
      maxSurge: 2  # (2)!
      maxUnavailable: 1  # (3)!
  selector:
    matchLabels:
      app: web
  template:
    metadata:
      labels:
        app: web
    spec:
      containers:
      - name: web
        image: myapp:v2
```

1. `RollingUpdate` is the default. `Recreate` stops every old Pod before starting new ones, which means downtime; it exists for applications that can't run two versions at once.
2. How many Pods may exist above `replicas` during the rollout. A percentage rounds up.
3. How many of the `replicas` may be unavailable during the rollout. A percentage rounds down.

**Why these get tuned:** `maxSurge` costs capacity: 2 extra Pods means 2 extra Pods' worth of CPU and memory the scheduler has to find *right now*, on a cluster other teams are scheduling onto too. `maxUnavailable` costs availability: during the rollout, fewer replicas serve traffic. The defaults (25% each) are a reasonable start; for anything user-facing, set `maxUnavailable: 0` so capacity never drops, as long as `maxSurge` stays above 0 (both can't be 0).

### Rollback: The Panic Button

A Deployment keeps its previous ReplicaSets (10 by default, set by `revisionHistoryLimit`), so a bad rollout can be reversed without rebuilding anything:

✅ **Safe (Read-Only):** `rollout history`. ⚠️ **Caution (Modifies Resources):** `rollout undo`.

```bash title="Roll back a Deployment"
kubectl rollout history deployment/nginx-deployment  # (1)!
# REVISION  CHANGE-CAUSE
# 1         <none>
# 2         image updated to 1.22

kubectl rollout undo deployment/nginx-deployment  # (2)!
# deployment.apps/nginx-deployment rolled back

kubectl rollout undo deployment/nginx-deployment --to-revision=1  # (3)!
```

1. `CHANGE-CAUSE` is copied from the Deployment's `kubernetes.io/change-cause` annotation, so setting that annotation in the manifest alongside each change gives the history meaning. (Old guides use `kubectl --record` for this; the flag is deprecated.)
2. Puts the previous revision's Pod template back. It's a normal rolling update in reverse: the kept ReplicaSet scales up as the current one scales down, so it takes about as long as a rollout, minus any image build.
3. Or go back to a specific revision.

How a rollback fits depends on who applies the cluster's configuration. Applied by hand, `rollout undo` is the quick way back. Under Flux, it lasts only until the next reconcile, which re-applies the manifest with the bad image. The rollback that sticks is a `git revert` of the change, published as a new artifact. In an incident, `rollout undo` with the Kustomization suspended buys time while the revert goes through; the revert is still the fix.

---

## Scaling Deployments

Scaling is a change to `replicas`, and the production path is the same as for an image: change the number in the manifest and apply it.

⚠️ **Caution (Modifies Resources): a dev shortcut:**

```bash title="Scale imperatively"
kubectl scale deployment/nginx-deployment --replicas=5
```

Fine for "more capacity for this load test, right now." It lasts until the next apply or reconcile, which resets `replicas` to the manifest's number.

**Autoscaling:** a HorizontalPodAutoscaler (HPA) adjusts `replicas` automatically, here to keep average CPU use near 80% of what the Pods request:

``` yaml title="nginx-hpa.yaml" linenums="1"
apiVersion: autoscaling/v2
kind: HorizontalPodAutoscaler
metadata:
  name: nginx-deployment
spec:
  scaleTargetRef:  # (1)!
    apiVersion: apps/v1
    kind: Deployment
    name: nginx-deployment
  minReplicas: 2
  maxReplicas: 10
  metrics:
  - type: Resource
    resource:
      name: cpu
      target:
        type: Utilization
        averageUtilization: 80  # (2)!
```

1. The Deployment whose `replicas` this HPA controls.
2. A percentage of the Pods' CPU **requests**, which is why an HPA can't work on containers without them ([Resource Requests and Limits](resource_requests_limits.md)). It also needs the cluster's metrics-server installed.

Once an HPA owns `replicas`, **remove `replicas` from the Deployment's manifest**. Otherwise every apply, and every Flux reconcile, resets the count to the manifest's number and fights the autoscaler. (Removing it from a running Deployment drops it to the default of 1 at the next apply, so do it with the HPA already in place and expect a brief dip.)

---

## Working with Deployments

The commands from this article, gathered as a reference and grouped by how much each can affect:

``` bash title="Deployment Operations"
# Read-only
kubectl get deployments
kubectl get deploy                          # short form
kubectl describe deployment nginx-deployment
kubectl get replicasets                     # see the ReplicaSets underneath
kubectl rollout status deployment/nginx-deployment

# ⚠️ Modifies resources
kubectl rollout pause deployment/nginx-deployment
kubectl rollout resume deployment/nginx-deployment
kubectl rollout restart deployment/nginx-deployment   # replace every Pod, as a rolling update

# 🚨 Destructive
kubectl delete deployment nginx-deployment
```

!!! warning "Blast Radius: Deleting a Deployment"
    Deleting a Deployment deletes its ReplicaSets and every Pod they own. A Service that routed to those Pods now has no endpoints, and callers get connection failures, not a graceful error. Check the name and your context before running it. On a cluster Flux manages, a Deployment deleted by hand comes back at the next reconcile; removing it for good means removing it from Git.

---

## Practice Exercises

??? question "Exercise 1: Manual Deletion"
    You have a Deployment managing 3 Pods. You manually delete one Pod with `kubectl delete pod <pod-name>`. What happens 5 seconds later?

    ??? tip "Solution"
        **A replacement Pod already exists**, with a new name.

        The ReplicaSet controller sees 2 Pods where it wants 3 and creates one immediately, usually within a second. It's the same mechanism that recovers from a node failure: self-healing doesn't distinguish "someone deleted it" from "the hardware failed."

??? question "Exercise 2: Updating Images"
    You update the image from `nginx:1.21` to `nginx:1.22` on a Deployment with 10 replicas and apply it. Does Kubernetes kill all 10 Pods at once?

    ??? tip "Solution"
        **No.** The defaults are `maxUnavailable: 25%` and `maxSurge: 25%`. For 10 replicas, 25% unavailable rounds down to 2 and 25% surge rounds up to 3, so at least 8 Pods stay available and there are never more than 13 in total. With readiness probes and graceful shutdown in place, the application stays up throughout.

??? question "Exercise 3: Rollback Scenario"
    v2.0 of `my-app` is crashing in production, and the cluster's configuration is applied by Flux. What's the fastest way back to the working v1.0, and what makes the rollback stick?

    ??? tip "Solution"
        The fast lever is the kept ReplicaSet, but under Flux it has to be protected from the next reconcile:

        ```bash title="Roll back now, fix in Git"
        flux suspend kustomization my-app  # (1)!
        kubectl rollout undo deployment/my-app  # (2)!
        git revert <commit-that-shipped-v2>  # (3)!
        flux resume kustomization my-app  # (4)!
        ```

        1. Stop Flux re-applying v2.0 while you work.
        2. Roll back to the previous ReplicaSet: no rebuild, no CI wait.
        3. Revert the change in Git and let it publish as a new artifact.
        4. Resume once the revert is published; Flux now applies v1.0, which matches what's running.

        Without Flux, step 2 alone is the rollback, and the manifest still needs fixing before anyone applies it again.

---

## Quick Recap

| Object | Purpose |
| :--- | :--- |
| **Pod** | Atomic unit of execution |
| **ReplicaSet** | Ensures the correct number of Pods exist |
| **Deployment** | Manages versions, rollouts, and rollbacks |
| **Rolling Update** | Gradual replacement, old version → new; no downtime only with readiness probes and graceful shutdown |
| **Rollback** | `rollout undo` reuses a kept ReplicaSet; under GitOps, `git revert` is what makes it stick |
| **Self-Healing** | Automatic Pod replacement on failure |
| **HPA** | Owns `replicas` once in place; remove `replicas` from the manifest |

## What's Next?

A Deployment turns "3 replicas, please" into an application that repairs itself and updates without downtime, given two things it can't supply itself: [Resource Requests and Limits](resource_requests_limits.md), so the scheduler and the node behave predictably under load, and [Health Checks and Probes](probes.md), so Kubernetes knows when a Pod is ready.

**Next:** [ReplicaSets Under the Hood](replicasets.md): the layer underneath, and how it decides which Pods are its own.

---

## Further Reading

### Official Documentation

- [Kubernetes Docs: Deployments](https://kubernetes.io/docs/concepts/workloads/controllers/deployment/) - Complete deployment reference
- [Deployment Strategies](https://kubernetes.io/docs/concepts/workloads/controllers/deployment/#strategy) - RollingUpdate vs Recreate

### Deep Dives

- [Performing a Rolling Update](https://kubernetes.io/docs/tutorials/kubernetes-basics/update/update-intro/) - Tutorial walkthrough
- [Horizontal Pod Autoscaling](https://kubernetes.io/docs/concepts/workloads/autoscaling/horizontal-pod-autoscale/) - How the HPA decides, including the advice on `replicas`

### Related Articles

- [Pods: The Atomic Unit](pods.md) - What Deployments manage
- [ReplicaSets Under the Hood](replicasets.md) - How Deployments work internally
- [Resource Requests and Limits](resource_requests_limits.md) - What to set inside the container block
- [Health Checks and Probes](probes.md) - How Kubernetes knows a Pod is ready
