---
date: "2026-02-08 15:51"
title: Getting kubectl Access - Configuring Your Environment
description: Install kubectl, connect to your company's Kubernetes cluster with your own credentials, and verify access. Covers EKS, GKE, AKS, OIDC and on-prem.
---
# Getting kubectl Access

!!! tip "Part of Day One: Getting Started"
    This is the second article in [Day One: Getting Started](../overview.md). Make sure you've read [What Is Kubernetes?](../what_is_kubernetes.md) first.

Connecting to a company cluster takes three things: the `kubectl` tool, a credential that proves who you are, and a small configuration file that ties the two to the right cluster. This article sets up all three, then checks that they work. Most of the information comes from your platform team (the people who run the cluster), so start by collecting it:

!!! info "Kubernetes Onboarding Checklist"
    **Required:**

    - **Cluster name** - Which Kubernetes cluster to connect to (for example `dev-cluster`)
    - **Your namespace** - The partition of the cluster where you can deploy (for example `dev-yourteam`)
    - **Authentication method** - How you prove who you are: a cloud provider's command-line tool, a browser login through your company's identity provider, or a certificate
    - **Connection instructions** - The commands to run, or a link to internal documentation

    **Depends on your company's setup:**

    - **Cluster region** - For cloud providers (for example `us-west-2`, `europe-west1`)
    - **VPN requirements** - Whether you must be on the company VPN (virtual private network) to reach the cluster
    - **Registry credentials** - For pulling images from private container registries
    - **Resource limits** - How much CPU and memory your namespace is allowed to use
    - **Support channel** - Where to ask for help

    **Missing something?** These four questions cover it:

    - "Which cluster should I connect to?"
    - "Which namespace am I assigned?"
    - "How do I authenticate to the cluster?"
    - "Do I need to be on the VPN?"

With modern setups, your credential is issued to you personally, usually by your company's existing login system. That matters for two reasons. The cluster's audit log (its record of who did what) names you, not a shared account. And when your company account is disabled, your cluster access goes with it. The credential still deserves care: the files `kubectl` stores can act as you, so treat them like a password.

!!! info "What You'll Learn"
    By the end of this article, you'll be able to:

    - Install `kubectl` on your operating system (macOS, Linux, or Windows)
    - Understand which authentication method your company uses (cloud provider, OIDC, or certificates)
    - Connect to your company's Kubernetes cluster with your own credentials
    - Verify your access, your namespace and what you're permitted to do
    - Switch between multiple Kubernetes contexts (dev, staging, prod)
    - Troubleshoot common connection problems

## What You're Connecting To

A Kubernetes cluster is a group of servers that Kubernetes runs as one system. Someone else operates it; you deploy your applications into it.

**An analogy that holds up reasonably well:**

- The cluster is a shared server
- Your namespace is your home directory
- `kubectl` is your SSH (Secure Shell) client: the tool you connect with

