---
date: "2026-02-08 15:51"
title: "Labels and Selectors: The Query Layer of Kubernetes"
description: "How Kubernetes labels and selectors connect objects: equality and set-based selectors, the negative-match trap, the recommended labels, and Service selectors."
---
# Labels and Selectors: How Kubernetes Wires Itself Together

<!-- PATHWAY_ROADMAP:START -->
<div class="pathway-pills" markdown>
:material-map-marker-path: <span class="pathway-pills__label">Part of a deep dive:</span> [Core Primitives](pods.md){: .pathway-pill }
</div>

??? abstract ":material-map-legend: Consult the map"

    <div class="grid cards" markdown>

    -   :material-cube-outline: __Core Primitives__ — step 5 of 5

        ---

        ← [Namespaces](namespaces.md) · **you are here** · *(last step)* →

        [Start the deep dive →](pods.md)

    </div>
<!-- PATHWAY_ROADMAP:END -->

A Service doesn't hold a list of Pod names, and it doesn't know any Pod's IP address. It holds a *query*, "every Pod with `app: backend`", and sends traffic to whatever matches right now. That's how a Service keeps working while its Pods are replaced.

The mechanism is **labels and selectors**, and most of Kubernetes uses it. Services find their Pods this way, ReplicaSets decide which Pods they own this way, NetworkPolicies pick their targets this way, and `kubectl get -l` filters its output this way. Seen as a query layer, a lot of Kubernetes behavior stops being surprising.

!!! info "What You'll Learn"
    By the end of this article, you'll understand:

    - **Labels and selectors**: tags on objects, and queries over those tags
    - **Why this design exists**: loose coupling between controllers and the objects they act on
    - **Equality-based and set-based selectors**, where each is allowed, and the negative match that surprises people
    - **The recommended `app.kubernetes.io/*` labels**, and why tools depend on them
    - **How a Service selector finds its Pods**, and why its type limits what it can express

---

<figure markdown>
![Three readers of the same labels. A Service with selector app=backend sends traffic to the matching Pods. A ReplicaSet with selector app=backend counts them toward its replicas. kubectl get pods -l app=backend filters what you see. All three find the same two Pods labeled app=backend; no selector matches the Pod labeled app=frontend.](../images/essentials_labels_selectors/three_readers.svg){ width="900" }
<figcaption>A label is only a key and a value. Its meaning comes from whatever reads it, and three different things read the same ones.</figcaption>
</figure>

---

## Labels Are the Loose-Coupling Primitive

A **label** is a key/value pair in an object's metadata. A **selector** is a query that returns the objects whose labels match.

``` yaml title="Labels in an object's metadata"
metadata:
  labels:
    app: backend
    tier: api
    version: v1.4.2
```

The design decision behind this: a Service, a ReplicaSet or a NetworkPolicy doesn't store "Pod abc123, Pod def456". It stores a *selector*, and the set of matching Pods is worked out again whenever Pods change. That indirection is what makes replacement painless: when a Pod is replaced, the new one carries the same labels, so every Service and policy that matched the old Pod matches the new one. Nothing has to be rewired, because nothing was wired by name.

It's the same idea as a database query compared with a hardcoded list of row IDs: the query keeps working as rows come and go.

Keys and values have rules: a value is at most 63 characters of letters, digits, `-`, `_` and `.`, and a key may start with a DNS-style prefix and a slash, such as `example.com/team`. Prefixes under `kubernetes.io/` and `k8s.io/` are reserved for Kubernetes, which defines a few for everyone to use, such as the `app.kubernetes.io/` labels described below.

!!! tip "Labels vs annotations"
    Both are key/value metadata, but **labels are for selecting** and **annotations are for storing**. Anything you'll query on is a label. Descriptive data that no selector uses (a build URL, a Git commit, a checksum) is an annotation, which has no 63-character limit and can hold free-form text.

---

## Adding Labels

Labels go in the manifest, next to the object's name, so they're part of the desired state that gets applied and reviewed like everything else. In a Deployment, the labels that matter are the ones in the Pod template, since those are stamped onto every Pod it creates; this standalone Pod keeps the example short.

