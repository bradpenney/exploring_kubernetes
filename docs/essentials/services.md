---
date: "2026-02-08 15:51"
title: "Services: Stable Networking for Kubernetes Pods"
description: "How Kubernetes Services give short-lived Pods a stable name and address: selectors, ready endpoints, the Service types, DNS, and port-forwarding."
---
# Services: How Your Apps Talk to Each Other

<!-- PATHWAY_ROADMAP:START -->
<div class="pathway-pills" markdown>
:material-map-marker-path: <span class="pathway-pills__label">Part of a deep dive and a pathway:</span> [Core Primitives](pods.md){: .pathway-pill } [Put Your Kubernetes App on the Internet](https://bradpenney.io/pathways/cluster-to-internet){: .pathway-pill }
</div>

??? abstract ":material-map-legend: Consult the map"

    <div class="grid cards two-col" markdown>

    -   :material-cube-outline: __Core Primitives__ — step 2 of 5

        ---

        ← [Pods Deep Dive](pods.md) · **you are here** · [ConfigMaps and Secrets](config_and_secrets.md) →

        [Start the deep dive →](pods.md)

    -   :material-server-network: __Put Your Kubernetes App on the Internet__ — step 6 of 13

        ---

        ← [TLS Basics: How HTTPS Actually Works](https://networking.bradpenney.io/essentials/tls/tls_basics/) · **you are here** · [LoadBalancer Services: From Cloud to Bare Metal](https://k8s.bradpenney.io/essentials/loadbalancer_services/) →

        [Start the pathway →](https://bradpenney.io/pathways/cluster-to-internet)

    </div>
<!-- PATHWAY_ROADMAP:END -->

An application made of several parts needs them to find each other: a frontend calls a backend API, the API calls a cache. On Kubernetes, the backend runs as a set of Pods that are replaced over time, each replacement with a new IP address, so there's no fixed address to put in the frontend's configuration. A **Service** provides one: a permanent name and virtual IP address for a group of Pods, which stays the same while the Pods behind it change.

!!! info "What You'll Learn"
    By the end of this article, you'll understand:

    - **Why Pod IPs can't be used directly**, and what a Service does instead
    - **How a Service finds its Pods** using labels and selectors, and why only *ready* Pods get traffic
    - **The Service types** (ClusterIP, NodePort, LoadBalancer, ExternalName) and when each fits
    - **How other Pods find a Service by name**, in the same namespace and in others
    - **Port-forwarding** for reaching a Service from your own machine, and its limits
    - **The `kubectl` commands** for inspecting a Service and the Pods behind it

---

<figure markdown>
![Two panels. Calling a Pod by IP: the frontend calls 10.42.0.5, but that Pod is gone and its replacement has the new address 10.42.0.17, so the hardcoded call breaks; Pods are replaced all the time and their IPs change. Calling a Service by name: the frontend calls backend-svc, which has a stable name and IP and forwards to whichever backend Pods exist now, at 10.42.0.9, 10.42.0.12 and 10.42.0.17.](../images/essentials_services/stable_address.svg){ width="900" }
<figcaption>Pod IPs are disposable. A Service gives callers one address that outlives every Pod behind it.</figcaption>
</figure>

---

## The Networking Problem Services Solve

[Pods](pods.md) are disposable: a rollout, an eviction or a node failure replaces them, and every replacement is a new Pod with a **new IP address**. (A container that crashes and restarts *inside* the same Pod keeps the Pod's IP; it's replacement that changes it.)

A frontend configured with `http://10.42.0.5` breaks at the next rollout. Even an address that somehow tracked one Pod would send every request to that one Pod, instead of spreading them across all the replicas.

**A Service fixes this with two stable things:**

1. A **virtual IP address**, the ClusterIP, that doesn't change for the life of the Service
2. A **DNS name** to use in application configuration, such as `http://backend-svc`

Behind them, Kubernetes keeps the list of Pods to send traffic to up to date, so the calling application never needs to know which Pods exist.

---

## How Services Find Pods: Labels and Selectors

A Service doesn't hardcode Pod names or IPs: it uses **label selectors** to dynamically find matching Pods.

1. You give your Pods a label: `app: backend`
2. You configure the Service to select Pods with `app: backend`
3. Kubernetes watches for Pods with that label and sends the Service's traffic to the ones that are **ready**

<figure markdown>
![A Service with selector app=backend matches three Pods labeled app=backend and ignores a Pod labeled app=frontend. The EndpointSlice controller lists every matching Pod in an EndpointSlice: 10.42.0.5 and 10.42.0.12 on port 8080 are ready. The Pod at 10.42.0.9 matches the selector but is failing its readiness probe, so it stays listed, marked not ready. kube-proxy on every node reads the list and programs iptables or nftables rules for the ready Pods only, so a packet sent to the Service's ClusterIP is rewritten to one ready Pod IP.](../images/essentials_services/endpoints.svg){ width="900" }
<figcaption>The selector picks the candidates, the EndpointSlice records which are ready, and <code>kube-proxy</code> turns the ready ones into kernel rules on every node.</figcaption>
</figure>

When a Pod stops, or fails its readiness probe, it's removed from the Service's list; when a new matching Pod becomes ready, it's added. Nobody edits the list by hand.

Deployments, NetworkPolicies and `kubectl get -l` select Pods the same way. [Labels and Selectors](labels_selectors.md) covers the rest: set-based selectors, the recommended label set, and how labels should be designed.

!!! info "What's actually doing the work"
    No proxy process sits in the request path of a ClusterIP Service. The virtual IP isn't assigned to any machine; it exists only as rules in each node's kernel. Two components maintain it:

    - **The EndpointSlice controller** watches the Pods matching the Service's selector and records their current IP:port pairs in **EndpointSlice** objects, marking each one ready or not. This is the live membership list: when a Pod's readiness probe fails, it's marked not ready here, which is *why* that Pod stops receiving traffic. (The older `Endpoints` object holds the same list and is deprecated since Kubernetes 1.33.)
    - **`kube-proxy`** runs on every node, watches those EndpointSlices, and programs the kernel, with `iptables` rules by default or `nftables` rules, so that a packet sent to the ClusterIP has its destination rewritten (DNAT, destination network address translation) to one of the ready Pods, chosen at random for each new connection. Some network plugins replace `kube-proxy` and do the same job themselves.

    So a Service is *bookkeeping in the cluster plus kernel rules on every node*. When traffic isn't spreading the way you expect, or a Pod you thought was gone still gets requests, this is the layer to check, starting with the EndpointSlices.

---

## Service Types

A Service's `type` decides **who can reach it**, and how.

=== ":material-lock: ClusterIP (default)"

    **Why it matters:** it's the narrowest exposure. The address only works from inside the cluster: other Pods can reach it, nothing outside can.

    **When to use it:** anything that only other parts of your application need to call.

    - Gets a stable cluster-internal IP (for example, `10.96.45.123`)
    - Reachable by DNS name from within the cluster (for example, `http://backend-svc`)
    - **Not** reachable from outside the cluster
    - Reachable from Pods in **every** namespace by default. "Internal" isn't a security boundary between teams; NetworkPolicies are what restrict which Pods may connect

    **Example:** A backend API only your frontend calls. An internal cache. A worker queue processor.

=== ":material-network: NodePort"

    **Why it matters:** it opens the same port on **every node's** IP address and forwards it to the Service, so anything that can reach a node can reach the Service.

    **When to use it:** rarely on its own. It's the building block most LoadBalancer implementations use underneath, and a stopgap for testing.

    - Port range: 30000 to 32767 by default, allocated by the cluster unless you pick one
    - Reachable at `<NodeIP>:<NodePort>`, on every node, including nodes running none of the Service's Pods
    - Callers have to know node addresses, which change as nodes are replaced, and the port is open on every node's firewall

=== ":material-cloud: LoadBalancer"

    **Why it matters:** it asks the platform for a real load balancer with its own address in front of the Service.

    **When to use it:** exposing a Service outside the cluster, usually just the cluster's one entry point (a Gateway or Ingress controller) rather than each application.

    - In a cloud, the provider creates a network load balancer (on AWS, an NLB, or a Classic Load Balancer on older setups), which costs money for each one
    - The address can be public or private, depending on how the Service is annotated
    - On your own hardware, something in the cluster has to fulfill the request: MetalLB, or the load balancer feature of a network plugin such as Cilium. Without one, the Service waits with `EXTERNAL-IP <pending>` forever

    What gets created, and why one per application gets expensive, is covered in [LoadBalancer Services](loadbalancer_services.md).

=== ":material-dns: ExternalName"

    **Why it matters:** it gives something *outside* the cluster a Service name inside it. There are no Pods and no selector; the cluster's DNS answers the Service's name with another DNS name.

    **When to use it:** to give in-cluster callers one stable name for an external dependency (a managed database, a partner's API) that can later be repointed without touching every caller.

    - `spec.externalName: db.example.com` makes `backend-db` resolve to `db.example.com` (a DNS `CNAME` record)
    - Nothing is proxied: callers connect to the external host directly
    - HTTP and TLS can break: the client still sends the Service's name as the hostname, which the external server won't recognize or have a certificate for

---

## Creating a ClusterIP Service

ClusterIP is the type almost every application uses: a stable internal address for Pods that other Pods call.

```yaml title="backend-service.yaml" linenums="1"
apiVersion: v1
kind: Service
metadata:
  name: backend-svc  # (1)!
spec:
  type: ClusterIP  # (2)!
  selector:
    app: backend  # (3)!
  ports:
  - protocol: TCP
    port: 80  # (4)!
    targetPort: 8080  # (5)!
```

1. The Service's name becomes its DNS name: other Pods call `http://backend-svc`
2. ClusterIP is the default, so `type` can be left out
3. Sends traffic to ready Pods labeled `app: backend`
4. The port the Service listens on, which callers connect to
5. The port the Pods listen on, which can differ from `port`. It can also name a port (`targetPort: http`) declared in the Pod's `containerPort` list, so the Pod's port number can change without editing the Service

`type`, `selector` and `ports` are three of the many fields on [`ServiceSpec`, core/v1/types.go](https://github.com/kubernetes/api/blob/v0.36.2/core/v1/types.go#L5979-L6227) in the Kubernetes API source. The same struct holds `externalTrafficPolicy`, `sessionAffinity` and the dual-stack `ipFamilies` fields, which this article doesn't cover. One detail is visible in the type itself: `Selector` is a plain `map[string]string`, so a Service can only match labels by exact value, never with the set-based expressions Deployments allow.

```bash title="Apply and verify"
kubectl apply -f backend-service.yaml
# service/backend-svc created

kubectl get services
# NAME           TYPE        CLUSTER-IP      EXTERNAL-IP   PORT(S)   AGE
# backend-svc    ClusterIP   10.96.45.123    <none>        80/TCP    5s
```

Once the Service exists, the cluster's DNS resolves its name. How much of the name a caller needs depends on where the caller is:

| Caller | Name to use |
|---|---|
| A Pod in the same namespace | `backend-svc` |
| A Pod in another namespace | `backend-svc.dev-yourteam` |
| Anywhere in the cluster, unambiguous | `backend-svc.dev-yourteam.svc.cluster.local` |

The short name works only within the namespace because each Pod's DNS configuration searches its own namespace first. (`cluster.local` is the default cluster domain; some clusters use a different one.)

A Service can also be **headless**: with `clusterIP: None`, it gets no virtual IP, and its DNS name returns the IP addresses of the ready Pods themselves. Applications that need to reach each Pod individually, such as the members of a database cluster, use this instead of load-balanced traffic.

---

## Port-Forwarding: Local Development Access

To call a ClusterIP Service from your own machine during development, `kubectl port-forward` opens a tunnel from a local port into the cluster.

```bash title="Forward a local port to a Service"
kubectl port-forward service/backend-svc 8080:80
# Forwarding from 127.0.0.1:8080 -> 80
```

Requests to `http://localhost:8080` now reach the application in the cluster.

!!! warning "A port-forward reaches one Pod, not the Service"
    `kubectl port-forward service/...` uses the Service only to pick **one** of its Pods when it starts, then forwards every connection to that Pod: no spreading across replicas, and no readiness checks. If that Pod is deleted, the forward ends and has to be restarted. It's a debugging tunnel, and it runs until you press `Ctrl+C`. [Essential kubectl Commands](../day_one/kubectl/commands.md) covers the details.

---

## Essential kubectl Commands

Three read-only commands answer most questions about a Service:

✅ **Safe (Read-Only):**

```bash title="Inspect a Service and what's behind it"
kubectl get svc  # (1)!
kubectl describe service backend-svc  # (2)!
kubectl get endpointslices -l kubernetes.io/service-name=backend-svc  # (3)!
# NAME                ADDRESSTYPE   PORTS   ENDPOINTS              AGE
# backend-svc-7xk2p   IPv4          8080    10.42.0.5,10.42.0.12   5m
```

1. List the Services in the current namespace.
2. One Service in detail: type, selector, ports and the addresses behind it.
3. The EndpointSlices for one Service: the Pod addresses currently receiving its traffic. Every slice carries the label `kubernetes.io/service-name`, which is how to find a Service's slices.

When a Service exists but traffic reaches nothing, there are two usual causes. If its selector matches no Pods, the slice is empty and `ENDPOINTS` shows `<unset>`. If it matches Pods that aren't ready, their addresses *are* listed, but marked not ready, and `kubectl describe endpointslice` shows `Ready: false` against each one. Exercise 3 below works through both.

---

## Practice Exercises

??? question "Exercise 1: Label Selectors"
    A Service has the selector `app: web`. You have three Pods with these labels:

    - Pod A: `app: web, tier: frontend`
    - Pod B: `app: api, tier: backend`
    - Pod C: `app: web, version: v2`

    Which Pods receive traffic from this Service?

    ??? tip "Solution"
        **Pod A and Pod C.**

        A selector is an AND of every key and value in it: a Pod must carry **all** of them to match. Here the selector has one pair, `app: web`, which Pods A and C have and Pod B doesn't.

        **Extra** labels on a Pod (`tier: frontend`, `version: v2`) don't prevent a match. Which is also how two Deployments can end up sharing one Service by accident: if `version: v2` Pods came from a second Deployment, the Service sends traffic to both versions.

??? question "Exercise 2: Service Type Selection"
    An application has three components:

    1. A payments API, which only the order service should call, and never the internet
    2. A public web frontend, reachable from the internet, on Amazon EKS (Elastic Kubernetes Service)
    3. An internal metrics dashboard that you want to look at from your own machine while developing

    What Service type, or tool, fits each one?

    ??? tip "Solution"
        1. **ClusterIP.** It keeps the API off the network outside the cluster. It doesn't limit callers to the order service, though: every Pod in the cluster can reach a ClusterIP. Restricting it to the order service takes a NetworkPolicy.

        2. **ClusterIP, behind the cluster's entry point.** A `type: LoadBalancer` Service would work, creating an AWS Network Load Balancer, but one per application gets expensive. The usual design is one LoadBalancer Service in front of a Gateway or Ingress controller, which routes by hostname and path to ClusterIP Services like this one. ([LoadBalancer Services](loadbalancer_services.md) and [Ingress](ingress.md) cover both.)

        3. **`kubectl port-forward`** to its ClusterIP Service. Nothing is exposed, and the tunnel closes when you stop it.

??? question "Exercise 3: Debug a Broken Service"
    A Service named `my-svc` has the selector `app: backend`. Its Pods show `Running`, but requests to the Service fail. Which two causes do you check for, and with which commands?

    ??? tip "Solution"
        First, whether the selector matches any Pods at all:

        ```bash title="Compare the selector with the Pods' labels"
        kubectl get endpointslices -l kubernetes.io/service-name=my-svc  # (1)!
        kubectl describe service my-svc | grep Selector  # (2)!
        kubectl get pods -l app=backend  # (3)!
        kubectl get pods --show-labels  # (4)!
        ```

        1. `ENDPOINTS` shows `<unset>` when no Pod matches.
        2. What the Service is looking for: `app=backend`.
        3. The selector run as a query. "No resources found" confirms the mismatch.
        4. What the Pods carry: perhaps `app=my-backend`, or `app=Backend` (label values are case-sensitive).

        If addresses *are* listed, the Pods match but may not be ready. `Running` only means a container started; `READY 0/1` in `kubectl get pods` means the readiness probe is failing, and `kubectl describe endpointslice` shows `Ready: false` against those addresses. `kubectl describe pod` shows why the probe fails.

        Fix the labels in the Deployment's Pod template, or the Service's selector, in the manifest, and apply it again.

---

## Quick Recap

| Concept | What to Know |
|---------|-------------|
| **Service** | A stable virtual IP and DNS name for a changing group of Pods |
| **ClusterIP** | The default; reachable from inside the cluster only, from every namespace |
| **NodePort** | A port on every node's IP; mostly a building block for load balancers |
| **LoadBalancer** | A real load balancer in front of the Service: cloud-provided, or MetalLB on your own hardware |
| **ExternalName** | A Service name that resolves to a DNS name outside the cluster |
| **Selector** | Exact label matches only; a Pod needs every key and value in it |
| **EndpointSlice** | The Pod addresses behind a Service, each marked ready or not; only ready ones get traffic |
| **DNS name** | `name` in the same namespace, `name.namespace` from another |
| **Port-forwarding** | A local tunnel to one Pod behind the Service, for debugging |

## What's Next?

Pods run the application and Services give them a stable address. Two topics follow from here, and either can come next:

<div class="grid cards two-col" markdown>

-   :material-file-cog: **[ConfigMaps and Secrets](config_and_secrets.md)**

    ---

    How to keep configuration and credentials out of container images, and what a Secret does and doesn't protect.

-   :material-lan: **[LoadBalancer Services: From Cloud to Bare Metal](loadbalancer_services.md)**

    ---

    What happens when a Service has to be reachable from outside the cluster, in a cloud and on your own hardware.

</div>

---

## Further Reading

### Official Documentation

- [Kubernetes Docs: Services](https://kubernetes.io/docs/concepts/services-networking/service/) - Complete Service reference with all types
- [EndpointSlices](https://kubernetes.io/docs/concepts/services-networking/endpoint-slices/) - The objects that list a Service's Pods, and their ready, serving and terminating conditions
- [DNS for Services and Pods](https://kubernetes.io/docs/concepts/services-networking/dns-pod-service/) - The names the cluster's DNS creates, and how the search path works
- [kubectl port-forward](https://kubernetes.io/docs/tasks/access-application-cluster/port-forward-access-application-cluster/) - Port-forwarding reference

### Deep Dives

- [Virtual IPs and Service Proxies](https://kubernetes.io/docs/reference/networking/virtual-ips/) - How `kube-proxy` implements the virtual IP, mode by mode

### Related Articles

- [Pods](pods.md) - What a Service routes traffic to
- [Labels and Selectors](labels_selectors.md) - The query language behind every selector
- [Essentials: Core Primitives Overview](overview.md) - The full Essentials learning path

