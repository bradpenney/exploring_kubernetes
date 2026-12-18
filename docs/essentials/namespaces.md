---
date: "2026-02-08 15:51"
title: "Namespaces: Multi-Tenancy Boundaries in Kubernetes"
description: "What a Kubernetes namespace scopes, how quotas and limit ranges share a cluster fairly, and why a namespace on its own isolates nothing."
---
# Namespaces: The Boundary Everything Else Is Scoped To

<!-- PATHWAY_ROADMAP:START -->
<div class="pathway-pills" markdown>
:material-map-marker-path: <span class="pathway-pills__label">Part of a deep dive:</span> [Core Primitives](pods.md){: .pathway-pill }
</div>

??? abstract ":material-map-legend: Consult the map"

    <div class="grid cards" markdown>

    -   :material-cube-outline: __Core Primitives__ — step 4 of 5

        ---

        ← [ConfigMaps and Secrets](config_and_secrets.md) · **you are here** · [Labels and Selectors](labels_selectors.md) →

        [Start the deep dive →](pods.md)

    </div>
<!-- PATHWAY_ROADMAP:END -->

Almost every object covered so far (Pods, Services, ConfigMaps, Secrets) lives **inside a namespace**. Namespaces let many teams share one cluster without their object names colliding, let one cluster hold `dev` and `staging` side by side, and give the platform team a unit to attach quotas and access rules to.

