---
date: "2026-02-08 15:51"
title: Essential kubectl Commands - A Developer's Cheat Sheet
description: The everyday kubectl commands for inspecting, changing and debugging Pods, Deployments and Services, each labeled by risk, with real output.
---
# Essential kubectl Commands

!!! tip "Part of Day One: Getting Started"
    This is the fourth article in [Day One: Getting Started](../overview.md). If you haven't deployed anything yet, do [Your First Deployment](first_deploy.md) first.

`kubectl` has dozens of subcommands and hundreds of flags, but everyday work with an application uses a small, stable set: a few to look, a few to change things, and a few to find out why something broke. This article groups that set by what you're trying to do, shows the output each command really prints, and labels every one by what it can change.

!!! info "What You'll Learn"
    By the end of this article, you'll know:

    - The read-only commands for seeing what's running and why
    - The commands that change resources, and how to preview a change first
    - The troubleshooting commands for a failing release or a failing app
    - The flags that narrow, reformat and follow output
    - Which commands are read-only, which change things, and which destroy them

## The Daily Commands

Read-only commands come first because they can't change anything: you can run them as often as you like, in any namespace you're allowed to read.

<figure markdown>
![A Pod in the center with four read-only commands around it. kubectl get lists what exists and whether it is running. kubectl describe shows the detail plus recent events. kubectl logs shows what the application printed. kubectl explain gives built-in documentation for any field. None of them change anything, so they are safe to run as often as you like.](../../images/kubectl_commands/read_only.svg){ width="900" }
<figcaption>Four ways to look at the same thing. Reach for these first: they never change anything.</figcaption>
</figure>

Each answers a different question, so pick the tab for the one you have:

=== "kubectl get"

    ### Get (Viewing Resources)

    The `kubectl get` command lists resources. This is usually your first step when checking on deployments, debugging issues, or just seeing what's running.

    ```bash title="List Pods"
    kubectl get pods
    # NAME                        READY   STATUS    RESTARTS   AGE
    # my-app-7c5ddbdf54-2xkqn     1/1     Running   0          5m
    # my-app-7c5ddbdf54-8mz4p     1/1     Running   0          5m
    ```

    ```bash title="List Deployments"
    kubectl get deployments
    kubectl get deploy  # Short form
    # NAME      READY   UP-TO-DATE   AVAILABLE   AGE
    # my-app    3/3     3            3           10m
    ```

    ```bash title="List Services"
    kubectl get services
    kubectl get svc  # Short form
    # NAME         TYPE        CLUSTER-IP      EXTERNAL-IP   PORT(S)   AGE
    # my-app-svc   ClusterIP   10.96.45.123    <none>        80/TCP    10m
    ```

    ```bash title="List Everything in Namespace"
    kubectl get all
    # Shows pods, services, deployments, replicasets
    ```

    ```bash title="Get More Details"
    kubectl get pods -o wide
    # NAME                        READY   STATUS    RESTARTS   AGE   IP           NODE
    # my-app-7c5ddbdf54-2xkqn     1/1     Running   0          5m    10.244.1.5   worker-1
    ```

    ✅ **Safe:** Read-only

=== "kubectl describe"

    ### Describe (Detailed Info)

    When `kubectl get` shows something's wrong, `kubectl describe` usually shows **why**. It combines the object's settings, its current status, and its recent **events**: short messages the cluster records as things happen to an object.

    ```bash title="Describe a Pod"
    kubectl describe pod my-app-7c5ddbdf54-2xkqn
    # Name:             my-app-7c5ddbdf54-2xkqn
    # Namespace:        dev-yourteam
    # Node:             worker-1/192.168.1.10
    # Status:           Running
    # IP:               10.244.1.5
    # Containers:
    #   nginx:
    #     Image:          nginx:1.21
    #     Port:           80/TCP
    #     State:          Running
    # Events:
    #   Type    Reason     Age   From               Message
    #   ----    ------     ----  ----               -------
    #   Normal  Scheduled  5m    default-scheduler  Successfully assigned dev-yourteam/my-app-7c5ddbdf54-2xkqn to worker-1
    #   Normal  Pulled     5m    kubelet            Container image "nginx:1.21" already present on machine
    #   Normal  Created    5m    kubelet            Created container: nginx
    #   Normal  Started    5m    kubelet            Started container nginx
    ```

    Read the Events section at the bottom first: failed image pulls, scheduling problems and crashed containers all show up there. Events are kept for about an hour, so an old failure may no longer be listed.

    ✅ **Safe:** Read-only

=== "kubectl logs"

    ### Logs (Application Output)

    The `kubectl logs` command shows what your application wrote to standard output and standard error: the same thing `podman logs` or `docker logs` shows for a container on your own machine.

    ```bash title="View Pod Logs"
    kubectl logs my-app-7c5ddbdf54-2xkqn
    # 192.168.1.100 - - [12/Feb/2026:14:23:11 +0000] "GET / HTTP/1.1" 200
    # 192.168.1.101 - - [12/Feb/2026:14:23:15 +0000] "GET /health HTTP/1.1" 200
    ```

    ```bash title="Follow Logs in Real-Time"
    kubectl logs -f my-app-7c5ddbdf54-2xkqn
    # Like tail -f - keeps running and shows new log lines as they appear
    # Press Ctrl+C to stop
    ```

    ```bash title="Last N Lines"
    kubectl logs --tail=50 my-app-7c5ddbdf54-2xkqn
    # Shows only the last 50 lines
    ```

    ```bash title="Multi-Container Pod"
    kubectl logs my-app-7c5ddbdf54-2xkqn -c nginx
    # When a pod has multiple containers, specify which one
    ```

    ```bash title="Any Pod of a Deployment"
    kubectl logs deployment/my-app
    # kubectl picks one of the Deployment's Pods for you
    ```

    ✅ **Safe:** Read-only

