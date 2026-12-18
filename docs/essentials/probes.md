---
date: "2026-07-19 09:00"
title: "Liveness, Readiness & Startup Probes Explained"
description: "Liveness, readiness and startup probes: what each one controls, the defaults that bite, the mistake that turns a dependency outage into a crash loop, and graceful shutdown."
---
# Health Checks and Probes

<!-- PATHWAY_ROADMAP:START -->
<div class="pathway-pills" markdown>
:material-map-marker-path: <span class="pathway-pills__label">Part of a deep dive:</span> [Workloads](deployments.md){: .pathway-pill }
</div>

??? abstract ":material-map-legend: Consult the map"

    <div class="grid cards" markdown>

    -   :material-rocket-launch-outline: __Workloads__ — step 5 of 5

        ---

        ← [Resource Requests and Limits](resource_requests_limits.md) · **you are here** · *(last step)* →

        [Start the deep dive →](deployments.md)

    </div>
<!-- PATHWAY_ROADMAP:END -->

A Pod can be `Running` and still be broken. A deadlocked process is alive, so `kubectl get pods` shows `1/1`, but every request to it hangs. A process that's still loading its data at startup is alive too, and not ready to answer. By default, Kubernetes only knows whether the process exists, so it treats both as healthy.

**Probes tell it more.** They define "alive" and "ready" on the application's terms, and Kubernetes acts on those definitions: it restarts containers that are stuck, and sends traffic only to Pods that are ready for it.

!!! info "What You'll Learn"
    - The three probe types, and what each one triggers when it fails
    - The four probe mechanisms (HTTP, TCP, gRPC and exec), and the defaults behind the timing fields
    - The mistake that turns a brief dependency outage into a crash loop
    - How a Pod shuts down without dropping requests

---

<figure markdown>
![A timeline. First the startup probe checks until it passes once, giving a slow-booting app time; liveness and readiness are held off meanwhile, and if startup fails for too long the container is restarted. After it passes, two probes run side by side and independently. Liveness: when it fails, the container is restarted. Readiness: when it fails, the Pod is taken out of the Service until it passes again. A Pod can be alive and not ready.](../images/essentials_probes/probes_timeline.svg){ width="900" }
<figcaption>Each probe has one consequence. Liveness restarts, readiness removes from traffic, startup buys time.</figcaption>
</figure>

---

## Three Probes, Three Different Actions

<div class="grid cards" markdown>

-   :material-heart-pulse: **Liveness: is it alive?**

    ---

    **On failure:** the container is restarted.

    **Use for:** deadlocks, hung states, anything a restart would actually fix.

    **Don't use for:** anything a restart *won't* fix; see below. It's the most common probe mistake.

-   :material-traffic-light: **Readiness: is it ready for traffic?**

    ---

    **On failure:** the Pod is marked not ready, and its address is marked not ready in the Service's EndpointSlice, so it gets no new traffic. **The container is not restarted**; it's only out of rotation until the probe passes again.

    **Use for:** startup warm-up, temporary overload, and dependencies the app can't serve any request without (with the caveat [below](#the-mistake-checking-dependencies-in-the-liveness-probe)).

-   :material-rocket-launch: **Startup: has it finished starting?**

    ---

    **What it does:** holds off the liveness and readiness probes until it passes once. It exists for applications with long, unpredictable startup times that a normal liveness probe would kill mid-startup.

    **Use for:** legacy apps, anything that takes minutes rather than seconds to become ready.

</div>

---

## The Mistake: Checking Dependencies in the Liveness Probe

This is the most common probe mistake, and it's worth understanding *why* it's wrong.

```yaml title="WRONG: liveness checks the database"
livenessProbe:
  httpGet:
    path: /healthz   # /healthz internally checks: "is the database reachable?"
    port: 8080
```