``` yaml title="pod-with-labels.yaml" linenums="1"
apiVersion: v1
kind: Pod
metadata:
  name: backend
  labels:  # (1)!
    app: backend
    tier: api
    environment: dev
    version: "1.4.2"
spec:
  containers:
  - name: app
    image: myapp:1.4.2
```

1. Services, controllers and policies find this Pod through these labels, so changing one changes what selects it.

---

## Querying with Selectors

Kubernetes has two selector grammars, and they aren't interchangeable everywhere: `kubectl` accepts both, but some API objects, a Service's `spec.selector` among them, only understand the simpler one.

### Equality-based

Equality selectors compare a key with one value:

✅ **Safe (Read-Only):**

``` bash title="Equality selectors"
kubectl get pods -l app=backend  # (1)!
kubectl get pods -l app!=backend  # (2)!
kubectl get pods -l app=backend,environment=dev  # (3)!
kubectl get pods -l app=backend --show-labels  # (4)!
```

1. Exact match.
2. Not equal, which includes Pods that have **no** `app` label at all.
3. A comma means AND: both must match.
4. Also print each Pod's labels.

### Set-based

Set-based selectors test a key against a set of values, or test whether the key exists at all:

✅ **Safe (Read-Only):**

``` bash title="Set-based selectors"
kubectl get pods -l 'app in (backend,frontend)'  # (1)!
kubectl get pods -l 'environment notin (prod)'  # (2)!
kubectl get pods -l tier  # (3)!
kubectl get pods -l '!tier'  # (4)!
```

1. The value is one of these.
2. The value isn't `prod`, **or the Pod has no `environment` label**. To exclude unlabeled Pods too, add `environment,` in front: `'environment,environment notin (prod)'`.
3. The label exists, with any value.
4. The label is absent.

The negative matches (`!=` and `notin`) catching unlabeled objects is the one to remember. A cleanup script that deletes `environment notin (prod)` also deletes every Pod someone forgot to label.

