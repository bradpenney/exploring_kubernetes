---
date: "2026-02-15 14:43"
title: Your First Helm Deployment - Deploying Kubernetes Charts
description: Install your first Helm chart from your team's CI pipeline or a third-party OCI registry, with a committed values file, then upgrade, roll back and remove it.
---
# Your First Helm Deployment

!!! tip "Part of Day One: Getting Started"
    This is the third article in the Helm Path for [Day One: Getting Started](../overview.md). Make sure you've completed [Getting Helm Access](access.md) first.

Helm doesn't deploy files one at a time; it installs a chart as a **release**. A release is one named installation of a chart in one namespace, with its own settings and its own history. The same chart can be installed several times side by side, as `web-a` and `web-b` for example, and each is upgraded, rolled back and removed separately. This article installs a release, changes it, undoes the change, and removes it.

Charts reach you from two places: your own team's build pipeline, or a third party that publishes one. The steps before `helm install` differ between the two; everything after it is the same.

!!! info "What You'll Learn"
    By the end of this article, you'll be able to:

    - **Install a chart** from your team's pipeline or from a third-party OCI registry, pinned to an exact version
    - **Configure it** with a small, committed values file that holds only what you change
    - **Confirm it's running** with `helm` and `kubectl`, and wait for readiness at install time
    - **Upgrade and roll back** a release, and keep your values file in step with what's running
    - **Remove the release** and know what goes with it

---

