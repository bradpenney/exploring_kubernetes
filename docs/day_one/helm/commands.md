---
date: "2026-02-15 14:43"
title: "Essential Helm Commands: Managing Releases"
description: "The everyday Helm commands for inspecting, upgrading, previewing and rolling back releases, and how to tell a Helm problem from a job for kubectl."
---
# Essential Helm Commands

!!! tip "Part of Day One: Getting Started"
    This is the fourth article in the Helm path of [Day One: Getting Started](../overview.md). If you haven't deployed anything yet, complete [Your First Helm Deployment](first_deploy.md) first.

Most of the work with a release happens after it's installed: a new image to roll out, a bad upgrade to undo, a question about what configuration is actually running in a shared environment. Each of those has a `helm` command, and about a dozen cover all of them. Half of the dozen only read, and are safe to run any time.

The examples use the `my-web` release of the `podinfo` chart from [Your First Helm Deployment](first_deploy.md), with its committed values file `my-web-values.yaml`.

!!! info "What You'll Learn"
    By the end of this article, you'll know:

    - The read-only commands for **inspecting** a release, and which of them can print credentials
    - The commands that **change** a release: upgrade, rollback and uninstall
    - How to **preview** an upgrade against the cluster before running it
    - How to see **what Helm generated** and how it changed between revisions
    - **When to use Helm and when to switch to `kubectl`**

---

<figure markdown>
![A decision fan with four branches. To see what's running, use the read-only helm list, helm status and helm get values. To change a release, use helm upgrade, helm rollback or helm uninstall, which change the cluster. To find what Helm did, use the read-only helm history and helm get manifest. To debug the application itself, go back to kubectl: logs, describe and port-forward.](../../images/helm_commands/which_command.svg){ width="900" }
<figcaption>Start from the goal. Two of the four groups never change anything, and app problems are a <code>kubectl</code> job.</figcaption>
</figure>

---

## The Daily Toolbox (Read-Only)

These three commands only read. They change nothing in the cluster and can be run any time.

<div class="grid cards" markdown>

-   :material-format-list-bulleted: **helm list**

    ---

    **Why it matters:** it's the inventory of what's installed in your namespace: each release's name, revision, status, chart version and application version.

    ```bash title="List releases in your current namespace"
    helm list
    # NAME    NAMESPACE      REVISION  UPDATED                                  STATUS    CHART          APP VERSION
    # my-web  dev-yourteam   2         2026-02-10 11:00:00.123456 -0400 AST     deployed  podinfo-7.0.0  7.0.0
    ```

    **The revision number** goes up by one with every upgrade and every rollback. Revision 2 means the release has changed once since it was installed.

    **Other namespaces:** `-n <namespace>` lists one other namespace; `-A` lists every namespace, but only if your account may read Secrets across the cluster, which developer accounts usually can't.

    ✅ **Safe (Read-Only)**

-   :material-stethoscope: **helm status**

    ---

    **Why it matters:** it shows the result of the last operation on the release, plus the chart author's **NOTES**: instructions specific to that chart, such as how to reach the application.

    ```bash title="Check release status and notes"
    helm status my-web
    # NAME: my-web
    # LAST DEPLOYED: Mon Feb 10 11:00:00 2026
    # NAMESPACE: dev-yourteam
    # STATUS: deployed
    # REVISION: 2
    # DESCRIPTION: Upgrade complete
    # TEST SUITE: None
    # NOTES:
    # 1. Get the application URL by running these commands:
    #   echo "Visit http://127.0.0.1:8080 to use your application"
    #   kubectl -n dev-yourteam port-forward deploy/my-web-podinfo 8080:9898
    ```

    `DESCRIPTION` says what the last operation was: `Install complete`, `Upgrade complete`, `Rollback to 1`, or the error if it failed.

    ✅ **Safe (Read-Only)**

-   :material-cog-outline: **helm get values**

    ---

    **Why it matters:** it answers "what configuration is *actually* running?" from Helm's own record, not from the file you think you used.

    ```bash title="See the values supplied for a release"
    helm get values my-web
    # USER-SUPPLIED VALUES:
    # replicaCount: 3
    # ui:
    #   message: Deployed with Helm
    ```

    `--all` adds every chart default underneath your values: the complete configuration the templates were rendered with. `--revision 1` shows what an earlier revision used.

    ✅ **Read-only, but may show credentials:** a chart that takes a password or token as a value stores it in the release, and `helm get values` prints it in plain text. Don't run it on a shared screen, and don't paste its output into a ticket without checking.

</div>

---

## Deployment & Management

These commands change the cluster. Before any of them, confirm which cluster and namespace you're pointed at:

```bash title="Verify your target before any write operation"
kubectl config current-context
kubectl config view --minify | grep namespace
```

=== "helm upgrade"

    ### Upgrade (Apply Changes)

    **Why it matters:** every change to a release (a new image tag, a different replica count, a new chart version) goes through `helm upgrade`.

    The loop is always the same: edit the values file, commit it, upgrade with the full file:

    ⚠️ **Caution (Modifies Resources):**

    ```bash title="Upgrade with your committed values file"
    # Your team's chart
    helm upgrade my-app ./my-chart -f values-dev.yaml --wait --timeout 5m

    # A third-party chart, pinned to a version
    helm upgrade my-web oci://ghcr.io/stefanprodan/charts/podinfo \
      --version 7.0.0 -f my-web-values.yaml --wait --timeout 5m
    ```

    **`--install`** makes one command work whether or not the release exists yet: it installs the first time and upgrades after that. Pipelines use it so the same step runs on every deploy:

    ```bash title="Install or upgrade in one command"
    helm upgrade --install my-app ./my-chart -f values-dev.yaml --wait --timeout 5m
    ```

    **`--rollback-on-failure`** goes one step further: if the upgrade doesn't become ready within the timeout, Helm rolls the release back to its last good revision. (Older guides call this `--atomic`; Helm 4 still accepts that name but warns that it's deprecated.)

    !!! warning "Never use --set"
        `--set` puts configuration on the command line, where it's recorded nowhere but your shell history. If the release has to be rebuilt, upgraded by a teammate, or audited, the setting is lost. Commit every change to the values file before running `helm upgrade`.

    In many clusters you won't run `helm upgrade` by hand at all. A GitOps controller such as Flux watches a Git repository and runs the upgrade for you through a [`HelmRelease`](https://gitops.bradpenney.io/day_one/flux_resources/) resource: you change the values in a pull request, and merging it is the deploy. [What Is GitOps?](https://gitops.bradpenney.io/day_one/what_is_gitops/) explains the model.