=== "kubectl explain"

    ### Explain (Documentation)

    The `kubectl explain` command prints the documentation for any resource type and any field in it. It reads the schema from your cluster's API server, so the answer matches the Kubernetes version you're actually running.

    ```bash title="Explain a Resource Type"
    kubectl explain pods
    # KIND:       Pod
    # VERSION:    v1
    #
    # DESCRIPTION:
    #     Pod is a collection of containers that can run on a host...
    ```

    ```bash title="Drill Down into Fields"
    kubectl explain pods.spec
    # Shows all fields under spec

    kubectl explain pods.spec.containers
    # Shows container-specific fields

    kubectl explain pods.spec.containers.resources
    # Shows resource request/limit fields
    ```

    ```bash title="Explain Other Resources"
    kubectl explain deployments
    kubectl explain services
    kubectl explain configmaps
    # Works for ANY Kubernetes resource
    ```

    When you're writing YAML and can't remember a field name, `kubectl explain` answers faster than a search engine, and for your cluster's exact version.

    ✅ **Safe:** Read-only; it only reads the API schema

---

Typing `kubectl` hundreds of times a day is worth shortening. The shortcuts below are optional, and each is one line in your shell's startup file.

??? tip "Shortcuts: aliases, tab completion, default namespace"
    **Shell aliases for the commands you run constantly:**

    === "bash/zsh (Linux/Mac)"

        ```bash title="Add to ~/.bashrc or ~/.zshrc"
        alias k=kubectl
        alias kgp='kubectl get pods'
        alias kgd='kubectl get deployments'
        alias kgs='kubectl get svc'
        alias kga='kubectl get all'
        alias kd='kubectl describe'
        alias kl='kubectl logs'
        alias kaf='kubectl apply -f'
        ```

        There's deliberately no alias for `delete`: a destructive command should take a little longer to type.

        After adding these, run `source ~/.bashrc` (or `source ~/.zshrc`), then you can use `k get pods` instead of `kubectl get pods`.

    === "PowerShell (Windows)"

        ```powershell title="Add to your PowerShell profile"
        # Find your profile location:
        # $PROFILE

        # Edit your profile (creates if missing):
        # notepad $PROFILE

        # Add these:
        Set-Alias -Name k -Value kubectl
        function kgp { kubectl get pods $args }
        function kgd { kubectl get deployments $args }
        function kgs { kubectl get svc $args }
        function kga { kubectl get all $args }
        function kd { kubectl describe $args }
        function kl { kubectl logs $args }
        function kaf { kubectl apply -f $args }
        ```

        After adding these, restart PowerShell, then you can use `k get pods` instead of `kubectl get pods`.

        To reload the profile without restarting, run `. $PROFILE`.

    **Enable kubectl autocomplete** for tab completion of commands and resource names:

    === "bash"

        ```bash title="Add to ~/.bashrc"
        # Enable kubectl autocompletion
        source <(kubectl completion bash)

        # If using alias 'k', add completion for it:
        complete -o default -F __start_kubectl k
        ```

        After adding, run `source ~/.bashrc` or restart your terminal.

    === "zsh"

        ```bash title="Add to ~/.zshrc"
        # Enable kubectl autocompletion (aliases such as 'k' work automatically)
        source <(kubectl completion zsh)
        ```

        After adding, run `source ~/.zshrc` or restart your terminal. If zsh reports `command not found: compdef`, add `autoload -Uz compinit && compinit` above that line.

    === "PowerShell"

        ```powershell title="Add to your PowerShell profile"
        # Enable kubectl autocompletion
        kubectl completion powershell | Out-String | Invoke-Expression
        ```

        After adding, restart PowerShell or run `. $PROFILE`.

    **With autocomplete enabled:** Press `Tab` while typing commands:

    - `kubectl get po` + `Tab` → `kubectl get pods`
    - `kubectl describe pod my-app-` + `Tab` → shows matching pod names
    - `kubectl -n ` + `Tab` → shows available namespaces

    **A default namespace** saves typing `-n` on every command; [Getting kubectl Access](access.md#step-2-check-your-namespace) sets one, and its [Switching Contexts](access.md#switching-contexts) section covers moving between clusters.

---

## Deployment Commands

The next commands **change what's running**. In your own dev namespace the blast radius is your own work, but each one acts the moment you press Enter. The figure shows the rule that keeps changes manageable: the file is the record, and the cluster is made to match it.

<figure markdown>
![On the left, deployment.yaml, kept in Git, says replicas: 3. kubectl apply makes the cluster on the right match the file: 3 Pods. kubectl scale changes the cluster but not the file, so the next apply resets it; it is break-glass only. kubectl delete removes resources with no confirmation.](../../images/kubectl_commands/file_is_truth.svg){ width="900" }
<figcaption>Change the file, then apply it. Anything you change in the cluster directly, the next <code>apply</code> undoes.</figcaption>
</figure>

=== "kubectl apply"

    ### Apply (Create/Update Resources)

    The `kubectl apply` command is how you deploy applications. It reads YAML files and creates or updates resources to match what's in the file.

    ```bash title="Apply a Single File"
    kubectl apply -f deployment.yaml
    # deployment.apps/my-app created
    ```

    **Example YAML that `kubectl apply` reads:**

    ```yaml title="deployment.yaml" linenums="1"
    apiVersion: apps/v1  # (1)!
    kind: Deployment  # (2)!
    metadata:
      name: my-app  # (3)!
    spec:
      replicas: 3  # (4)!
      selector:
        matchLabels:
          app: my-app
      template:
        metadata:
          labels:
            app: my-app  # (5)!
        spec:
          containers:
          - name: nginx
            image: nginx:1.21  # (6)!
            ports:
            - containerPort: 80
            resources:
              requests:
                cpu: 50m
                memory: 64Mi
              limits:
                memory: 128Mi
    ```

    1. The API group and version that defines Deployments
    2. A Deployment manages ReplicaSets, which manage Pods
    3. Must be unique among Deployments in the namespace
    4. How many Pods to keep running
    5. The label that connects the Deployment, its Pods and any Service selecting them
    6. **Pin a version**; `:latest` changes underneath you

    [Your First Deployment](first_deploy.md#understanding-the-yaml) walks through every field, including `resources`.

    ```bash title="Apply All Files in Directory"
    kubectl apply -f ./configs/
    # deployment.apps/my-app created
    # service/my-app-svc created
    # configmap/my-app-config created
    ```

    `apply` also accepts a URL (`kubectl apply -f https://…`), which applies whatever that address serves at that moment. Download and read the file first; then you know what you applied.

    **How it works:** `kubectl apply` is declarative: it compares the file with what's in the cluster and creates, updates or leaves alone each object to match. Running it twice with the same file changes nothing the second time.

    **Preview first.** `kubectl diff` shows exactly what `apply` would change, without changing anything:

    ```bash title="Preview a change"
    kubectl diff -f deployment.yaml
    # (abridged: the real output is a unified diff of the whole object)
    # -  replicas: 3
    # +  replicas: 5
    ```

    No output means nothing would change. `diff` asks the API server to work out the result, so it also catches changes the server itself would make.

    In many production clusters nobody runs `apply` by hand: you commit the file to Git and a GitOps controller applies it. [What Is GitOps?](https://gitops.bradpenney.io/day_one/what_is_gitops/) explains the pattern.

    ⚠️ **Caution:** Creates or modifies resources. Any change to the Pod template (image, environment variables, resources) replaces the running Pods through a rolling update

=== "kubectl delete"

    ### Delete (Remove Resources)

    The `kubectl delete` command removes resources. There's no "Are you sure?" prompt and no undo.

    ```bash title="Delete by File"
    kubectl delete -f deployment.yaml
    # deployment.apps "my-app" deleted
    # Removes everything defined in that YAML file
    ```

    ```bash title="Delete by Resource Name"
    kubectl delete deployment my-app
    # deployment.apps "my-app" deleted
    # Also deletes the ReplicaSet and all Pods it manages

    kubectl delete pod my-app-7c5ddbdf54-2xkqn
    # pod "my-app-7c5ddbdf54-2xkqn" deleted
    # The ReplicaSet immediately creates a replacement Pod
    ```

    Deleting one Pod of a Deployment is a quick way to restart just that Pod: its ReplicaSet notices the shortfall and creates a replacement, with a new name. To restart them all, `kubectl rollout restart` (in the Troubleshooting section) replaces them gradually instead.

    ```bash title="Delete by Label"
    kubectl get all -l app=my-app      # see what matches first
    kubectl delete all -l app=my-app   # then delete it
    ```

    Despite its name, `all` covers only the common workload types (Pods, Services, Deployments, ReplicaSets and a few more), not ConfigMaps, Secrets or PersistentVolumeClaims.

    !!! warning "Check Where You Are"
        `kubectl delete` acts on your current context and namespace, and nothing about being "in dev" stops it reaching further. If your context points at a production cluster, or you add `-n production`, the command deletes there, as far as your permissions allow. Run `kubectl config current-context` and check your namespace before deleting anything.

    🚨 **DANGER:** Permanently deletes resources, with no confirmation prompt

=== "Scaling"

    ### Scaling (Adjust Replicas)

    ⚠️ **Caution:** Scaling changes running resources; check your context and namespace first.

    Scale by changing `replicas:` in the file and applying it, so the file stays the record of what should run.

    Edit `deployment.yaml` to change `replicas: 3` to `replicas: 5`, then:

    ```bash title="Apply Updated Replicas"
    kubectl apply -f deployment.yaml
    # deployment.apps/my-app configured
    ```

    ```bash title="Watch Pods Start"
    kubectl get pods --watch
    # NAME                     READY   STATUS    RESTARTS   AGE
    # my-app-7c5ddbdf54-2xkqn  1/1     Running   0          5m
    # my-app-7c5ddbdf54-8mz4p  1/1     Running   0          5m
    # my-app-7c5ddbdf54-kx9qw  1/1     Running   0          5m
    # my-app-7c5ddbdf54-p2mzn  0/1     Pending   0          1s   ← new
    # my-app-7c5ddbdf54-w4r7t  0/1     Pending   0          1s   ← new
    ```

    !!! tip "Break-glass only: `kubectl scale`"
        `kubectl scale deployment my-app --replicas=5` changes the cluster directly and leaves the file behind, so the next `kubectl apply` of the old file sets the count back. Use it only in an emergency, and update the file straight afterwards.

---

## Troubleshooting Commands

When something is wrong, these commands find out where. The figure is the order to use them in: first ask whether the latest release finished, then whether the app answers when you reach it directly.

<figure markdown>
![A triage tree. First, kubectl rollout status: did the latest release finish? If not, it is a bad release: kubectl rollout undo rolls back, then fix the YAML. If it finished, kubectl port-forward tests whether the app answers directly. If it does not, the app itself is failing: look inside with kubectl logs or kubectl exec. If it does, the app is fine and the problem is in front of it, in the Service or Ingress. Investigation commands are green; rollout undo is amber because it changes the cluster, so commit the fix to your YAML afterwards.](../../images/kubectl_commands/triage.svg){ width="900" }
<figcaption>Two questions split most problems three ways: a bad release, a broken app, or something in front of the app.</figcaption>
</figure>

=== "kubectl port-forward"

    ### Port Forward (Local Access)

    The `kubectl port-forward` command opens a tunnel from a port on your laptop, through the API server, to a Pod in the cluster. Nothing is exposed to anyone else, which makes it the standard way to check an app that has no public address.

    ```bash title="Forward Pod Port to localhost"
    kubectl port-forward pod/my-app-7c5ddbdf54-2xkqn 8080:80
    # Forwarding from 127.0.0.1:8080 -> 80
    # Now open http://localhost:8080 in your browser
    # Press Ctrl+C to stop forwarding
    ```

    ```bash title="Forward Service Port"
    kubectl port-forward service/my-app-svc 8080:80
    # kubectl picks one of the Service's Pods and forwards to it
    ```

    Naming the Service saves looking up a Pod name, but the tunnel still goes to **one** Pod, chosen when the command starts. If that Pod is deleted or replaced, the session ends and you run the command again ([`kubectl port-forward` reference](https://kubernetes.io/docs/reference/kubectl/generated/kubectl_port-forward/)).

    **When to use this:**

    - Testing an application before creating an Ingress
    - Accessing an internal service (an admin UI or metrics endpoint) that isn't publicly exposed
    - Debugging connectivity issues

    ✅ **Safe:** Changes nothing in the cluster; the tunnel exists only while the command runs

=== "kubectl exec"

    ### Exec (Shell Into Pod)

    The `kubectl exec` command runs a command inside a running container, much as SSH runs one on a remote server. It's the tool for questions logs can't answer: is the config file really mounted, can this container reach that service?

    ??? danger "Why exec is often restricted"
        **Many companies restrict `kubectl exec`, especially in production.** Here's why:

        **You're inside the cluster network:** Once you `exec` into a Pod, you have network access to:

        - Internal services (databases, APIs, message queues)
        - Other pods in the same namespace
        - Potentially other namespaces (depending on network policies)
        - Secrets mounted as environment variables or files

        **An attacker with `exec` access can:**

        - Exfiltrate sensitive data from databases
        - Access internal APIs that should be isolated
        - Pivot to other systems within the cluster
        - Read mounted secrets and credentials

        The permission is `pods/exec` in RBAC, so it can be granted in dev and withheld in production. A `Forbidden` error for `exec` is usually that policy working as intended.

        **Alternatives to consider:**

        - `kubectl logs` answers most questions without entering the container
        - Metrics and traces built into the app answer the rest without anyone logging in
        - `kubectl debug` attaches a temporary debugging container to a running Pod (an *ephemeral container*, stable since Kubernetes 1.25), so the application's own image needs no debugging tools; it needs its own permission, and the [Debug Running Pods](https://kubernetes.io/docs/tasks/debug/debug-application/debug-running-pod/) guide shows it
        - Temporary elevated access, through whatever approval process your company uses

    ```bash title="Run a Single Command"
    kubectl exec my-app-7c5ddbdf54-2xkqn -- ls /usr/share/nginx/html
    # 50x.html
    # index.html
    ```

    ```bash title="Interactive Shell"
    kubectl exec -it my-app-7c5ddbdf54-2xkqn -- sh
    # Opens a shell inside the container; type exit to leave
    # Many images include sh but not bash
    ```

    ```bash title="Multi-Container Pod"
    kubectl exec -it my-app-7c5ddbdf54-2xkqn -c nginx -- sh
    # Specify container name when pod has multiple containers
    ```

    ```bash title="If Exec is Blocked"
    kubectl exec my-app-7c5ddbdf54-2xkqn -- sh
    # Error from server (Forbidden): pods "my-app-7c5ddbdf54-2xkqn" is forbidden:
    # User "your-username" cannot create resource "pods/exec" in API group "" in the namespace "dev"
    ```

    **Typical uses, where you have `exec` access:**

    - Check that config files are mounted where the app expects them
    - Test network connectivity to another service (with whatever tools the image has)
    - Check environment variables (`env`)
    - Inspect file permissions

    ⚠️ **Caution:**

    - Anything you change in the container's filesystem is lost when the container restarts, and never reaches the file you deploy from
    - You act with the container's network access and its mounted secrets
    - `exec` sessions can be audited; use them in dev and test, and in production only when your company's process allows it

=== "kubectl rollout"

    ### Rollout (Manage Deployments)

    The `kubectl rollout` commands watch, list and reverse Deployment updates.

    ```bash title="Check Rollout Status"
    kubectl rollout status deployment/my-app
    # Waiting for deployment "my-app" rollout to finish: 1 out of 3 new replicas updated...
    # deployment "my-app" successfully rolled out
    ```

    ```bash title="View Rollout History"
    kubectl rollout history deployment/my-app
    # REVISION  CHANGE-CAUSE
    # 1         <none>
    # 2         <none>
    # 3         image updated to nginx 1.22
    ```

    Each change to the Pod template creates a new revision. `CHANGE-CAUSE` is copied from the Deployment's `kubernetes.io/change-cause` annotation; set it in your file's `metadata.annotations` and the history explains itself. Without it the column says `<none>`. Older guides use the `--record` flag to fill it in, but that flag is deprecated ([Deployment docs](https://kubernetes.io/docs/concepts/workloads/controllers/deployment/#checking-rollout-history-of-a-deployment)).

    ```bash title="Rollback to Previous Version"
    kubectl rollout undo deployment/my-app
    # deployment.apps/my-app rolled back
    # A rolling update back to the previous revision's Pod template
    ```

    ```bash title="Rollback to Specific Revision"
    kubectl rollout undo deployment/my-app --to-revision=2
    # deployment.apps/my-app rolled back
    ```

    ```bash title="Restart Deployment"
    kubectl rollout restart deployment/my-app
    # deployment.apps/my-app restarted
    # Replaces every Pod through a rolling update
    ```

    `restart` works by stamping a timestamp annotation onto the Pod template, which is a real change to the Deployment and starts a rollout. It's how Pods pick up a changed ConfigMap or Secret that they read only at startup.

    `undo` and `restart` change the cluster without changing your file. After an `undo`, fix the file to match, or the next `apply` brings the bad version back.

    ⚠️ **Caution:** `undo` and `restart` replace running Pods; `status` and `history` only read

---

## Useful Flags

These flags work with most `kubectl` commands: they pick the namespace, change the output format, filter by label, and follow changes live.

=== "Namespace"

    ### Namespace

    By default, `kubectl` commands operate on your current namespace. These flags name another one, if your permissions allow it:

    ```bash title="Specific Namespace"
    kubectl get pods -n other-namespace
    # Shows pods in 'other-namespace' instead of current namespace
    ```

    ```bash title="All Namespaces"
    kubectl get pods --all-namespaces
    kubectl get pods -A  # Short form
    # Shows pods from all namespaces (if you have permission)
    ```

=== "Output Formats"

    ### Output Formats

    Get resources in different formats for parsing, saving, or detailed inspection:

    ```bash title="YAML Output"
    kubectl get pod my-app-7c5ddbdf54-2xkqn -o yaml
    # Shows complete pod definition in YAML
    # Great for seeing every field and current values
    ```

    ```bash title="JSON Output"
    kubectl get pod my-app-7c5ddbdf54-2xkqn -o json
    # Same as YAML but in JSON format
    # Useful for scripting with jq
    ```

    ```bash title="Custom Columns"
    kubectl get pods -o custom-columns=NAME:.metadata.name,STATUS:.status.phase,IP:.status.podIP
    # NAME                        STATUS    IP
    # my-app-7c5ddbdf54-2xkqn     Running   10.244.1.5
    ```

=== "Labels"

    ### Labels

    Labels are key/value pairs attached to resources, and the way Kubernetes objects find each other: Deployments find their Pods by label, and so do Services.

    ```bash title="Filter by Label"
    kubectl get pods -l app=nginx
    # Shows only pods with label app=nginx

    kubectl get pods -l app=nginx,environment=prod
    # Multiple labels (AND condition)
    ```

    ```bash title="Show Labels"
    kubectl get pods --show-labels
    # NAME                        READY   STATUS    LABELS
    # my-app-7c5ddbdf54-2xkqn     1/1     Running   app=nginx,pod-template-hash=7c5ddbdf54
    ```

    ```bash title="Trace Label Matching (Troubleshooting)"
    # 1. Check what label your Service is looking for
    kubectl get service my-app-svc -o jsonpath='{.spec.selector}'
    # {"app":"nginx"}

    # 2. Check if your Pods have that label
    kubectl get pods -l app=nginx
    # If empty, labels don't match!

    # 3. Check which Pods the Service found
    kubectl get endpointslices -l kubernetes.io/service-name=my-app-svc
    # ENDPOINTS lists Pod IPs; <unset> means the selector matches no Pods
    ```

    !!! tip "Understanding Labels"
        A Service whose selector matches no Pods is accepted without complaint and sends traffic nowhere, so a label mismatch is one of the first things to check when a Service doesn't answer. [Your First Deployment](first_deploy.md#your-first-deployment) has a diagram of the matching, and [Understanding What Happened](understanding.md#labels-the-glue) explains it in full.

=== "Watch"

    ### Watch

    `--watch` keeps the command running and prints each change as it happens:

    ```bash title="Watch for Changes"
    kubectl get pods --watch
    kubectl get pods -w  # Short form
    # Shows initial list, then updates as pods start/stop/change
    # Press Ctrl+C to stop watching
    ```

**Combine flags:** You can use multiple flags together, like `kubectl get pods -n dev -l app=nginx -o wide --watch`

---

## Command Cheat Sheet

The ten commands from this article you'll reach for most, with their risk labels:

| Task | Command | Safety |
|------|---------|--------|
| **List pods** | `kubectl get pods` | ✅ Safe |
| **Pod details** | `kubectl describe pod <name>` | ✅ Safe |
| **Pod logs** | `kubectl logs <name>` | ✅ Safe |
| **Get docs** | `kubectl explain <resource>` | ✅ Safe |
| **Preview a change** | `kubectl diff -f file.yaml` | ✅ Safe |
| **Create or update** | `kubectl apply -f file.yaml` | ⚠️ Caution |
| **Watch a rollout** | `kubectl rollout status deployment/<name>` | ✅ Safe |
| **Port forward** | `kubectl port-forward service/<name> 8080:80` | ✅ Safe |
| **Shell in pod** | `kubectl exec -it <name> -- sh` | ⚠️ Caution |
| **Rollback** | `kubectl rollout undo deployment/<name>` | ⚠️ Caution |
| **Delete resources** | `kubectl delete -f file.yaml` | 🚨 Danger |

---

## Real-World Workflows

Three situations that come up every week, and the commands for each, in order.

=== "Debugging a Broken Pod"

    ### Debugging a Broken Pod

    When you see a pod with status `CrashLoopBackOff`, `Error`, or `ImagePullBackOff`:

    ```bash title="1. Identify the Problem Pod"
    kubectl get pods
    # NAME                        READY   STATUS             RESTARTS   AGE
    # my-app-7c5ddbdf54-2xkqn     0/1     CrashLoopBackOff   5          3m
    ```

    ```bash title="2. Check Events"
    kubectl describe pod my-app-7c5ddbdf54-2xkqn
    # Look at the Events section at the bottom
    # Common errors:
    # - "ImagePullBackOff" → wrong image name or tag, or no permission to pull
    # - "CrashLoopBackOff" → the container keeps exiting; the logs say why
    # - "Pending" + "Insufficient cpu/memory" → no node has room for the requests
    ```

    ```bash title="3. Check Application Logs"
    kubectl logs my-app-7c5ddbdf54-2xkqn
    # See what the application printed before crashing

    # If it restarted multiple times, check previous logs:
    kubectl logs my-app-7c5ddbdf54-2xkqn --previous
    ```

    ```bash title="4. Shell Into Pod (if it's running and you have exec access)"
    kubectl exec -it my-app-7c5ddbdf54-2xkqn -- sh
    # Investigate filesystem, test connections, check config
    ```

=== "Deploying an Update"

    ### Deploying an Update

    A new version goes out by changing the file, previewing, applying, and watching:

    ```bash title="1. Edit Your YAML"
    # Update the image version in deployment.yaml
    # image: nginx:1.21 → image: nginx:1.22
    ```

    ```bash title="2. Preview, Then Apply"
    kubectl diff -f deployment.yaml
    # Shows the image line changing, and nothing else
    kubectl apply -f deployment.yaml
    # deployment.apps/my-app configured
    ```

    ```bash title="3. Watch the Rollout"
    kubectl rollout status deployment/my-app
    # Waiting for deployment "my-app" rollout to finish...
    # deployment "my-app" successfully rolled out
    ```

    ```bash title="4. Verify Pods are Running"
    kubectl get pods
    # All pods should show STATUS: Running and READY: 1/1
    ```

    ```bash title="5. If Something Broke, Rollback"
    kubectl rollout undo deployment/my-app
    # deployment.apps/my-app rolled back
    # Rolls back to the previous revision; then set the image in the file back too
    ```

=== "Checking Application Health"

    ### Checking Application Health

    Quick health check workflow:

    ```bash title="1. Check All Resources"
    kubectl get all
    # See pods, services, deployments, replicasets at once
    ```

    ```bash title="2. Verify Pods are Running"
    kubectl get pods
    # All should be Running with correct READY count
    ```

    ```bash title="3. Check the Service Found the Pods"
    kubectl get endpointslices -l kubernetes.io/service-name=my-app-svc
    # ENDPOINTS should list one address per ready Pod
    ```

    ```bash title="4. Test Connectivity"
    kubectl port-forward service/my-app-svc 8080:80
    # Forwarding from 127.0.0.1:8080 -> 80

    # Open http://localhost:8080 in your browser
    # If it answers, the app and the Service in front of it are working
    ```

---

## Real-World Pitfalls

These catch out experienced users as often as new ones, because each command looks harmless when you type it.

=== "Wrong Namespace"

    ### The Wrong Namespace Trap

    The classic mistake is running a command in the wrong place: the wrong namespace, or the wrong cluster entirely.

    ```bash title="Check Where You Are"
    kubectl config current-context
    # company-dev
    kubectl config view --minify | grep namespace
    #     namespace: dev
    ```

    **You think you're in `dev`, but your context points at production.** This leads to:

    - Deleting production pods by accident
    - Deploying test code to production
    - Scaling down production deployments

    **Protection:** Show the context in your shell prompt, keep production in a separate kubeconfig file, and check before anything destructive. [Getting kubectl Access: Context Safety](access.md#context-safety) sets these up.

=== "--all Flag Danger"

    ### The `--all` Flag Danger

    Two flags widen a command's reach: `--all` selects every object of the type, and `-A` (short for `--all-namespaces`) extends it to every namespace.

    ```bash title="Dangerous: Affects ALL Namespaces"
    kubectl delete pods --all -A
    # 🚨 DELETES EVERY POD IN EVERY NAMESPACE YOU HAVE ACCESS TO

    kubectl get pods -A
    # ✅ Safe - just lists pods across all namespaces
    ```

    **Rule:** with `get` and `describe`, these flags only widen what you see. With `delete`, they widen what you destroy.

=== "Label Selectors"

    ### The `-l` Label Selector Trap

    A label selector matches every object carrying that label, including ones another team or tool created with the same common label (`app=web` is a frequent collision). The habit from the delete tab applies every time: run the selector with `get`, read the list, then `delete`.

    ```bash title="Safe Testing Pattern"
    # 1. See what matches
    kubectl get all -l app=my-app

    # 2. If it looks right, then delete
    kubectl delete all -l app=my-app
    ```

=== "kubectl apply Risks"

    ### The `kubectl apply` Isn't Always Safe

    `kubectl apply` is predictable, but a small edit can still disrupt a running app:

    - Changing anything in the Pod template (image, resources, environment) → every Pod is replaced
    - Changing a Service's selector → traffic moves to different Pods, or to none
    - Applying an old copy of the file → undoes whatever changed since

    **Habit:** run `kubectl diff -f` before every `apply`, and read what it says will change.

=== "--previous Flag"

    ### The Forgotten `--previous` Flag

    When debugging crashed pods:

    ```bash title="Current Container vs the One That Crashed"
    kubectl logs crashing-pod-abc123
    # (empty or nearly empty: this container just restarted)

    kubectl logs crashing-pod-abc123 --previous
    # The previous container's output, including the error it died with
    ```

    When a Pod is crash-looping, `--previous` shows the run that actually failed.


---

## Practice Exercises

The exercises use the `my-first-app` Deployment and `my-first-app-svc` Service from [Your First Deployment](first_deploy.md). If you cleaned them up, apply `nginx-deployment.yaml` and `nginx-service.yaml` again first.

??? question "Exercise 1: Explore Your Deployed Application"
    Use the read-only commands to see what's running.

    **Tasks:**

    1. List all pods in your namespace
    2. Get detailed information about one pod
    3. View the logs from that pod
    4. List all services

    **Goal:** Get comfortable with read-only commands.

    ??? tip "Solution"
        ```bash title="1. List All Pods"
        kubectl get pods
        # NAME                            READY   STATUS    RESTARTS   AGE
        # my-first-app-7c5ddbdf54-2xkqn   1/1     Running   0          10m
        # my-first-app-7c5ddbdf54-8mz4p   1/1     Running   0          10m
        ```

        ```bash title="2. Get Detailed Pod Info"
        kubectl describe pod my-first-app-7c5ddbdf54-2xkqn
        # Check the Events section at the bottom
        # Look at Status, IP address, Node assignment
        ```

        ```bash title="3. View Pod Logs"
        kubectl logs my-first-app-7c5ddbdf54-2xkqn
        # nginx access log lines, one per request it has served
        ```

        ```bash title="4. List Services"
        kubectl get svc
        # NAME               TYPE        CLUSTER-IP     EXTERNAL-IP   PORT(S)   AGE
        # my-first-app-svc   ClusterIP   10.96.123.45   <none>        80/TCP    10m
        ```

        **What you practiced:** the four read-only commands (`get pods`, `describe pod`, `logs`, `get svc`) that answer most "what's going on?" questions.

??? question "Exercise 2: Scale Your Application"
    Scale through the file, the way the Deployment Commands section recommends.

    **Tasks:**

    1. Check the current number of replicas
    2. Change the file to 4 replicas, preview the change, and apply it
    3. Watch the new Pods start
    4. Scale back to 2 replicas
    5. Verify the change

    **Goal:** Get comfortable modifying resources safely.

    ??? tip "Solution"
        ```bash title="1. Check Current Replicas"
        kubectl get deployment my-first-app
        # NAME           READY   UP-TO-DATE   AVAILABLE   AGE
        # my-first-app   2/2     2            2           15m
        ```

        ```bash title="2. Scale to 4 Replicas"
        # Edit nginx-deployment.yaml: change replicas: 2 to replicas: 4, then:
        kubectl diff -f nginx-deployment.yaml
        # shows replicas changing from 2 to 4
        kubectl apply -f nginx-deployment.yaml
        # deployment.apps/my-first-app configured
        ```

        ```bash title="3. Watch Pods Being Created"
        kubectl get pods -w
        # Watch as new pods go from Pending → ContainerCreating → Running
        # Press Ctrl+C to stop watching
        ```

        ```bash title="4. Scale Back to 2"
        # Edit nginx-deployment.yaml: change replicas: 4 to replicas: 2, then:
        kubectl apply -f nginx-deployment.yaml
        # deployment.apps/my-first-app configured
        ```

        ```bash title="5. Verify the Change"
        kubectl get pods
        # Two Pods remain; the others show Terminating briefly, then disappear

        kubectl get deployment my-first-app
        # NAME           READY   UP-TO-DATE   AVAILABLE   AGE
        # my-first-app   2/2     2            2           20m
        ```

        **What you practiced:** changing scale through the file, so the file and the cluster never disagree. Scaling up takes as long as the new Pods take to start; scaling down gives the removed Pods a grace period to shut down.

??? question "Exercise 3: Test Connectivity with Port Forwarding"
    Access your application locally without exposing it publicly.

    **Tasks:**

    1. Forward your Service's port 80 to localhost:8080
    2. Test it in your browser or with `curl`
    3. Forward directly to a Pod, then delete that Pod and watch what happens to the forward

    **Goal:** Learn how to test applications before exposing them.

    ??? tip "Solution"
        ```bash title="1. Forward Service Port"
        kubectl port-forward service/my-first-app-svc 8080:80
        # Forwarding from 127.0.0.1:8080 -> 80
        # Forwarding from [::1]:8080 -> 80
        # (Keeps running - don't close the terminal yet)
        ```

        ```bash title="2. Test in Browser"
        # Open a new terminal (don't stop port-forward)
        # Visit http://localhost:8080

        # Or use curl:
        curl http://localhost:8080
        # Should see HTML response from nginx
        ```

        ```bash title="3. Forward to a Specific Pod"
        # Stop the previous port-forward (Ctrl+C)

        # Get a pod name:
        kubectl get pods
        # NAME                            READY   STATUS    RESTARTS   AGE
        # my-first-app-7c5ddbdf54-2xkqn   1/1     Running   0          25m

        # Forward to that specific pod:
        kubectl port-forward pod/my-first-app-7c5ddbdf54-2xkqn 8080:80

        # In a second terminal, delete that Pod:
        kubectl delete pod my-first-app-7c5ddbdf54-2xkqn
        # The forward in the first terminal ends with an error
        ```

        **What you practiced:** a port-forward is a tunnel to one Pod, whether you name the Pod or a Service. When that Pod goes away, the tunnel does too; the Deployment has already started a replacement, and running the command again connects to it.

??? question "Exercise 4: Investigate a Resource Type"
    Use `kubectl explain` to learn about Kubernetes resources without leaving your terminal.

    **Tasks:**

    1. Get documentation for pods
    2. Drill down into pod.spec
    3. Find out what fields are available under containers

    **Goal:** Get comfortable with built-in documentation.

    ??? tip "Solution"
        ```bash title="1. Explain Pods"
        kubectl explain pods
        # KIND:       Pod
        # VERSION:    v1
        #
        # DESCRIPTION:
        #     Pod is a collection of containers that can run on a host...
        ```

        ```bash title="2. Drill Into pod.spec"
        kubectl explain pod.spec
        # KIND:       Pod
        # VERSION:    v1
        #
        # FIELD: spec <PodSpec>
        #
        # DESCRIPTION:
        #     Specification of the desired behavior of the pod...
        # FIELDS:
        #   containers   <[]Container> -required-
        #   volumes      <[]Volume>
        #   ... (many more fields)
        ```

        ```bash title="3. Explore Containers"
        kubectl explain pod.spec.containers
        # FIELD: containers <[]Container>
        # ...
        # FIELDS:
        #   env          <[]EnvVar>
        #   image        <string>
        #   name         <string> -required-
        #   ports        <[]ContainerPort>
        #   resources    <ResourceRequirements>
        #   ... (many more fields)
        ```

        `kubectl explain pod.spec.containers.resources` goes one level further, to the requests and limits fields.

        **What you practiced:** reading the API's own documentation from the terminal, for your cluster's version. `-required-` marks the fields a manifest can't leave out.

??? question "Challenge: Deploy, Break, and Fix"
    **Advanced exercise:** Deploy an application with a mistake in it, then find and fix the mistake.

    **Scenario:** A release goes out with a typo in the image tag. Find and fix it using only `kubectl` and the file.

    **Tasks:**

    1. Create a Deployment whose image tag doesn't exist (`nginx:nonexistent-tag`)
    2. Observe the failure
    3. Diagnose it with `kubectl describe`
    4. Fix the file and apply it again
    5. Verify it's now working

    ??? tip "Solution"
        Save this as `broken-deployment.yaml`:

        ```yaml title="broken-deployment.yaml" linenums="1"
        apiVersion: apps/v1
        kind: Deployment
        metadata:
          name: broken-app
        spec:
          replicas: 2
          selector:
            matchLabels:
              app: broken-app
          template:
            metadata:
              labels:
                app: broken-app
            spec:
              containers:
              - name: nginx
                image: nginx:nonexistent-tag
                ports:
                - containerPort: 80
                resources:
                  requests:
                    cpu: 50m
                    memory: 64Mi
                  limits:
                    memory: 128Mi
        ```

        ```bash title="1. Apply the Broken Deployment"
        kubectl apply -f broken-deployment.yaml
        # deployment.apps/broken-app created
        ```

        ```bash title="2. Observe the Failure"
        kubectl get pods
        # NAME                          READY   STATUS             RESTARTS   AGE
        # broken-app-5f6d9c8b7d-2xkqn   0/1     ImagePullBackOff   0          30s
        # broken-app-5f6d9c8b7d-8mz4p   0/1     ImagePullBackOff   0          30s
        ```

        ```bash title="3. Diagnose with describe"
        kubectl describe pod broken-app-5f6d9c8b7d-2xkqn
        # Events:
        #   Type     Reason   Age   From     Message
        #   ----     ------   ----  ----     -------
        #   Warning  Failed   10s   kubelet  Failed to pull image "nginx:nonexistent-tag": ... not found
        #   Warning  Failed   10s   kubelet  Error: ErrImagePull
        ```

        `kubectl logs` has nothing to show here: the container never started, so it never wrote a line. The events are the evidence.

        ```bash title="4. Fix the Deployment"
        # Edit broken-deployment.yaml and change:
        #   image: nginx:nonexistent-tag
        # to:
        #   image: nginx:1.21
        # Save the file, then reapply:
        kubectl apply -f broken-deployment.yaml
        # deployment.apps/broken-app configured
        ```

        ```bash title="5. Verify It's Fixed"
        kubectl rollout status deployment/broken-app
        # deployment "broken-app" successfully rolled out

        kubectl get pods
        # NAME                          READY   STATUS    RESTARTS   AGE
        # broken-app-7d9f8b6c4f-q4z8n   1/1     Running   0          20s
        # broken-app-7d9f8b6c4f-w2k7m   1/1     Running   0          18s
        ```

        The Pod names changed in the middle: fixing the image changed the Pod template, so the Deployment created a new ReplicaSet (a new hash in the name) and removed the old one's Pods. Delete the exercise with `kubectl delete -f broken-deployment.yaml`.

        **What you practiced:** the loop for a failed release. `get` shows that something is wrong, the Events in `describe` say what, and the fix goes into the file, not the cluster.

---

## Quick Recap

The same commands grouped by job, in the order a working session uses them:

| Category | Command | Purpose |
|----------|---------|---------|
| **Read-Only** | `kubectl get pods` | List all pods |
| **Read-Only** | `kubectl describe pod <name>` | Detailed pod info and events |
| **Read-Only** | `kubectl logs <name>` | Application output |
| **Read-Only** | `kubectl explain <resource>` | Built-in documentation |
| **Deployment** | `kubectl diff -f <file>` | Preview a change |
| **Deployment** | `kubectl apply -f <file>` | Create or update resources |
| **Deployment** | `kubectl delete -f <file>` | Remove what a file created |
| **Troubleshooting** | `kubectl rollout status deployment/<name>` | Did the release finish? |
| **Troubleshooting** | `kubectl port-forward service/<name> 8080:80` | Does the app answer? |
| **Troubleshooting** | `kubectl exec -it <name> -- sh` | Look inside the container |
| **Troubleshooting** | `kubectl rollout undo deployment/<name>` | Roll back a bad release |

Look first, change second: `get`, `describe` and `logs` tell you the state before anything you run alters it.

## What's Next?

These commands show what Kubernetes created. The next article explains what those objects are and why there are so many of them:

**[Understanding What Happened](understanding.md)** - Learn about the Kubernetes architecture, how controllers work, and what all those resources (`Deployment`, `ReplicaSet`, `Pod`, `Service`) actually do behind the scenes.

---

## Further Reading

### Official Documentation

- [kubectl Cheat Sheet](https://kubernetes.io/docs/reference/kubectl/cheatsheet/) - Official quick reference
- [kubectl Command Reference](https://kubernetes.io/docs/reference/kubectl/) - Complete command documentation
- [kubectl Usage Conventions](https://kubernetes.io/docs/reference/kubectl/conventions/) - Best practices and patterns

### Interactive Learning

- [kubectl and Kustomize guides](https://kubectl.docs.kubernetes.io/) - SIG CLI's own guides and references for `kubectl`
- [Kubernetes Tutorials](https://kubernetes.io/docs/tutorials/) - Official tutorials
- [Kubernetes Examples on GitHub](https://github.com/kubernetes/examples) - Real-world YAML examples

### Related Learning

- [Pipes and Redirection](https://linux.bradpenney.io/essentials/pipes_and_redirection/) - The `|` operator behind commands like `kubectl get pods | grep CrashLoop`
- [grep](https://linux.bradpenney.io/essentials/grep/) - Filtering `kubectl` output by pattern, for finding one Pod or event in a busy namespace
- [Reading Logs](https://linux.bradpenney.io/day_one/reading_logs/) - The habit behind `kubectl logs`: find the process, read its output, locate the error

### Related Articles

- [Your First Deployment](first_deploy.md) - How you got here
- [Understanding What Happened](understanding.md) - What's next: understand the architecture

