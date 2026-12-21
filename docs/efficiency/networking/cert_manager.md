---
date: "2026-07-09 12:00"
title: "cert-manager Explained: Automated TLS in Kubernetes"
description: "Issuers, Certificates and one Gateway annotation: how cert-manager turns TLS issuance into desired state, and the debug chain for when it won't issue."
---
# cert-manager: Certificates as Cluster Resources

<!-- PATHWAY_ROADMAP:START -->
<div class="pathway-pills" markdown>
:material-map-marker-path: <span class="pathway-pills__label">Part of a deep dive and a pathway:</span> [Networking](../../essentials/loadbalancer_services.md){: .pathway-pill } [Put Your Kubernetes App on the Internet](https://bradpenney.io/pathways/cluster-to-internet){: .pathway-pill }
</div>

??? abstract ":material-map-legend: Consult the map"

    <div class="grid cards two-col" markdown>

    -   :material-lan: __Networking__ — step 4 of 5

        ---

        ← [Gateway API with Traefik: The Standard Front Door](gateway_api.md) · **you are here** · [Pointing Your Domain at the Cluster with external-dns](external_dns.md) →

        [Start the deep dive →](../../essentials/loadbalancer_services.md)

    -   :material-server-network: __Put Your Kubernetes App on the Internet__ — step 11 of 13

        ---

        ← [Automating TLS Certificates: ACME and Let's Encrypt](https://networking.bradpenney.io/efficiency/tls/certificate_management/) · **you are here** · [Pointing Your Domain at the Cluster with external-dns](https://k8s.bradpenney.io/efficiency/networking/external_dns/) →

        [Start the pathway →](https://bradpenney.io/pathways/cluster-to-internet)

    </div>
<!-- PATHWAY_ROADMAP:END -->

!!! tip "Prerequisites"
    It assumes the [Gateway API front door](gateway_api.md), and the Automatic Certificate Management Environment ([ACME](https://networking.bradpenney.io/efficiency/tls/certificate_management/)), the protocol by which a machine proves it controls a domain and gets a certificate for it, as Exploring Networking explains it.

The [Gateway article](gateway_api.md) ends with a promise: its HTTPS listener references a Secret called `example-com-tls`, and something has to put a valid certificate in it and keep replacing it before it expires, for as long as the site runs. Done by hand, that's the calendar-driven outage the ACME protocol exists to end, and it gets more frequent every year: public certificate lifetimes are shrinking from 90 days toward 45.

**cert-manager** is how a cluster keeps that promise. It applies the move Kubernetes applies to everything: a certificate stops being a file someone fetches and becomes **desired state** (a resource declaring *which names, issued by whom, stored where*), with a controller reconciling reality to match through every issuance and renewal. This article wires it up: the two resources that model issuance, the one Gateway annotation that automates the whole front door, and the debug chain for the day a certificate won't issue.

!!! info "What You'll Learn"
    - **The two-resource model:** Issuers as platform policy, Certificates as requests
    - **The Gateway integration:** one annotation, and listener Secrets fill and renew themselves
    - **The debug chain:** `Certificate → CertificateRequest → Order → Challenge`, and where failures actually live
    - **Staging discipline in cluster terms:** two ClusterIssuers, and which environments may touch production
    - **What still needs watching:** renewal timing that survives shorter lifetimes, expiry alerts, and the reach of DNS credentials
    - **Internal PKI:** the same resources with your own certificate authority as the signer

---

<figure markdown>
![A Gateway listener references the Secret example-com-tls and carries the cert-manager annotation. cert-manager watches it, reads how to issue from the ClusterIssuer letsencrypt-prod, which is platform policy, and proves control of the name to Let's Encrypt over ACME to receive a certificate. It writes the certificate into the kubernetes.io/tls Secret, and refills it at every renewal. The listener serves whatever is in the Secret, so renewals need no one.](../../images/efficiency_cert_manager/renewal_loop.svg){ width="900" }
<figcaption>Nobody fetches a certificate. The listener asks for a Secret, and cert-manager keeps that Secret valid.</figcaption>
</figure>

---

## Two Resources: Policy and Request

cert-manager adds its own custom resources to the cluster, and the two that matter first divide the same way [Gateway API's resources](gateway_api.md) do, into platform policy and request:

**The Issuer** (platform-owned) says *where certificates come from and how to prove control of a name*. `ClusterIssuer`, the cluster-wide variant, is the usual choice:

```yaml title="platform/cert-manager/cluster-issuers.yaml" linenums="1"
apiVersion: cert-manager.io/v1
kind: ClusterIssuer
metadata:
  name: letsencrypt-prod
spec:
  acme:
    server: https://acme-v02.api.letsencrypt.org/directory  # (1)!
    email: platform@example.com  # (2)!
    privateKeySecretRef:
      name: letsencrypt-prod-account  # (3)!
    solvers:
    - http01:
        gatewayHTTPRoute:
          parentRefs:
          - name: web-gateway
            namespace: infra
            kind: Gateway  # (4)!
```

1. Let's Encrypt's **production** endpoint. A `letsencrypt-staging` twin of this resource, pointed at the staging endpoint, belongs beside it in the platform config; see the discipline note below.
2. The ACME account's contact address: a team inbox, not a person. Don't count on it for expiry warnings; Let's Encrypt stopped sending them in June 2025, which is why expiry alerting (below) belongs to the platform.
3. The ACME *account* key, which cert-manager creates: not a certificate, but the cluster's standing identity with the certificate authority (CA).
4. How [HTTP-01 challenges](https://networking.bradpenney.io/efficiency/tls/certificate_management/) get answered: cert-manager briefly attaches a temporary HTTPRoute to the existing Gateway's port-80 listener to serve the token, then removes it. That route is created in the Certificate's namespace, so the listener has to admit it (here both live in `infra`). A `dns01` solver block, with DNS provider credentials, goes here instead for wildcards or internal names.

**The Certificate** (the request) says *which names, stored where*:

```yaml title="What cert-manager acts on" linenums="1"
apiVersion: cert-manager.io/v1
kind: Certificate
metadata:
  name: example-com-tls
  namespace: infra
spec:
  secretName: example-com-tls  # (1)!
  dnsNames:
  - "example.com"
  - "*.example.com"  # (2)!
  issuerRef:
    name: letsencrypt-prod
    kind: ClusterIssuer
```

1. The output: a standard `kubernetes.io/tls` Secret, the exact shape every TLS consumer mounts, [chain included](https://networking.bradpenney.io/essentials/tls/tls_basics/). cert-manager rewrites it at every renewal.
2. A wildcard means this Certificate needs a **DNS-01** solver on its issuer; HTTP-01 can't prove control of a wildcard, by the ACME rules. The wildcard covers one label (`shop.example.com`, not `a.b.example.com`).

Like everything on the platform, these are manifests in the config repo, [delivered by GitOps](https://gitops.bradpenney.io/essentials/deploying_the_edge_stack/): the `platform/cert-manager/` directory of the edge-stack artifact.

## The Payoff: Annotate the Gateway, Delete the Chore

This is the part that closes the loop with the [front door](gateway_api.md). Usually nobody writes the `Certificate` resource at all: cert-manager can generate it **from the Gateway itself**. The integration is enabled the same way Traefik's Gateway API support was, with a flag on the controller Deployment.

```yaml title="platform/cert-manager/cert-manager.yaml: the controller Deployment, one arg added" linenums="1"
      containers:
      - name: cert-manager-controller
        args:
        - --enable-gateway-api  # (1)!
```

1. Tells cert-manager to watch Gateways for the annotation below: the same declarative-flag pattern as Traefik's `--providers.kubernetesgateway=true`, and both live in the vendored manifest. cert-manager checks for the Gateway API CRDs when it starts, so they must be installed first (under Flux, the cert-manager Kustomization `dependsOn` the CRDs' one).

With the flag set:

```yaml title="A Gateway whose certificates manage themselves" linenums="1"
apiVersion: gateway.networking.k8s.io/v1
kind: Gateway
metadata:
  name: web-gateway
  namespace: infra
  annotations:
    cert-manager.io/cluster-issuer: letsencrypt-prod  # (1)!
spec:
  gatewayClassName: traefik
  listeners:
  - name: websecure
    port: 443
    protocol: HTTPS
    hostname: "shop.example.com"  # (2)!
    tls:
      mode: Terminate
      certificateRefs:
      - name: shop-example-com-tls  # (3)!
```

1. The whole integration. cert-manager watches Gateways carrying this annotation.
2. cert-manager reads each listener's `hostname` to know which names the certificate must cover.
3. cert-manager creates a `Certificate` for this Secret name, runs the ACME exchange, and fills it: the Secret the Gateway article left unexplained now creates *and renews* itself. It must be in the Gateway's own namespace; cert-manager skips listeners that reference a Secret elsewhere. The platform annotates once, and every future listener on this Gateway gets the same treatment.

That's the end state worth naming: **renewal stops being a chore on anyone's calendar.** What's left is making sure a *failed* renewal is loud.

!!! warning "Two ClusterIssuers, one discipline"
    Let's Encrypt's production endpoint has [rate limits that can lock a domain out for days](https://networking.bradpenney.io/efficiency/tls/certificate_management/). In cluster terms the discipline is structural: the platform config carries **both** a `letsencrypt-staging` and a `letsencrypt-prod` ClusterIssuer, ephemeral and test environments annotate their Gateways with **staging** (untrusted certificates, far higher limits), and only long-lived environments reference **prod**. The annotation *is* the control point.

### What Automation Doesn't Cover

Three things stay the platform's job, and each has bitten teams that assumed automation covered it.

**Renewal timing.** Don't build anything around "90 days." Let's Encrypt's default lifetime drops to 64 days in February 2027 and 45 days in February 2028, and every public CA faces the same shrinking maximum under the CA/Browser Forum's rules, reaching 47 days in 2029. cert-manager copes without configuration: unless `renewBefore` (or `renewBeforePercentage`) says otherwise, it renews when a third of the certificate's lifetime remains, whatever that lifetime is. A hard-coded `renewBefore: 720h` (30 days) would be fine today and renew constantly against a 45-day certificate, so leave the default unless there's a reason.

**Expiry alerts.** Automation removes the routine work, not the failure mode: a renewal can fail for weeks (a closed port, a revoked credential) while the old certificate keeps serving. cert-manager exports `certmanager_certificate_expiration_timestamp_seconds` and `certmanager_certificate_ready_status` as Prometheus metrics; an alert on any certificate expiring within, say, a fifth of its lifetime, or not ready for an hour, is the one that matters. No CA will send that warning for you.

**DNS-01 credentials.** A DNS-01 solver needs a credential that can write TXT records, and most DNS providers' tokens can write *any* record in the zone: whoever holds it can point `example.com` anywhere. Scope it as tightly as the provider allows (TXT records only, one zone), keep it in the namespace cert-manager reads ClusterIssuer secrets from (`cert-manager` by default) and nowhere else, and consider delegating `_acme-challenge` with a CNAME to a small zone used only for challenges, so the credential can't touch the real one.

## When It Doesn't Issue: Follow the Chain

cert-manager breaks every issuance into a chain of resources (`Certificate → CertificateRequest → Order → Challenge`), and debugging means walking it, outermost first, until the story changes. Here's the walk as it typically goes, twelve minutes after a new listener shipped:

- :material-clock-alert-outline: **09:14, the report.** `stats.example.com` is serving Traefik's default certificate. Start at the outermost resource:

    ```bash title="Is the Certificate ready?"
    kubectl get certificate -n infra
    # NAME                    READY   SECRET                  AGE
    # stats-example-com-tls   False   stats-example-com-tls   12m
    ```

- :material-stairs-down: **09:15, one link down.** Twelve minutes is too long. `kubectl describe certificate` points at a `CertificateRequest`, which is waiting on an ACME `Order`:

    ```bash title="Walk down the chain"
    kubectl get order,challenge -n infra
    # NAME                                           STATE     AGE
    # order.acme.cert-manager.io/stats-example...    pending   12m
    # NAME                                           STATE     DOMAIN              AGE
    # challenge.acme.cert-manager.io/stats-exa...    pending   stats.example.com   12m
    ```

- :material-file-search: **09:16, the Challenge names it.** The innermost resource holds the real story, as it almost always does:

    ```bash title="The Challenge names the failure"
    kubectl describe challenge -n infra | grep -A3 "Reason"
    #  Reason: Waiting for HTTP-01 challenge propagation:
    #    failed to perform self check GET request
    #    'http://stats.example.com/.well-known/acme-challenge/xK3f...':
    #    dial tcp: lookup stats.example.com: no such host
    ```

- :material-lightbulb-on: **09:18, the actual cause.** `no such host`: the listener shipped, but nobody created the DNS record, and the CA can't fetch a token from a name that doesn't resolve. The fix isn't in cert-manager at all: it's a missing record (or, as the [next article](external_dns.md) argues, a missing controller that would have created it).

- :material-check-circle: **09:31, resolved without intervention.** Record created. With no further human input, the Challenge retries on its own schedule and passes, and the chain unwinds: `Order` valid, `CertificateRequest` issued, `READY: True`, real certificate served. Nobody had to tell cert-manager to try again; reconcilers don't wait to be asked twice.

That walk is every "cert won't issue" incident: outermost resource in, until a `Reason` names the cause; and the cause is almost never cert-manager itself. Port 80 blocked at the load balancer, DNS credentials rejected, a record that doesn't exist yet: the Challenge tells you which.

## Internal Names: The CA Issuer

ACME with a public CA assumes the CA can reach the domain, but names under a private domain like `internal.example.com`, and service-to-service certificates, will never be public. cert-manager handles them with other **issuer types**: a `CA` issuer signs with a [private CA](https://networking.bradpenney.io/essentials/tls/tls_basics/) key pair stored in a Secret, and the Vault and Venafi issuers delegate to an enterprise public key infrastructure (PKI). Same `Certificate` resources, same Secrets, same renewal loop; only the signer changes. That key pair is now the most sensitive Secret in the cluster, since it can sign for any name its clients trust, so many teams keep the root offline and give cert-manager only an intermediate. On-prem platforms get the familiar lesson: the machinery doesn't change, only who fulfills the request.

## Common Pitfalls

=== ":material-dns-outline: The Challenge is stuck on DNS-01"

    The Challenge sits `pending` with TXT-record errors. Check, in order: the **DNS provider credentials Secret** the solver references (a wrong key, or a token scoped too narrowly, shows as `Forbidden` in the challenge's events); **split-horizon DNS**, where the record landed in an internal zone but the public zone the CA queries never saw it; or propagation lag to a slow secondary server. The Challenge's `describe` output says which.

=== ":material-sync-alert: Renewed, but clients still get the old cert"

    The Secret holds a fresh certificate, but `openssl s_client` against the live endpoint shows the old one. Something isn't reloading: Traefik watches Secret changes, but a content delivery network (CDN) or external load balancer in front may hold *its own* copy that isn't cert-manager's to update. Compare what's served with what's in the Secret, then find the layer holding the stale copy. Also check for **two Certificates writing one Secret**: contents that keep flipping are the tell.

=== ":material-certificate-outline: `READY: True` but the Gateway serves a default cert"

    The Certificate issued fine, into a Secret the listener isn't referencing. Compare the listener's `certificateRefs` name with the Certificate's `secretName` character by character, and namespace by namespace. Traefik serving its built-in default certificate is the classic symptom of a reference mismatch, not an issuance failure.

## Practice Exercises

??? question "Exercise 1: Walk the Chain"

    A new listener's certificate has shown `READY: False` for an hour. Walk the debugging chain and name the likely culprit given this finding: the Challenge is `pending`, HTTP-01, and its events say the self-check for `http://shop.example.com/.well-known/acme-challenge/<token>` times out.

    ??? tip "Solution"

        Chain: `Certificate` (False) → `CertificateRequest` → `Order` (pending) → `Challenge` (pending, with the actual reason). A self-check that times out means the token URL isn't reachable **from outside**: either `shop.example.com` doesn't resolve to the Gateway's address yet (a missing record, or a cached negative answer; plain [TTL math](https://networking.bradpenney.io/essentials/dns/how_dns_works/)), or **port 80 is closed** at the load balancer or firewall because only 443 was opened. HTTP-01 requires the CA to fetch over plain HTTP, so an HTTPS-only edge breaks issuance while looking more secure. Open the port-80 path (serving only the challenge plus a redirect is fine) or switch the solver to DNS-01.

??? question "Exercise 2: The Preview-Environment Pipeline"

    A continuous integration (CI) pipeline creates a full preview environment per merge request, each with its own hostname under `preview.example.com`, and tears it down after review. Design the certificate strategy: which ClusterIssuer, which challenge, and what one change removes most of the issuance load?

    ??? tip "Solution"

        Preview environments shouldn't each request from the **production** ACME endpoint: per-domain rate limits make CI-driven issuance a self-inflicted outage. Options, best first: (1) a **wildcard certificate** for `*.preview.example.com`, via DNS-01, issued *once* under the production issuer and served by the platform Gateway's listener to every preview environment, which removes per-environment issuance entirely (the "one change"); (2) if per-environment certificates are truly required, annotate preview Gateways with the **staging** ClusterIssuer and accept the browser warning internally. The wildcard on the Gateway is the platform/application split paying off again: one platform-owned certificate, any number of application environments behind it.

??? question "Exercise 3: Who Owns Which Resource?"

    A platform runs one Gateway with the `cert-manager.io/cluster-issuer` annotation. An application team asks for `pay.example.com` with TLS. List what already exists, what the application team creates, and what cert-manager creates on its own, and name the one thing that would force a *platform* change.

    ??? tip "Solution"

        **Already exists (platform):** cert-manager itself, both ClusterIssuers, and the annotated Gateway with a listener whose hostname covers `pay.example.com`. **Application team creates:** exactly what the [Gateway article](gateway_api.md) teaches, an HTTPRoute in their namespace (plus their Service). **cert-manager creates on its own:** the `Certificate`, the `CertificateRequest`/`Order`/`Challenge` chain, and the filled `kubernetes.io/tls` Secret the listener references; no human writes any of them. The platform change trigger: a hostname *outside* every existing listener's coverage (say `pay.example.io`): new listener, new certificate coverage, and that's a platform-owned edit to the Gateway, exactly where the ownership line belongs.

## Quick Recap

| Concept | What to Know |
|---------|-------------|
| **Desired state** | A Certificate declares names, issuer and Secret; the controller reconciles issuance and every renewal |
| **Issuer and Certificate** | Platform policy (how certificates are issued) and request (which names, stored where) |
| **Gateway annotation** | `cert-manager.io/cluster-issuer` on the Gateway → Certificates generated from its listeners |
| **Renewal** | Default: when a third of the lifetime remains; survives the move to 45-day certificates |
| **Still the platform's job** | Expiry alerts from cert-manager's metrics, and tightly scoped DNS-01 credentials |
| **Two ClusterIssuers** | `letsencrypt-staging` for ephemeral/test, `letsencrypt-prod` for long-lived; the annotation is the control point |
| **Debug chain** | `Certificate → CertificateRequest → Order → Challenge`; the Challenge names the real failure |
| **Reference mismatch** | `READY: True` + default cert served = listener `certificateRefs` ≠ Certificate `secretName` |
| **CA issuer** | Same resources, your own signer: internal PKI without new machinery |

---

## What's Next?

The front door now keeps its own certificates current. One hand-made piece remains between users and the application: the DNS record pointing the domain at the Gateway, which the walk above shows going missing.

**Next:** [external-dns](external_dns.md): the same reconcile-loop move, applied to DNS records.

---

## Further Reading

### Official Documentation

- [cert-manager documentation](https://cert-manager.io/docs/) - Installation, issuer types, and configuration
- [cert-manager: Gateway API usage](https://cert-manager.io/docs/usage/gateway/) - The annotation integration used in this article
- [cert-manager: Prometheus metrics](https://cert-manager.io/docs/devops-tips/prometheus-metrics/) - The expiry and readiness metrics to alert on
- [Let's Encrypt: Decreasing Certificate Lifetimes to 45 Days](https://letsencrypt.org/2025/12/02/from-90-to-45) - The schedule, and the renewal guidance behind it

### Related Learning

- [Automating TLS Certificates: ACME and Let's Encrypt (networking.bradpenney.io)](https://networking.bradpenney.io/efficiency/tls/certificate_management/) - The protocol this controller runs: challenges, rate limits and short-lived certificates
- [TLS Basics (networking.bradpenney.io)](https://networking.bradpenney.io/essentials/tls/tls_basics/) - What the issued certificates are, chain and all
- [Deploying Platform Services with Flux and OCI Artifacts (gitops.bradpenney.io)](https://gitops.bradpenney.io/essentials/deploying_the_edge_stack/) - How `platform/cert-manager/` reaches the cluster

### Related Articles

- [Gateway API with Traefik: The Standard Front Door](gateway_api.md) - The listeners whose Secrets this article fills
- [Pointing Your Domain at the Cluster with external-dns](external_dns.md) - The other controller in the closed loop