=== "helm rollback"

    ### Rollback (Undo a Bad Deploy)

    **Why it matters:** Helm keeps the previous revisions of each release (the last 10, by default), so a bad upgrade can be undone without rebuilding anything.

    Check the history first, to pick the revision to return to:

    ✅ **Safe (Read-Only):**

    ```bash title="View release history"
    helm history my-web
    # REVISION  UPDATED                   STATUS      CHART          APP VERSION  DESCRIPTION
    # 1         Mon Feb 10 10:05:00 2026  superseded  podinfo-7.0.0  7.0.0        Install complete
    # 2         Mon Feb 10 11:00:00 2026  deployed    podinfo-7.0.0  7.0.0        Upgrade complete
    ```

    Then roll back:

    ⚠️ **Caution (Modifies Resources):**

    ```bash title="Roll back to a specific revision"
    helm rollback my-web 1 --wait --timeout 5m
    # Rollback was a success! Happy Helming!
    ```

    **What actually happens:** Helm takes the stored manifests of revision 1 and applies them as a new revision, 3. Kubernetes then applies the difference as it would any other change. Where the Pods themselves change, it replaces them gradually, and whether users notice depends on the application having readiness probes ([Health Checks and Probes](../../essentials/probes.md)).

    After a rollback, your committed values file still describes the bad revision. Fix the file to match before the next upgrade, or that upgrade will reapply the problem.

=== "helm uninstall"

    ### Uninstall (Clean Up Everything)

    **Why it matters:** one command removes the release and every resource it created: Deployments, Services, ConfigMaps and the rest. Use it to decommission a release or to clean up after a test.

    🚨 **DANGER (Destructive: removes all release resources):**

    ```bash title="Remove a release and every resource it created"
    helm uninstall my-web
    # release "my-web" uninstalled
    ```

    !!! warning "No undo for uninstall"
        The release's history is deleted with it, so `helm rollback` can't bring it back. The way back is to install again from your committed values file. Check the release name and namespace before you press Enter.

---

## Troubleshooting & Investigation

When something's wrong, the first question is what Helm actually did. Three commands answer it, and none of them change anything.

### View Release History

Every install, upgrade and rollback adds a revision, and `helm history` lists them, newest last:

```bash title="See the revision history for a release"
helm history my-web
# REVISION  UPDATED                   STATUS      CHART          APP VERSION  DESCRIPTION
# 1         Mon Feb 10 10:05:00 2026  superseded  podinfo-7.0.0  7.0.0        Install complete
# 2         Mon Feb 10 11:00:00 2026  superseded  podinfo-7.0.0  7.0.0        Upgrade complete
# 3         Mon Feb 10 11:20:00 2026  deployed    podinfo-7.0.0  7.0.0        Rollback to 1
```

A failed upgrade shows as `failed`, with the error in `DESCRIPTION`. The last `deployed` or `superseded` revision before it is usually the one to return to.