A namespace is less of a wall than it looks. By default it separates *names* and nothing else: Pods in different namespaces can still talk to each other, and a namespace grants no permissions of its own ([The Soft-Boundary Reality](#the-soft-boundary-reality) below has the details). Isolation comes from the policies attached to it, and this article covers where the boundary stops and what's added to make it real.

!!! info "What You'll Learn"
    By the end of this article, you'll understand:

    - **What a namespace scopes**, and the cluster-wide objects it doesn't
    - **Why namespaces exist**: name collisions, multi-tenancy, environment separation
    - **Creating and targeting namespaces**, declaratively and from the command line
    - **ResourceQuotas and LimitRanges**: keeping one tenant from starving the others
    - **Cross-namespace DNS**: reaching a Service in another namespace
    - **The soft-boundary reality**: why access rules, network policies and Pod Security are the real walls
    - **Deletion blast radius**: what deleting a namespace takes with it

---

<figure markdown>
![A cluster holds three namespaces. team-a and team-b each have their own Pods, Deployments, Services, ConfigMaps, Secrets and PersistentVolumeClaims. kube-system holds cluster components such as CoreDNS, kube-proxy and the network plugin's agents, and is marked hands off. Outside every namespace sit the cluster-scoped resources, one global copy shared by everyone: Nodes, PersistentVolumes, StorageClasses, the Namespaces themselves, ClusterRoles and CustomResourceDefinitions. kubectl api-resources --namespaced=false lists them.](../images/essentials_namespaces/scope.svg){ width="900" }
<figcaption>Most of what you create lives in a namespace. Nodes, PersistentVolumes and cluster-wide roles do not, and one change to them reaches every team.</figcaption>
</figure>

---

## What a Namespace Actually Scopes

A namespace is a scope for the *names* of namespaced API objects. Two teams can both have a Deployment named `web-app` in different namespaces, because an object's full identity is `namespace/name`.

<div class="grid cards two-col" markdown>

-   :material-package-variant-closed: **Inside a namespace**

    ---

    Each namespace has its own set.

    - Pods, Services, Deployments, ReplicaSets, StatefulSets, Jobs
    - ConfigMaps, Secrets, ServiceAccounts
    - PersistentVolumeClaims, Ingresses, NetworkPolicies, ResourceQuotas, LimitRanges

-   :material-earth: **Cluster-scoped**

    ---

    Outside every namespace: one shared set for the whole cluster.

    - Nodes, PersistentVolumes, StorageClasses
    - Namespaces themselves
    - ClusterRoles and ClusterRoleBindings, CustomResourceDefinitions

</div>

A quick way to see which is which:

✅ **Safe (Read-Only):**

``` bash title="List namespaced and cluster-scoped resource types"
kubectl api-resources --namespaced=true   # (1)!
kubectl api-resources --namespaced=false  # (2)!
```

1. Every resource type that lives in a namespace.
2. Every cluster-scoped type. For these, `-n` does nothing, and a change affects every team.

---

## Why Namespaces Exist

Namespaces solve three overlapping problems:

### Name collisions

Without namespaces, every object name would have to be unique across the whole cluster, which stops working as soon as two teams share it. Namespaces make `team-a/web-app` and `team-b/web-app` two separate objects.

### Multi-tenancy on a shared cluster

This is the reason that matters most in operation. One cluster serves many tenants (teams, environments, or both), each with a namespace, and the platform team attaches the controls to it: access rules, resource quotas, network policies and Pod Security levels all apply per namespace. "Give team-c a namespace" is shorthand for setting all of those up.

### Environment separation

`dev` and `staging` as namespaces in one cluster is common: the same manifests, applied to a different namespace. It's cheaper than separate clusters, but a namespace is a *soft* boundary (see below), and the cluster's control plane, nodes and upgrades are shared. Production usually gets its own cluster, so that a mistake in `dev` can't reach it.

---

## The Default Namespaces

Every cluster starts with four namespaces:

| Namespace | Purpose |
|-----------|---------|
| `default` | Where objects land when no namespace is given; avoid it for real work |
| `kube-system` | The cluster's own components: CoreDNS, `kube-proxy`, the network plugin's agents |
| `kube-public` | Readable by everyone, even unauthenticated clients; holds cluster bootstrap information |
| `kube-node-lease` | One Lease object per node, its heartbeat to the control plane |

✅ **Safe (Read-Only):**

``` bash title="List namespaces"
kubectl get namespaces
```

!!! danger "kube-system is the cluster's life support"
    `kube-system` runs the components that make the cluster work. Deleting or changing objects here can take down DNS, networking or the cluster itself for **every** team, not just yours. Read it to understand your cluster; change it only if you own the cluster's operation, and then through the same reviewed manifests as everything else.

---

## Creating Namespaces

A namespace is an object like any other, created from a manifest.

### Declaratively (the default)

Keeping the namespace's manifest in Git matters because of its labels, which other policies select on: network policies, Pod Security levels, cost reports:

``` yaml title="namespace.yaml" linenums="1"
apiVersion: v1
kind: Namespace
metadata:
  name: team-a-dev
  labels:
    team: team-a  # (1)!
    environment: development
    pod-security.kubernetes.io/enforce: restricted  # (2)!
```

1. Labels on a namespace are how network policies and tools select it. The control plane also adds `kubernetes.io/metadata.name: team-a-dev` to every namespace itself, so any namespace can be selected by name
2. Pod Security Admission reads this label and rejects Pods in the namespace that don't meet the `restricted` standard (covered [below](#the-soft-boundary-reality))

Notice what a namespace *doesn't* have: [`NamespaceSpec`, core/v1/types.go](https://github.com/kubernetes/api/blob/v0.36.2/core/v1/types.go#L7077-L7084) in the Kubernetes API source holds a single field, `Finalizers`. A namespace enforces nothing itself; quotas, limits and policies are separate objects that point at it.

⚠️ **Caution (Modifies Resources):**

``` bash title="Create the namespace"
kubectl apply -f namespace.yaml
```

On a shared cluster, creating namespaces is usually the platform team's job, and your account may not be allowed to. `kubectl create namespace team-a-dev` does the same from the command line, without the labels, so it's for scratch clusters only.

---

## Targeting the Right Namespace

Every `kubectl` command runs against *some* namespace. Looking in the wrong one is the usual cause of "my resources vanished": they're fine, in the namespace you aren't looking at.

✅ **Safe (Read-Only):**

``` bash title="Choose the namespace a command reads"
kubectl get pods -n team-a-dev  # (1)!
kubectl get pods -A  # (2)!
kubectl config view --minify | grep namespace:  # (3)!
```

1. One specific namespace.
2. Every namespace you're allowed to read.
3. The default namespace of your current context. No output means `default`.

To stop typing `-n` on every command, set the default namespace for the current context. It changes only your own kubeconfig file, not the cluster:

``` bash title="Set your default namespace"
kubectl config set-context --current --namespace=team-a-dev  # (1)!
```

1. From now on, commands without `-n` target `team-a-dev`.

`kubens`, from the `kubectx` project, does the same in fewer keystrokes and lists the namespaces to choose from.

Manifests usually leave `namespace:` out, so that the same files can be applied to `dev` and `staging`; the namespace comes from Kustomize's `namespace:` setting, the Flux Kustomization that applies them, or `-n`. Set it in the manifest only for an object that must always live in one place.

---

## Requests vs. Limits: Floor and Ceiling

The quota and limit range below are written in terms of two per-container settings:

- **`requests`** is what the scheduler **books** for the container on a node: a node is full when its bookings add up to its capacity, however busy it really is.
- **`limits`** is the **ceiling** enforced while the container runs: above its CPU limit it's slowed down (throttled), above its memory limit it's killed (`OOMKilled`).

A namespace's quota caps the *sum* of those settings across every container in it. The per-container side, including why a CPU limit can throttle a Pod whose average usage looks low, is covered in [Resource Requests and Limits](resource_requests_limits.md).

---

## Resource Quotas: Stopping One Tenant from Eating the Cluster

A namespace with no quota can keep adding Pods until the cluster runs out of capacity, and on a shared cluster that's every team's problem. A `ResourceQuota` caps the namespace's total:

``` yaml title="resource-quota.yaml" linenums="1"
apiVersion: v1
kind: ResourceQuota
metadata:
  name: team-a-quota
  namespace: team-a-dev
spec:
  hard:
    requests.cpu: "10"      # (1)!
    requests.memory: 20Gi
    limits.cpu: "20"
    limits.memory: 40Gi
    pods: "50"              # (2)!
    persistentvolumeclaims: "5"
```

1. The CPU *requests* of all containers in the namespace can't add up to more than 10 CPUs.
2. Counts matter too: a misconfigured controller can create Pods in a loop without using much CPU.

The `hard:` block is one field, `Hard`, on [`ResourceQuotaSpec`, core/v1/types.go](https://github.com/kubernetes/api/blob/v0.36.2/core/v1/types.go#L7822-L7838) in the Kubernetes API source. The struct's other fields, `scopes` and `scopeSelector`, apply a quota to only some Pods, such as those of one priority class.

✅ **Safe (Read-Only):**

``` bash title="Check quota usage"
kubectl describe resourcequota team-a-quota -n team-a-dev  # (1)!
```

1. Shows `Used` against `Hard` for each resource.

!!! warning "A quota rejects Pods, and the error isn't where you look"
    Once a quota covers `requests.cpu` or `limits.memory`, **every** new Pod in the namespace must set that value, and a Pod that would take the namespace over its quota is rejected. Rejected means the API server refuses to create the Pod at all, so there's no Pending Pod to describe. For a Deployment, the error appears in the events of its ReplicaSet (`kubectl describe replicaset`), which keeps retrying, while the Deployment shows fewer ready replicas than it asked for. A `LimitRange` (next) fills in defaults so that Pods without resource settings aren't rejected.

---

## LimitRanges: Defaults and Guardrails per Container

A `ResourceQuota` caps the *namespace total*; a `LimitRange` sets *per-container* defaults and bounds, so that Pods without resource settings still satisfy the quota:

``` yaml title="limit-range.yaml" linenums="1"
apiVersion: v1
kind: LimitRange
metadata:
  name: team-a-limits
  namespace: team-a-dev
spec:
  limits:
  - type: Container
    default:          # (1)!
      cpu: 500m
      memory: 512Mi
    defaultRequest:   # (2)!
      cpu: 250m
      memory: 256Mi
```

1. Becomes the container's *limit* if it doesn't set one.
2. Becomes the container's *request* if it doesn't set one, which is what lets it pass the quota.

`default`, `defaultRequest`, and the `max` and `min` bounds described next are all fields on [`LimitRangeItem`, core/v1/types.go](https://github.com/kubernetes/api/blob/v0.36.2/core/v1/types.go#L7689-L7708) in the Kubernetes API source; a `LimitRangeSpec` is a list of them.

A `LimitRange` can also set `max` and `min`, rejecting any container that asks for more or less. Defaults are applied only when a Pod is created, so changing a `LimitRange` doesn't touch running Pods. A quota plus a limit range is the usual baseline a platform team gives every tenant namespace.

---

## Cross-Namespace Communication

A Service's short name only resolves *within its own namespace*. From another namespace, the name needs the Service's namespace added: `<service>.<namespace>` works, and the fully qualified form is `<service>.<namespace>.svc.cluster.local`.

=== "Same namespace"

    ``` yaml
    env:
    - name: API_URL
      value: "http://backend-svc"  # (1)!
    ```

    1. The short name resolves because the caller is in the same namespace.

=== "Different namespace"

    ``` yaml
    env:
    - name: API_URL
      value: "http://backend-svc.team-b.svc.cluster.local"  # (1)!
    ```

    1. The fully qualified domain name (FQDN). `http://backend-svc.team-b` works too; the full form can't be confused with anything outside the cluster.

[Services](services.md) covers how those names are resolved. Nothing about the call needs a permission: any Pod can look up and connect to a Service in any namespace, which leads to the next section.

---

## The Soft-Boundary Reality

**By default, a Pod in one namespace can reach Pods and Services in every other namespace.** The namespace scopes names and gives policies something to attach to. It doesn't separate network traffic, and it restricts nothing on its own.

Isolation comes from three kinds of policy, each attached to the namespace:

<div class="grid cards two-col" markdown>

-   :material-shield-account: **RBAC** = who can touch the objects

    ---

    Role-based access control (RBAC) decides which users and service accounts may read or change which objects in a namespace. A Role lists the allowed actions; a RoleBinding grants it to someone in that namespace. ([Using RBAC Authorization](https://kubernetes.io/docs/reference/access-authn-authz/rbac/))

-   :material-lan-disconnect: **NetworkPolicies** = who can talk to whom

    ---

    Until a NetworkPolicy selects a Pod, any Pod can connect to it. A policy lists the traffic a Pod accepts, and everything else is dropped, so it's how `team-a` is stopped from reaching `team-b`'s Pods. It only works if the cluster's network plugin enforces it; most do, check yours. ([Network Policies](https://kubernetes.io/docs/concepts/services-networking/network-policies/))

-   :material-shield-lock: **Pod Security** = what a Pod may do

    ---

    Pod Security Admission reads a label on the namespace and rejects Pods that ask for more than the level allows: `privileged` (anything), `baseline` (blocks known escalations such as host access), or `restricted` (non-root, no added capabilities). Without it, anyone who can create a Pod in the namespace can ask to run it privileged, with access to the node itself. ([Pod Security Standards](https://kubernetes.io/docs/concepts/security/pod-security-standards/))

</div>

!!! warning "Why this matters when you're carving up a cluster"
    If two tenants must not reach or affect each other, a separate namespace is the *start*: they also need access rules, network policies, Pod Security and quotas. Even then they share nodes, the kernel and the control plane, so tenants that don't trust each other (customers, say) usually get separate clusters. A namespace organizes and anchors policy; it isn't a firewall.

---

## Deletion Blast Radius

A namespace is deleted as one object, but the delete reaches everything inside it.

!!! danger "Deleting a namespace deletes everything in it"
    `kubectl delete namespace team-a-dev` deletes **every object inside it**: Pods, Services, Deployments, ConfigMaps, Secrets, PersistentVolumeClaims. Deleting a claim can delete its volume and the data on it too, if the storage class's reclaim policy is `Delete`, which it usually is. There is no undo. Check the name and your context first; on a cluster that Flux manages, recreating the namespace's objects is a reconcile, but the data in its volumes is gone.

🚨 **DANGER (Destructive):**

``` bash title="Delete a namespace and everything in it"
kubectl delete namespace team-a-dev
```

A namespace that stays in `Terminating` is waiting on a finalizer: some controller has to finish cleaning up an object inside before the delete can complete. `kubectl get namespace team-a-dev -o yaml` shows which objects are holding it up in its `status.conditions`. Removing finalizers by hand to force it through skips that cleanup, and can leave cloud resources such as load balancers behind.

---

## Practice Exercises

??? question "Exercise 1: Prove the namespace boundary is soft"
    On a scratch cluster where you're allowed to create namespaces, create two, run a Service in one, and reach it from a Pod in the other, with no NetworkPolicy in place.

    ??? tip "Solution"
        These are throwaway objects, so the imperative shortcuts are fine here:

        ``` bash title="Two namespaces, one Service, one client"
        kubectl create namespace svc-ns
        kubectl create namespace client-ns

        kubectl run web --image=nginx:1.21 -n svc-ns --labels=app=web  # (1)!
        kubectl expose pod web --port=80 --name=web-svc -n svc-ns

        kubectl run client --image=busybox:1.37 -n client-ns -it --rm --restart=Never -- \
          wget -qO- http://web-svc.svc-ns  # (2)!
        ```

        1. A Pod and a Service in front of it, in `svc-ns`.
        2. A temporary Pod in `client-ns` fetches the page by `service.namespace`, then is deleted.

        The `nginx` welcome page comes back with nothing configured to allow it: traffic between namespaces is open by default, and a NetworkPolicy is what would block it.

        🚨 Clean up by deleting both namespaces: `kubectl delete namespace svc-ns client-ns`.

??? question "Exercise 2: A quota that forces resource specs"
    On a scratch cluster, apply a `ResourceQuota` to a namespace, then try to create a Pod with no resource requests. What happens, and where would you see it if a Deployment had created the Pod?

    ??? tip "Solution"
        ``` bash title="Create a scratch namespace"
        kubectl create namespace quota-demo
        ```

        ``` yaml title="quota.yaml"
        apiVersion: v1
        kind: ResourceQuota
        metadata:
          name: demo-quota
          namespace: quota-demo
        spec:
          hard:
            requests.cpu: "2"
            requests.memory: 2Gi
        ```

        ``` bash title="Apply the quota, then try a Pod without requests"
        kubectl apply -f quota.yaml
        kubectl run nginx --image=nginx:1.21 -n quota-demo
        # Error from server (Forbidden): pods "nginx" is forbidden: failed quota: demo-quota:
        # must specify requests.cpu for: nginx; requests.memory for: nginx
        ```

        The quota makes resource requests mandatory, and the API server refuses the Pod outright, so no Pod exists to inspect. Had a Deployment created it, `kubectl get pods` would show nothing new, and the same error would be in `kubectl describe replicaset` for the Deployment's ReplicaSet. A `LimitRange` with `defaultRequest` would have let the Pod in with default requests.

        🚨 Clean up with `kubectl delete namespace quota-demo`.

---

## Quick Recap

| Concept | What to Know |
|---------|-------------|
| **Namespace** | A scope for the names of namespaced objects, and the anchor for tenant policies |
| **Namespaced or cluster-scoped** | `kubectl api-resources --namespaced=true` (or `=false`) |
| **`default`** | Where objects land when no namespace is set; avoid it for real work |
| **`kube-system`** | The cluster's own components; changes there affect every team |
| **ResourceQuota** | Caps a namespace's total requests, limits and object counts; rejects Pods over it |
| **LimitRange** | Per-container defaults and bounds, applied when a Pod is created |
| **Cross-namespace DNS** | `service.namespace`, or `service.namespace.svc.cluster.local` |
| **Soft boundary** | A namespace alone isolates nothing; RBAC, NetworkPolicies and Pod Security do |
| **Deletion** | Deletes everything inside, volumes' data included; no undo |

## What's Next?

Namespace policies keep coming back to labels: NetworkPolicies select namespaces and Pods by label, Pod Security reads a namespace label, and Services and Deployments find their Pods by label.

**Next:** [Labels and Selectors](labels_selectors.md): the key/value query language that controllers and policies use to find the objects they act on.

---

## Further Reading

### Official Documentation

- [Namespaces](https://kubernetes.io/docs/concepts/overview/working-with-objects/namespaces/) - Concept reference
- [Resource Quotas](https://kubernetes.io/docs/concepts/policy/resource-quotas/) - All quota dimensions
- [Limit Ranges](https://kubernetes.io/docs/concepts/policy/limit-range/) - Defaults and constraints
- [Pod Security Admission](https://kubernetes.io/docs/concepts/security/pod-security-admission/) - The namespace labels that enforce the Pod Security Standards

### Deep Dives

- [Kubernetes Multi-Tenancy](https://kubernetes.io/docs/concepts/security/multi-tenancy/) - Where namespaces fit and where they don't
- [Three Tenancy Models for Kubernetes](https://kubernetes.io/blog/2021/04/15/three-tenancy-models-for-kubernetes/) - When a namespace is enough, and when separate clusters are needed

### Related Articles

- [Services: Stable Networking for Pods](services.md) - The DNS that cross-namespace access builds on
- [ConfigMaps and Secrets](config_and_secrets.md) - Namespace-scoped, no cross-namespace references
- [Labels and Selectors](labels_selectors.md) - How namespace labels drive policy