The four set-based forms correspond to `In`, `NotIn`, `Exists` and `DoesNotExist`, the allowed values of `Operator` in [`LabelSelector`, pkg/apis/meta/v1/types.go](https://github.com/kubernetes/apimachinery/blob/v0.36.2/pkg/apis/meta/v1/types.go#L1319-L1334) in the `apimachinery` repository (not `api`, since a selector is shared plumbing rather than a resource of its own). This is the structured selector that ReplicaSets, Deployments, Jobs and most controllers use in their `spec.selector`.

---

## The Recommended Labels

Kubernetes documents a set of shared labels under the `app.kubernetes.io/` prefix. They aren't required, but dashboards, cost reports, observability tools and many charts and operators read them, so using them means those tools group your objects correctly without extra configuration:

``` yaml title="recommended-labels.yaml" linenums="1"
metadata:
  labels:
    app.kubernetes.io/name: redis          # (1)!
    app.kubernetes.io/instance: redis-cache
    app.kubernetes.io/version: "7.2"
    app.kubernetes.io/component: cache      # (2)!
    app.kubernetes.io/part-of: storefront   # (3)!
    app.kubernetes.io/managed-by: flux
```

1. The name of the application.
2. The component's role within the larger application.
3. The larger application this belongs to, so tools can group everything in one system.

Your own organizational labels (`environment`, `team`, `tier`) need to be short, consistent and *agreed across teams*: a cost report or a cluster-wide query is only as good as the labeling.

Choose the labels a controller selects on carefully, because some can't be changed later. A Deployment's `spec.selector` is immutable: changing it means deleting and recreating the Deployment. Labels used *only* for reporting can change freely; the ones in a selector should be the small, stable core, such as `app.kubernetes.io/name` and `app.kubernetes.io/instance`.

---

## A Selector Inside a Service

The most common selector is a Service's `spec.selector`: equality-based, an AND of exact matches:

``` yaml title="service.yaml" linenums="1"
apiVersion: v1
kind: Service
metadata:
  name: backend-svc
spec:
  selector:  # (1)!
    app: backend
    tier: api
  ports:
  - port: 80
    targetPort: 8080
```

1. Matches Pods that have **both** labels. A Pod with extra labels still matches; a Pod missing either one does not.

The limit is visible in the type: [`ServiceSpec.Selector`, core/v1/types.go](https://github.com/kubernetes/api/blob/v0.36.2/core/v1/types.go#L5979-L6227) is a plain `map[string]string`, not the structured `LabelSelector` above. A Service *can't* express set-based matching, because the field has nowhere to put an operator. A ReplicaSet's or Deployment's `spec.selector` is the full `LabelSelector`, so it supports both forms.

When a Service's selector matches *no* Pods, its EndpointSlice is empty and traffic goes nowhere; Exercise 3 in [Services](services.md#practice-exercises) works through finding the mismatch.

---

## Practice Exercises

??? question "Exercise 1: Predict the match set"
    A namespace holds three Pods:

    - Pod A: `app: web, environment: prod`
    - Pod B: `app: web, environment: dev`
    - Pod C: `app: web` (no `environment` label)

    Which Pods does `kubectl get pods -l 'environment notin (prod)'` return? And `-l environment!=prod`?

    ??? tip "Solution"
        **B and C, for both.** `notin` and `!=` match objects whose value differs *and* objects that don't have the key. Pod C has no `environment` label, so it matches.

        To match only Pods that have the label and a value other than `prod`, require the key first:

        ``` bash title="Exclude unlabeled Pods"
        kubectl get pods -l 'environment,environment notin (prod)'
        # returns only Pod B
        ```

        Before any command that changes or deletes by a negative selector, run the same selector with `kubectl get` and read the list.

??? question "Exercise 2: Design labels for a three-tier app"
    A `storefront` application has three components (a web frontend, an API backend and a Redis cache), each with several replicas, on a cluster other applications share. Design a label scheme that lets you (a) select just the storefront's API Pods, (b) select *everything* belonging to `storefront`, and (c) works with tools that read the shared labels.

    ??? tip "Solution"
        Use the recommended `app.kubernetes.io/*` labels, with `part-of` shared across all three tiers and `component` distinguishing them:

        ``` yaml title="api Pods (the other tiers differ only in name/component)"
        metadata:
          labels:
            app.kubernetes.io/name: api
            app.kubernetes.io/component: backend
            app.kubernetes.io/part-of: storefront
        ```

        - **(a) Just the storefront's API Pods:** `kubectl get pods -l app.kubernetes.io/part-of=storefront,app.kubernetes.io/component=backend`. `component=backend` alone would also match every other application's backend on the cluster.
        - **(b) Everything in storefront:** `kubectl get pods -l app.kubernetes.io/part-of=storefront`; the frontend, backend and cache all carry it.
        - **(c) Shared tooling:** dashboards and observability tools that read the `app.kubernetes.io/*` labels group these Pods without extra configuration.

        The pattern: `part-of` is shared across the whole system, while `component` and `name` tell the parts apart.

---

## Quick Recap

| Concept | What to Know |
|---------|-------------|
| **Label** | Key/value metadata you select on; an annotation is metadata you don't |
| **Selector** | A query over labels; how controllers and policies find their objects |
| **Equality-based** | `app=web`, `app!=web`; a comma means AND |
| **Set-based** | `in`, `notin`, exists, doesn't exist; Services can't use it |
| **Negative matches** | `!=` and `notin` also match objects without the key |
| **Recommended labels** | `app.kubernetes.io/*`; tools group objects by them |
| **Selector labels** | Few and stable: a Deployment's selector can't be changed |

## What's Next?

That completes the core primitives: Pods, Services, configuration, namespaces, and the labels that connect them. The workloads come next, starting with Deployments, which use the selectors from this article to find the Pods they manage.

**Next:** [Deployments](deployments.md): how a Deployment rolls out a new version, scales, and rolls back, all from one declarative manifest.

---

## Further Reading

### Official Documentation

- [Labels and Selectors](https://kubernetes.io/docs/concepts/overview/working-with-objects/labels/) - The full selector grammar
- [Recommended Labels](https://kubernetes.io/docs/concepts/overview/working-with-objects/common-labels/) - The `app.kubernetes.io/*` set
- [Annotations](https://kubernetes.io/docs/concepts/overview/working-with-objects/annotations/) - The non-selectable counterpart

### Related Articles

- [Services: Stable Networking for Pods](services.md) - Selectors in their most common form
- [Pods: What Actually Runs Your Application](pods.md) - Where labels are stamped
- [Namespaces](namespaces.md) - Namespace labels drive policy targeting

