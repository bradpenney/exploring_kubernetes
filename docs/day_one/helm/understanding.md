---
date: "2026-02-15 14:43"
title: "Understanding Helm Releases: Charts, Values, and Resources"
description: "How Helm turns a values file into running Kubernetes objects, where it keeps each release's history, and which layer to check when a release breaks."
---
# Understanding What Helm Created

!!! tip "Part of Day One: Getting Started"
    This is the final article in the Helm path of [Day One: Getting Started](../overview.md). Complete [Your First Helm Deployment](first_deploy.md) and [Essential Helm Commands](commands.md) before reading this.

`helm install` takes a chart and a values file and produces a Deployment, a Service and whatever else the chart defines. Between the command and the running Pods there are several distinct steps, and each one fails in its own way: a values file the chart refuses, a template that can't render, YAML the cluster rejects, or Pods that start and then crash. Troubleshooting Helm is mostly a matter of knowing which step an error came from, so this article goes through them in order.

The examples continue with the `my-web` release of the `podinfo` chart from [Your First Helm Deployment](first_deploy.md).

!!! info "What You'll Learn"
    By the end of this article, you'll understand:

    - **What Helm does, step by step**, from values file to objects in the cluster, and where its job ends
    - **What a release creates**: ordinary Kubernetes objects, and the hierarchy among them
    - **How Helm keeps each release's history**, in Secrets in your namespace, and what that means for access
    - **How to tell which layer an error came from**, and the command that inspects each layer

---

<figure markdown>
![A chart template has blanks such as replicas: {{ .Values.replicaCount }} and image: {{ .Values.image.tag }}. Your values.yaml sets replicaCount: 2 and image tag 1.21. Helm renders the two together on your machine into plain Kubernetes YAML, replicas: 2 and the 1.21 image, and that plain YAML is what reaches the cluster, which runs 2 Pods.](../../images/helm_understanding/render.svg){ width="900" }
<figcaption>Helm is a YAML generator. By the time anything reaches the cluster, the blanks are filled and it is ordinary Kubernetes YAML.</figcaption>
</figure>

---

## Helm Is a YAML Generator

Helm doesn't run inside the cluster. It does its work on your machine (or in a pipeline), sends the result to the Kubernetes API, and records what it sent.

**`helm install` and `helm upgrade`, in order:**

1. **Merge** your values over the chart's defaults
2. **Check** the result against the chart's schema, if the chart ships one (`values.schema.json`); a value the schema forbids stops everything here
3. **Render** the chart's templates with those values, producing plain Kubernetes YAML
4. **Send** that YAML to the Kubernetes API, which validates it and stores the objects
5. **Record** the release, a snapshot of what was sent, as a new revision
6. **Wait**, only if you passed `--wait`, until the new objects report ready, then exit

**After that, Kubernetes does the rest.** The Deployment's controller creates Pods, the kubelet starts them, and a crashed container is restarted, exactly as for YAML you applied with `kubectl`. Helm isn't watching: it runs again only when someone runs `helm` again.

**Why this matters for troubleshooting:** steps 1 to 3 happen before the cluster sees anything, so errors there are Helm errors, and `kubectl` can't show them. Everything from step 4 on is Kubernetes, and `kubectl` is how you investigate it.

---

## Seeing the Raw YAML