Two separate mechanisms shape what you see. **Namespaces** divide the cluster into named partitions, and `kubectl` works in one namespace at a time (your default, unless you name another with `-n`). **RBAC** (role-based access control, the cluster's permission system) decides what you're allowed to do in each one. On a typical company cluster, a developer's permissions cover their own namespace and little else. So when `kubectl get pods` answers "No resources found", that only means nothing is deployed in your namespace yet. Other teams' applications are running in theirs, and RBAC, not the namespace itself, is what keeps you out of them.

<figure markdown>
![On the left, you run kubectl on your laptop; your kubeconfig file says which cluster to reach and who you are. The request passes an identity check, done by cloud IAM, Microsoft Entra ID, OIDC or a certificate. On the right, your company's cluster holds four namespaces: dev-yourteam is lit and holds your Pods, while team-payments, team-search and kube-system are dimmed, reachable only where role-based access control grants access.](../../images/kubectl_access/connecting.svg){ width="900" }
<figcaption>Every <code>kubectl</code> command carries your identity. The cluster checks it, then lets you work in your own namespace.</figcaption>
</figure>

---

## Installing kubectl

`kubectl` (pronounced "kube-control" or "kube-cuttle") is the command-line tool for talking to Kubernetes. Any recent release works, because `kubectl` is supported within one minor version of the cluster, older or newer ([version skew policy](https://kubernetes.io/releases/version-skew-policy/#kubectl)). A 1.38 `kubectl` talks to 1.37, 1.38 and 1.39 clusters. Pick the tab for your operating system; if you work inside WSL2 (the Windows Subsystem for Linux), use the Linux tab.

=== "macOS"

    **Using Homebrew** (the usual macOS package manager), which picks the right build for Apple Silicon or Intel and keeps `kubectl` updated:

    ```bash title="Install kubectl with Homebrew"
    brew install kubectl
    ```

    **Verify installation:**

    ```bash title="Verify kubectl installation"
    kubectl version --client
    # Client Version: v1.38.0   (your number may be newer)
    ```

    ??? tip "Installing without Homebrew"
        Download the binary for your chip, then check it against the published checksum before running it. A checksum proves the file you received is the file the Kubernetes project published.

        ```bash title="Download and verify kubectl (Apple Silicon)"
        V="$(curl -L -s https://dl.k8s.io/release/stable.txt)"   # (1)!
        curl -LO "https://dl.k8s.io/release/$V/bin/darwin/arm64/kubectl"
        curl -LO "https://dl.k8s.io/release/$V/bin/darwin/arm64/kubectl.sha256"
        echo "$(cat kubectl.sha256)  kubectl" | shasum -a 256 --check   # (2)!
        chmod +x kubectl
        sudo mv kubectl /usr/local/bin/
        ```

        1. `stable.txt` holds the current stable version number, so this always fetches the latest release.
        2. Prints `kubectl: OK` when the file matches. If it prints `FAILED`, delete the file and download again; don't run it.

        **Intel Mac?** Replace `darwin/arm64` with `darwin/amd64` in both URLs.

=== "Linux"

    Download the binary, then check it against the published checksum before installing it. A checksum proves the file you received is the file the Kubernetes project published.

    ```bash title="Download, verify and install kubectl"
    V="$(curl -L -s https://dl.k8s.io/release/stable.txt)"   # (1)!
    curl -LO "https://dl.k8s.io/release/$V/bin/linux/amd64/kubectl"
    curl -LO "https://dl.k8s.io/release/$V/bin/linux/amd64/kubectl.sha256"
    echo "$(cat kubectl.sha256)  kubectl" | sha256sum --check   # (2)!
    sudo install -o root -g root -m 0755 kubectl /usr/local/bin/kubectl   # (3)!
    ```

    1. `stable.txt` holds the current stable version number, so this always fetches the latest release. On an ARM machine, replace `amd64` with `arm64` in both URLs.
    2. Prints `kubectl: OK` when the file matches. If it prints `FAILED`, delete the file and download again; don't install it.
    3. `install` copies the file and sets its owner and permissions in one step.

    **Verify installation:**

    ```bash title="Verify kubectl installation"
    kubectl version --client
    # Client Version: v1.38.0   (your number may be newer)
    ```

    Prefer a package manager? The [official instructions](https://kubernetes.io/docs/tasks/tools/install-kubectl-linux/#install-using-native-package-management) cover the Kubernetes `apt` and `dnf` repositories, which keep `kubectl` updated with the rest of the system.

    ??? tip "Don't have sudo access? Install to your home directory"
        `sudo` runs a command with administrator rights. Without it, install into your own home directory instead. Download and verify the file as above, then:

        ```bash title="Install kubectl without sudo"
        chmod +x kubectl            # make it executable
        mkdir -p ~/.local/bin       # create a personal bin directory if needed
        mv kubectl ~/.local/bin/
        ```

        **Add the directory to PATH** if it isn't there already. `PATH` is the list of directories your shell searches for commands:

        ```bash title="Add ~/.local/bin to PATH"
        # Add to your shell config (~/.bashrc, ~/.zshrc, etc.)
        echo 'export PATH="$HOME/.local/bin:$PATH"' >> ~/.bashrc

        # Reload your shell config
        source ~/.bashrc
        ```

        **Verify:**

        ```bash title="Verify kubectl installation"
        kubectl version --client
        ```

=== "Windows"

    === "PowerShell (Recommended)"

        Everything here installs into your own user folder, so a normal (non-Administrator) PowerShell window is enough:

        ```powershell title="Download and verify kubectl"
        $v = curl.exe -sL https://dl.k8s.io/release/stable.txt   # (1)!
        curl.exe -LO "https://dl.k8s.io/release/$v/bin/windows/amd64/kubectl.exe"
        curl.exe -LO "https://dl.k8s.io/release/$v/bin/windows/amd64/kubectl.exe.sha256"
        $(Get-FileHash -Algorithm SHA256 .\kubectl.exe).Hash -eq $(Get-Content .\kubectl.exe.sha256)   # (2)!

        # Move to a permanent location
        New-Item -Path "$env:USERPROFILE\bin" -ItemType Directory -Force
        Move-Item -Path "kubectl.exe" -Destination "$env:USERPROFILE\bin\kubectl.exe"
        ```

        1. `stable.txt` holds the current stable version number, so this fetches the latest release.
        2. Prints `True` when the file matches the published checksum. If it prints `False`, delete the file and download again.

        Add the folder to your user `PATH` (the list of folders Windows searches for commands):

        ```powershell title="Add kubectl to PATH"
        # Get current PATH
        $currentPath = [Environment]::GetEnvironmentVariable("Path", "User")

        # Add kubectl directory to PATH
        [Environment]::SetEnvironmentVariable(
            "Path",
            "$currentPath;$env:USERPROFILE\bin",
            "User"
        )
        ```

        **Close and reopen PowerShell** (needed for PATH change to take effect).

    === "Manual Download"

        If you prefer clicking through:

        1. Download the current release:

            - Find the current version number on [Kubernetes releases](https://kubernetes.io/releases/)
            - Download `https://dl.k8s.io/release/<version>/bin/windows/amd64/kubectl.exe`, replacing `<version>` with that number (for example `v1.38.0`)
            - Save the file to your Downloads folder

        2. Create a directory for `kubectl`:

            - Open File Explorer
            - Navigate to `C:\Users\YourUsername\`
            - Create a new folder called `bin`
            - Move `kubectl.exe` from Downloads to `C:\Users\YourUsername\bin\`

        3. Add to PATH:

            - Press `Win + X`, select "System"
            - Click "Advanced system settings" (right side)
            - Click "Environment Variables" button
            - Under "User variables", find and select "Path", click "Edit"
            - Click "New" and add: `C:\Users\YourUsername\bin`
            - Click OK on all windows
            - **Restart any open PowerShell or Command Prompt windows**

    === "Package Managers"

        If you use Chocolatey:

        ```powershell title="Install with Chocolatey"
        choco install kubernetes-cli
        ```

        If you use winget (Windows 10+):

        ```powershell title="Install with winget"
        winget install -e --id Kubernetes.kubectl
        ```

    **Verify Installation:**

    Open a **new** PowerShell window (a normal one, not Administrator) and run:

    ```powershell title="Verify kubectl works"
    kubectl version --client
    # Client Version: v1.38.0   (your number may be newer)
    ```

    !!! tip "Troubleshooting"
        If you get "`kubectl` is not recognized":

        1. Make sure you opened a **new** PowerShell window after changing PATH
        2. Verify `kubectl.exe` exists: `Test-Path "$env:USERPROFILE\bin\kubectl.exe"`
        3. Check your PATH includes the bin folder: `$env:PATH -split ';' | Select-String 'bin'`

### What If I Can't Install kubectl?

Company laptops are often locked down. When the steps above are blocked, one of these usually applies:

<div class="grid cards" markdown>

-   :material-security: **No Admin/Sudo Access**

    ---

    **Solution:** Install to your home directory, which needs no extra rights

    - **Linux/Mac:** Use the "Don't have sudo access?" section above
    - **Windows:** The PowerShell method already installs to `$env:USERPROFILE\bin` without Administrator rights

-   :material-lock: **Corporate Security Blocks kubectl**

    ---

    **Solution:** Contact your platform or IT team

    Your company may provide:

    - A pre-approved `kubectl` package
    - A company-managed software portal
    - Developer virtual machines with `kubectl` already installed

    **Ask:** "Is there an approved way to install `kubectl`?"

-   :material-cloud: **Using a Managed Development Environment**

    ---

    **Solution:** kubectl might already be there

    If your company provides:

    - Browser-based development environments (such as GitHub Codespaces)
    - A jump host (a server you log in to first, which can reach the cluster)
    - Developer virtual machines

    **Check first:** Run `kubectl version --client` in that environment's terminal; it may already be installed.

-   :material-web: **Can't Install Anything**

    ---

    **Solution:** A graphical interface your company already runs

    Ask your platform team whether they provide one of these:

    - **Headlamp** - A web interface for Kubernetes, maintained by the Kubernetes project (the older Kubernetes Dashboard project has been archived)
    - **Rancher** - A multi-cluster management platform with a web interface
    - **OpenShift Console** - Built into OpenShift clusters
    - **Lens** - A desktop application, which may be on your company's approved-software list

    These cover exploring and simple deploys. The rest of Day One uses `kubectl`, because every other tool is built on the same API it uses.

</div>

If none of these fit, your platform team has met the problem before; ask them.

---

## Using OpenShift? Use `oc` Instead

OpenShift clusters come with their own command-line tool. If your company doesn't use OpenShift, skip to [Getting Your Credentials](#getting-your-credentials).

!!! info "OpenShift Users: Read This First"
    **If your company uses Red Hat OpenShift**, you'll usually use the `oc` command in place of `kubectl`.

    `oc` includes the standard `kubectl` commands, so every command in this series works the same way with `oc` in front.

**What's OpenShift?**

OpenShift is Red Hat's Kubernetes distribution, in the way Ubuntu is a Linux distribution. It adds its own pieces on top, such as a web console, built-in image builds and stricter security defaults, but the core is standard Kubernetes.

**Do I use `oc` or `kubectl`?**

Ask your platform team, or check their instructions:

- If they mention **"OpenShift"** or **"oc login"** → use `oc`
- If they mention **"EKS"** (AWS), **"GKE"** (Google), or **"AKS"** (Azure) → use `kubectl`
- Not sure? If your instructions included installing `oc`, or your login page says OpenShift, you're on OpenShift

**Installing `oc`:**

=== "macOS"

    ```bash title="Install oc with Homebrew"
    brew install openshift-cli
    ```

=== "Linux"

    Download from [Red Hat OpenShift downloads](https://mirror.openshift.com/pub/openshift-v4/clients/ocp/stable/openshift-client-linux.tar.gz):

    ```bash title="Install oc on Linux"
    wget https://mirror.openshift.com/pub/openshift-v4/clients/ocp/stable/openshift-client-linux.tar.gz
    tar -xzf openshift-client-linux.tar.gz
    sudo mv oc /usr/local/bin/
    sudo mv kubectl /usr/local/bin/  # the archive includes kubectl too
    ```

=== "Windows"

    Download from [Red Hat OpenShift downloads](https://mirror.openshift.com/pub/openshift-v4/clients/ocp/stable/openshift-client-windows.zip):

    1. Download and extract the ZIP
    2. Move `oc.exe` to `C:\Users\YourUsername\bin\`
    3. Add to PATH (same steps as kubectl installation above)

**Using `oc` with this guide:**

Throughout this series, wherever you see `kubectl`, you can type `oc`:

- `kubectl get pods` → `oc get pods`
- `kubectl apply -f file.yaml` → `oc apply -f file.yaml`
- `kubectl describe pod my-pod` → `oc describe pod my-pod`

`oc` also has OpenShift-specific commands (`oc new-app`, `oc new-project`) that `kubectl` doesn't, but Day One doesn't need them. The examples use `kubectl` throughout.

---

## Getting Your Credentials

`kubectl` needs to know:

1. Where the cluster is: the address of its API server, the single front door that every `kubectl` command talks to
2. Who you are: your own credential, not a shared one
3. Which namespace to use by default

`kubectl` reads all three from a **kubeconfig file**:

- **Linux/Mac:** `~/.kube/config`
- **Windows:** `%USERPROFILE%\.kube\config` (or `$env:USERPROFILE\.kube\config` in PowerShell)

You rarely write this file by hand. The setup command your platform team gives you writes it, with your personal credential (or instructions for fetching one) inside.

### Which Method Does Your Company Use?

What your platform team's instructions asked you to install tells you which method your company uses:

<figure markdown>
![A decision fan. What your platform team's setup instructions handed you decides which tab below to read: a cloud CLI to install (aws, gcloud or az) leads to the Cloud Provider tab for EKS, GKE or AKS; a login page in your browser leads to the OIDC/SSO Login tab; certificate files ending .crt and .key lead to the Certificate-Based Auth tab; and just a kubeconfig file leads to the Shared Config File tab, marked red as an anti-pattern: ask for your own credentials.](../../images/kubectl_access/which_method.svg){ width="900" }
<figcaption>Match what you were handed to the tab below. A shared kubeconfig file is the one to push back on.</figcaption>
</figure>

<div class="grid cards" markdown>

-   :material-aws: **AWS EKS**

    ---

    **You know it's AWS if:**

    - Instructions mention "EKS" or "Elastic Kubernetes Service"
    - You were told to install AWS CLI (`aws`)
    - You have AWS IAM access or AWS SSO login

    → Use the **Cloud Provider (AWS EKS)** tab below

-   :material-google-cloud: **Google Cloud GKE**

    ---

    **You know it's GKE if:**

    - Instructions mention "GKE" or "Google Kubernetes Engine"
    - You were told to install `gcloud`
    - You have a Google Cloud project assigned

    → Use the **Cloud Provider (GKE)** tab below

-   :material-microsoft-azure: **Azure AKS**

    ---

    **You know it's AKS if:**

    - Instructions mention "AKS" or "Azure Kubernetes Service"
    - You were told to install Azure CLI (`az`)
    - You sign in with a Microsoft Entra ID account (formerly called Azure Active Directory)

    → Use the **Cloud Provider (AKS)** tab below

-   :material-login: **Company SSO (Okta, Entra ID, Google)**

    ---

    **You know it's SSO (single sign-on, one company login for many systems) if:**

    - Instructions mention logging in through a browser
    - You were given a URL or portal to visit
    - You log in with your company account and a second factor (2FA: a code or prompt on your phone)

    → Use the **OIDC/SSO Login** tab below

</div>

**Still not sure?** Ask your platform team: "What authentication method does our Kubernetes cluster use?"

### How Your Company Authenticates

Company clusters authenticate in one of these ways. Read the tab that matches your instructions:

=== "Cloud Provider (Most Common)"

    **Why it matters:** Your company's cloud identity becomes your Kubernetes identity. That's AWS IAM (Identity and Access Management) on AWS, a Google account on Google Cloud, and Microsoft Entra ID on Azure. There's no separate Kubernetes password, the credential refreshes itself, and access is managed in one place. It's the usual setup on the managed services (EKS, GKE, AKS).

    **If your cluster runs on AWS, Google Cloud, or Azure**, the cloud's command-line tool fetches short-lived Kubernetes credentials for you.

    **AWS EKS:**

    Your platform team should tell you the cluster name and region. If they didn't, here's how to find it:

    ??? question "How do I find my cluster name and region?"
        **Ask your platform team first** - they should tell you which cluster to use.

        If you have AWS CLI access and need to discover clusters:

        ```bash title="List all EKS clusters you have access to"
        # List clusters in a specific region
        aws eks list-clusters --region us-west-2

        # Check multiple common regions
        for region in us-east-1 us-west-2 eu-west-1; do
            echo "Checking $region..."
            aws eks list-clusters --region $region
        done
        ```

        Cluster names usually follow a convention, such as `dev-cluster` or `teamname-dev`. Your onboarding documentation or internal wiki is the place to confirm it.

    Sign in to AWS first, then write the cluster entry. Companies commonly sign people in through IAM Identity Center, which is what `aws sso login` talks to:

    ```bash title="Connect to your EKS cluster"
    aws sso login                                  # (1)!
    aws eks update-kubeconfig --name my-cluster --region us-west-2   # (2)!
    ```

    1. Opens a browser for your company login. Your platform team's instructions may use a named profile (`aws sso login --profile dev`).
    2. Replace `my-cluster` and `us-west-2` with your cluster's name and region.

    **What just happened?**

    - `aws eks update-kubeconfig` asked the EKS API for the cluster's connection details
    - It added an entry for the cluster to `~/.kube/config`, alongside any you already have
    - The entry tells `kubectl` to run `aws eks get-token` for each command, so every request carries a fresh token proving your AWS identity
    - Your AWS identity also needs to be granted access inside the cluster. That's a one-time step for your platform team (EKS calls it an *access entry*), and without it you'll see `Unauthorized`

    **Google Cloud GKE:**

    Your platform team should tell you the cluster name and zone/region. If they didn't:

    ??? question "How do I find my cluster name and zone?"
        **Ask your platform team first** - they should specify which cluster and project to use.

        If you have gcloud CLI access:

        ```bash title="List all GKE clusters you have access to"
        # List clusters in current project
        gcloud container clusters list

        # List clusters in a specific project
        gcloud container clusters list --project=my-project-id

        # See which project you're currently using
        gcloud config get-value project
        ```

        **The output shows:** cluster name, location (zone or region), and status. Your onboarding documentation should confirm the right project and cluster.

    GKE needs one extra piece first: `gke-gcloud-auth-plugin`, the small program `kubectl` calls to get your Google token. Without it, every command fails with `executable gke-gcloud-auth-plugin not found` ([Google's instructions](https://cloud.google.com/kubernetes-engine/docs/how-to/cluster-access-for-kubectl)):

    ```bash title="Connect to your GKE cluster"
    gcloud components install gke-gcloud-auth-plugin   # (1)!
    gcloud auth login                                  # (2)!
    gcloud container clusters get-credentials my-cluster --region us-central1   # (3)!
    ```

    1. One-time install. If you installed the Google Cloud CLI through `apt` or `dnf`, install the package `google-cloud-cli-gke-gcloud-auth-plugin` instead.
    2. Opens a browser for your Google login.
    3. Replace the name and region with yours. For a zonal cluster (one that lives in a single zone), use `--zone us-central1-a` in place of `--region`.

    **What just happened?**

    - `gcloud container clusters get-credentials` asked the GKE API for the cluster's connection details
    - It added an entry for the cluster to `~/.kube/config`
    - The entry tells `kubectl` to call `gke-gcloud-auth-plugin` for each command, which hands over a token for your Google identity
    - Every `kubectl` request now carries that token, so the cluster sees you, not a shared account

    **Azure AKS:**

    Your platform team should tell you the cluster name and resource group. If they didn't:

    ??? question "How do I find my cluster name and resource group?"
        **Ask your platform team first** - they should specify which cluster and subscription to use.

        If you have Azure CLI access:

        ```bash title="List all AKS clusters you have access to"
        # List clusters in current subscription
        az aks list --output table

        # List clusters in a specific resource group
        az aks list --resource-group my-resource-group --output table

        # See which subscription you're currently using
        az account show

        # List all your subscriptions
        az account list --output table
        ```

        **The output shows:** cluster name, resource group, location, and status.

        A resource group is Azure's folder for related resources; names like `rg-dev` are common. Your onboarding documentation should name the right one.

    Microsoft recommends signing in to AKS with Microsoft Entra ID. On a cluster set up that way (your instructions will say), `kubectl` needs `kubelogin`, a helper that fetches your Entra ID token ([Microsoft's instructions](https://learn.microsoft.com/en-us/azure/aks/kubelogin-authentication)):

    ```bash title="Connect to your AKS cluster"
    az aks install-cli                                              # (1)!
    az login                                                        # (2)!
    az aks get-credentials --name my-cluster --resource-group my-rg # (3)!
    kubelogin convert-kubeconfig -l azurecli                        # (4)!
    ```

    1. One-time install of `kubectl` and `kubelogin` together. Skip it if both are already installed.
    2. Opens a browser for your company login.
    3. Replace the name and resource group with yours. Don't add `--admin` unless your platform team tells you to: it fetches an all-powerful credential instead of your own.
    4. Tells `kubectl` to reuse your `az login` session for its tokens, so you don't sign in twice.

    **What just happened?**

    - `az aks get-credentials` asked the AKS API for the cluster's connection details and added an entry to `~/.kube/config`
    - `kubelogin convert-kubeconfig` set that entry to call `kubelogin` on each command, which turns your Azure CLI session into a token for the cluster
    - Every `kubectl` request now carries your own Entra ID identity

    !!! success "Why this is better"
        - **Your identity:** audit logs show what you did, not what "shared-user" did
        - **Short-lived tokens:** a stolen token stops working within minutes to an hour or so, depending on the provider
        - **Revocation:** when your cloud account is disabled, your `kubectl` access ends with it
        - **Nothing long-lived to leak:** the kubeconfig holds a command to run, not a password

=== "OIDC/SSO Login"

    **Why it matters:** Single sign-on means one company login for Kubernetes, email and internal tools. Access follows group membership in your identity provider (the system that holds company accounts, such as Okta or Entra ID): IT adds or removes you from a group, and the change reaches Kubernetes the next time your token is refreshed. A browser login with a second factor is also much harder to steal than a long-lived file.

    **If your company uses Okta, Entra ID, or Google Workspace**, you authenticate through a browser login. The standard behind it is OIDC (OpenID Connect), which lets the cluster trust tokens issued by your company's identity provider.

    **Common tools your company might use:**

    === "kubelogin (Entra ID)"

        On AKS with **Microsoft Entra ID**, the Cloud Provider tab's setup is the whole job: `az aks install-cli` installs `kubelogin`, and `kubelogin convert-kubeconfig -l azurecli` makes `kubectl` reuse your `az login` session.

        If you need `kubelogin` without the Azure CLI's installer:

        ```bash title="Install Microsoft's kubelogin"
        # macOS
        brew install Azure/kubelogin/kubelogin   # (1)!

        # Windows
        winget install --id=Microsoft.Azure.Kubelogin -e
        ```

        1. Type the full `Azure/kubelogin/kubelogin` name. A plain `brew install kubelogin` installs a *different* tool with the same name, the generic OIDC plugin in the next tab.

        **What happens:** with `-l azurecli`, no browser opens when you run `kubectl`. Each command asks the Azure CLI for a token from the session `az login` created, so you sign in again only when that session ends. Other login modes (`-l devicecode`, `-l interactive`) do prompt in the terminal or browser; your platform team's instructions will say which mode they expect.

    === "Teleport"

        If your company uses **Teleport**, an access gateway that sits in front of the cluster, you log in with its client, `tsh`.

        **Install `tsh`** from [Teleport's downloads page](https://goteleport.com/download/), choosing the version your platform team names (the client should match the server's major version). Teleport [recommends against the Homebrew package](https://goteleport.com/docs/installation/single-machine/macos/), which it doesn't maintain.

        **Your platform team will provide:**

        - The Teleport proxy address (for example `teleport.company.com`)
        - The name of the cluster to connect to

        **Login flow:**

        ```bash title="Login to Kubernetes via Teleport"
        # Login to Teleport (opens browser for SSO)
        tsh login --proxy=teleport.company.com --user=your.email@company.com

        # List available Kubernetes clusters
        tsh kube ls

        # Login to specific cluster
        tsh kube login my-cluster

        # Now kubectl commands work
        kubectl get pods
        ```

        **What happens:** `tsh` fetches a short-lived certificate, valid for as long as your company's Teleport policy allows, and updates your kubeconfig to use it. When it expires, `tsh login` again.

    === "Generic OIDC (Okta, Google, etc.)"

        If your company uses **Okta, Google Workspace, or another OIDC provider**:

        **Your platform team should provide:**

        - The `kubectl` plugin or tool to install
        - The issuer URL (the address of your identity provider)
        - The client ID registered for the cluster

        **The common pattern, with the `kubectl oidc-login` plugin:**

        ```bash title="Set up generic OIDC authentication"
        brew install kubelogin   # (1)!

        kubectl oidc-login setup \
          --oidc-issuer-url=https://accounts.company.com \
          --oidc-client-id=kubernetes-cluster-id   # (2)!

        kubectl get pods   # (3)!
        ```

        1. This `kubelogin` is the generic OIDC plugin from [int128/kubelogin](https://github.com/int128/kubelogin), not Microsoft's. Without Homebrew, `kubectl krew install oidc-login` installs the same plugin through `krew`, the `kubectl` plugin manager.
        2. Your platform team supplies both values. The setup command checks the login works and prints the kubeconfig entry to add.
        3. The first command opens a browser for the company login; later commands reuse the cached token.

        **Company-specific tools:**

        Some companies build internal tools. Your instructions might look like:

        ```bash title="Company-specific authentication tool"
        # Company-specific login command (example)
        company-k8s-login dev

        # Or a web portal where you download a kubeconfig
        # Visit https://k8s.company.com → Login → Download Config
        ```

    **General OIDC Flow:**

    1. Run the login command, or your first `kubectl` command
    2. A browser opens automatically
    3. Log in with your company account and second factor
    4. Browser shows "Success! You can close this window"
    5. The token is cached (for the `oidc-login` plugin, in `~/.kube/cache/oidc-login/`)
    6. The token is valid for a period your company sets, usually hours
    7. When it expires, you're prompted to log in again

    **What just happened?**

    - Your identity provider (Okta, Entra ID, Google) verified who you are
    - It issued a time-limited token stating your identity and group memberships
    - The cluster is configured to trust tokens from that provider
    - Every `kubectl` command carries the token, so audit logs show your own username

    !!! success "Why this is better"
        - **Your identity:** the audit trail shows your actual user account
        - **Central access control:** permissions follow group membership in one place, and changes apply when the token refreshes
        - **Token expiry:** a lost laptop's cached tokens stop working on their own
        - **Single sign-on:** the same login for Kubernetes and your other company tools

=== "Certificate-Based Auth"

    **Why it matters:** A client certificate needs no external identity provider, so it works on clusters that can't reach one, including air-gapped clusters (networks with no connection to the internet). The trade-off is that you hold a private key, and the cluster can't cancel a certificate once it's issued.

    Some companies, mostly with self-hosted clusters, issue each person an X.509 client certificate (the same certificate standard websites use for HTTPS).

    **When you'd see this:**

    - Self-hosted Kubernetes clusters (not managed cloud services)
    - Environments where OIDC integration isn't available
    - Clusters set up with `kubeadm`, the standard installer, before a central login was added

    **How certificates work:**

    - The cluster has a Certificate Authority (CA): a key it uses to sign certificates it will trust
    - Your platform team (or you, in the CSR tab) produces a certificate and private key, signed by that CA
    - The certificate's Common Name (CN) field holds your username, and its Organization (O) fields become your groups
    - The cluster accepts any unexpired certificate signed by its CA
    - **Certificates expire** on a date your company chooses. `kubeadm`'s default for the certificates it issues is one year

    !!! danger "A certificate can't be revoked"
        Kubernetes [does not support certificate revocation](https://kubernetes.io/docs/reference/access-authn-authz/authentication/#x509-client-certificates). If your private key leaks, whoever holds it can act as you until the certificate expires, and the only fast fix is for the platform team to remove the permissions granted to the certificate's username and groups. That is why the key needs the care described below, and why short certificate lifetimes matter.

    **Common workflows:**

    === "Automated Tool (Easiest)"

        If your platform team provides a script or command-line tool:

        ```bash title="Generate certificate with automated tool"
        # Platform team provides a script or tool
        company-k8s-cert-generator --user yourname@company.com --cluster dev

        # This generates:
        # - yourname.crt (certificate: public, safe to share)
        # - yourname.key (private key: never share)
        # - an updated ~/.kube/config
        ```

        **This is the easiest option**: the tool handles every step.

    === "Self-Service Portal"

        1. Visit internal portal (e.g., `https://k8s-certs.company.com`)
        2. Log in with company credentials
        3. Request certificate for cluster "dev" or "prod"
        4. Download `yourname.crt` and `yourname.key`
        5. Configure `kubectl`:

        ```bash title="Configure kubectl to use your certificate"
        # Add your certificate to kubectl config
        kubectl config set-credentials yourname \
          --client-certificate=yourname.crt \
          --client-key=yourname.key \
          --embed-certs=true  # (1)!

        # Set the cluster and context (platform team provides these values)
        kubectl config set-cluster my-cluster \
          --server=https://k8s-api.company.com:6443 \
          --certificate-authority=ca.crt

        kubectl config set-context my-cluster \
          --cluster=my-cluster \
          --user=yourname \
          --namespace=dev-yourteam   # (2)!

        kubectl config use-context my-cluster
        ```

        1. `--embed-certs=true` copies the certificate and key into the kubeconfig file instead of pointing at their paths. The kubeconfig then holds your private key, so it needs the same protection the key does.
        2. Use the namespace your platform team assigned. Leaving it as `default` sends your work into the cluster's catch-all namespace.

    === "CSR Workflow (Advanced)"

        With a **Certificate Signing Request (CSR)**, you generate the private key yourself, so it never leaves your machine. That makes it the most secure of the three workflows. You send only the request, which contains your public key and your name:

        ```bash title="Generate a key and certificate signing request"
        openssl genrsa -out yourname.key 2048   # (1)!
        chmod 600 yourname.key

        openssl req -new -key yourname.key -out yourname.csr \
          -subj "/CN=yourname@company.com/O=dev-team"   # (2)!
        ```

        1. Creates your private key. It stays on this machine.
        2. `CN` becomes your Kubernetes username and `O` becomes a group, so use exactly the values your platform team gives you.

        Send `yourname.csr` to your platform team through whatever channel they name. They sign it and return `yourname.crt`. Then configure `kubectl` with the commands in the Self-Service Portal tab.

    **What just happened?** (applies to all three workflows)

    - You now hold a certificate tied to your username, plus the private key that proves it's yours
    - Every `kubectl` command uses them to prove who you are
    - Kubernetes audit logs show the certificate's Common Name (your username)
    - When the certificate expires, commands fail and you need a new one

    **Certificate renewal:**

    Certificates expire by design. When yours expires:

    1. You'll see an error like `error: You must be logged in to the server (Unauthorized)`
    2. Request a new certificate using the same process
    3. Update your kubeconfig with the new certificate
    4. Set a calendar reminder a week before the next expiry date. `openssl x509 -enddate -noout -in yourname.crt` prints it

    !!! warning "Protect Your Private Key"
        - `yourname.key` works like a password: never share it
        - Keep it out of project directories, where it can end up in a Git commit
        - Don't email it or paste it into chat
        - Restrict it to your own user: `chmod 600 yourname.key`
        - If it leaks, tell your platform team at once. Because the certificate can't be revoked, they need to remove its permissions straight away

=== "⚠️ Shared Config File (Anti-Pattern)"

    **Why it's a problem:** With a shared credential, everyone appears as the same user in the audit log, so nobody can tell who did what. And when one person leaves, or one laptop is compromised, the credential has to be replaced for everyone. Cloud IAM and OIDC remove both problems.

    **If your platform team sent you a kubeconfig file to copy**, it works, but understand what you're holding:

    ```bash title="Copy shared kubeconfig file (anti-pattern)"
    # Create kubectl config directory
    mkdir -p ~/.kube

    # Copy the file you received
    cp /path/to/received-config ~/.kube/config

    # Make it readable by your user only
    chmod 600 ~/.kube/config
    ```

    !!! danger "Two more risks of a shared file"
        - **Copies spread:** the file ends up on laptops, in home directories and in Git repositories, and every copy works
        - **It rarely expires:** a static token or certificate keeps working until someone replaces it by hand

        **If your company uses this method**, it's worth asking your platform team whether a move to cloud IAM or OIDC is planned.

    **While you use it:**

    - Treat the file like a password
    - Never copy it into a project directory, where it can be committed to Git by accident
    - Never paste it into chat or a ticket
    - Ask whether you can have access under your own identity instead

---

## Credential Lifecycle: What Happens Over Time?

Every credential above expires eventually, on a different clock. Two layers are worth telling apart: the short **token** `kubectl` sends with each request, and the longer **session** (your cloud or company login) that produces new tokens. Tokens renew themselves; sessions are what send you back to a login prompt.

<div class="credential-table" markdown>

| Auth Method | Typical Lifespan | What Happens When Expired | How to Refresh |
|-------------|------------------|---------------------------|----------------|
| **AWS EKS** | 15 minutes (refreshed automatically) | Invisible: `kubectl` runs `aws eks get-token` for a fresh token | If commands fail, sign in to AWS again: `aws sso login` |
| **Google GKE** | About 1 hour (refreshed automatically) | Invisible: `kubectl` calls `gke-gcloud-auth-plugin` for a fresh token | If commands fail, sign in again: `gcloud auth login` |
| **Azure AKS** | About 1 hour (refreshed automatically) | Invisible: `kubectl` calls `kubelogin` for a fresh token | If commands fail, sign in again: `az login` |
| **OIDC/SSO** | Hours (set by company policy) | Commands fail with `Unauthorized`, or a browser opens | Re-run the login command (for example `tsh kube login`, or the browser login) |
| **Certificates** | Fixed expiry date, often months (no automatic refresh) | Commands fail with `Unauthorized` | Request a new certificate from the platform team or portal |
| **Shared config** | Often never expires | Keeps working until someone replaces it | Platform team distributes a new file |

</div>

??? info "What does 'refreshed automatically' mean?"

    For cloud provider auth, your kubeconfig doesn't hold a token at all. It holds a command, such as `aws eks get-token`, and `kubectl` runs it to get a current token (some plugins keep a short cache of their own). As long as your cloud CLI session is valid, the command succeeds and you never see the token change.

    OIDC plugins cache the token on disk (`oidc-login` uses `~/.kube/cache/oidc-login/`) and reuse it until it expires. Certificates have nothing to renew them; the expiry date is written into the certificate itself.

### Common Scenarios

Three questions come up in the first week with almost every method:

??? question "I closed my laptop for the weekend - will `kubectl` still work?"

    **Cloud provider auth (AWS, Google Cloud, Azure):** Only if your cloud session survived. Session length is a company setting: AWS IAM Identity Center sessions, for example, [default to eight hours](https://docs.aws.amazon.com/singlesignon/latest/userguide/user-interactive-sessions.html). After a weekend, expect to run `aws sso login` (or `gcloud auth login`, or `az login`) once.

    **OIDC/SSO:** Probably not; tokens usually last hours. Log in again when prompted.

    **Certificates:** Yes, until the certificate's expiry date.

??? question "I got an 'Unauthorized' error"

    **First, check which auth method you're using:**
    ```bash title="Check your authentication method"
    kubectl config view --minify | grep -E 'user:|exec:|client-certificate'
    ```

    **If you see `exec:` (cloud provider or OIDC plugin):**

    - Check your cloud CLI login: `aws sts get-caller-identity`, `gcloud auth list`, or `az account show`
    - Sign in again if needed: `aws sso login`, `gcloud auth login`, `az login`, or your company's OIDC login command

    **If you see `client-certificate`:**

    - Check the expiry date with `openssl x509 -enddate -noout -in yourname.crt`; if it has passed, request a new certificate

    If none of these explains it, your identity may not have been granted access to the cluster yet. That's a question for your platform team.

??? question "Do I need to re-run the setup command every day?"

    **No.** Setup commands like `aws eks update-kubeconfig` are **one-time**: they write the kubeconfig entry. After that:

    - **Cloud provider:** keep your cloud CLI signed in
    - **OIDC:** log in again when tokens expire
    - **Certificates:** renew when the certificate expires

    Re-run the setup command only when the cluster's details change or you set up a new machine.

---

## Understanding Contexts

Once you work with more than one cluster or namespace, the kubeconfig file holds several entries, and `kubectl` needs to know which one to use. A **context** is a saved combination of:

- **Cluster** - which Kubernetes cluster to talk to
- **User** - which credentials to use
- **Namespace** - your default workspace in that cluster

Think of contexts as saved profiles, like browser profiles or AWS CLI profiles. Every setup command above added one.

### Why Multiple Contexts?

Contexts accumulate over time:

- **Multiple environments:** dev, staging, prod clusters
- **Multiple teams:** frontend-dev, backend-dev, data-platform
- **Multiple projects:** project-a-dev, project-b-dev
- **Multiple companies:** if you're a consultant working with several clients

A developer with access to three environments and a side project might see:

```bash title="Example: Multiple contexts for different environments"
kubectl config get-contexts
# CURRENT   NAME                    CLUSTER         AUTHINFO       NAMESPACE
# *         company-dev             eks-us-west-2   aws-iam        my-team-dev
#           company-staging         eks-us-west-2   aws-iam        my-team-staging
#           company-prod            eks-us-east-1   aws-iam        my-team-prod
#           side-project            gke-cluster     gcp-iam        default
```

The `*` marks your **current context**: the cluster, identity and namespace every `kubectl` command will use.

### Switching Contexts

`kubectl config get-contexts` lists them, as above. `use-context` switches, and `current-context` confirms where you are:

```bash title="Switch to a different context"
kubectl config use-context company-staging
# Switched to context "company-staging"

# Verify you're in the right place
kubectl config current-context
# company-staging
```

The `kubectx` tool shortens this, and its companion `kubens` does the same for namespaces:

```bash title="Install and use kubectx for easier context switching"
# Install kubectx (macOS; other systems: https://github.com/ahmetb/kubectx)
brew install kubectx

# List contexts
kubectx

# Switch with shorter command
kubectx company-staging

# Switch back to previous context
kubectx -
```

### Contexts vs Authentication

A context only *names* a cluster and a user; the details live in their own sections of the same file:

```yaml title="Context configuration in kubeconfig"
contexts:
- name: company-dev
  context:
    cluster: eks-us-west-2    # What cluster
    user: aws-iam              # Which auth method/user
    namespace: my-team-dev     # Default namespace
```

The user entry is where the authentication method lives. For EKS it's a command for `kubectl` to run:

```yaml title="User authentication configuration in kubeconfig"
users:
- name: aws-iam
  user:
    exec:                      # Cloud provider auth: run a command for a token
      apiVersion: client.authentication.k8s.io/v1beta1
      command: aws
      args:
        - eks
        - get-token
        - --cluster-name
        - my-cluster
```

**When you switch contexts**, you're changing:

1. Which cluster API server to connect to
2. Which auth credentials to use (may be same user, different cluster)
3. Which namespace is your default

Switching contexts doesn't log you in again; each context's user entry still holds a valid way to get a token, unless it has expired.

### Context Safety

Switching contexts is quick, which is exactly what makes it risky.

??? warning "Take care with production contexts"
    The classic accident is running a command against production while believing you're in dev. Every habit below exists to make that mistake visible before it happens.

    1. **Check before destructive commands:**

       ```bash title="Always verify your context before deleting"
       kubectl config current-context   # check first
       kubectl delete deployment my-app # then run the command
       ```

    2. **Name your contexts clearly:**
       - Good: `company-dev`, `company-PROD`
       - Bad: `context1`, `k8s`

    3. **Use namespace in context name:**
       - Good: `eks-dev-team-frontend`, `eks-prod-team-frontend`
       - Makes it obvious at a glance

    4. **Show the current context in your shell prompt** with [`kube-ps1`](https://github.com/jonmosco/kube-ps1), so it's in front of you on every command:

       ```bash title="Show Kubernetes context in shell prompt (Homebrew install)"
       brew install kube-ps1
       # Then add these two lines to ~/.zshrc or ~/.bashrc:
       source "$(brew --prefix)/opt/kube-ps1/share/kube-ps1.sh"
       PS1='$(kube_ps1)'$PS1
       ```

    5. **Keep production in a separate kubeconfig file.** The `KUBECONFIG` environment variable tells `kubectl` which file to read, so a production terminal can use a different file from your everyday ones. In your everyday terminals:

       ```bash title="Everyday terminals (Linux/Mac)"
       export KUBECONFIG=~/.kube/config-dev    # dev and staging only
       ```

       And only in a terminal opened for production work:

       ```bash title="Production terminal only (Linux/Mac)"
       export KUBECONFIG=~/.kube/config-prod
       ```

       On Windows PowerShell the same idea is `$env:KUBECONFIG="$env:USERPROFILE\.kube\config-dev"` in everyday windows and `$env:KUBECONFIG="$env:USERPROFILE\.kube\config-prod"` in the production one.

       To put the production entry in its own file, run its setup command with the file named: `aws eks update-kubeconfig ... --kubeconfig ~/.kube/config-prod` or `az aks get-credentials ... --file ~/.kube/config-prod`. `gcloud container clusters get-credentials` writes to whichever file `KUBECONFIG` names, so run it in the production terminal.

---

## Verifying Your Connection

Four read-only checks confirm the setup, each building on the one before: the cluster answers, you're in the right namespace, you can read it, and you can deploy to it.

### Step 1: Check cluster connection

`kubectl cluster-info` makes one authenticated request and prints the API server's address:

```bash title="Verify cluster connection"
kubectl cluster-info
# Kubernetes control plane is running at https://...
```

### Step 2: Check your namespace

Your context's default namespace decides where every command without `-n` lands:

```bash title="Check your assigned namespace"
kubectl config view --minify | grep namespace  # (1)!
#     namespace: dev-yourteam
```

1. `grep namespace` keeps only the lines containing "namespace", so your default namespace is easy to spot

!!! info "What's `--minify`?"
    The `--minify` flag shows only your **current context's configuration** (cluster, user, namespace). Without it, `kubectl config view` dumps your entire kubeconfig with all clusters and contexts, which can be overwhelming. Use `--minify` when troubleshooting to see just what's active right now.

If nothing prints, the context has no namespace set, and `kubectl` falls back to the one called `default`. That's rarely where your team deploys, so set the namespace your platform team assigned:

```bash title="Set your default namespace"
kubectl config set-context --current --namespace=your-namespace-here
```

### Step 3: Try listing pods

Listing Pods proves the cluster accepts your identity and lets you read the namespace:

```bash title="Test namespace access"
kubectl get pods
# No resources found in dev-yourteam namespace.
```

"No resources found" is success: you reached the cluster, it accepted your identity, and you're allowed to look in this namespace. It's empty because nothing is deployed yet.

### Step 4: Check what you're allowed to do

`kubectl auth can-i` asks the cluster whether your identity may perform an action, without performing it. It's read-only, and it answers the question the next article depends on:

```bash title="Ask the cluster about your permissions"
kubectl auth can-i create deployments   # (1)!
# yes

kubectl auth can-i create deployments -n kube-system   # (2)!
# no

kubectl auth can-i --list   # (3)!
```

1. Can you deploy in your own namespace? This should say `yes` before you start the next article.
2. The same question for a system namespace. `no` is the expected, healthy answer.
3. Lists everything you may do in the current namespace. The output is long, but it's the authoritative answer to "what can I do here?"

If a step fails, the next section explains each error.

---

## Common Connection Problems

Each error message says which layer failed: the network, your identity, or your permissions.

??? question "Error: The connection to the server was refused (or timed out)"
    **Problem:** `kubectl` can't reach the cluster at all. This is a network problem; your credentials haven't been checked yet.

    **Possible causes:**

    - VPN required but not connected
    - Wrong cluster address in kubeconfig
    - Firewall blocking the connection

    **Try:**

    1. Connect to VPN if your company requires it
    2. Ask platform team if cluster is accessible from your network
    3. Verify cluster address: `kubectl config view`

??? question "Error: You must be logged in to the server (Unauthorized)"
    **Problem:** The cluster doesn't know who you are. *Unauthorized* (HTTP 401) is about **identity**: your credential is missing, expired, or not recognized.

    **Possible causes:**

    - Cloud CLI session expired (AWS, Google Cloud, Azure)
    - OIDC token expired
    - Certificate expired
    - Your identity hasn't been granted access to this cluster yet (on EKS, a missing access entry)

    **Try:**

    1. **If using cloud provider auth**, check you're signed in:
        - AWS: `aws sts get-caller-identity`
        - Google Cloud: `gcloud auth list`
        - Azure: `az account show`
    2. **If using OIDC**, re-run the login command
    3. **If using a certificate**, check its expiry date
    4. **If all of that looks fine**, ask your platform team whether your access to this cluster is active

??? question "Error from server (Forbidden)"
    **Problem:** The cluster knows exactly who you are, and you're not allowed to do this. *Forbidden* (HTTP 403) is about **permission**: identity worked, RBAC said no. The full message looks like this:

    ```text title="A typical Forbidden error"
    Error from server (Forbidden): pods is forbidden: User "you@company.com" cannot list resource "pods" in API group "" in the namespace "default"
    ```

    It names your user, the action, and the namespace. Read all three:

    - **Wrong namespace?** The most common cause. Check it with `kubectl config view --minify | grep namespace`; you may be pointed at `default` or another team's namespace
    - **Right namespace, still forbidden?** Your role doesn't include this action. `kubectl auth can-i --list` shows what it does include
    - **Need the permission?** Send your platform team the exact error; it tells them which permission is missing

??? question "Message: No resources found in namespace"
    **Not an error.** You're connected, recognized, and allowed to look; nothing is deployed in this namespace yet. Move to the next article.

---

## Understanding Your Access

Permissions are set per company, so `kubectl auth can-i --list` is the authoritative answer for your cluster. The lists below are what a typical developer role looks like.

### What You Can Do

In your own namespace, a typical developer role allows:

- ✅ Creating Pods, Deployments and Services
- ✅ Viewing logs
- ✅ Deleting resources in the namespace
- ✅ Scaling Deployments

### What You Can't Do

Outside it, the same role usually stops you:

- ❌ Accessing other teams' namespaces
- ❌ Changing cluster-wide resources
- ❌ Accessing production (unless explicitly granted)
- ❌ Creating namespaces

Those limits are what make a shared cluster workable: a mistake in your namespace stays in your namespace.

---

## The kubectl Cheat Sheet

These are the commands Day One uses most, grouped by how much care they need. [Essential kubectl Commands](commands.md) covers each in detail.

**✅ Safe (Read-Only) - Use these freely to explore:**

```bash title="View resources (safe to run)"
# See what's running
kubectl get pods
kubectl get deployments
kubectl get services

# Get detailed info about a resource
kubectl describe pod <pod-name>

# View application logs
kubectl logs <pod-name>

# Check which context you're in
kubectl config current-context
```

**⚠️ Caution (Modifies Resources) - Double-check before running:**

```bash title="Modify resources (check your context first)"
# Apply configuration from a file (the primary way to create or update resources)
kubectl apply -f my-app.yaml

# Open a shell inside a running container
kubectl exec -it <pod-name> -- sh   # (1)!
```

1. `exec` runs a command inside a live container, with the container's access to its data and secrets, so treat it as a change, not a read. Many images include `sh` but not `bash`.

**🚨 DANGER (Destructive) - Always verify context and namespace:**

```bash title="Delete resources (DANGEROUS - cannot be undone)"
# Delete one resource by name
kubectl delete deployment my-app

# Delete every Pod carrying a label (-l selects by label)
kubectl delete pods -l app=my-app   # (1)!

# NEVER run these without explicit instruction:
# kubectl delete --all
# kubectl delete namespace <name>
```

1. A label selector can match far more than you expect. Run the same selector with `kubectl get pods -l app=my-app` first and read the list.

---

## Practice Exercise

The exercise runs the whole setup end to end, on your own machine and cluster.

??? question "Exercise: Verify Your Setup"
    Complete these steps to verify you're ready:

    1. Install `kubectl` for your operating system (see tabs above)
    2. Follow the authentication method your company uses (Cloud Provider, OIDC, or Certificate tabs above)
    3. Run `kubectl cluster-info` successfully
    4. Run `kubectl get pods` (even if it says "No resources found")
    5. Check your current namespace
    6. Confirm you're allowed to create Deployments there

    ??? tip "Solution"
        ```bash title="Verify your kubectl setup"
        # 1. Check kubectl is installed
        kubectl version --client

        # 2. Verify kubeconfig exists
        ls ~/.kube/config  # Linux/Mac
        # Windows (PowerShell): Test-Path "$env:USERPROFILE\.kube\config"

        # 3. Test cluster connection
        kubectl cluster-info

        # 4. Test namespace access
        kubectl get pods

        # 5. See current context and namespace
        kubectl config get-contexts
        kubectl config view --minify | grep namespace

        # 6. Check you can deploy
        kubectl auth can-i create deployments
        ```

        **Success looks like:**

        - `kubectl cluster-info` shows the cluster address
        - `kubectl get pods` returns (even if empty)
        - `kubectl auth can-i create deployments` answers `yes`
        - No "Unauthorized" or "Forbidden" errors

---

## Quick Recap

The commands from this article, in the order you'll first need them:

| Task | Command |
|------|---------|
| **Install kubectl** | `brew install kubectl` (macOS) |
| **Verify connection** | `kubectl cluster-info` |
| **List pods** | `kubectl get pods` |
| **Check a permission** | `kubectl auth can-i create deployments` |
| **Switch context** | `kubectl config use-context <name>` |
| **Set namespace** | `kubectl config set-context --current --namespace=<ns>` |

## What's Next?

With `kubectl` connected, your namespace set and `kubectl auth can-i create deployments` answering `yes`, everything is in place to deploy.

**Next:** [Your First Deployment](first_deploy.md) - Deploy a simple web application and see it run in Kubernetes.

---

## Further Reading

### Official Documentation

- [Install kubectl](https://kubernetes.io/docs/tasks/tools/) - Installation for all platforms
- [Configure kubectl](https://kubernetes.io/docs/tasks/tools/install-kubectl-linux/#verify-kubectl-configuration) - kubeconfig setup
- [kubectl Cheat Sheet](https://kubernetes.io/docs/reference/kubectl/cheatsheet/) - Command reference

### Authentication Methods

- [Kubernetes Authentication](https://kubernetes.io/docs/reference/access-authn-authz/authentication/) - Official authentication overview
- [AWS EKS Authentication](https://docs.aws.amazon.com/eks/latest/userguide/cluster-auth.html) - IAM integration with EKS
- [GKE `kubectl` Access](https://cloud.google.com/kubernetes-engine/docs/how-to/cluster-access-for-kubectl) - Configuring `kubectl` for GKE clusters
- [AKS Authentication with kubelogin](https://learn.microsoft.com/en-us/azure/aks/kubelogin-authentication) - Microsoft Entra ID sign-in for AKS
- [GKE auth plugin change](https://cloud.google.com/kubernetes-engine/docs/deprecations/auth-plugin) - Why `gke-gcloud-auth-plugin` is required

### Deep Dives

- [Understanding kubeconfig](https://kubernetes.io/docs/concepts/configuration/organize-cluster-access-kubeconfig/) - Configuration file format
- [kubectl Context and Configuration](https://kubernetes.io/docs/reference/kubectl/cheatsheet/#kubectl-context-and-configuration) - Managing contexts

### Related Learning

- [Getting Access](https://linux.bradpenney.io/day_one/getting_access/) - The same first-day step on the Linux site: getting credentials and connecting to a server over SSH