### View Generated YAML

**Why it matters:** a chart's templates turn your values into Kubernetes YAML, and `helm get manifest` shows that YAML exactly as it was sent to the cluster. When something is misconfigured, this is the ground truth.

✅ **Read-only, but may show credentials:** the manifest includes any Secrets the chart created, and their contents are only base64-encoded, not encrypted.

```bash title="See the Kubernetes YAML Helm applied"
helm get manifest my-web
# ---
# # Source: podinfo/templates/service.yaml
# apiVersion: v1
# kind: Service
# metadata:
#   name: my-web-podinfo
# ...
# ---
# # Source: podinfo/templates/deployment.yaml
# apiVersion: apps/v1
# kind: Deployment
# metadata:
#   name: my-web-podinfo
# ...
# spec:
#   replicas: 3
# ...
```

Each document starts with a `# Source:` line naming the template it came from, which tells you where to look in the chart.

Two common follow-ups: find one resource, and compare two revisions.

```bash title="Find the replica count, then compare revisions"
helm get manifest my-web | grep "replicas:"
#   replicas: 3

helm get manifest my-web --revision 1 > rev1.yaml
helm get manifest my-web --revision 2 > rev2.yaml
diff rev1.yaml rev2.yaml
# 42c42
# <   replicas: 2
# ---
# >   replicas: 3
```