The output of step 3 is the bridge between the two tools. `helm get manifest my-web` prints it, as [Essential Helm Commands](commands.md#view-generated-yaml) showed: a `Service` and a `Deployment`, each marked with the template it came from.

Nothing in it is specific to Helm. The `kind: Deployment` is the same object you would write by hand and apply with `kubectl apply`. As it sends each object, Helm adds one label and two annotations recording which release owns it (`app.kubernetes.io/managed-by: Helm`, `meta.helm.sh/release-name: my-web`, `meta.helm.sh/release-namespace`); they show on the live object with `kubectl get deployment my-web-podinfo -o yaml`, and that's the only difference.

!!! info "The bridge between paths"
    The kubectl path and the Helm path through Day One end in the same place: Deployments, ReplicaSets, Pods and Services, managed by Kubernetes. The kubectl path writes that YAML directly; the Helm path generates it from a chart. From Essentials on, this site works with the YAML directly, and it's the same YAML `helm get manifest` prints.

---

## How Resources Connect: The Hierarchy

The objects a release creates relate to each other exactly as they would without Helm. A **Deployment** creates a **ReplicaSet**, which creates the **Pods**; a **Service** sends traffic to those Pods by matching their labels. [Understanding What Happened](../kubectl/understanding.md) on the kubectl path covers each of these objects and how they behave.

<figure markdown>
![A dashed boundary marks the Helm release my-app. Inside it, the same objects you would write by hand: a Deployment that creates a ReplicaSet, which creates two Pods, and a Service that routes to them. Beside it, the release's history: one Secret per revision, named sh.helm.release.v1.my-app.v1, v2 and v3. helm upgrade, rollback and uninstall all read these Secrets, so never edit or delete them.](../../images/helm_understanding/release.svg){ width="900" }
<figcaption>Inside the release are the same objects you would write by hand. The release itself is only Helm's record of them.</figcaption>
</figure>

**What Helm adds on top of the objects:**

- **Consistent names and labels.** A well-written chart generates the Service's selector and the Pods' labels from one shared template, so they can't drift apart the way two hand-edited files can. `podinfo` names everything after the release (`my-web-podinfo`), which is what lets two releases of one chart share a namespace.
- **Hooks.** A chart can mark some resources, usually Jobs, to run at a set point: before an upgrade (a schema migration, for example), or after an install.
- **One unit.** Every object belongs to one release name, so `helm upgrade`, `helm rollback` and `helm uninstall` act on all of them together.

---

## How Helm Tracks Your Releases

Helm doesn't run in the cluster, so its memory has to live somewhere it can read back: by default, in **Secrets** in the release's namespace. Each revision gets its own Secret, holding a compressed snapshot of the release: the chart, the values you supplied, and the rendered YAML.

```bash title="See Helm's release Secrets"
kubectl get secrets -l owner=helm
# NAME                           TYPE                 DATA   AGE
# sh.helm.release.v1.my-web.v1   helm.sh/release.v1   1      1h
# sh.helm.release.v1.my-web.v2   helm.sh/release.v1   1      30m
```

The name says what each one is: release `my-web`, revision `v1` or `v2`. Labels on each Secret (`name`, `status`, `version`) let Helm find them. Helm keeps the last 10 revisions by default; the `--history-max` option on `helm upgrade` changes that.

Two consequences follow from where this record lives:

- **Helm needs Secret permissions.** Even `helm list` reads Secrets, which is why a namespace where your role can't read Secrets gives a "forbidden" error from Helm while `kubectl get pods` works fine.
- **Anyone who can read Secrets in the namespace can read every value passed to Helm**, passwords included, from these snapshots. Treat Secret access in a namespace with Helm releases as access to their full configuration.

!!! danger "Never touch these Secrets"
    Don't edit or delete the `sh.helm.release.v1.*` Secrets with `kubectl`. Without them Helm has no record of the release: `helm upgrade`, `helm rollback` and `helm uninstall` stop working for it, and its Kubernetes objects have to be found and removed by hand.

---

## Troubleshooting Through the Layers

A broken release can be broken at any of four layers, and each layer has its own command. Start from the symptom, which is usually at the bottom, and work upwards.

<figure markdown>
![Four stacked layers, with the command that checks each. Template logic: what does the chart expect? helm show values. Applied values: what configuration was used? helm get values. Rendered YAML: what did Helm actually apply? helm get manifest. Running resources: are the Pods running? kubectl get pods and describe pod. An arrow says to trace upwards from the bottom. A dashed line between applied values and rendered YAML marks where a values-schema or template error stops: nothing renders, so nothing reaches the cluster.](../../images/helm_understanding/layers.svg){ width="900" }
<figcaption>Each layer has its own command. A schema or template error never gets as far as the cluster, so <code>kubectl</code> will not show it.</figcaption>
</figure>

### Common Troubleshooting Scenarios

Each scenario below starts from what you'd actually see, and names the layer it comes from.

<div class="grid cards" markdown>

-   :material-alert-circle: **Scenario 1: Values Rejected or Template Fails**

    ---

    **The errors:** a chart with a values schema rejects a bad value by name:

    ```text
    Error: INSTALLATION FAILED: values don't meet the specifications of the schema(s) in the following chart(s):
    podinfo:
    - at '/service/type': value must be one of 'ClusterIP', 'NodePort', 'LoadBalancer'
    ```

    A chart without a schema can fail inside a template instead. Here a values file left out the whole `image:` section that the template reads:

    ```text
    Error: INSTALLATION FAILED: my-chart/templates/deployment.yaml:41:28
      executing "my-chart/templates/deployment.yaml" at <.Values.image.repository>:
        nil pointer evaluating interface {}.repository
    ```

    **The layer:** values or template. Both happen **before Kubernetes sees anything**, so nothing changed in the cluster.

    **How to fix:** the error names the value (`/service/type`) or the template line (`deployment.yaml:41`) and the value it was reading (`.Values.image.repository`). Compare your file with the chart's own defaults: `helm show values <chart>`.

-   :material-alert-circle: **Scenario 2: Helm Says "deployed" But App Isn't Working**

    ---

    **The symptom:** `helm list` shows `deployed`, but `kubectl get pods` shows `CrashLoopBackOff`.

    **What happened:** the install ran without `--wait`, so Helm reported success as soon as the API accepted the YAML. (With `--wait`, the same release would have ended `failed` after the timeout, which is the better outcome: the problem is reported where you ran the command.)

    **The layer:** running resources. Start at the bottom:

    ```bash title="Debug a Pod that won't stay up"
    # 1. The Pod's events and container state
    kubectl describe pod <pod-name>

    # 2. The application's own output, from the crashed attempt
    kubectl logs <pod-name> --previous

    # 3. If the cause looks like configuration, what Helm sent
    helm get manifest my-web

    # 4. And the values it was rendered from
    helm get values my-web
    ```

-   :material-alert-circle: **Scenario 3: Service Returns 503 Errors**

    ---

    **The symptom:** the Pods are running, but requests through the Service fail. Through an Ingress or gateway this usually shows as a 503 (Service Unavailable); from inside the cluster, as a refused or timed-out connection.

    **What happened:** the Service has no ready Pods to send traffic to. Either the Pods aren't passing their readiness probe, or the Service's selector doesn't match their labels.

    **The layer:** running resources first, then rendered YAML:

    ```bash title="Find out why a Service has nowhere to send traffic"
    # 1. Which Pods the Service currently sends traffic to
    kubectl get endpointslices -l kubernetes.io/service-name=my-web-podinfo

    # 2. Are the Pods ready? (READY 0/1 means a failing readiness probe)
    kubectl get pods --show-labels

    # 3. If they're ready, compare the selector with those labels
    helm get manifest my-web | grep -A 30 "kind: Service" | grep -A 1 "selector:"
    ```

    An empty `ENDPOINTS` column with `0/1` Pods points at the probe; check `kubectl describe pod` for the probe failure. Ready Pods with no endpoints point at the selector.

</div>

### The Troubleshooting Stack

The same four layers as a table, in the order you check them:

| Layer | What to Check | Command |
|---|---|---|
| **Running resources** | Are the Pods running and ready? | `kubectl get pods` / `kubectl describe pod` |
| **Rendered YAML** | What did Helm actually apply? | `helm get manifest <release>` |
| **Applied values** | What configuration was used? | `helm get values <release>` |
| **Template logic** | What does the chart expect? | `helm show values <chart>` |

### What You Need to Succeed with Helm

The skills the layers call for, from most used to least:

1. **`kubectl`** - most problems surface in running resources, and Helm has no commands for those
2. **Reading rendered YAML** - `helm get manifest` shows what really reached the cluster
3. **Checking applied values** - `helm get values` before assuming the chart is wrong
4. **Reading templates** - enough Go template syntax (`{{ .Values.foo }}`) to follow an error message to its source; writing templates isn't needed at this stage

!!! tip "Day One Reality Check"
    Learning Kubernetes and Helm at the same time means learning two systems, and every error starts with the question "is this a Kubernetes problem or a Helm problem?" The layer an error comes from answers it, and the second exercise below practices exactly that.

---

## You've Completed Day One

Day One covered the path from an empty namespace to a running, managed application: what Kubernetes is for, connecting with your own credentials, installing a chart with a committed values file, the commands for inspecting, upgrading and rolling back a release, and, here, how Helm produces Kubernetes objects and how to find which layer a problem is in.

That's enough to install and look after a chart-based application in a development namespace, and to describe a problem to a platform team in terms they'll recognize. The Essentials tier goes beneath the chart to the objects themselves, and the most useful places to start depend on what charts you're running:

- [Pods](../../essentials/pods.md), for what a Pod is and how it fails
- [Health Checks and Probes](../../essentials/probes.md), for the readiness checks that `--wait` and every rolling update depend on
- [ConfigMaps and Secrets](../../essentials/config_and_secrets.md), for the configuration objects most charts create

## Practice Exercises

Both exercises use the `my-web` release and `podinfo` chart.

??? question "Exercise 1: Trace Your Release"
    Using the troubleshooting stack, and without opening your values file, answer:

    1. What readiness probe does the Deployment use?
    2. Which labels does the Service select Pods by?
    3. Does the rendered YAML match what `helm get values` reports?

    ??? tip "Solution"
        ```bash title="Inspect the rendered manifest"
        # 1. The readiness probe, from the rendered Deployment
        helm get manifest my-web | grep -A 8 "readinessProbe"

        # 2. The Service's selector
        helm get manifest my-web | grep -A 30 "kind: Service" | grep -A 1 "selector:"
        #   selector:
        #     app.kubernetes.io/name: my-web-podinfo

        # 3. Your values, then the full set the templates used
        helm get values my-web
        helm get values my-web --all
        ```

        If the manifest reflects your values (two or three replicas, your `ui.message` in the container's environment as `PODINFO_UI_MESSAGE`), rendering did what you expected. If it doesn't, the problem is in your values or in the chart's templates.

??? question "Exercise 2: Simulate and Trace a Misconfiguration"
    Preview three broken upgrades of `my-web` with `--dry-run=server`, which changes nothing, and work out which layer stops each one:

    1. `service.type: InvalidType`
    2. `resources.requests.memory: lots`
    3. `image.tag: "0.0.0-missing"` (a tag that doesn't exist)

    Add each to a copy of your values file, one at a time.

    ??? tip "Solution"
        ```bash title="Preview a broken upgrade"
        helm upgrade my-web oci://ghcr.io/stefanprodan/charts/podinfo \
          --version 7.0.0 -f broken-values.yaml --dry-run=server --hide-secret
        ```

        1. **`InvalidType` stops at the values layer.** `podinfo`'s schema only allows `ClusterIP`, `NodePort` or `LoadBalancer`, so Helm refuses before rendering anything. On a chart without a schema, the same value would render fine and be rejected by the Kubernetes API instead.
        2. **`lots` gets through Helm and stops at the API.** The schema doesn't check resource quantities and the template copies the string straight in, so Helm renders it and sends it. The API server rejects it, with an error that includes `quantities must match the regular expression`.
        3. **A missing tag passes every check before the cluster.** It's a valid string, and Kubernetes accepts a Deployment for any image name without checking that it exists. The dry run succeeds. Run for real, the new Pods would sit in `ImagePullBackOff`, and only `kubectl describe pod` would say why.

        The third case is the reason to deploy with `--wait`: it's the only one of the three that a dry run can't catch, and `--wait` turns it into a failed upgrade instead of a silent one.

---

## Quick Recap

| Concept | What to Know |
|---------|-------------|
| **Helm is a YAML generator** | It checks values, renders templates on your machine, sends the YAML to the API, and records what it sent |
| **Standard Kubernetes resources** | A release creates the same Deployments and Services `kubectl apply` would |
| **Release tracking** | One Secret per revision in the namespace; never edit them, and treat read access to them as access to every value |
| **Troubleshooting order** | Running resources → Rendered YAML → Applied values → Template logic |
| **`kubectl` for debugging** | Once the YAML reaches the cluster, investigation is a `kubectl` job |

## What's Next?

The Helm path ends here. Essentials goes beneath the chart, one object at a time, starting with what every chart ultimately runs:

**[Essentials: Core Primitives](../../essentials/overview.md)** - Pods, Services, ConfigMaps and Secrets, Namespaces and Labels, worked with directly as YAML. Start with **[Pods](../../essentials/pods.md)**.

---

## Further Reading

### Official Documentation

- [Introduction to Helm](https://helm.sh/docs/intro/introduction/) - What Helm is made of: the client, the library, and charts
- [Chart Template Guide](https://helm.sh/docs/chart_template_guide/) - Go templating in Helm charts
- [Helm Provenance and Integrity](https://helm.sh/docs/topics/provenance/) - Verifying that a chart is what its author published

### Deep Dives

- [Helm Chart Best Practices](https://helm.sh/docs/chart_best_practices/) - Writing and using charts effectively
- [Debugging Templates](https://helm.sh/docs/chart_template_guide/debugging/) - The official guide to finding template errors
- [Storage backends](https://helm.sh/docs/topics/advanced/#storage-backends) - The release Secrets in detail, and the ConfigMap and SQL alternatives

### Related Articles

- [Essential Helm Commands](commands.md) - The commands that inspect each layer
- [Your First Helm Deployment](first_deploy.md) - The hands-on deployment workflow
- [Understanding What Happened](../kubectl/understanding.md) - The Deployment, ReplicaSet, Pod and Service hierarchy in depth
- [Reading and Modifying YAML in Python](https://python.bradpenney.io/essentials/yaml/) - YAML syntax, if the values format is unfamiliar