**What happens when the database has a brief outage:** the database is unreachable → `/healthz` fails → Kubernetes restarts the container → the database is *still* unreachable (restarting the app didn't fix it) → the new container fails its liveness probe too → another restart. And because every replica checks the same database, every replica restarts at once. The delays between restarts grow each time (the `CrashLoopBackOff` back-off), so a five-second blip can leave the application down for minutes after the database is back.

**The fix** is a division of labor: liveness checks only whether the process itself is stuck; readiness checks whether it can currently serve traffic, dependencies included.

```yaml title="RIGHT: dependencies belong in readiness, if anywhere"
readinessProbe:
  httpGet:
    path: /ready      # checks the database; if it's down, the Pod gets no new traffic
    port: 8080

livenessProbe:
  httpGet:
    path: /healthz    # only checks "is the process responding at all"
    port: 8080
```

When the database goes down under this setup, the readiness probe fails and the Pod stops getting new traffic. Nothing restarts. When the database recovers, the probe passes again and the Pod rejoins on its own: no crash loop, no manual intervention.

One caveat. If *every* replica depends on the same database, every replica goes not ready at once, and the Service has no ready endpoints: callers get connection errors instead of a response. Sometimes that's right. Often it's better for the application to stay ready and answer quickly with an error of its own (an HTTP 503, say), which callers and dashboards understand, and to keep readiness for what's specific to one Pod: still starting, or overloaded.

---

## Probe Mechanisms

Every example so far used `httpGet`, but Kubernetes can probe a container four ways, and the right one depends on what the container exposes:

=== "HTTP"
    The most common type. The `kubelet` sends an HTTP GET; any status from 200 to 399 is a success.

    ``` yaml title="HTTP probe" linenums="1"
    livenessProbe:
      httpGet:
        path: /healthz  # (1)!
        port: 8080  # (2)!
      initialDelaySeconds: 30
      periodSeconds: 10
      timeoutSeconds: 5
      failureThreshold: 3
    ```

    1. The application must implement this endpoint, and it should be cheap: it's called every few seconds.
    2. The container's port (or its name from `ports`), not the Service's port.

    **Use for:** anything with an HTTP interface, which is most services.

=== "TCP"
    The simplest check: can the `kubelet` open a TCP connection to the port?

    ``` yaml title="TCP probe" linenums="1"
    readinessProbe:
      tcpSocket:
        port: 6379  # (1)!
      initialDelaySeconds: 5
      periodSeconds: 10
    ```

    1. For example, 6379 for Redis.

    **Use for:** services that speak neither HTTP nor gRPC. **Limitation:** it confirms something is listening, nothing about whether the application behind the port works.

=== "gRPC"
    For services that implement the standard [gRPC health checking protocol](https://grpc.io/docs/guides/health-checking/), the `kubelet` can call it directly (stable since Kubernetes 1.27):

    ``` yaml title="gRPC probe" linenums="1"
    readinessProbe:
      grpc:
        port: 9090  # (1)!
      periodSeconds: 10
    ```

    1. The port the gRPC server listens on. The service must answer the standard `grpc.health.v1.Health/Check` call with `SERVING`.

    **Use for:** gRPC services, which otherwise needed a helper binary inside the image and an exec probe.

=== "Exec"
    Runs a command inside the container; success is exit code `0`.

    ``` yaml title="Exec probe" linenums="1"
    livenessProbe:
      exec:
        command:  # (1)!
        - cat
        - /tmp/healthy
      initialDelaySeconds: 5
      periodSeconds: 10
    ```

    1. The command must exist inside the container image, and runs without a shell unless you call one.

    **Use for:** checks the other mechanisms can't express. **Caution:** starting a process for every probe has real overhead on a busy node; prefer HTTP or gRPC when you can.

---

## Timing Fields

Every probe shares the same timing fields, and the defaults matter, because most probes rely on them:

| Field | Purpose | Default | Recommendation |
|-------|---------|---------|----------------|
| `initialDelaySeconds` | Delay before the first probe | 0 | Small; use a startup probe for slow starts |
| `periodSeconds` | How often to probe | 10 | 5 to 10s for readiness, 10 to 30s for liveness |
| `timeoutSeconds` | How long to wait for an answer | **1** | Raise it: one slow garbage-collection pause fails a 1-second probe |
| `failureThreshold` | Consecutive failures before acting | 3 | 3 to 5, so a single blip doesn't trigger anything |
| `successThreshold` | Consecutive successes to count as passing again | 1 | Must be 1 for liveness and startup |

**A fast-starting service** (a small Go binary, say) needs little beyond the defaults. **A slow-starting one** (a JVM application warming up for a minute or two) needs a startup probe, so the liveness probe isn't racing the startup:

```yaml title="Startup probe covering a slow boot"
startupProbe:
  httpGet:
    path: /healthz
    port: 8080
  periodSeconds: 10
  failureThreshold: 18  # 18 × 10s = up to 180s allowed for startup
livenessProbe:
  httpGet:
    path: /healthz
    port: 8080
  periodSeconds: 10
  failureThreshold: 3
```

Without the startup probe, the liveness probe would fail three times, 30 seconds in, long before a two-minute startup finished, and Kubernetes would restart the container again and again without ever letting it finish starting.

---

## Graceful Shutdown

Readiness decides when a Pod starts getting traffic; shutdown decides how it stops. Every rolling update and every node drain deletes Pods, and a Pod that drops its in-flight requests on the way out turns each of those into a burst of errors.

When a Pod is deleted, two things start at the same time:

- The Pod's address is marked **terminating** (and not ready) in the Service's EndpointSlices, and every node's `kube-proxy`, plus any ingress controller, updates its rules to stop sending new traffic. That takes a moment to reach everywhere.
- The `kubelet` runs the container's `preStop` hook, if it has one, then sends the main process `SIGTERM`. If the container is still running when the grace period (`terminationGracePeriodSeconds`, 30 seconds by default) runs out, it gets `SIGKILL`.

Two things follow. The application must handle `SIGTERM` by finishing the requests it has and then exiting, rather than dying on the spot (many runtimes and frameworks exit immediately by default). And because the routing update races the signal, a few new requests can still arrive just *after* `SIGTERM`. A short `preStop` sleep keeps the old Pod serving while the routing catches up:

``` yaml title="Shutdown settings in a Pod template" linenums="1"
spec:
  terminationGracePeriodSeconds: 45  # (1)!
  containers:
  - name: web
    image: registry.example.com/my-team/web:1.4.2
    lifecycle:
      preStop:
        sleep:
          seconds: 5  # (2)!
```

1. The whole budget: the `preStop` hook plus the application's own shutdown must fit inside it.
2. Keep serving for 5 seconds before `SIGTERM` is sent, while load balancers stop routing to this Pod. The built-in `sleep` action (stable since Kubernetes 1.34) works even in images with no `sleep` binary.

With readiness probes on the way in and graceful shutdown on the way out, a rolling update can replace every Pod without a caller noticing. [Pod Termination](https://kubernetes.io/docs/concepts/workloads/pods/pod-termination/) in the official docs walks through the sequence in full.

---

## Practice Exercises

??? question "Exercise 1: Add Probes to a Deployment"
    Add liveness and readiness probes to an nginx Deployment.

    ??? tip "Solution"
        ``` yaml title="deployment-with-probes.yaml" linenums="1"
        spec:
          template:
            spec:
              containers:
              - name: nginx
                image: nginx:1.21
                ports:
                - containerPort: 80
                livenessProbe:
                  httpGet:
                    path: /
                    port: 80
                  initialDelaySeconds: 10
                  periodSeconds: 10
                  failureThreshold: 3
                readinessProbe:
                  httpGet:
                    path: /
                    port: 80
                  initialDelaySeconds: 5
                  periodSeconds: 5
                  failureThreshold: 3
        ```

        This is a fragment to merge into a full Deployment, such as the one in [Deployments](deployments.md). Then:

        ```bash title="Apply and check the probes"
        kubectl apply -f nginx-deployment.yaml
        kubectl describe pod <pod-name>
        # the Liveness: and Readiness: lines show each probe's settings;
        # Events lists probe failures, if any (successes aren't recorded)
        ```

??? question "Exercise 2: Spot the Bug"
    A teammate wrote this probe config for a service with a flaky third-party payment API dependency. What will happen the next time that API has an outage, and how would you fix it?

    ```yaml
    livenessProbe:
      httpGet:
        path: /healthz   # checks payment API connectivity
        port: 8080
      periodSeconds: 10
      failureThreshold: 3
    ```

    ??? tip "Solution"
        **What happens:** the payment API goes down → `/healthz` starts failing → after 3 failures (30 seconds) Kubernetes restarts the container → the payment API is still down → the new container fails too → restarts with growing delays, on every replica at once, until the outage ends and then some. A third-party outage becomes an outage of your own service.

        **The fix:** take the payment-API check out of liveness, and make `/healthz` check only the process's own state:

        ```yaml
        readinessProbe:
          httpGet:
            path: /ready   # checks payment API
            port: 8080
          periodSeconds: 5
          failureThreshold: 3
        livenessProbe:
          httpGet:
            path: /healthz   # internal state only
            port: 8080
          periodSeconds: 10
          failureThreshold: 3
        ```

        Now an outage takes the Pods out of rotation without restarting anything, and they rejoin once the API recovers. Better still, if the service does more than take payments: leave the payment API out of readiness too, so the rest of the service keeps working and payment requests get a fast, explicit error.

---

## Quick Recap

| Probe | Purpose | On Failure |
|------------|---------|---------------|
| **Liveness** | Is the process alive? | Container restarted |
| **Readiness** | Ready for traffic? | Marked not ready in the EndpointSlice; not restarted |
| **Startup** | Finished starting? | Holds off liveness and readiness until it passes once |

**Mechanisms:** HTTP (most common), TCP (port open only), gRPC (the standard health protocol), exec (a custom command, with overhead).

**Defaults to override:** `timeoutSeconds` is 1 second.

**The rule that prevents crash loops:** shared dependencies never go in liveness, and rarely in readiness.

**Graceful shutdown:** handle `SIGTERM`, finish in-flight requests, and add a short `preStop` sleep so routing catches up.

## What's Next?

With [Resource Requests and Limits](resource_requests_limits.md) and probes in place, a Deployment's containers tell Kubernetes what they need, when they're ready, and when they're stuck. When something still goes wrong, the symptoms show up in the `STATUS` column first.

**Next:** [Diagnosing Pod Failure States](pod_failure_states.md): what `Pending`, `ImagePullBackOff`, `CrashLoopBackOff` and `OOMKilled` mean, and how to trace each to its cause.

---

## Further Reading

### Official Documentation

- [Kubernetes Docs: Configure Liveness, Readiness, and Startup Probes](https://kubernetes.io/docs/tasks/configure-pod-container/configure-liveness-readiness-startup-probes/) - Complete probe configuration reference
- [Kubernetes Docs: Pod Lifecycle](https://kubernetes.io/docs/concepts/workloads/pods/pod-lifecycle/) - Pod phases, conditions and container probes
- [Kubernetes Docs: Pod Termination](https://kubernetes.io/docs/concepts/workloads/pods/pod-termination/) - The shutdown sequence, grace periods and `preStop` hooks
- [Pods and Endpoints Termination Flow](https://kubernetes.io/docs/tutorials/services/pods-and-endpoint-termination-flow/) - A tutorial that watches terminating endpoints during shutdown

### Related Articles

- [Deployments](deployments.md) - Where probes live in a real Pod spec
- [Resource Requests and Limits](resource_requests_limits.md) - The other half of a production-ready Pod spec
