---
date: "2026-07-09 12:00"
title: "Kubernetes LoadBalancer Service Explained: MetalLB & Cloud"
description: "What happens when a Service sets type: LoadBalancer: cloud controllers, MetalLB on bare metal, pending IPs, traffic policy, and the one-per-app trap."
---
# LoadBalancer Services: From Cloud to Bare Metal

<!-- PATHWAY_ROADMAP:START -->
<div class="pathway-pills" markdown>
:material-map-marker-path: <span class="pathway-pills__label">Part of a deep dive and a pathway:</span> [Networking](loadbalancer_services.md){: .pathway-pill } [Put Your Kubernetes App on the Internet](https://bradpenney.io/pathways/cluster-to-internet){: .pathway-pill }
</div>

??? abstract ":material-map-legend: Consult the map"

    <div class="grid cards two-col" markdown>

    -   :material-lan: __Networking__ — step 1 of 5

        ---

        ← *(first step)* · **you are here** · [Kubernetes Ingress: Reading the Front Door You Inherit](ingress.md) →

        [Start the deep dive →](loadbalancer_services.md)

    -   :material-server-network: __Put Your Kubernetes App on the Internet__ — step 7 of 13

        ---

        ← [Services — Stable Networking for Pods](https://k8s.bradpenney.io/essentials/services/) · **you are here** · [Gateway API: Gateways and HTTPRoutes with Traefik](https://k8s.bradpenney.io/efficiency/networking/gateway_api/) →

        [Start the pathway →](https://bradpenney.io/pathways/cluster-to-internet)

    </div>
<!-- PATHWAY_ROADMAP:END -->

!!! tip "Prerequisites"
    This builds on [Services](services.md): the selector, EndpointSlice and `kube-proxy` mechanics from that article are assumed here.

A ClusterIP [Service](services.md) gives an application a stable address that only works inside the cluster. Other Pods can reach it; a browser outside can't, and `kubectl port-forward` is a debugging tunnel, not a way to serve users. Getting traffic in from outside starts with one field: a Service's `type: LoadBalancer`.

What that field *does* depends on where the cluster runs. On a managed cloud cluster, `kubectl get svc` shows an external IP a minute or two after the apply, and the cloud account has a new monthly charge. On a cluster in your own datacenter, the same manifest produces **nothing**: `EXTERNAL-IP` says `<pending>` and stays that way.

Both outcomes have the same cause. `type: LoadBalancer` is a *request*, and Kubernetes itself ships nothing that fulfills it; something else has to. This article follows the request end to end: who fulfills it in a cloud, the three layers every fulfillment builds on, how MetalLB fulfills it on your own hardware, and what the resulting load balancer can and can't do.

!!! info "What You'll Learn"
    By the end of this article, you'll understand:

    - **Why `type: LoadBalancer` is a request**, and who fulfills it where
    - **The full traffic path**: how the external load balancer, NodePorts and ClusterIP stack on each other
    - **MetalLB in depth**: how bare-metal clusters answer for an external IP, in Layer 2 or BGP mode
    - **`externalTrafficPolicy`**: the trade between an extra hop and the real client IP
    - **Why production clusters don't run one LoadBalancer per app**: cost, IP addresses, and the front-door pattern

---

<figure markdown>
![A client on the internet sends traffic to the external IP 203.0.113.10, which lives on a load balancer outside the Pods: a cloud load balancer, or MetalLB on bare metal. The load balancer forwards to NodePort 31672 on any node. On each node, kube-proxy's ClusterIP rules pick a Pod, which may be on another node. Each layer is built on the one below: LoadBalancer, then NodePort, then ClusterIP.](../images/essentials_loadbalancer_services/packet_path.svg){ width="900" }
<figcaption>The external IP is the only new piece. Behind it sit the NodePort and ClusterIP machinery every Service already has.</figcaption>
</figure>

---

## In the Cloud: One Field, One API Call

Kubernetes itself can't create an external IP: nothing inside the cluster owns [address space the outside world can route to](https://networking.bradpenney.io/essentials/http/from_url_to_endpoint/). What it *can* do is record the request and let something fulfill it: the same [declare-and-reconcile pattern](../day_one/kubectl/understanding.md) behind everything else in Kubernetes. On a managed cloud cluster, that something is the **cloud controller manager**: a control-plane loop that watches Service objects, and when one requests `type: LoadBalancer`, calls the cloud provider's API to create a real, external **[Layer 4 (L4) load balancer](https://networking.bradpenney.io/essentials/load_balancers/load_balancer_basics/)**, one that forwards TCP and UDP connections without reading them, pointed at your cluster.

```yaml title="web-lb.yaml" linenums="1"
apiVersion: v1
kind: Service
metadata:
  name: web-lb
spec:
  type: LoadBalancer  # (1)!
  selector:
    app: web  # (2)!
  ports:
  - protocol: TCP
    port: 80  # (3)!
    targetPort: 8080
```

1. The request: "build me a load balancer." Everything else happens outside the cluster, asynchronously.
2. The same [selector mechanics](labels_selectors.md) as every Service. The LoadBalancer type *adds* external reachability; it doesn't change how Pods are found.
3. The port the external load balancer listens on. Port 80 here means `http://<external-ip>/` works with no port in the URL.

Apply it and watch the asynchronous part play out:

⚠️ **Caution (Modifies Resources):** in a cloud, this creates a billed load balancer.

```bash title="Watch the provisioning happen"
kubectl apply -f web-lb.yaml
# service/web-lb created

kubectl get svc web-lb  # (1)!
# NAME     TYPE           CLUSTER-IP     EXTERNAL-IP   PORT(S)        AGE
# web-lb   LoadBalancer   10.96.112.45   <pending>     80:31672/TCP   4s

kubectl get svc web-lb --watch  # (2)!
# NAME     TYPE           CLUSTER-IP     EXTERNAL-IP     PORT(S)        AGE
# web-lb   LoadBalancer   10.96.112.45   203.0.113.42    80:31672/TCP   93s
```

1. `<pending>` is normal at first, while the cloud builds. The Service object exists; the infrastructure doesn't yet.
2. When the cloud API finishes (typically 1–3 minutes), the controller writes the result back into the Service's status, and `EXTERNAL-IP` fills in.

That write-back makes the Service object the *declarative record* of a piece of cloud infrastructure, which cuts both ways.

!!! danger "Deleting the Service deletes the cloud load balancer"
    Deleting the Service, with `kubectl delete` or by removing it from the Git repository Flux applies, also makes the cloud controller **tear down the external load balancer and release its public IP**. If DNS points at that IP, the application is down, and the IP may be handed to someone else's workload. Recovering means a new load balancer, a new IP, a DNS update and a [TTL wait](https://networking.bradpenney.io/essentials/dns/how_dns_works/). If an address must outlive the Service, reserve a **static IP** with the cloud provider and reference it in the Service (each provider has its own annotation for this).

A public load balancer is also reachable by the whole internet unless you say otherwise. `spec.loadBalancerSourceRanges` lists the client address ranges allowed in (for example, `198.51.100.0/24` for an office network); most cloud providers turn it into firewall rules on the load balancer, and MetalLB leaves it to `kube-proxy`'s node rules. For a Service that only your own network should reach, providers also offer an *internal* load balancer, with a private address, selected by an annotation.

## It's Services All the Way Down

Look again at that `PORT(S)` column: `80:31672/TCP`. You never asked for port 31672; Kubernetes allocated it. That's because **a LoadBalancer Service is built on top of the other two Service types**, not beside them:

1. **ClusterIP**: the in-cluster virtual IP and `kube-proxy` routing from [Services](services.md). Still there, still how Pods are reached.
2. **NodePort**: Kubernetes also opens a high port (30000 to 32767) on *every node* for this Service. Traffic arriving at any node on that port goes into the ClusterIP layer.
3. **The cloud load balancer**: it lives *outside* the cluster, and usually can't reach Pod or ClusterIP addresses. The stable targets it can see are the **nodes**, so it forwards to the NodePort, and the cluster takes it from there.

So the cloud load balancer's job is *get traffic to any node*, and `kube-proxy`'s job is *get it from the node to a Pod*: two load-balancing layers, stacked, which matters [below](#externaltrafficpolicy-the-extra-hop-vs-the-real-client).

Some clouds can skip the middle layer. Where Pods have addresses on the cloud's own network, the load balancer can send traffic straight to Pod IPs: on AWS, for example, the AWS Load Balancer Controller does this for a Service annotated with the `ip` target type. The NodePort hop, and the source-address problem it causes, disappear. The layered model is still the default, and the one MetalLB uses.

## On Your Own Metal: MetalLB Makes You the Provider

Clusters on your own hardware (k0s on your own machines, OpenShift in your datacenter, three servers in a rack) have no cloud controller, so a `type: LoadBalancer` Service sits at `<pending>` forever: the request is recorded, and nothing is listening for it. [MetalLB](https://metallb.io/) is the standard way to fulfill it. Some platforms bring their own (F5, VMware NSX, `kube-vip`, or a network plugin's load balancer feature such as Cilium's), but MetalLB is the common default, and the clearest view of the actual problem.

It's **two** problems:

1. **Assignment**: deciding which IP a Service gets. This part is easy: MetalLB's *controller* hands out addresses from a pool you define.
2. **Announcement**: making the physical network deliver packets for that IP to the cluster. This is the part a cloud hides: an IP is just a number until some machine on the network claims it.

Both are configured declaratively, with custom resources (objects whose types MetalLB adds to the API through CustomResourceDefinitions, CRDs):

```yaml title="metallb-pool.yaml" linenums="1"
apiVersion: metallb.io/v1beta1
kind: IPAddressPool
metadata:
  name: lan-pool
  namespace: metallb-system
spec:
  addresses:
  - 192.168.10.240-192.168.10.250  # (1)!
---
apiVersion: metallb.io/v1beta1
kind: L2Advertisement
metadata:
  name: lan-l2
  namespace: metallb-system
spec:
  ipAddressPools:
  - lan-pool  # (2)!
```

1. Addresses MetalLB may assign: real IPs on your local network, **outside your DHCP server's range** so nothing else is ever given them. The range is an agreement between you and whoever runs the network.
2. Announce this pool's addresses in Layer 2 mode. Replacing this object with a `BGPAdvertisement` (plus a `BGPPeer`) announces them over the Border Gateway Protocol (BGP) instead.

With that applied, the same `web-lb.yaml` gets `192.168.10.240` in `EXTERNAL-IP` within seconds: the same Service manifest, a different fulfiller. If a cluster has more than one fulfiller (MetalLB for the local network, a second one for something else), a Service picks one with `spec.loadBalancerClass`, which can't be changed after the Service is created. The interesting engineering is in *how* the announcement works, and MetalLB has two modes:

=== ":material-lan: Layer 2 mode: one node answers for the IP"

    MetalLB runs a *speaker* on every node (a DaemonSet, which puts one Pod on each node). In Layer 2 (L2) mode, the speakers elect **one node per Service IP**, and that node answers Address Resolution Protocol (**ARP**) requests for it (on IPv6, Neighbor Discovery Protocol, NDP): when anything on the local network asks "who has `192.168.10.240`?", the elected node replies "me." All traffic for that Service arrives at that one node, and from there the [layers above](#its-services-all-the-way-down), `kube-proxy`'s rules, spread it to Pods anywhere in the cluster.

    What that means:

    - **It is failover, not load balancing.** One node carries *all* ingress traffic for the Service; its NIC is the ceiling. (Different Services elect different leaders, so a cluster's Services spread out, but each individual Service bottlenecks on one node.)
    - **Failover is measured in seconds.** If the leader dies, the remaining speakers detect it (via memberlist gossip), elect a new leader, and broadcast **gratuitous ARP** so every device on the LAN updates its cache to the new node's MAC. Clients see a brief stall, not a permanent outage.
    - **It requires nothing from your network.** No router config, no protocols: any flat LAN works. This is why L2 is the default answer for homelabs and small on-prem clusters.

=== ":material-router-network: BGP mode: the routers spread the load"

    In BGP mode, each speaker opens a **BGP session with your routers** (configured in a `BGPPeer` resource: the router's IP and Autonomous System Number, ASN, and the cluster's own ASN) and advertises a route: "the Service IP is reachable through me." Every node advertises the *same* IP, so the router sees several equal paths and uses Equal-Cost Multi-Path routing (**ECMP**), hashing each connection onto one of them.

    What that buys and costs:

    - **True multi-node load balancing.** Traffic for one Service enters through *many* nodes simultaneously, with no single-NIC ceiling. This is the datacenter answer, and it's the same technique cloud providers use internally.
    - **It requires the network to participate.** You need BGP-capable routers and someone (possibly you) willing to peer them with the cluster: the network team is now part of your deployment.
    - **The sharp edge: ECMP re-hashing.** When the set of advertising nodes changes (node down, Pod moved under `externalTrafficPolicy: Local`), routers re-hash flows, and long-lived connections through re-mapped paths get **reset**. Short-lived HTTP barely notices; hours-long connections do.

The decision rule falls out of the mechanics: **L2 for simplicity** (any network, zero router config, single-node throughput per Service), **BGP for scale** (multi-node throughput, at the price of running real routing). And `externalTrafficPolicy` composes with both, the same way as in the cloud: with `Local`, MetalLB only announces from nodes actually hosting a ready Pod (leader eligibility in L2, route advertisement in BGP), so client IPs survive.

!!! tip "MetalLB is the better teacher"
    MetalLB makes you decide what a cloud decides for you: address pools, ARP, which machine answers for an IP, what routers do with equal-cost paths. A cloud LoadBalancer is the same story with the answers filled in by someone else's network team, so understanding MetalLB means understanding what `type: LoadBalancer` *means* everywhere.

## IP or Hostname: What You'll Point DNS At

However the request got fulfilled (cloud API or MetalLB), it ends the same way: a value in `EXTERNAL-IP`. What *kind* of value differs by fulfiller, and it decides which DNS record you create:

- **GCP and Azure** hand you an IP address (`203.0.113.42`): the kind of value a DNS **A record** points at.
- **AWS** hands you a hostname (`a1b2c3-1234.elb.amazonaws.com`); AWS moves the underlying IPs around, so you point a **CNAME** at it instead.

**MetalLB** always hands you an IP, an A record, with one on-prem wrinkle: it's an address on *your* network, so whether the internet can reach it depends on your edge (a firewall rule or port-forward at your router, not anything Kubernetes controls).

If those record types ring a bell, it's the [DNS machinery](https://networking.bradpenney.io/essentials/dns/how_dns_works/) showing up in `kubectl` output. Pointing your domain at this value, and keeping it pointed automatically, is [its own automation story](../efficiency/networking/external_dns.md); for now, note which kind of value your setup gives you.

## `externalTrafficPolicy`: The Extra Hop vs. the Real Client

The two stacked load-balancing layers force a choice. When the load balancer sends traffic to a node, the Pod it ends up at might be on a *different* node, so `kube-proxy` forwards it on, and to make the reply come back the same way it **rewrites the source address** (source network address translation, SNAT). The application then sees a node's internal IP as the client; the real caller's address is gone.

The `externalTrafficPolicy` field picks your trade:

| | `Cluster` (default) | `Local` |
| :--- | :--- | :--- |
| **Routing** | Any node accepts traffic, forwards anywhere | A node only accepts traffic for Pods it hosts |
| **Client IP** | **Lost** (SNAT rewrites it) | **Preserved**: the app sees the real caller |
| **Extra hop** | Possible (node → node) | Never |
| **Load spread** | Even across all Pods | Only as even as your Pod placement |
| **LB health checks** | Every node passes | Nodes *without* a Pod deliberately fail |

`Local` is what you want when the application needs the caller's address: per-IP rate limiting, allowlists, honest access logs. The catch is placement: with three Pods on two nodes of a six-node cluster, four nodes fail the cloud load balancer's health checks *by design*, which is the mechanism working, not an outage. With `Local`, spread the Pods across nodes (a node with two Pods still gets the same share of traffic as a node with one).

## What This Load Balancer Won't Do

What the cloud builds is a **Layer 4** load balancer: it moves TCP connections to nodes. The [L4 vs L7 distinction](https://networking.bradpenney.io/essentials/load_balancers/load_balancer_basics/) draws the boundary precisely:

- **No TLS termination.** Port 443 traffic arrives at your Pods still encrypted; something in the cluster must hold the certificate and do the [handshake](https://networking.bradpenney.io/essentials/tls/tls_basics/).
- **No routing.** It can't send `/api` one place and `/` another, or tell `app.example.com` from `admin.example.com`. Connections in, connections out.
- **No auth, no rate limits, no rewrites.** It never reads an HTTP request, so it can't act on one.

And each LoadBalancer Service provisions its **own** cloud load balancer with its **own** public IP and its own monthly cost. Twenty microservices as twenty LoadBalancer Services means twenty cloud load balancers: twenty charges and twenty addresses to manage and secure.

Production clusters converge on the same shape: **one** LoadBalancer Service, pointed at an in-cluster L7 router that handles TLS, hostname and path routing, and policy for every app behind it. Building that front door is exactly what [Gateway API](../efficiency/networking/gateway_api.md) is for. `type: LoadBalancer` isn't the wrong tool; it's the entrance, and it's how your router itself gets exposed. (A dedicated LB per Service still earns its keep for raw non-HTTP TCP, such as a message broker's protocol, where L7 routing can't help.)

## Common Pitfalls

=== ":material-timer-sand: EXTERNAL-IP stuck on `<pending>`"

    Minutes are normal; forever means **nothing is fulfilling the request**. On bare metal with no MetalLB (or on kind/minikube), that's expected: install and configure the fulfiller (see [the MetalLB section](#on-your-own-metal-metallb-makes-you-the-provider)). With MetalLB installed, `<pending>` usually means the address pool is exhausted or missing; check `kubectl get ipaddresspool -n metallb-system` and the Service's events. On a managed cloud cluster, it points at the cloud controller's permissions or configuration; the events in `kubectl describe svc web-lb` say what failed.

=== ":material-download-network: One node carries all the traffic (MetalLB L2)"

    Every packet for the Service lands on the same node while the others sit idle. That's **Layer 2 mode working as designed**: one elected node answers ARP for the Service IP, and its NIC is the Service's throughput ceiling. If a single Service is outgrowing one node's bandwidth, the fix isn't tuning L2; it's **BGP mode**, where every node advertises the IP and the routers spread connections across them.

=== ":material-incognito: Every request logs the same client IP"

    Your access logs show one internal IP (or a node's IP) for all callers. That's `externalTrafficPolicy: Cluster` doing SNAT on the node-to-node hop: the real client address was rewritten in transit. Switch the Service to `Local` (and accept the placement caveats above), and the application sees genuine caller IPs again.

=== ":material-heart-off: The cloud console shows unhealthy nodes"

    Half your nodes are failing the cloud LB's health checks, but nothing is wrong with them. With `externalTrafficPolicy: Local`, nodes that don't host a Pod for this Service **fail the health check on purpose**: that's how the LB learns where it's allowed to send traffic. Only investigate if a node that *does* host a ready Pod is marked unhealthy.

=== ":material-target: Which nodes belong in the target pool?"

    Hand-building the front end (an external HAProxy pointed at NodePorts, say) raises a question managed clouds answer for you: which nodes should the balancer target? Not a dedicated [control plane](../day_one/what_is_kubernetes.md). User traffic doesn't belong on the machines running `etcd` and the API server: an ingress spike shouldn't threaten cluster control, and on managed clouds you don't own those nodes anyway. Target the nodes where the Pods behind the Service are eligible to run, which usually means all workers, and let health checks trim the set: with `externalTrafficPolicy: Local`, nodes without a local Pod exclude themselves. (Small clusters whose "managers" are untainted and double as workers get a pragmatic pass; there, the managers *are* the worker pool.)

## Practice Exercises

??? question "Exercise 1: Trace the Packet"
    A browser requests `http://203.0.113.42/`. The matching Pod runs on Node 3; the cloud LB happens to forward the connection to Node 1. With the default `externalTrafficPolicy`, list each hop the traffic takes and name the mechanism at each one.

    ??? tip "Solution"
        1. **Internet → cloud load balancer** (203.0.113.42): the L4 load balancer the cloud controller created; the public IP lives here, not in the cluster.
        2. **Load balancer → Node 1 on the NodePort** (for example, :31672): the load balancer targets nodes, and with the `Cluster` policy every node accepts.
        3. **Node 1 → Node 3**: `kube-proxy`'s rules choose a Pod behind the ClusterIP layer; it's on another node, so the packet crosses nodes, and **SNAT rewrites the source** so the reply can retrace the path.
        4. **Node 3 → Pod**: final delivery on the Pod's `targetPort` (8080).

        The app sees Node 1's address as the client, which is exactly the `externalTrafficPolicy` trade from this article.

??? question "Exercise 2: The Rate-Limiting Requirement"
    Your API must rate-limit by client IP. It runs as 3 Pods on a 6-node cluster behind a LoadBalancer Service with default settings, and rate limiting is "broken": a few buckets absorb all the traffic. Diagnose, fix, and name the operational consequence of the fix.

    ??? tip "Solution"
        **Diagnosis:** default `externalTrafficPolicy: Cluster` SNATs forwarded traffic, so every request appears to come from a handful of node IPs, and all clients share a few rate-limit buckets. **Fix:** set `externalTrafficPolicy: Local` in the Service manifest and apply it; the app now sees real client IPs and limits correctly. **Consequence:** only the nodes hosting the 3 Pods pass the load balancer's health checks (the other 3 fail *by design*), and load is only as even as Pod placement, so spread the Pods across nodes with `topologySpreadConstraints` in the Deployment.

??? question "Exercise 3: Design the On-Prem Setup"
    Your three-node on-prem cluster sits on a `192.168.10.0/24` LAN whose DHCP server hands out `.100`–`.200`. There's no BGP-capable router. Design the MetalLB deployment: what address range goes in the `IPAddressPool`, which announcement mode, and, walking through the mechanics, what exactly happens to client traffic when the node currently handling a Service's IP loses power?

    ??? tip "Solution"
        **Pool:** a range *outside* DHCP's (say `192.168.10.240-192.168.10.250`), so the DHCP server can never lease an address MetalLB has announced (that collision produces maddening intermittent outages). **Mode:** Layer 2: BGP isn't on the table without a router to peer with, and L2 needs nothing from the network. **On node failure:** the dead node stops answering ARP for the Service IP; the surviving speakers notice via memberlist gossip and elect a new leader; the new leader broadcasts **gratuitous ARP** so every device on the LAN remaps the IP to its MAC. In-flight connections to the dead node are lost, new connections stall for the few seconds the election and cache update take, then flow to the new node, where `kube-proxy` routes them to Pods as before. Seconds of disruption, no human involved.

??? question "Exercise 4: Twelve Microservices"
    Your team is about to expose 12 HTTP microservices publicly and drafts 12 LoadBalancer Services. Argue the case against, and name the one kind of service in the fleet that might still justify its own LoadBalancer.

    ??? tip "Solution"
        Twelve LoadBalancer Services = **twelve cloud load balancers**: twelve monthly charges, twelve public IPs to secure and manage, twelve DNS entries pointing at twelve separate front doors; and since each is L4, *still* nothing doing TLS or path routing for you. The production shape is **one** LoadBalancer Service in front of an in-cluster L7 router: one IP, one bill, and hostname/path rules dispatch to all 12 apps internally (each of which stays a plain ClusterIP Service). The exception that earns its own LB: a **non-HTTP TCP service** (a message broker, a game server) whose protocol an HTTP router can't route.

## Quick Recap

| Concept | What to Know |
|---------|-------------|
| **`type: LoadBalancer`** | Asks the cloud controller to provision a real external L4 load balancer |
| **`<pending>`** | Normal for minutes; forever = nothing fulfilling the request (bare metal → install MetalLB) |
| **The stack** | External LB → NodePort (every node) → ClusterIP/`kube-proxy` → Pod |
| **MetalLB** | You define the IP pool; the *announcement* is the real work: assignment + announcement |
| **L2 mode** | One elected node answers ARP for the IP: failover in seconds, one-node throughput ceiling, works on any LAN |
| **BGP mode** | Every node advertises the IP to your routers; ECMP spreads real load, but needs a BGP-capable network |
| **IP vs hostname** | GCP/Azure/MetalLB give an IP (A record); AWS gives a hostname (CNAME) |
| **`externalTrafficPolicy`** | `Cluster`: even spread, client IP lost. `Local`: real client IP, placement matters |
| **Delete = teardown** | Removing the Service destroys the cloud LB and releases its IP; reserve static IPs for addresses that must survive |
| **L4 only** | No TLS, no path/host routing; that's the in-cluster router's job |
| **The pattern** | One LoadBalancer Service fronting one L7 router, not one per app |

---

## What's Next?

A LoadBalancer Service puts a real external address in front of the cluster, fulfilled by a cloud or by MetalLB, but one per application doesn't scale past a handful. Behind that one address, the production front door is a Layer 7 router that terminates TLS and routes by hostname and path, so a single load balancer serves every application. Kubernetes has two APIs for configuring that router: Gateway API, the current standard, and [Ingress](ingress.md), the older one most existing clusters still run.

**Next:** [Gateway API with Traefik](../efficiency/networking/gateway_api.md): building that front door with Gateways and HTTPRoutes.

---

## Further Reading

### Official Documentation

- [Kubernetes Docs: type LoadBalancer](https://kubernetes.io/docs/concepts/services-networking/service/#loadbalancer) - The full field reference, including provider annotations
- [Cloud Controller Manager](https://kubernetes.io/docs/concepts/architecture/cloud-controller/) - The control loop that talks to your cloud

### Deep Dives

- [Create an External Load Balancer](https://kubernetes.io/docs/tasks/access-application-cluster/create-external-load-balancer/) - The task guide, including static IP and traffic policy notes
- [MetalLB Concepts](https://metallb.io/concepts/) - Layer 2 and BGP modes from the source, including the limitations discussed here
- [MetalLB Configuration](https://metallb.io/configuration/) - `IPAddressPool`, `L2Advertisement`, and `BGPPeer` reference

### Related Learning

- [Load Balancer Basics (networking.bradpenney.io)](https://networking.bradpenney.io/essentials/load_balancers/load_balancer_basics/) - L4 vs L7 and health checks: the theory behind this article's cloud load balancer
- [How DNS Actually Works (networking.bradpenney.io)](https://networking.bradpenney.io/essentials/dns/how_dns_works/) - A records vs CNAMEs, for the value in `EXTERNAL-IP`

### Related Articles

- [Services: Stable Networking for Pods](services.md) - The selector and `kube-proxy` foundations this builds on
- [Essentials Overview](overview.md) - The full Essentials learning path
