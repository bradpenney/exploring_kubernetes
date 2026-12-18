---
date: "2026-02-15 14:43"
title: Install Helm - Kubernetes Package Manager Setup Guide
description: Install Helm 4 on macOS, Linux or Windows, confirm it reaches your cluster with your existing kubeconfig, and find charts in OCI registries and chart repositories.
---
# Getting Helm Access

!!! tip "Part of Day One: Getting Started"
    This is the second article in the Helm Path for [Day One: Getting Started](../overview.md). Make sure you've read [What Is Kubernetes?](../what_is_kubernetes.md) first.

A lot of software reaches a Kubernetes cluster as a Helm chart: a package of Kubernetes manifests with settings you fill in. Vendors ship their products as charts, open-source tools publish them, and many teams package their own applications the same way, so running an application on Kubernetes often starts with installing someone else's chart. Helm is the command-line tool that installs those charts and keeps track of what it installed. This article sets it up on your machine and confirms it can reach your cluster.

!!! info "Where Helm fits, and where it stops"
    Helm earns its place on Day One because charts are something you *inherit*: from vendors, and from whoever packaged your team's application before you. It isn't the pattern the rest of this site builds on. Further in, deployment becomes plain declarative manifests [delivered automatically from version control](https://gitops.bradpenney.io/day_one/what_is_gitops/). Learn Helm here to run what you've been handed.

!!! info "What You'll Learn"
    By the end of this article, you'll be able to:

    - **Install the Helm CLI** on your operating system, and check the download is genuine
    - **Explain how Helm relates to `kubectl`**: same credentials, separate tool
    - **Confirm Helm can reach your cluster**, and read the two errors you're most likely to hit
    - **Find charts** in OCI registries and in classic chart repositories

## Helm: Kubernetes Package Manager

`helm` is a command-line tool that runs on your machine and talks to the Kubernetes API on your behalf. Nothing Helm-specific is installed in the cluster: like `kubectl`, it's purely a client. (Helm 2 did run a component inside the cluster, called Tiller; Helm 3 removed it in 2019, so a guide that mentions Tiller is out of date.)

**The relationship:**

- **Kubernetes** is the platform that runs your containers
- **`kubectl`** is the general-purpose client for reading and changing anything in the cluster
- **`helm`** is a package manager for the cluster, as `apt` or `brew` are for a machine: it installs a chart, upgrades it, and removes it as one unit

`helm` reads the same kubeconfig file (`~/.kube/config`) you set up in [Getting kubectl Access](../kubectl/access.md). Your cluster, your identity and your default namespace all come from there, so everything that article covered about authentication, contexts and namespaces applies to Helm unchanged.

<figure markdown>
![Two command-line tools, kubectl and helm, both read the same kubeconfig file, which names your cluster, your user and your namespace, dev-yourteam. Helm is a separate tool and does not call kubectl. With the same identity, both reach the same namespace in the cluster: whatever kubectl can do there, helm can too, and nothing more.](../../images/helm_access/shared_kubeconfig.svg){ width="900" }
<figcaption>Helm needs nothing new: it uses the kubeconfig your platform team already set up for <code>kubectl</code>.</figcaption>
</figure>

The current major version is Helm 4, released in November 2025. Helm 3 receives security fixes only until February 10, 2027, and nothing after that ([Helm 3 End of Life](https://helm.sh/blog/helm-v3-end-of-life/)), so install Helm 4. The Helm maintainers expect charts that work with Helm 3 to work with Helm 4 unchanged.

---

## Prerequisites: kubectl Access

Before you can use `helm`, you need working access to your cluster. If you haven't set up your credentials yet, follow **[Getting kubectl Access](../kubectl/access.md)** first.

The test is one command: if `kubectl get pods` works, `helm` will be able to reach the cluster too, because it's using the same file. If `kubectl` can't connect, `helm` can't either.

---

## Before You Install: Understanding Helm's Hidden Cost

Helm makes installing a packaged application easier, and it makes troubleshooting that application harder. Both are worth knowing before you choose the Helm path.

=== "What You Gain"

    - **One command for many resources** - A chart can contain a Deployment, a Service, a ConfigMap and a dozen other objects; `helm install` creates them all, in the right order.

    - **Ready-made packages** - Tools such as Prometheus publish charts, so installing them doesn't mean writing their Kubernetes YAML yourself.

    - **Settings in one file** - You change a chart through its values file (`values.yaml`): replicas, image tag, environment variables. You never edit the chart's templates.

    - **Release history** - Helm records every install and upgrade as a numbered revision, and `helm rollback` returns to an earlier one.

=== "What You Trade"

    - **More layers to debug** - When something breaks, the cause could be in your values, in the chart's templates, in the Kubernetes YAML they produced, or in the running resources. Each layer has its own command and its own kind of error.

    - **Hidden YAML** - What actually reaches the cluster is generated from templates. Until you look at it with `helm get manifest`, you're trusting the chart author's template logic.

    - **Two things to learn** - Reading a chart means understanding Helm's templating (Go templates, values, chart layout) *and* the Kubernetes resources it produces.

!!! warning "Helm's Hidden Cost"
    In a large chart, a single wrong value can produce invalid YAML deep inside a template you didn't write, and a template error looks nothing like a Kubernetes error. Debugging still comes down to `kubectl`: Helm doesn't remove the need to understand Kubernetes itself.

**Our recommendation:** if your team already deploys with Helm, or you've been handed a chart to run, learn it here. If you're choosing for yourself, start with the [kubectl path](../kubectl/access.md), which shows you the resources directly, and add Helm later.

The rest of this article assumes you're taking the Helm path.

---

## Installing Helm

`helm` is a single binary. Each tab below installs the current Helm 4 release; after installing, check the version.

=== "macOS"

    **Using Homebrew:**

    ```bash title="Install Helm with Homebrew"
    brew install helm
    ```

    The Homebrew formula is maintained by Homebrew's community rather than the Helm project.

    **Verify the installation:**

    ```bash title="Check the Helm version"
    helm version --short
    # v4.3.3+g...
    ```

=== "Linux"

    **Using the Helm project's install script:**

    The script finds the latest release, downloads it, checks its SHA-256 checksum, and installs it to `/usr/local/bin`. Setting `VERIFY_SIGNATURES=true` makes it check the release's GPG signature as well (it needs `gpg` installed). Download the script and read it before running it, rather than piping it straight into `bash`:

    ```bash title="Install Helm with the official script"
    curl -fsSL -o get_helm.sh https://raw.githubusercontent.com/helm/helm/main/scripts/get-helm-4
    less get_helm.sh        # read what it will do
    chmod 700 get_helm.sh
    VERIFY_SIGNATURES=true ./get_helm.sh
    ```

    On Fedora, `sudo dnf install helm` installs the distribution's package instead. Distribution packages are community-built and can trail the latest release, security releases included, so check `helm version` afterwards.

    !!! warning "Debian and Ubuntu: check your apt sources"
        Older guides add an apt repository at `baltocdn.com`. That domain no longer belongs to the Helm project and has been [re-registered by a third party](https://helm.sh/blog/security-notice-baltocdn/); remove any reference to it. The Helm project's current apt repository is in the [installation guide](https://helm.sh/docs/intro/install/).

    **Verify the installation:**

    ```bash title="Check the Helm version"
    helm version --short
    # v4.3.3+g...
    ```

=== "Windows"

    === "winget"

        **Using winget, built into current Windows 10 and 11:**

        ```powershell title="Install Helm with winget"
        winget install Helm.Helm
        ```

        Close and reopen PowerShell so the new `PATH` takes effect, then check:

        ```powershell title="Check the Helm version"
        helm version --short
        # v4.3.3+g...
        ```

    === "PowerShell (Manual)"

        **Works on any Windows machine, without a package manager.** It downloads the latest release and checks it against the published checksum before installing anything:

        ```powershell title="Download, verify, and install Helm"
        # Ask the Helm project which version is current
        $v = (curl.exe -sL https://get.helm.sh/helm4-latest-version).Trim()

        # Download the release and its published checksum
        curl.exe -L -o helm.zip "https://get.helm.sh/helm-$v-windows-amd64.zip"
        $expected = (curl.exe -sL "https://get.helm.sh/helm-$v-windows-amd64.zip.sha256").Trim()

        # Stop unless the download matches
        if ((Get-FileHash helm.zip -Algorithm SHA256).Hash -ne $expected) { throw "Checksum mismatch: do not install" }

        # Unpack and move helm.exe into a bin folder in your profile
        Expand-Archive -Path helm.zip -DestinationPath "$env:TEMP\helm" -Force
        New-Item -Path "$env:USERPROFILE\bin" -ItemType Directory -Force | Out-Null
        Move-Item -Path "$env:TEMP\helm\windows-amd64\helm.exe" -Destination "$env:USERPROFILE\bin\helm.exe" -Force

        # Add that folder to your user PATH permanently
        $userPath = [Environment]::GetEnvironmentVariable("Path", "User")
        if ($userPath -notlike "*$env:USERPROFILE\bin*") {
            [Environment]::SetEnvironmentVariable("Path", "$userPath;$env:USERPROFILE\bin", "User")
        }

        # Clean up
        Remove-Item -Path helm.zip, "$env:TEMP\helm" -Recurse -Force
        ```

        `curl.exe` ships with Windows 10 and 11 (it's the real curl, unlike the `curl` alias in older PowerShell). `Get-FileHash` returns the hash in capitals and the published file is lowercase; PowerShell's `-ne` ignores case, so the comparison still works.

        Close and reopen PowerShell, then check:

        ```powershell title="Check the Helm version"
        helm version --short
        # v4.3.3+g...
        ```

    === "Chocolatey"

        **If you already use Chocolatey:**

        ```powershell title="Install Helm with Chocolatey"
        choco install kubernetes-helm
        ```

        **Verify the installation:**

        ```powershell title="Check the Helm version"
        helm version --short
        ```

    === "Scoop"

        **If you already use Scoop:**

        ```powershell title="Install Helm with Scoop"
        scoop install helm
        ```

        **Verify the installation:**

        ```powershell title="Check the Helm version"
        helm version --short
        ```

Whichever method you used, the version should start with `v4`. A `v3` means an older copy is first on your `PATH`; `which helm` (or `Get-Command helm` in PowerShell) shows which file is running.

The Helm project also signs each release with GPG, and the [installation guide](https://helm.sh/docs/intro/install/#verifying-helm-binaries) shows how to verify a signature by hand. The checksum above proves the download is intact; the signature proves the Helm maintainers built it.

---

## Verifying Your Connection

Once `helm` is installed, confirm it can reach the cluster and see the namespace you expect.

### Step 1: Check your context and namespace

`helm` uses whichever context is current in your kubeconfig, and that context's namespace. Check both the same way you did for `kubectl` (the [kubectl access guide](../kubectl/access.md#step-2-check-your-namespace) explains the output):

```bash title="Check where Helm will act"
# Which cluster and identity
kubectl config current-context

# Which namespace (no output means "default")
kubectl config view --minify | grep namespace
```

If the cluster and namespace are the ones your team uses, go on to Step 2.

### Step 2: Test Helm's reach

`helm list` shows the **releases** in your current namespace: each install of a chart is a release, with its own name. It's read-only, and it needs to reach the cluster to answer, so it doubles as a connection test.

```bash title="List releases"
helm list
# NAME    NAMESPACE    REVISION    UPDATED    STATUS    CHART    APP VERSION
```

Headers with nothing under them is a success: Helm reached the cluster and found no releases yet.

**If you see an error instead:**

- **`Error: kubernetes cluster unreachable: ...`** - Helm couldn't talk to the API server. Check that `kubectl get pods` works; if it doesn't, the cause is your network (VPN) or expired credentials, and [Getting kubectl Access](../kubectl/access.md) covers both.
- **`Error: list: failed to list: secrets is forbidden: User "..." cannot list resource "secrets" ...`** - You reached the cluster, but your account can't list Secrets in this namespace. Helm keeps its record of each release in a Kubernetes Secret, so it needs that permission even to list releases. Ask your platform team whether Helm is expected to work in this namespace; if it is, your role is missing Secret access.

---

## Adding Chart Repositories

Charts are published in two ways, and you'll meet both. Newer charts are pushed to **OCI registries**, the same kind of registry that stores container images (OCI is the Open Container Initiative, the standard those registries follow). Older and many community charts are served from classic **chart repositories**: web servers with an index file.

An OCI chart needs no setup. You use its address directly, starting with `oci://`. This reads the chart's description without installing anything:

```bash title="Read a chart straight from an OCI registry"
helm show chart oci://ghcr.io/stefanprodan/charts/podinfo
# Pulled: ghcr.io/stefanprodan/charts/podinfo:7.0.0
# Digest: sha256:775196d6177d75492492af6146b3c34c6d34de730f26365391047ee29294a6bd
# apiVersion: v1
# appVersion: 7.0.0
# description: Podinfo Helm chart for Kubernetes
# name: podinfo
# version: 7.0.0
# ...
```

`podinfo` is a small demonstration web application, used by CNCF (Cloud Native Computing Foundation) projects for testing; this site uses its chart as the example third-party chart. The **digest** is a fingerprint of the exact chart contents: the same digest always means the same chart.

A classic repository has to be added to Helm under a short name first, which is what the rest of this section covers.

!!! info "Repositories are local; releases are not"
    `helm repo add` writes to a file on **your machine** (`helm env HELM_REPOSITORY_CONFIG` prints where). Nothing changes in the cluster, and repositories aren't tied to namespaces: every person keeps their own list.

    A **release** is different. Once you run `helm install`, the release lives in the cluster, recorded as a Secret in its namespace, and teammates with access to that namespace can see it with `helm list`. To upgrade it, though, they need the chart too: the same repository added on their machine, or the same `oci://` address.

### Common Repositories

Projects that use classic repositories publish the URL in their installation instructions. Two examples, one for a monitoring stack and one for the `podinfo` chart above (which is published both ways):

```bash title="Add two chart repositories"
helm repo add prometheus-community https://prometheus-community.github.io/helm-charts
helm repo add podinfo https://stefanprodan.github.io/podinfo

# Download each repository's current index
helm repo update
# ...Successfully got an update from the "podinfo" chart repository
# ...Successfully got an update from the "prometheus-community" chart repository
# Update Complete. ⎈Happy Helming!⎈
```

`helm repo update` refreshes your local copy of each repository's index. Run it before searching or installing, or Helm will only know about chart versions that existed when you last updated.

!!! warning "Older guides and the Bitnami repository"
    Many tutorials use `https://charts.bitnami.com/bitnami`. Since August 2025, Bitnami's free container images are only published under the `latest` tag and are [intended for development use](https://github.com/bitnami/containers/issues/83267); versioned images need a paid subscription. A chart whose images can't be pinned to a version is a poor base for anything you need to reproduce, so check that before following an older guide.

### Searching for Software

`helm search repo` searches the indexes of the repositories you've added:

```bash title="Search your added repositories"
helm search repo podinfo
# NAME               CHART VERSION    APP VERSION    DESCRIPTION
# podinfo/podinfo    7.0.0            7.0.0          Podinfo Helm chart for Kubernetes
```

**CHART VERSION** is the version of the package; **APP VERSION** is the version of the software inside it. They change independently: a chart fix bumps the chart version without changing the application.

To search beyond your own list, [Artifact Hub](https://artifacthub.io/) indexes public charts from many publishers' repositories and registries, and shows who publishes each one. Prefer charts published by the project that makes the software.

---

## Safety and Exploration

Helm can do exactly what your Kubernetes account can do, and nothing more, because it signs in as you.

!!! info "Remember: Your Namespace Is Your Sandbox"
    Helm works inside the same namespace boundaries as `kubectl`, described in [Getting kubectl Access](../kubectl/access.md).

    **Before you install anything:**

    - Check your namespace (Step 1 above); `helm install` uses it unless you pass `-n`
    - Releases belong to one namespace, like the resources they create
    - `helm list`, `helm search` and `helm show` only read; `helm install`, `helm upgrade` and `helm uninstall` change the cluster

---

## Practice Exercises

??? question "Exercise 1: Verify Installation"
    Confirm you're running Helm 4, then confirm Helm can reach your cluster.

    ??? tip "Solution"
        ```bash title="Verify Helm"
        helm version --short
        # v4.3.3+g...

        helm list
        # NAME    NAMESPACE    REVISION    UPDATED    STATUS    CHART    APP VERSION
        ```

        A version starting with `v4` and a `helm list` that prints headers (with or without releases under them) means the CLI is installed and talking to the Kubernetes API.

??? question "Exercise 2: Find a Chart Two Ways"
    Find the `podinfo` chart through a chart repository, then read the same chart's details from its OCI registry. Do the two report the same chart version?

    ??? tip "Solution"
        ```bash title="Repository, then registry"
        helm repo add podinfo https://stefanprodan.github.io/podinfo
        helm repo update
        helm search repo podinfo
        # podinfo/podinfo    7.0.0    7.0.0    Podinfo Helm chart for Kubernetes

        helm show chart oci://ghcr.io/stefanprodan/charts/podinfo
        # version: 7.0.0
        ```

        Both report the same chart version: the project publishes each release to both places. Where a project offers OCI, prefer it: there's no repository to add, and the digest lets you pin the exact chart.

---

## Quick Recap

| Goal | Command |
|------|---------|
| **Install Helm** | `brew install helm` (macOS), `get-helm-4` script (Linux), `winget install Helm.Helm` (Windows) |
| **Check the version** | `helm version --short` |
| **Check the connection** | `helm list` |
| **Read an OCI chart** | `helm show chart oci://<registry>/<chart>` |
| **Add a repository** | `helm repo add <name> <url>` |
| **Refresh repositories** | `helm repo update` |
| **Search repositories** | `helm search repo <keyword>` |

## What's Next?

Helm is installed and reaching your namespace. Next, put something on the cluster.

**Next:** **[Your First Helm Deployment](first_deploy.md)** - Install a chart with your own values file, upgrade it, roll it back and remove it, whether the chart is your team's own or a third party's.

---

## Further Reading

### Official Documentation

- [Installing Helm](https://helm.sh/docs/intro/install/) - Every installation method, plus verifying a release's signature
- [Helm Quickstart Guide](https://helm.sh/docs/intro/quickstart/) - The shortest path from install to a first release
- [Using Helm](https://helm.sh/docs/intro/using_helm/) - Core `helm` concepts and workflows
- [Use OCI-based registries](https://helm.sh/docs/topics/registries/) - How charts are stored and pulled from OCI registries
- [The Chart Repository Guide](https://helm.sh/docs/topics/chart_repository/) - How classic chart repositories work

### Deep Dives

- [Helm 4 Overview](https://helm.sh/docs/overview/) - What changed from Helm 3, including renamed flags you'll meet in older guides
- [Helm GitHub Repository](https://github.com/helm/helm) - Source code, issues, and release notes

### Related Articles

- [Getting kubectl Access](../kubectl/access.md) - **Required** before `helm` will work
- [What Is Kubernetes?](../what_is_kubernetes.md) - Core concepts
