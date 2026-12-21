---
date: "2026-07-09 12:00"
title: "external-dns Explained: Automated DNS for Kubernetes"
description: "The last manual step, automated: external-dns turns HTTPRoutes into DNS records, safely scoped and owned, in a cloud provider or DNS servers you run yourself."
---
# Pointing Your Domain at the Cluster with external-dns

<!-- PATHWAY_ROADMAP:START -->
<div class="pathway-pills" markdown>
:material-map-marker-path: <span class="pathway-pills__label">Part of a deep dive and a pathway:</span> [Networking](../../essentials/loadbalancer_services.md){: .pathway-pill } [Put Your Kubernetes App on the Internet](https://bradpenney.io/pathways/cluster-to-internet){: .pathway-pill }
</div>

??? abstract ":material-map-legend: Consult the map"

    <div class="grid cards two-col" markdown>

    -   :material-lan: __Networking__ — step 5 of 5

        ---

        ← [cert-manager: Certificates as Cluster Resources](cert_manager.md) · **you are here** · *(last step)* →

        [Start the deep dive →](../../essentials/loadbalancer_services.md)

    -   :material-server-network: __Put Your Kubernetes App on the Internet__ — step 12 of 13

        ---

        ← [cert-manager: Certificates as Cluster Resources](https://k8s.bradpenney.io/efficiency/networking/cert_manager/) · **you are here** · [Deploying Platform Services with Flux and OCI Artifacts](https://gitops.bradpenney.io/essentials/deploying_the_edge_stack/) →

        [Start the pathway →](https://bradpenney.io/pathways/cluster-to-internet)

    </div>
<!-- PATHWAY_ROADMAP:END -->

!!! tip "Prerequisites"
    It assumes the [Gateway API front door](gateway_api.md) is in place.

On a platform where the load balancer provisions itself, routes attach themselves and certificates renew themselves, one piece is often still made by hand: the **DNS record**. An application team ships an HTTPRoute for `pay.example.com`, the route attaches, and then they wait for someone with access to the zone to type an address into a DNS console, for every hostname in every environment.

**external-dns** removes that step. It watches the cluster's routing resources and writes the matching records into the DNS zone, with the same reconcile loop as everything else here: HTTPRoutes declare hostnames, the Gateway knows its address, and a controller makes the zone agree. Because that controller holds credentials that can rewrite a company's DNS, most of this article is about limiting what it may touch.

!!! info "What You'll Learn"
    - **How external-dns computes records:** hostnames from HTTPRoutes, targets from the Gateway's address
    - **The TXT ownership registry:** how it avoids destroying records it didn't create, and why every cluster needs its own owner ID
    - **`--policy` and `--domain-filter`:** the blast-radius controls to set before trusting it, and what a filter can't protect
    - **The provider fork:** managed DNS (Route 53, Cloudflare) or authoritative DNS you run yourself
    - **The completed loop:** a new HTTPRoute becoming a live, TLS-secured, resolvable application with no tickets

---

<figure markdown>
![external-dns takes two facts from the cluster: the name pay.example.com from the HTTPRoute pay, and the address 203.0.113.42 from the Gateway web-gateway's status. It writes them into your DNS zone as an A record, plus a TXT record marking the owner as prod-cluster. A record it did not create, such as mail.example.com's MX record, has no TXT record of ours and is never touched. The TXT record is how external-dns knows which records it owns: --txt-owner-id=prod-cluster.](../../images/efficiency_external_dns/dns_records.svg){ width="900" }
<figcaption>The cluster already knows the name and the address. external-dns writes them down, and marks what it wrote as its own.</figcaption>
</figure>

---

## How external-dns Computes a Record

external-dns is a controller with one reconcile question: *what records should exist, given what's running?* With the Gateway API source enabled, it answers from resources that already exist:

- **The name** comes from each attached HTTPRoute's `spec.hostnames`, narrowed against the parent Gateway's listener hostnames, so a route can't create records outside what the platform's listeners serve.
- **The target** comes from the Gateway's `status.addresses`: the external IP (or, on AWS, the load balancer's hostname) that the [LoadBalancer machinery](../../essentials/loadbalancer_services.md) wrote there. An IP becomes an A record; a hostname becomes a CNAME. It's the [A-or-CNAME decision](https://networking.bradpenney.io/essentials/dns/how_dns_works/) made at a DNS console by hand, now made by a controller.

Configuration is a handful of flags on its Deployment: declarative manifests in the platform's config repo, [delivered by GitOps like everything else](https://gitops.bradpenney.io/essentials/deploying_the_edge_stack/).

```yaml title="external-dns Deployment: the flags that matter" linenums="1"
        args:
        - --source=gateway-httproute  # (1)!
        - --provider=cloudflare  # (2)!
        - --domain-filter=example.com  # (3)!
        - --txt-owner-id=prod-cluster  # (4)!
        - --policy=sync  # (5)!
```

1. Watch HTTPRoutes (companion sources exist for `gateway-grpcroute`, Services and legacy Ingress). Without it, external-dns ignores Gateway API resources entirely.
2. Where records are written; each provider takes credentials from a Secret. The list is long: Route 53, Cloudflare, Google Cloud DNS and, important later, `rfc2136` for DNS servers you run yourself.
3. **Scope guard:** external-dns only considers zones under this suffix. Always set it, as an explicit allow-list, never "everything minus exceptions." It's a filter inside the controller, though, not a permission: see the warning below.
4. This cluster's identity in the ownership registry (next section). The default is the literal string `default`, so leaving it unset is how two clusters end up with the same identity.
5. The blast-radius decision; read on before choosing. Current releases require it to be set explicitly.

!!! warning "The filter limits the controller, not the credential"
    `--domain-filter` stops a correctly working external-dns from touching other zones. It does nothing about the API token in its Secret: anyone who can read that Secret, or run code in the external-dns Pod, can do whatever the token allows. Scope the credential at the DNS provider too: on Cloudflare, an API token limited to DNS edit on the one zone; on Route 53, an IAM policy limited to the one hosted zone; on BIND, a TSIG key that an `update-policy` limits to the names external-dns manages. The filter and the credential scope should describe the same boundary.

## Ownership: Why It Won't Eat Your Zone

A controller that writes to a DNS zone raises an obvious fear: what stops it from overwriting the MX (mail) records, or the marketing site? The answer is the **registry**. For every record external-dns creates, it also creates a companion **TXT record**, named after it with a type prefix (`a-pay.example.com` for the A record `pay.example.com`), whose value stamps it with `heritage=external-dns,external-dns/owner=<txt-owner-id>`. On every reconcile, it modifies or deletes only records that carry *its own* stamp. Hand-made records, another cluster's records and mail configuration are invisible to it, by design.

That's why `--txt-owner-id` must be **unique per cluster**. Give staging and production the same owner ID against a shared zone, by setting both to `prod` or by leaving both at `default`, and each treats the other's records as its own, deleting "orphans" that are the other environment's live entries. The registry also trusts what it finds: anyone who can create TXT records in the zone can forge a stamp, which is one more reason the zone's write access belongs to as few identities as possible.

## `policy`: The Deletion Question

Ownership settles what external-dns *may* touch. The `policy` setting settles what it *does* when the source of truth changes underneath it, and specifically when an HTTPRoute disappears.

| | `upsert-only` | `sync` |
| :--- | :--- | :--- |
| **Route created** | Record created | Record created |
| **Route's hostname changed** | New record created; **old one stays** | Old record replaced |
| **Route deleted** | **Record stays until someone removes it** | Record deleted |
| **Failure mode** | The zone fills with stale records pointing at the Gateway | Deleting a route (or Flux pruning it) also removes its DNS record |

(A third policy, `create-only`, never updates or deletes anything.)

`sync` is the right default *because* of the ownership registry: it can delete only records this cluster stamped, and a stale record is its own hazard, a name that resolves to an address the organization might later release to someone else. Choose `upsert-only` for a transition, such as a cluster migration (below), and accept that cleanup becomes a human job again.

## The Fork: Whose DNS Server Is It?

Everything above assumed somewhere to write records. Here the road forks, the same way it does in [the LoadBalancer article](../../essentials/loadbalancer_services.md): who provides the infrastructure?

**Path one, a managed DNS provider.** Route 53, Cloudflare, Google Cloud DNS: you own the zone data; they run the authoritative servers. external-dns writes through their APIs, and the [registrar delegation](https://networking.bradpenney.io/essentials/dns/how_dns_works/) points at servers on somebody else's pager. This is the default for internet-facing applications, and for most teams the right one.

**Path two, authoritative DNS you run yourself.** On-prem estates, regulated environments that can't put zone data in a third party's systems, and small self-hosted clusters end up here, often on [BIND9](https://www.isc.org/bind/), the software behind much of the internet's DNS. There are two ways to automate against it:

- **external-dns with the `rfc2136` provider.** BIND9 accepts the standard dynamic-update protocol (RFC 2136), so external-dns can push records to a BIND server you already run, authenticated with a TSIG (Transaction Signature) key. Two details matter: BIND must also allow that key a zone transfer (AXFR), or external-dns can't read the zone and behaves as if the policy were `create-only`; and the BIND deployment itself stays something you manage by other means.
- **An operator that manages the DNS servers too**, the fully declarative shape: the servers, zones and records all become Kubernetes resources. [Bindy](https://bindy.firestoned.io/) is one example: an operator that deploys and configures BIND9 clusters through custom resources (`Bind9Cluster`, zones, and records applied over RNDC, BIND's remote control channel), extending the desired-state pattern down into the DNS layer.

!!! info "Disclosure"
    I'm involved in the Bindy project and recommend it. I have no financial stake in it, so the recommendation isn't a paid placement.

The decision mirrors the LoadBalancer one: managed DNS for simplicity and global anycast reach; self-hosted when policy, network isolation or ownership requirements say the zone can't leave your infrastructure, at the price of running one more critical service.

## The Loop, Closed

With all three controllers in place, shipping an application exercises the whole edge stack in one motion:

1. The payments team merges an HTTPRoute into their config repo, and Flux delivers it: `pay.example.com`, `parentRef: web-gateway`, backend `pay-svc`. *(Their only action.)*
2. The Gateway [accepts the attachment](gateway_api.md): the listener's `allowedRoutes` already admits their namespace.
3. **external-dns** sees the new hostname, sees the Gateway's address, and writes `pay.example.com → 203.0.113.42` (plus its TXT stamp) into the zone.
4. **cert-manager** [needs that record](cert_manager.md): its HTTP-01 challenge URL must resolve, and now it does, so the challenge passes, the certificate issues, and the Secret fills.
5. Traffic flows: [resolver](https://networking.bradpenney.io/essentials/dns/how_dns_works/) → [load balancer](../../essentials/loadbalancer_services.md) → Gateway → [TLS termination](https://networking.bradpenney.io/essentials/tls/tls_basics/) → route → Service → Pods.

No tickets and no consoles: every piece declarative, reviewed in Git and reconciled by a controller, and every layer one you can name, debug and explain.

## Common Pitfalls

=== ":material-file-question: No records appear"

    Check in order: is `--source=gateway-httproute` actually set? Does the hostname fall inside `--domain-filter` (a route for `pay.example.io` is silently ignored when the filter says `example.com`)? Does the **Gateway have an address** in `status.addresses`? No address means no target and no record; that's the [L4 layer's problem](../../essentials/loadbalancer_services.md), not external-dns's. The controller's logs narrate every decision, including what it skipped and why.

=== ":material-content-duplicate: It won't manage a record that already exists"

    `pay.example.com` was created by hand months ago, and external-dns logs that it's skipping it. That's correct: the record carries **no ownership stamp**, so it isn't external-dns's to modify. To hand it over, delete the manual record and let the controller recreate it (mind the [TTL window](https://networking.bradpenney.io/essentials/dns/how_dns_works/) during the swap); don't hand-forge the registry record.

=== ":material-delete-alert: Records vanished after a cluster migration"

    The old and new clusters both ran external-dns with `--policy=sync` and the **same `--txt-owner-id`** against the shared zone. When the old cluster's routes were deleted during teardown, its controller deleted "its" records, which the new cluster believed were its own. Unique owner IDs per cluster, always. During a migration, run the incoming cluster as `upsert-only` until the outgoing one is fully off, and to hand existing records to the new owner ID, use `--migrate-from-txt-owner` rather than editing the TXT records by hand.

## Practice Exercises

??? question "Exercise 1: Two Clusters, One Zone"
    Staging and production clusters both expose applications under `example.com`. Design the external-dns configuration for each (`--txt-owner-id`, `--policy`, `--domain-filter`, and the credential), and name the specific disaster the design prevents.

    ??? tip "Solution"
        Give each cluster a **unique owner ID** (`--txt-owner-id=staging`, `--txt-owner-id=prod`) so each only touches records it stamped. Scope further where the naming allows: staging applications under `staging.example.com` let staging's filter cover that subtree only, while production keeps `example.com`. Best of all, delegate `staging.example.com` as its own zone, so staging's *credential* can't touch production records either, not just its filter. With ownership, filters and credentials scoped, `--policy=sync` is safe for both and keeps the zone clean. The prevented disaster: shared owner IDs plus `sync` lets either cluster treat the other's records as orphans, so tearing down staging deletes production's DNS. The registry only protects you if the identities are distinct.

??? question "Exercise 2: The Record That Never Came"
    A team's new app at `api.example.com` isn't resolving an hour after they applied their HTTPRoute. `kubectl get httproute` shows it `Accepted`. Walk the diagnosis in order and name the three most likely findings.

    ??? tip "Solution"
        The route is attached, so the Gateway layer is fine: this is external-dns territory. (1) **Source/scope:** is `--source=gateway-httproute` set, and does `api.example.com` pass `--domain-filter`? A filter mismatch is silent by design. (2) **No target:** does the Gateway have a `status.addresses` value? A `<pending>` LoadBalancer upstream means external-dns has a name but no address to point it at. (3) **Ownership:** a manually pre-created `api.example.com` record makes external-dns refuse to adopt it. The controller's logs distinguish all three in one read; if the record *was* created recently, the last suspect is plain [TTL/negative caching](https://networking.bradpenney.io/essentials/dns/how_dns_works/) on the resolver doing the checking.

??? question "Exercise 3: The Air-Gapped Estate"
    A platform runs on-prem for a regulated client: zone data may not leave their infrastructure, and the applications are internal only. Which parts of this article's setup survive unchanged, and what replaces the provider?

    ??? tip "Solution"
        Everything cluster-side survives: the Gateway, HTTPRoutes as the source of truth for hostnames, the reconcile pattern, ownership and policy. What changes is the write target: no managed provider, so the authoritative servers are **BIND9 run in-house**. Either point external-dns at them with the **`rfc2136` provider** (TSIG-authenticated updates and zone transfers against BIND you administer separately), or go fully declarative with an operator that manages the BIND9 deployment, zones and records as cluster resources, the Bindy pattern from this article. Certificates change by the same logic: a [CA issuer](cert_manager.md#internal-names-the-ca-issuer) instead of a public ACME CA, since Let's Encrypt can't reach (and shouldn't vouch for) internal names.

## Quick Recap

| Concept | What to Know |
|---------|-------------|
| **external-dns** | A reconcile loop for a DNS zone: HTTPRoute hostnames + the Gateway's address → records |
| **Record shape** | The Gateway's address is an IP → A record; an AWS-style hostname → CNAME |
| **TXT registry** | Records are stamped with the `--txt-owner-id`; the controller only touches what it stamped |
| **Unique owner IDs** | Per cluster, always, and never the default `default`; shared IDs on a shared zone end in mutual deletion |
| **`--domain-filter`** | The controller's scope guard; the credential needs the same scope at the provider |
| **`--policy`** | Required: `sync` keeps the zone truthful (safe *because* of ownership); `upsert-only` never deletes |
| **The fork** | Managed provider APIs, or self-hosted BIND9 (`rfc2136` with AXFR, or an operator like Bindy) |
| **The closed loop** | Route applied → record written → challenge passes → certificate issued → application live |

---

## What's Next?

The edge is now complete: from a name typed into a browser, through resolvers, load balancers and a TLS handshake, to a Gateway routing into Pods, with every layer understood and every piece maintaining itself. One question remains: how does the stack itself (Traefik, cert-manager, external-dns) reach the cluster?

**Next:** [Deploying Platform Services with Flux and OCI Artifacts](https://gitops.bradpenney.io/essentials/deploying_the_edge_stack/), on Exploring GitOps: the whole edge stack as one versioned artifact, with no manual commands.

---

## Further Reading

### Official Documentation

- [external-dns](https://github.com/kubernetes-sigs/external-dns) - The project, provider list, and setup tutorials
- [external-dns: Gateway API sources](https://kubernetes-sigs.github.io/external-dns/latest/docs/sources/gateway/) - How hostnames and targets are derived from routes
- [external-dns: The TXT registry](https://kubernetes-sigs.github.io/external-dns/latest/docs/registry/txt/) - The ownership record format and its migration options

### Related Articles

- [Gateway API with Traefik: The Standard Front Door](gateway_api.md) - The resources external-dns watches
- [LoadBalancer Services: From Cloud to Bare Metal](../../essentials/loadbalancer_services.md) - Where the Gateway's address comes from
- [How DNS Actually Works (networking.bradpenney.io)](https://networking.bradpenney.io/essentials/dns/how_dns_works/) - The zones, records, and TTLs this controller is writing
- [cert-manager: Certificates as Cluster Resources](cert_manager.md) - The other controller in the closed loop
