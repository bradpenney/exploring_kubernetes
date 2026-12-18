---
date: "2026-07-09 12:00"
title: "Kubernetes Gateway API Explained: Traefik Setup Guide"
description: "How Gateway API splits the front door by owner (GatewayClass, Gateway, HTTPRoute, ReferenceGrant), wired end to end with Traefik, TLS included."
---
# Gateway API with Traefik: The Standard Front Door

<!-- PATHWAY_ROADMAP:START -->
<div class="pathway-pills" markdown>
:material-map-marker-path: <span class="pathway-pills__label">Part of a deep dive and a pathway:</span> [Networking](../../essentials/loadbalancer_services.md){: .pathway-pill } [Put Your Kubernetes App on the Internet](https://bradpenney.io/pathways/cluster-to-internet){: .pathway-pill }
</div>

??? abstract ":material-map-legend: Consult the map"

    <div class="grid cards two-col" markdown>

    -   :material-lan: __Networking__ — step 3 of 5

        ---

        ← [Kubernetes Ingress: Reading the Front Door You Inherit](../../essentials/ingress.md) · **you are here** · [cert-manager: Certificates as Cluster Resources](cert_manager.md) →

        [Start the deep dive →](../../essentials/loadbalancer_services.md)

    -   :material-server-network: __Put Your Kubernetes App on the Internet__ — step 8 of 13

        ---

        ← [LoadBalancer Services: From Cloud to Bare Metal](https://k8s.bradpenney.io/essentials/loadbalancer_services/) · **you are here** · [Kubernetes Ingress: Reading the Front Door You Inherit](https://k8s.bradpenney.io/essentials/ingress/) →

        [Start the pathway →](https://bradpenney.io/pathways/cluster-to-internet)

    </div>
<!-- PATHWAY_ROADMAP:END -->

!!! tip "Prerequisites"
    It assumes the [LoadBalancer Services](../../essentials/loadbalancer_services.md) picture: one external address at layer 4 (L4, TCP and UDP), and the question of what routes layer-7 (L7, HTTP) traffic behind it.

On a shared cluster, a dozen application teams typically want hostnames, paths and TLS (Transport Layer Security) behind one public address, the one [that costs money or a scarce IP](../../essentials/loadbalancer_services.md). If the edge configuration is a single shared object, every routing change from every team lands in the platform team's queue, because only the platform team can safely touch it.

That bottleneck comes from one resource having to describe infrastructure *and* application routing at once. **Gateway API**, the successor to Ingress and the current Kubernetes standard for L7 traffic, is designed around that fault line: it splits the front door into resources that match who owns what. The platform team defines the door once, and application teams attach their own routes to it, declaratively, in their own namespaces. This article builds that front door with Traefik.

!!! info "What You'll Learn"
    - **The three-resource model** (GatewayClass, Gateway, HTTPRoute) and why the split maps to teams
    - **How to wire it up with Traefik:** the CRDs, the provider flag and the GatewayClass, as declarative manifests delivered by GitOps
    - **Listeners and TLS:** where certificates live, and who may attach routes to which listener
    - **Cross-namespace references:** why a route can attach to another namespace's Gateway, but needs a `ReferenceGrant` to send traffic to another namespace's Service
    - **What HTTPRoutes can express:** hostname, path and header matching, traffic splits, redirects
    - **How to debug attachment:** the status conditions that say why a route isn't live

---

<figure markdown>
![Three ownership bands. The platform team owns the cluster-scoped GatewayClass traefik, which says which implementation runs, and the Gateway web-gateway in the infra namespace, which holds the listeners, hostnames and TLS and allows routes only from namespaces labeled gateway-access: granted. App teams own HTTPRoutes in their own namespaces: shop in team-shop and api in team-api carry the label and attach to the Gateway by parentRef, sending traffic to shop-svc and api-svc. A route in team-sandbox has no label, so it never attaches.](../../images/efficiency_gateway_api/ownership.svg){ width="900" }
<figcaption>Gateway API splits one Ingress object into three resources, each owned by the team that should decide it.</figcaption>
</figure>

---

## Three Resources, Three Owners

Gateway API's core design decision is that exposing an application at L7 involves three jobs, done by three roles, so it uses three resources instead of Ingress's one:

| Resource | Scope | What it declares | Who owns it |
| :--- | :--- | :--- | :--- |
| **GatewayClass** | Cluster | *Which implementation* handles Gateways of this class, like a StorageClass for traffic | Platform/infrastructure |
| **Gateway** | Namespaced | *The door itself*: listeners (ports, protocols, hostnames, TLS certificates) and who may attach | Platform team |
| **HTTPRoute** | Namespaced | *One app's routing*: hostnames/paths/headers → backend Services | Application team |

The connection between them is deliberate: an HTTPRoute names its Gateway in `parentRefs`, **from the application team's own namespace**, and the Gateway declares which namespaces may attach. That control is an **allow-list**: nothing from another namespace attaches by default, and there's no "block the bad ones" mode to get wrong. It's a zero-trust posture applied to routing. Routing changes stop flowing through the platform queue, and the platform's control moves to *policy* (who may attach, on which listener, for which hostnames) instead of *every change*.

That's also the blast-radius story, which is why the split holds up operationally: a **Gateway** change (a listener, a certificate) affects every app behind it and belongs with the team that owns that risk; an **HTTPRoute** change affects exactly one app and can safely live with the people who ship it.

!!! info "Why not Ingress?"
    Ingress standardized only the basics (host and path to Service), so every real-world need (redirects, traffic splits, header rules) escaped into **controller-specific annotations**, unportable and untyped, in one flat resource with no ownership boundary. Gateway API absorbs those needs into the *typed spec* used below. Ingress is still everywhere in existing clusters, so [reading it fluently matters](../../essentials/ingress.md), but new builds start here.

## Wiring It Up with Traefik

Like everything else on the platform, Traefik rolls out **through GitOps**: a Kustomize directory of plain Kubernetes manifests, packaged as a versioned **OCI artifact** (an image in a container registry that carries manifests instead of an application) and reconciled into the cluster by Flux. Nobody applies it by hand. (The full pipeline of artifact, registry and reconciler is [its own article](https://gitops.bradpenney.io/essentials/deploying_the_edge_stack/); here's the directory it delivers.)

```yaml title="platform/traefik/kustomization.yaml" linenums="1"
apiVersion: kustomize.config.k8s.io/v1beta1
kind: Kustomization
namespace: infra
resources:
  - gateway-api-crds.yaml  # (1)!
  - rbac.yaml  # (2)!
  - deployment.yaml
  - service.yaml
  - gatewayclass.yaml
```

1. The Gateway API custom resource definitions (CRDs), versioned and released separately from Kubernetes, vendored from the Standard channel's `v1.7.0` `standard-install.yaml`, the version Traefik v3.8 implements. The artifact is self-contained by design: nothing is fetched from the internet at deploy time, and a spec upgrade is a reviewable diff.
2. Traefik itself is ordinary Kubernetes objects: a ServiceAccount with role-based access control (RBAC) permissions, a Deployment, and its own `type: LoadBalancer` Service, which is where the door gets its address.

Two of those manifests carry the actual decisions. The Deployment's args enable the Gateway API provider:

```yaml title="platform/traefik/deployment.yaml: the part that matters" linenums="1"
      containers:
      - name: traefik
        image: traefik:v3.8.3  # (1)!
        args:
        - --providers.kubernetesgateway=true  # (2)!
        - --entrypoints.web.address=:80
        - --entrypoints.websecure.address=:443
```

1. Pinned to an exact release, like every image on the platform (production pins go further, to the image digest). Upgrading Traefik and upgrading the CRDs are one reviewed change, because each Traefik release implements one Gateway API version.
2. Turns on Traefik's Gateway API support. Traefik v3.8 implements the Standard channel of Gateway API v1.7.0, which includes HTTPRoute, GRPCRoute and TLSRoute.

And the **GatewayClass**, the cluster-wide "which implementation" answer, is a manifest the platform team writes, not something an installer creates behind the scenes:

```yaml title="platform/traefik/gatewayclass.yaml" linenums="1"
apiVersion: gateway.networking.k8s.io/v1
kind: GatewayClass
metadata:
  name: traefik
spec:
  controllerName: traefik.io/gateway-controller  # (1)!
```

1. The controller identifier Traefik announces. From now on, any Gateway with `gatewayClassName: traefik` belongs to this Traefik.

Merge the directory into the platform's config repo, let the pipeline package and the reconciler deliver it, and verify the claim:

```bash title="Verify the class is claimed"
kubectl get gatewayclass
# NAME      CONTROLLER                      ACCEPTED   AGE
# traefik   traefik.io/gateway-controller   True       15s
```

`ACCEPTED: True` means the controller has claimed the class: the "which implementation" question is answered once, cluster-wide.

The door's address comes from the [LoadBalancer machinery](../../essentials/loadbalancer_services.md): a cloud controller on a managed service, MetalLB on your own hardware. **Everything from here on is identical in both worlds.** The Gateway API layer doesn't know what answers for the IP in front of it, which is the payoff of a layered stack.

!!! tip "Where should the Traefik Pods themselves run?"
    On the general worker pool, as a small Deployment (2 or 3 replicas) with a hard [topology spread constraint](../scheduler.md#scoring-bin-packing-vs-spreading) so no two share a node. That's the right default, and the load balancer's health checks follow wherever they land. Clusters with stricter requirements move to **dedicated edge nodes**: a labeled, tainted pool that only edge traffic touches, for predictable capacity and a tighter firewall boundary. What the front door should *not* run on in production is the **control plane**: an internet-facing proxy doesn't belong on the machines running `etcd` and the API server, for isolation and for contention. (Small clusters where every node is both control plane and worker are the pragmatic exception.)

## The Gateway: The Platform Team's Door

The Gateway declares the listeners: what ports and hostnames the door serves, where TLS terminates, and who may attach.

```yaml title="web-gateway.yaml" linenums="1"
apiVersion: gateway.networking.k8s.io/v1
kind: Gateway
metadata:
  name: web-gateway
  namespace: infra
spec:
  gatewayClassName: traefik  # (1)!
  listeners:
  - name: web
    port: 80
    protocol: HTTP  # (2)!
  - name: websecure
    port: 443
    protocol: HTTPS
    hostname: "*.example.com"  # (3)!
    tls:
      mode: Terminate
      certificateRefs:
      - name: example-com-tls  # (4)!
    allowedRoutes:
      namespaces:
        from: Selector
        selector:
          matchLabels:
            gateway-access: "granted"  # (5)!
```

1. Binds this Gateway to the Traefik-controlled class declared in the platform config.
2. The plaintext listener exists for one purpose: redirecting to HTTPS (shown below). Nothing should serve real traffic here. With no `allowedRoutes`, it accepts routes only from the Gateway's own namespace, so the platform team owns the redirect.
3. This listener only serves names under `example.com`; a route claiming `evil.other.com` can't attach to it. The listener's wildcard is a suffix match (`shop.example.com` and `a.b.example.com`, but not `example.com` itself), unlike a certificate's wildcard, which covers exactly one label: a route for `a.b.example.com` would attach here and then fail the TLS handshake. Server Name Indication (SNI), the hostname a client sends at the start of the TLS handshake, decides which certificate it sees.
4. A standard `kubernetes.io/tls` Secret in this namespace. TLS terminates *here*, at the platform's door; applications behind it never handle certificates. (Making that Secret issue and renew itself is [cert-manager's job](cert_manager.md).)
5. The governance Ingress never had, and zero trust in miniature: **only what's explicitly allowed attaches.** Namespaces attach because the platform labeled them, never because nothing blocked them. Namespace labels are the control here, so only the platform team should be able to set them. `from: Same` (the default) is the tightest posture; treat `from: All` as a deliberate, documented exception.

```bash title="Verify the door is up"
kubectl get gateway -n infra
# NAME          CLASS     ADDRESS         PROGRAMMED   AGE
# web-gateway   traefik   203.0.113.42    True         40s
```

`PROGRAMMED: True` is the controller reporting that the configuration is live in its data plane (the proxies that carry the traffic). The `ADDRESS` is what the DNS record points at.

## The HTTPRoute: The App Team's Claim

Now the part that scales: each team declares its own routing, in its own namespace.

```yaml title="shop-route.yaml (namespace: team-shop)" linenums="1"
apiVersion: gateway.networking.k8s.io/v1
kind: HTTPRoute
metadata:
  name: shop
  namespace: team-shop
spec:
  parentRefs:
  - name: web-gateway
    namespace: infra  # (1)!
    sectionName: websecure  # (2)!
  hostnames:
  - "shop.example.com"  # (3)!
  rules:
  - matches:
    - path:
        type: PathPrefix
        value: /  # (4)!
    backendRefs:
    - name: shop-svc
      port: 80  # (5)!
```

1. Attaching across namespaces is the *intended* pattern: the route lives with the application, the Gateway with the platform. It works only because the listener's `allowedRoutes` admits this namespace.
2. Attach to the HTTPS listener specifically. Without `sectionName`, the route attaches to every listener that admits it.
3. Must fit inside the listener's `*.example.com`: what serves is the intersection of the listener's and the route's hostnames.
4. `PathPrefix` and `Exact` are core match types; every match is a typed field, not an annotation string.
5. A plain ClusterIP [Service](../../essentials/services.md) in the route's own namespace. With a real front door, *nothing else* in the cluster needs `type: LoadBalancer`.

Merge that manifest, and once it reconciles, `https://shop.example.com` reaches the shop team's Pods, with no ticket to the platform team and no shared file edited. The next team ships `api-route.yaml` in `team-api`, and the same door serves both.

### Crossing Namespaces the Other Way: ReferenceGrant

Attaching a route to a Gateway in another namespace is governed by the Gateway's `allowedRoutes`. The opposite direction, a route in `team-shop` sending traffic to a Service in `team-inventory`, or a Gateway using a certificate Secret from another namespace, is governed by the *target's* owner: the reference is invalid unless the target namespace contains a **ReferenceGrant** that permits it.

```yaml title="reference-grant.yaml (namespace: team-inventory)" linenums="1"
apiVersion: gateway.networking.k8s.io/v1
kind: ReferenceGrant
metadata:
  name: shop-routes-to-inventory
  namespace: team-inventory  # (1)!
spec:
  from:
  - group: gateway.networking.k8s.io
    kind: HTTPRoute
    namespace: team-shop  # (2)!
  to:
  - group: ""
    kind: Service
    name: inventory-svc  # (3)!
```

1. Lives in the namespace being referred *to*, so only its owner can grant access to it.
2. Who may refer in: HTTPRoutes from `team-shop`, and nothing else.
3. Optional, and worth setting: without `name`, the grant covers every Service in the namespace.

Without the grant, the route stays attached but that backend is refused: its `ResolvedRefs` condition reads `False` with reason `RefNotPermitted`. The rule exists because the alternative, any route able to point at any Service, would let one team publish another team's internal Service to the internet. Grants are the exception rather than the design: a Service usually lives beside the route that exposes it.

## What Routes Can Express

The features that used to live in a pile of annotations are typed rules now. Three come up first:

=== ":material-call-split: Canary by weight"

    Split traffic between two versions of a backend, the primitive under progressive delivery:

    ```yaml title="90/10 split" linenums="1"
    rules:
    - backendRefs:
      - name: shop-svc
        port: 80
        weight: 90
      - name: shop-svc-canary
        port: 80
        weight: 10  # (1)!
    ```

    1. Weights are proportions, not percentages: `9` and `1` behave identically. Shift the ratio in Git, let it reconcile, watch the canary's error rate, repeat.

=== ":material-format-header-pound: Route on a header"

    Send matching requests (a debug flag, a beta cohort) to a different backend from everyone else's:

    ```yaml title="Header-based routing" linenums="1"
    rules:
    - matches:
      - headers:
        - name: X-Beta
          value: "enrolled"  # (1)!
      backendRefs:
      - name: shop-svc-beta
        port: 80
    - backendRefs:  # (2)!
      - name: shop-svc
        port: 80
    ```

    1. Exact header match, the core type (regular-expression matching is implementation-specific). An L4 load balancer can't do this: reading headers is what an L7 door is for.
    2. A rule with no `matches` matches every request. Precedence is by specificity, not by order in the file, so the header rule wins for matching requests either way; listing the specific rule first just makes that easier to read.

=== ":material-arrow-right-bold: Redirect HTTP → HTTPS"

    The port-80 listener's only legitimate job, expressed as a filter on a route attached to it:

    ```yaml title="Redirect route (attach via sectionName: web)" linenums="1"
    rules:
    - filters:
      - type: RequestRedirect
        requestRedirect:
          scheme: https
          statusCode: 301  # (1)!
    ```

    1. Every plaintext request is redirected to HTTPS before it reaches a backend. This used to be a per-controller annotation; now it's part of the spec.

## Debugging Attachment: Read the Status

Gateway API's other quiet win is that it **reports back**, and that's what keeps the ownership split workable. A shared front door only works if, when a route doesn't serve, the status says *whose move it is*. Every Gateway and HTTPRoute carries conditions explaining what the controller decided, which turns "my route isn't working" into a lookup:

```bash title="The route tells you what's wrong"
kubectl describe httproute shop -n team-shop  # (1)!
# Conditions:
#   Type:     Accepted
#   Status:   False
#   Reason:   NotAllowedByListeners  (2)
```

1. Check the route's status first, the Gateway's second (`kubectl describe gateway -n infra` shows each listener's `attachedRoutes` count).
2. This reason means the listener's `allowedRoutes` doesn't admit the route's namespace: the namespace label or the selector needs fixing, by the platform team. `NoMatchingListenerHostname` means the route's hostname falls outside the listener's. `ResolvedRefs: False` concerns backends: `BackendNotFound` for a Service that doesn't exist, `RefNotPermitted` for one in another namespace with no ReferenceGrant.

## Common Pitfalls

=== ":material-cube-off: Nothing recognizes `kind: Gateway`"

    `error: resource mapping not found for ... "gateway.networking.k8s.io/v1"`: the CRDs aren't installed. They ship separately from Kubernetes *and* from Traefik, so the vendored CRD manifest is missing from the platform kustomization (or, under Flux, the CRDs and the objects that use them are in one Kustomization that fails its dry run; the usual fix is a separate CRD Kustomization that the rest `dependsOn`). If the GatewayClass exists but `ACCEPTED` stays `Unknown`, nothing has claimed it: `--providers.kubernetesgateway=true` is missing from Traefik's args, or its `controllerName` doesn't match.

=== ":material-link-off: Route exists, traffic 404s"

    First, is the route attached? `describe` it and read `Accepted` and `ResolvedRefs` (above). If it's accepted and the test was `curl https://203.0.113.42/`, the 404 is the hostname: routing matches on `shop.example.com`, and the request carried the raw IP as its Host and SNI. Test the way real traffic arrives, before DNS exists: `curl --resolve shop.example.com:443:203.0.113.42 https://shop.example.com/`.

=== ":material-timer-sand: Gateway PROGRAMMED but no ADDRESS"

    The door is configured, but nothing answers for it from outside. This is the [LoadBalancer article's](../../essentials/loadbalancer_services.md) problem in a new place: Traefik's own LoadBalancer Service is `<pending>`. On a cloud, check the cloud controller; on bare metal, MetalLB isn't installed or its pool is exhausted. The Gateway API layer is fine; the L4 layer under it isn't.

## Practice Exercises

??? question "Exercise 1: Draw the Ownership Line"
    A platform team runs one Gateway. The `payments` team needs `pay.example.com` routed to their Service, TLS included. List every resource that must exist or change, which team owns each, and the one thing the platform team must have done *in advance* for payments to self-serve.

    ??? tip "Solution"
        **Platform-owned, already in place:** the GatewayClass (one manifest in the platform config) and the Gateway with an HTTPS listener whose hostname covers `pay.example.com` (e.g. `*.example.com`), TLS Secret referenced, and, as the advance requirement, an `allowedRoutes` policy that admits the payments namespace (e.g. the platform labels `team-payments` with `gateway-access: granted`). **Payments-owned:** their ClusterIP Service and one `HTTPRoute` in `team-payments` with a `parentRef` to `infra/web-gateway`, hostname `pay.example.com`, and a `backendRef` to their Service. Plus a DNS record for `pay.example.com` pointing at the Gateway's address, which [external-dns](external_dns.md) can maintain from the route itself. No platform ticket in the request path: the platform's decision was made once, as policy.

??? question "Exercise 2: The Canary That Took All the Traffic"
    A teammate ships a split: rule 1 matches `PathPrefix: /`, `backendRef: shop-svc`; rule 2 matches `PathPrefix: /`, `backendRef: shop-svc-canary`. They expected 50/50; the canary gets nothing. Why, and what's the correct manifest shape?

    ??? tip "Solution"
        They wrote **two rules**, and each request is handled by exactly one rule: with identical matches, the tie goes to the first rule listed, which takes everything, so the canary starves. A traffic split is **one rule with two weighted `backendRefs`**: a single `backendRefs` list with `shop-svc` at `weight: 50` and `shop-svc-canary` at `weight: 50`. Matches decide *which rule* handles a request; weights decide *which backend within that rule* receives it. Mixing up the two levels is a common Gateway API manifest bug.

??? question "Exercise 3: Accepted: False"
    The `analytics` team copies the shop team's working HTTPRoute into their namespace, changes the hostname to `stats.example.com` and the backend to their Service, and applies. Traffic 404s; `kubectl describe` shows `Accepted: False, Reason: NotAllowedByListeners`. Diagnose precisely, name the fix, and say which team must act.

    ??? tip "Solution"
        The route's `parentRef` and hostname are fine: the listener **refused the attachment** because its `allowedRoutes` namespace selector doesn't admit `team-analytics`. Copying the manifest copied everything *except* the one thing that isn't in it: the namespace's standing with the Gateway. The fix is labeling the `team-analytics` namespace to match the selector (`gateway-access: granted`), and that's the **platform team's** action, by design: admitting a new team to the shared door is a policy decision, made once, after which analytics self-serves like everyone else.

## Quick Recap

| Concept | What to Know |
|---------|-------------|
| **GatewayClass** | Cluster-scoped "which implementation"; one authored manifest binds `traefik` → `traefik.io/gateway-controller` |
| **Gateway** | Platform-owned listeners: ports, hostnames, TLS termination, attachment policy |
| **HTTPRoute** | App-owned routing in the app's namespace, attached via `parentRefs` |
| **`allowedRoutes`** | Zero-trust allow-list: nothing attaches unless explicitly permitted, never a block-list |
| **ReferenceGrant** | The target namespace's permission for a route (or Gateway) to reference its Service (or Secret) |
| **Versions** | Traefik and the Gateway API CRDs upgrade together; v3.8 implements v1.7.0 |
| **Typed rules** | Splits, header matches, redirects are spec fields, not controller annotations |
| **Status conditions** | `Accepted` and `ResolvedRefs` on the route say why traffic isn't flowing |
| **One LB total** | The Gateway sits behind a single LoadBalancer Service; cloud or MetalLB, same YAML above it |
| **Ingress** | The predecessor you'll still encounter: read it, migrate from it, don't start new work on it |

---

## What's Next?

That's the standard front door: one address, TLS at the edge, and routing that application teams own without owning the edge. Existing clusters will still have [Ingress resources](../../essentials/ingress.md) to read and migrate. And the `example-com-tls` Secret above still has to come from somewhere.

**Next:** [cert-manager](cert_manager.md): making that Secret issue and renew itself, so certificates stop being something anyone has to remember.

---

## Further Reading

### Official Documentation

- [Gateway API](https://gateway-api.sigs.k8s.io/) - The spec, concepts, and guides from the SIG
- [Traefik: Kubernetes Gateway provider](https://doc.traefik.io/traefik/reference/install-configuration/providers/kubernetes/kubernetes-gateway/) - Enabling and configuring the provider used here

### Deep Dives

- [Gateway API: HTTP routing](https://gateway-api.sigs.k8s.io/guides/http-routing/) - The official walk-through of match types and precedence
- [Gateway API: ReferenceGrant](https://gateway-api.sigs.k8s.io/reference/api-types/referencegrant/) - Cross-namespace references and why they need a grant
- [Gateway API: Security Model](https://gateway-api.sigs.k8s.io/docs/concepts/security/) - The roles, and limiting cross-namespace references
- [Traefik blog: Getting started with Kubernetes Gateway API and Traefik](https://traefik.io/blog/getting-started-with-kubernetes-gateway-api-and-traefik) - The vendor's own end-to-end tour

### Related Learning

- [Reverse Proxies and API Gateways (networking.bradpenney.io)](https://networking.bradpenney.io/efficiency/api_gateways/reverse_proxies_and_gateways/) - The front-door theory this article implements on Kubernetes
- [Deploying Platform Services with Flux and OCI Artifacts (gitops.bradpenney.io)](https://gitops.bradpenney.io/essentials/deploying_the_edge_stack/) - How this article's `platform/traefik` directory actually reaches the cluster
- [Load Balancer Basics (networking.bradpenney.io)](https://networking.bradpenney.io/essentials/load_balancers/load_balancer_basics/) - L4 and L7: why the Gateway can route on hostnames and the load balancer in front of it can't

### Related Articles

- [LoadBalancer Services: From Cloud to Bare Metal](../../essentials/loadbalancer_services.md) - The L4 layer this Gateway sits behind
- [Services: Stable Networking for Pods](../../essentials/services.md) - The ClusterIP backends every route points at