!!! tip "New to pipes and grep?"
    The `|` sends the output of `helm get manifest` into `grep`, which keeps only the lines that match. `diff` compares two files line by line: `<` marks a line from the first file, `>` the same line in the second. [Pipes and Redirection](https://linux.bradpenney.io/essentials/pipes_and_redirection/) on the Linux site covers the pattern, and you'll use it constantly in Kubernetes troubleshooting.

---

## The Golden Rule: Helm vs. kubectl

Helm and `kubectl` both talk to the same cluster, so for any task there's a question of which to reach for. The split is consistent:

- **Helm changes what should exist:** the release, its values and its chart version
- **`kubectl` investigates what does exist:** the running Pods, their logs and their events

| If you want to... | Use this | Command |
|---|---|---|
| **Change configuration** (replicas, image tag, env vars) | **Helm** | `helm upgrade my-web <chart> -f my-web-values.yaml` |
| **Undo a broken deploy** | **Helm** | `helm rollback my-web <revision>` |
| **Read application logs** | **kubectl** | `kubectl logs deployment/my-web-podinfo` |
| **Debug a crashing Pod** | **kubectl** | `kubectl describe pod <pod-name>` |
| **Test the application from your machine** | **kubectl** | `kubectl port-forward deploy/my-web-podinfo 8080:9898` |
| **Check what's running** | **kubectl** | `kubectl get pods` |

The one thing not to do with `kubectl` is change a release's resources directly (`kubectl edit`, `kubectl scale`). Helm's record doesn't include the change, so the next `helm upgrade` either puts its own value back or stops with a conflict error, depending on how the release was installed. Either way, the change belongs in the values file.

!!! info "kubectl logs and the Helm workflow"
    `kubectl logs` works the same however the Pod was deployed: Helm has no command for application logs. If reading logs is new, the approach on [Reading Logs](https://linux.bradpenney.io/day_one/reading_logs/) on the Linux site carries straight over: find the process, read its output, find the first error.

---

## Practice Exercises

??? question "Exercise 1: Audit a Running Release"
    Using only read-only commands, answer three questions about a release in your namespace:

    1. Which revision is currently deployed, and what was the last operation?
    2. What `replicaCount` is actually applied right now?
    3. Which Kubernetes resources did the release create?

    ??? tip "Solution"
        ```bash title="Investigate a release"
        # 1. Revision and last operation
        helm status my-web
        # REVISION: 2
        # DESCRIPTION: Upgrade complete

        # 2. The applied configuration, including the chart's default if you didn't set it
        helm get values my-web --all | grep replicaCount
        # replicaCount: 3

        # 3. Everything the release created, by kind
        helm get manifest my-web | grep "^kind:"
        # kind: Service
        # kind: Deployment
        ```

        `--all` matters for question 2: without it, a value you never set wouldn't appear at all.

??? question "Exercise 2: Preview Before You Deploy"
    Before upgrading a release, you want the cluster to check the change without applying it. Find the option that does this, and use it to preview raising `replicaCount` to 4.

    ??? tip "Solution"
        Set `replicaCount: 4` in `my-web-values.yaml`, then:

        ```bash title="Preview an upgrade on the server"
        helm upgrade my-web oci://ghcr.io/stefanprodan/charts/podinfo \
          --version 7.0.0 -f my-web-values.yaml --dry-run=server --hide-secret
        ```

        - **`--dry-run=server`** sends the rendered YAML to the API server marked as a dry run: the server validates it, as it would a real change, but persists nothing.
        - **`--dry-run=client`** only renders the templates on your machine. It catches template errors but not values the cluster would reject.
        - **`--hide-secret`** leaves Secrets out of the printed YAML.

        The output ends with the full rendered manifest. Older guides use a bare `--dry-run`; Helm 4 treats that as `--dry-run=client` and warns that it's deprecated.

        Change the file back afterwards if you don't mean to make the change.

??? question "Exercise 3: Simulate and Recover from an Incident"
    Simulate a bad deploy and recover from it, in the order you'd follow for real:

    1. Install a release named `practice-app` from the `podinfo` chart with `replicaCount: 3`
    2. "Break" it: set `replicaCount: 0`, commit, and upgrade
    3. Confirm the problem with `kubectl get pods`
    4. Find the last good revision
    5. Roll back, confirm the recovery, and fix the values file

    ??? tip "Solution"
        ```bash title="Deploy, break, and roll back"
        # 1. Install (replicaCount: 3 in practice-values.yaml)
        helm install practice-app oci://ghcr.io/stefanprodan/charts/podinfo \
          --version 7.0.0 -f practice-values.yaml --wait --timeout 5m

        # 2. "Bad" upgrade (replicaCount: 0 in practice-values.yaml)
        helm upgrade practice-app oci://ghcr.io/stefanprodan/charts/podinfo \
          --version 7.0.0 -f practice-values.yaml --wait --timeout 5m

        # 3. The "incident"
        kubectl get pods
        # No resources found in dev-yourteam namespace.

        # 4. Revision 1 was good, revision 2 is the problem
        helm history practice-app

        # 5. Roll back, then check
        helm rollback practice-app 1 --wait --timeout 5m
        kubectl get pods
        # three practice-app-podinfo-... Pods, Running

        # Clean up
        helm uninstall practice-app
        ```

        `kubectl get pods` only shows `practice-app`'s Pods here if nothing else runs in the namespace; with other releases present, look for names starting `practice-app-podinfo-`.

        After step 5 in real life, set `replicaCount` back to 3 in the values file and commit it, so the file matches what's running again.

---

## Quick Recap

| Command | What It Does | Safe? |
|---------|-------------|-------|
| `helm list` | See releases in the current namespace | ✅ Read-only |
| `helm status <name>` | Last operation, status, and chart notes | ✅ Read-only |
| `helm get values <name>` | Values the release was installed with | ✅ Read-only, may show credentials |
| `helm history <name>` | Every revision and what happened in it | ✅ Read-only |
| `helm get manifest <name>` | The Kubernetes YAML Helm applied | ✅ Read-only, may show credentials |
| `helm upgrade ... --dry-run=server` | Preview an upgrade, validated by the cluster | ✅ Changes nothing |
| `helm upgrade <name> <chart> -f <file>` | Apply a change | ⚠️ Modifies cluster |
| `helm upgrade --install` | Install or upgrade in one command | ⚠️ Modifies cluster |
| `helm rollback <name> <revision>` | Return to an earlier revision | ⚠️ Modifies cluster |
| `helm uninstall <name>` | Remove the release and its resources | 🚨 Destructive |

## What's Next?

The commands are covered. The last Helm article looks at what they act on: how a chart becomes Kubernetes objects, where Helm keeps its record of a release, and which layer to check when something breaks.

**Next:** [Understanding What Helm Created](understanding.md) - The rendering step, the release record, and troubleshooting layer by layer.

---

## Further Reading

### Official Documentation

- [helm upgrade Reference](https://helm.sh/docs/helm/helm_upgrade/) - Complete flag reference for upgrades
- [helm rollback Reference](https://helm.sh/docs/helm/helm_rollback/) - Rollback options and behavior
- [helm get Reference](https://helm.sh/docs/helm/helm_get/) - All `helm get` subcommands

### Deep Dives

- [Using Helm: Upgrade and Rollback](https://helm.sh/docs/intro/using_helm/#helm-upgrade-and-helm-rollback-upgrading-a-release-and-recovering-on-failure) - The official guide to upgrade and rollback workflows
- [Storage backends](https://helm.sh/docs/topics/advanced/#storage-backends) - Where Helm keeps release history (Secrets by default) and the alternatives

### Related Articles

- [Your First Helm Deployment](first_deploy.md) - Install, upgrade, and rollback fundamentals
- [Understanding What Helm Created](understanding.md) - What these commands are managing under the hood
- [Pipes and Redirection](https://linux.bradpenney.io/essentials/pipes_and_redirection/) - The Linux tools (`grep`, `|`) used throughout Helm troubleshooting
- [Reading Logs](https://linux.bradpenney.io/day_one/reading_logs/) - The `kubectl logs` mental model applies directly