<figure markdown>
![A route map. You need to deploy something, and the route forks by where the chart comes from. For your own app, the chart comes from your CI pipeline as a directory or .tgz file, and you set your values such as the image tag and replica count. For a third-party tool, the chart comes from the vendor's repository; you export its default values with helm show values and edit them. Both routes rejoin at helm install with your values file, then verify with helm list and kubectl get all, ending at a running release.](../../images/helm_first_deploy/two_sources.svg){ width="900" }
<figcaption>Where the chart comes from changes the first two steps. From <code>helm install</code> on, both paths are identical.</figcaption>
</figure>

## Which Scenario Are You In?

Pick the tab that matches where your chart comes from. Both install into your current namespace, so check that first.

!!! warning "Check Your Namespace First"
    `helm install` deploys into your **current namespace** unless you pass `-n`. Before running any install command, confirm you're in the right place:

    ```bash title="Check current namespace"
    kubectl config view --minify | grep namespace
    #     namespace: dev-yourteam
    ```

    If nothing prints, you're in the namespace called `default`. For a refresher, see [Verifying Your Connection](access.md#verifying-your-connection).

=== ":material-rocket-launch: Scenario 1: The CI/CD Chart"

    **Your situation:** your team's CI/CD (continuous integration and delivery) pipeline, in Jenkins, GitLab or GitHub Actions, builds your application's container image and packages a Helm chart for it. You need to deploy that application to a development namespace.

    **What you have:** a chart directory containing `Chart.yaml`, `values.yaml` and a `templates/` folder (or the same thing packaged as a `.tgz` file), and usually a values file per environment beside it.

    ### Examine values.yaml

    A chart's templates turn settings into Kubernetes YAML; its `values.yaml` holds the default for every setting. To deploy, you change **values**, never templates. Keep the chart's defaults as they are, and put what differs in development in its own file, committed to version control next to the chart:

    ```yaml title="values-dev.yaml" linenums="1"
    replicaCount: 1  # (1)!

    image:
      repository: registry.example.com/my-team/my-app  # (2)!
      tag: "1.0.1"  # (3)!

    resources:
      requests:
        cpu: 50m  # (4)!
        memory: 64Mi
      limits:
        memory: 128Mi
    ```

    1. How many copies of the application to run
    2. Where the pipeline pushed the image
    3. The exact version the pipeline built; never `latest`, so every install of this file runs the same code
    4. What the container reserves on a node. [Resource Requests and Limits](../../essentials/resource_requests_limits.md) explains how to choose these numbers

    Which keys exist (`replicaCount`, `image.tag`, `resources`) depends on the chart: they're whatever its templates read. The chart's own `values.yaml` lists them all.

    !!! warning "Edit the File, Then Commit"
        Commit `values-dev.yaml` before running `helm install`. Every deployment should be reproducible from your repository, by a teammate or a pipeline, with no settings that live only on your machine.

    ### Install the Release

    From the directory that contains the chart:

    ⚠️ **Caution (Modifies Resources):**

    ```bash title="Install from a local chart directory"
    # Usage: helm install <release-name> <chart> -f <values-file>
    helm install my-app ./my-chart -f values-dev.yaml --wait --timeout 5m
    # NAME: my-app
    # LAST DEPLOYED: Mon Feb 10 10:00:00 2026
    # NAMESPACE: dev-yourteam
    # STATUS: deployed
    # REVISION: 1
    # DESCRIPTION: Install complete
    ```

    `--wait` makes Helm wait until the new resources are ready (Pods running and passing their readiness checks) before reporting success, up to the `--timeout`. Without it, `STATUS: deployed` only means the cluster accepted the YAML.

=== ":material-store: Scenario 2: The Vendor Chart"

    **Your situation:** you need to run software someone else packages: a web application, a cache such as Redis, a monitoring tool such as Prometheus. The project or vendor publishes a chart for it.

    **What you have:** a chart address from the project's installation instructions. This article uses `podinfo`, a small demonstration web application whose chart is published at `oci://ghcr.io/stefanprodan/charts/podinfo` (an OCI registry address, as covered in [Getting Helm Access](access.md#adding-chart-repositories)).

    ### Find the Available Settings

    Every chart has different settings. Export the chart's defaults to a file so you can read them, pinning the chart version you mean to install:

    ✅ **Safe (Read-Only):**

    ```bash title="Export the chart's default values"
    helm show values oci://ghcr.io/stefanprodan/charts/podinfo --version 7.0.0 > podinfo-defaults.yaml
    # Pulled: ghcr.io/stefanprodan/charts/podinfo:7.0.0
    # Digest: sha256:775196d6177d75492492af6146b3c34c6d34de730f26365391047ee29294a6bd
    ```

    `podinfo-defaults.yaml` is over 400 lines, most of them comments describing each setting. It's reference material: you don't install from it.

    `--version` matters. Without it, Helm installs whichever chart version is newest at that moment, so the same command can install different software next week.

    ### Customize, Commit, and Deploy

    Write a new file containing only the settings you're changing, copied from the defaults with your values in place, and commit it to version control. A short file makes it obvious, in every later review, what you changed from the chart's defaults:

    ```yaml title="my-web-values.yaml" linenums="1"
    replicaCount: 2  # (1)!

    ui:
      message: "Deployed with Helm"  # (2)!
    ```

    1. The chart's default is 1
    2. Text the `podinfo` web page displays; it makes each change easy to see

    !!! warning "Never Use --set"
        `helm install --set key=value` puts configuration on the command line, so it exists nowhere but your shell history. If the release has to be rebuilt, upgraded by a teammate, or audited, there's no record of it. Put every setting in a committed values file.

    ⚠️ **Caution (Modifies Resources):**

    ```bash title="Install with your committed values file"
    helm install my-web oci://ghcr.io/stefanprodan/charts/podinfo \
      --version 7.0.0 -f my-web-values.yaml --wait --timeout 5m
    # NAME: my-web
    # LAST DEPLOYED: Mon Feb 10 10:05:00 2026
    # NAMESPACE: dev-yourteam
    # STATUS: deployed
    # REVISION: 1
    # DESCRIPTION: Install complete
    # NOTES:
    # 1. Get the application URL by running these commands:
    #   echo "Visit http://127.0.0.1:8080 to use your application"
    #   kubectl -n dev-yourteam port-forward deploy/my-web-podinfo 8080:9898
    ```

    The chart version, the values, and the install command are all written down, so anyone can repeat this install exactly.

    The `NOTES` come from the chart's author. Run the `port-forward` line they suggest and open `http://127.0.0.1:8080`: the page shows "Deployed with Helm". Press `Ctrl+C` to stop forwarding.

---

## Verifying the Deployment

Check the release from both sides: Helm's record of what it installed, and Kubernetes' view of what's running.

### Check Helm Status

`helm list` shows each release's revision and status:

✅ **Safe (Read-Only):**

```bash title="Check Helm releases"
helm list
# NAME    NAMESPACE      REVISION  UPDATED                                  STATUS    CHART          APP VERSION
# my-web  dev-yourteam   1         2026-02-10 10:05:00.123456 -0400 AST     deployed  podinfo-7.0.0  7.0.0
```

`deployed` means the last operation on the release succeeded. With `--wait`, that includes the resources becoming ready; without it, it only means Kubernetes accepted them.

### Use kubectl to Investigate

The chart created ordinary Kubernetes objects, and `kubectl` shows them the same way it shows anything else. [Essential kubectl Commands](../kubectl/commands.md) covers the commands in depth.

✅ **Safe (Read-Only):**

```bash title="See the resources the chart created"
kubectl get all
# NAME                                  READY   STATUS    RESTARTS   AGE
# pod/my-web-podinfo-6d9f7c8b5d-4kq2x   1/1     Running   0          2m
# pod/my-web-podinfo-6d9f7c8b5d-r8wzn   1/1     Running   0          2m
#
# NAME                     TYPE        CLUSTER-IP     EXTERNAL-IP   PORT(S)             AGE
# service/my-web-podinfo   ClusterIP   10.96.41.207   <none>        9898/TCP,9999/TCP   2m
#
# NAME                             READY   UP-TO-DATE   AVAILABLE   AGE
# deployment.apps/my-web-podinfo   2/2     2            2           2m
#
# NAME                                        DESIRED   CURRENT   READY   AGE
# replicaset.apps/my-web-podinfo-6d9f7c8b5d   2         2         2       2m
```

The names start with the release name, `my-web`, which is how most charts keep two releases of the same chart from colliding. `kubectl get all` doesn't actually list every kind of object (ConfigMaps, Secrets and Ingresses are left out), so `helm get manifest my-web`, covered in [Essential Helm Commands](commands.md), is the complete list of what the release created.

---

## Updating and Rolling Back

Every change to a release goes through the same loop: edit the values file, commit it, then upgrade.

### Upgrading

Change `replicaCount` to `3` in `my-web-values.yaml`, commit it, then run the same command as the install, with `upgrade` in place of `install`:

⚠️ **Caution (Modifies Resources):**

```bash title="Upgrade a release"
# Scenario 1: your team's chart
helm upgrade my-app ./my-chart -f values-dev.yaml --wait --timeout 5m

# Scenario 2: the third-party chart
helm upgrade my-web oci://ghcr.io/stefanprodan/charts/podinfo \
  --version 7.0.0 -f my-web-values.yaml --wait --timeout 5m
# Release "my-web" has been upgraded. Happy Helming!
# NAME: my-web
# ...
# STATUS: deployed
# REVISION: 2
# DESCRIPTION: Upgrade complete
```

Pass the full values file every time. Helm builds each upgrade from the chart's defaults plus the values you supply *on that command*; what you passed last time isn't merged in. (Only an upgrade with no values at all reuses the previous ones.) An upgrade with a file containing only `replicaCount: 3` would quietly drop your `ui.message`.

### Rolling Back

If an upgrade breaks something, Helm can return the release to any earlier revision. Start with the history to find the revision you want:

✅ **Safe (Read-Only):**

```bash title="View release history"
helm history my-web
# REVISION  UPDATED                   STATUS      CHART          APP VERSION  DESCRIPTION
# 1         Mon Feb 10 10:05:00 2026  superseded  podinfo-7.0.0  7.0.0        Install complete
# 2         Mon Feb 10 11:00:00 2026  deployed    podinfo-7.0.0  7.0.0        Upgrade complete
```

Then roll back to it:

⚠️ **Caution (Modifies Resources):**

```bash title="Roll back to revision 1"
helm rollback my-web 1 --wait --timeout 5m
# Rollback was a success! Happy Helming!
```

A rollback doesn't erase revision 2. It creates revision 3, a copy of revision 1, and Kubernetes applies the difference like any other change: here it scales back to two Pods; a change to the Pods themselves, such as a new image, would roll out as a rolling update. Your values file still says `replicaCount: 3`, though: change it back and commit it before the next upgrade, or that upgrade will reapply the change you just undid.

---

## Cleaning Up

`helm uninstall` removes a release and the resources it created, in one command.

🚨 **DANGER (Destructive):**

```bash title="Uninstall a release"
helm uninstall my-web
# release "my-web" uninstalled
```

There's no undo. The release's history goes too, so `helm rollback` can't bring it back; reinstalling from your committed values file can. A chart can also mark individual resources to survive an uninstall ([the `keep` resource policy](https://helm.sh/docs/howto/charts_tips_and_tricks/#tell-helm-not-to-uninstall-a-resource)), so check with `kubectl get all` afterwards if a chart may have done that.

---

## Common Pitfalls

Four problems account for most first-week Helm surprises.

??? warning "Release Already Exists"
    Running `helm install` with a release name that's already in use in the namespace fails:

    ```text
    Error: INSTALLATION FAILED: cannot reuse a name that is still in use
    ```

    **Fix:** to change the existing release, use `helm upgrade`. To start again, `helm uninstall` it first.

??? warning "Deployed But Pods Aren't Running"
    `helm list` shows `deployed`, but the application isn't responding. Without `--wait`, Helm reports success as soon as Kubernetes accepts the YAML, before any Pod has started.

    **Fix:** install and upgrade with `--wait --timeout 5m`, so a failure to become ready fails the command. For a release that's already in this state, check `kubectl get pods`; for a Pod in `CrashLoopBackOff` or `Error`, `kubectl logs <pod-name>` usually says why.

??? warning "Values Change Not Taking Effect"
    You edited the values file and ran `helm upgrade`, but nothing changed. The usual causes:

    - The upgrade command didn't include `-f` with your file
    - The key is misspelt. A chart only reads the keys its templates use, and anything else is ignored. Some charts ship a schema that rejects unknown keys: `podinfo`'s rejects `ui.mesage`, but not a misspelt top-level key such as `replicaCont`
    - The setting is right but belongs to something that only changes on restart, such as a ConfigMap the application reads at startup

    **Fix:** `helm get values my-web` shows the values Helm actually applied. Compare it with your file.

??? warning "Release Not in helm list"
    `helm list` shows nothing, but you know the release exists. `helm list` only shows releases in your **current namespace**.

    **Fix:** `helm list -n <namespace>` checks another namespace; `helm list -A` checks every namespace your account can see.

---

## Practice Exercise

The exercise repeats the whole lifecycle with a fresh release, so it doesn't disturb `my-web`.

??? question "Exercise: Deploy and Scale a Web App"

    1. Write `practice-values.yaml` that sets `replicaCount` to `3` and `ui.message` to `"Practice"`, using the `podinfo` chart's keys.
    2. Install a release named `practice-web` from `oci://ghcr.io/stefanprodan/charts/podinfo`, version `7.0.0`, with your values file, waiting for readiness.
    3. Confirm three Pods are running.
    4. Uninstall the release.

    ??? tip "Solution"
        ```yaml title="practice-values.yaml"
        replicaCount: 3
        ui:
          message: "Practice"
        ```

        ```bash title="Install, check, and remove"
        helm install practice-web oci://ghcr.io/stefanprodan/charts/podinfo \
          --version 7.0.0 -f practice-values.yaml --wait --timeout 5m

        kubectl get pods
        # NAME                                       READY   STATUS    RESTARTS   AGE
        # practice-web-podinfo-5b7c9d8f6c-2xkqn      1/1     Running   0          20s
        # practice-web-podinfo-5b7c9d8f6c-8mz4p      1/1     Running   0          20s
        # practice-web-podinfo-5b7c9d8f6c-kx9qw      1/1     Running   0          20s

        helm uninstall practice-web
        # release "practice-web" uninstalled
        ```

        Because the install waited, the three Pods were already ready when `helm install` returned.

---

## Quick Recap

| Action | Command | Why It Matters |
|--------|---------|----------------|
| **Deploy** | `helm install <name> <chart> --version <v> -f <file> --wait` | Creates a release from a pinned chart, and waits until it's ready |
| **Customize** | Edit and commit your values file | Declarative, reproducible configuration |
| **Verify** | `helm list`, then `kubectl get pods` | Helm's record, then what's actually running |
| **Update** | `helm upgrade <name> <chart> --version <v> -f <file> --wait` | Applies changes; always pass the full file |
| **Rollback** | `helm rollback <name> <revision>` | Returns to an earlier revision as a new one |
| **Delete** | `helm uninstall <name>` | Removes the release, its resources and its history |

## What's Next?

The release is installed, changed, rolled back and removed. The next article covers the rest of the commands for looking after releases day to day.

**Next:** **[Essential Helm Commands](commands.md)** - Inspect a release's values, history and generated YAML, preview an upgrade before running it, and decide when a problem is a job for `kubectl` instead.

**Also worth exploring:** [Essential kubectl Commands](../kubectl/commands.md). Helm creates the same Kubernetes resources as any other method, and you'll use `kubectl` to debug them whichever way they were deployed.

---

## Further Reading

### Official Documentation

- [helm install Reference](https://helm.sh/docs/helm/helm_install/) - Full options for the `helm install` command and chart sources
- [helm upgrade Reference](https://helm.sh/docs/helm/helm_upgrade/) - Complete options for upgrading and customizing releases
- [Using Helm](https://helm.sh/docs/intro/using_helm/) - Core `helm` workflows: searching, installing, and managing releases

### Deep Dives

- [Helm Chart Structure](https://helm.sh/docs/topics/charts/) - The directory layout and files in a chart, including the values schema
- [Values Best Practices](https://helm.sh/docs/chart_best_practices/values/) - How chart authors are expected to structure and document values
- [podinfo](https://github.com/stefanprodan/podinfo) - The example application and chart used in this article

### Related Articles

- [Getting Helm Access](access.md) - Prerequisites for this article: install, connect, and find charts
