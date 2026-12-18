---
date: "2026-02-08 15:51"
title: Getting Started with Kubernetes - Day One Guide
description: Developer-focused introduction to Kubernetes. Learn what K8s is, deploy your first application, and use the everyday kubectl commands safely.
---
# Day One: Getting Started with Kubernetes

!!! tip "Where Day One Starts"
    Day One starts from a common position: access to a company's development cluster, an application to deploy, and three questions. What is this? How do I use it? Will I break something?

## Welcome to Kubernetes

Day One answers those three questions. It covers the part of Kubernetes you need to deploy and debug your own application on a cluster someone else runs. Building and operating clusters comes later, in the higher tiers.

!!! info "What You'll Learn"
    By the end of Day One, you'll know how to:

    - **Understand Kubernetes** - What it is, why your company uses it, what problem it solves
    - **Connect to your cluster** - Authentication, contexts, and namespaces
    - **Deploy your first application** - From container image to running Pods
    - **Use essential commands** - The tools you'll use daily for deployment and troubleshooting
    - **Understand what you just did** - What actually happens when you deploy
    - **Explore safely** - Read-only vs. destructive operations, troubleshooting basics

## Your First Day: The Journey

Day One offers two paths, depending on how your team works with Kubernetes:

- **kubectl Path (From Scratch)**: Write YAML manifests (plain-text files describing what should run) and deploy them with `kubectl apply`, using the standard Kubernetes command-line tool
- **Helm Path (Package Manager)**: Helm installs prepackaged bundles of manifests called *charts*. You deploy with `helm install` and customize through a values file instead of editing the manifests

Both paths follow the same pattern and reach the same destination: a running application. Only the tools in the middle differ. The map below shows where the paths split and where they meet again:

<figure markdown>
![A route map of the two Day One paths. Both start the same way: get credentials from your platform team, then connect with a kubeconfig context and check your namespace, which Helm uses too. The route then forks. The kubectl path writes the YAML and runs kubectl apply. The Helm path installs the helm CLI and runs helm install with a chart. Both rejoin to watch the Pods start with kubectl get pods and read them with kubectl logs, ending at a running application.](../images/day_one_overview/two_paths.svg){ width="900" }
<figcaption>Only the middle of the journey differs. Both paths connect with the same credentials, and both end in ordinary Pods that you check with <code>kubectl</code>.</figcaption>
</figure>

## Understanding Your Context

Many Kubernetes tutorials begin by building a cluster on a laptop. Day One begins with a cluster that already exists and is run by someone else.

<div class="grid cards" markdown>

-   :material-account-check: **What Day One Assumes**

    ---

    **In place before you start:**

    - A containerized application: a container image stored in a registry (a server that hosts images)
    - Credentials for a shared development cluster, usually issued by a platform or operations team
    - A namespace you're allowed to deploy into (a namespace is a named partition of the cluster; [Getting kubectl Access](kubectl/access.md) explains them)
    - For the Helm path, the chart your team or pipeline uses

    **Not needed:**

    - Any Kubernetes knowledge
    - Your own cluster, or any cluster administration
    - Much command-line experience; every command is shown and explained

-   :material-flag-checkered: **What Day One Delivers**

    ---

    The working knowledge to deploy your own application, check that it's healthy, read its logs when something fails, and undo a bad change.

    It isn't certification preparation, and it doesn't make you the person who runs the cluster. The [Essentials](../essentials/overview.md) tier starts where Day One stops, with how each piece works and why it's designed that way.

</div>

---

## Common Developer Scenarios

Most Day One work falls into five tasks. Each tab shows what the task involves on both paths:

=== ":material-rocket-launch: Deploy My App to Dev"

    **Your situation:** The QA (quality assurance) team needs to test your latest build. You have a container image. Now what?

    === "kubectl Path"

        **What you need to learn:**

        - How to write a Deployment manifest (or modify the existing one)
        - `kubectl apply -f deployment.yaml` - send it to the cluster
        - `kubectl get pods` - verify it's running
        - `kubectl rollout status` - watch the deployment happen

    === "Helm Path"

        **What you need to learn:**

        - How to write a values file that holds your settings for the chart
        - `helm install my-app ./chart -f values-dev.yaml --wait` - deploy your application and wait until it's ready
        - `kubectl get pods` - verify it's running (the same command as on the kubectl path)
        - `helm status my-app` - check deployment status

    **Covered in:** [Your First Deployment](kubectl/first_deploy.md) and [Your First Helm Deployment](helm/first_deploy.md).

=== ":material-bug: Check Logs When Bug Reported"

    **Your situation:** QA says "it's broken in dev" or "I'm seeing weird errors." You need to investigate.

    **What you need to learn (same for both paths):**

    - `kubectl get pods` - find your pod name
    - `kubectl logs pod-name-xyz` - see what's failing
    - `kubectl logs -f pod-name-xyz` - follow logs live
    - `kubectl describe pod pod-name-xyz` - see why it crashed

    !!! info "Both Paths Use kubectl for Debugging"
        Helm users rely on `kubectl` for troubleshooting too. Helm creates the resources, but they're ordinary Kubernetes objects, and `kubectl` is how you inspect them.

    **Covered in:** [Essential kubectl Commands](kubectl/commands.md).

=== ":material-cog: Update Environment Variable"

    **Your situation:** The app needs to point at a different service, use a replacement API key, or pick up a changed setting.

    === "kubectl Path"

        **What you need to learn:**

        - ConfigMaps and Secrets (the Kubernetes objects that hold settings and sensitive values)
        - How to update them with `kubectl apply`
        - Why Pods that read them as environment variables need a restart to see the change
        - How to verify the new value is being used

    === "Helm Path"

        **What you need to learn:**

        - How values flow from `values.yaml` to ConfigMaps/Secrets
        - Update your values file with the new configuration, and commit it
        - Run `helm upgrade my-app ./chart -f values-dev.yaml --wait` to apply the change
        - How to verify the new value is being used

    **Covered in:** [ConfigMaps and Secrets](../essentials/config_and_secrets.md), in Essentials.

=== ":material-undo: Roll Back Bad Deploy"

    **Your situation:** A deploy broke the dev environment, and the previous version needs to come back quickly.

    === "kubectl Path"

        **What you need to learn:**

        - `kubectl rollout undo deployment/yourapp` - roll back to the previous version
        - `kubectl rollout history` - see what versions exist
        - How to verify you're back to the working version

    === "Helm Path"

        **What you need to learn:**

        - `helm rollback my-app` - roll back to the previous release
        - `helm history my-app` - see all release versions
        - How to verify you're back to the working version

    **Covered in:** [Essential kubectl Commands](kubectl/commands.md) and [Essential Helm Commands](helm/commands.md), then in depth in [Deployments](../essentials/deployments.md).

=== ":material-scale-balance: Scale Up for Load Testing"

    **Your situation:** A load test needs more copies of the app running.

    === "kubectl Path"

        **What you need to learn:**

        - Edit `replicas:` in your YAML and run `kubectl apply` (scaling by changing the file, so the file stays the record of what runs)
        - How to verify all replicas are running
        - How to scale back down when done

    === "Helm Path"

        **What you need to learn:**

        - Set the replica count in your values file (most charts call it `replicaCount`)
        - Run `helm upgrade my-app ./chart -f values-dev.yaml --wait` to apply the new scale
        - How to verify all replicas are running
        - Update values and upgrade again to scale back down

    **Covered in:** [Deployments](../essentials/deployments.md), in Essentials.

Each of these is a practical task, and Day One teaches the parts of Kubernetes they need. Architecture comes in Essentials, where these tasks give it something concrete to explain.

---

## Which Day One Path Are You On?

Not sure which path to choose? Use these criteria to decide:

<div class="grid cards" markdown>

-   :material-console: **The kubectl Path**

    ---

    **Choose this if:**

    - You're learning Kubernetes from the ground up
    - You'll be writing your own YAML manifests
    - Your team deploys with `kubectl apply`
    - You want to understand every building block

-   :material-dharmachakra: **The Helm Path**

    ---

    **Choose this if:**

    - Your CI/CD pipeline (the automated build-and-deploy system) deploys with a Helm chart
    - You need to install vendor software from its published chart (Prometheus, Grafana, Redis)
    - Your team standardizes on Helm for all deployments
    - You were told "just run `helm install`"

</div>

---

## The Articles

### Shared Foundation

Both paths begin with one shared article:

- :material-help-circle: **[What Is Kubernetes and Why?](what_is_kubernetes.md)** - Understand the problem Kubernetes solves.

=== "kubectl Path (From Scratch)"

    The kubectl path writes every manifest by hand, so you see each field Kubernetes uses.

    <div class="grid cards" markdown>

    - :material-connection: **[Getting kubectl Access](kubectl/access.md)**
      Connect to your company's cluster and verify access.

    - :material-rocket-launch: **[Your First Deployment](kubectl/first_deploy.md)**
      Deploy a simple application from a YAML file.

    - :material-console: **[Essential kubectl Commands](kubectl/commands.md)**
      The commands you'll use most, and which ones change things.

    - :material-lightbulb: **[Understanding What Happened](kubectl/understanding.md)**
      Learn about Pods, ReplicaSets, and how they fit together.

    </div>

=== "Helm Path (Package Manager)"

    The Helm path uses a package manager in place of hand-written YAML. Helm is common for installing vendor software, and many pipelines deploy with it, so it's often the first tool a developer is handed.

    <div class="grid cards" markdown>

    - :material-connection: **[Getting Helm Access](helm/access.md)**

      Install the `helm` CLI and connect to your cluster using existing `kubectl` credentials.

    - :material-dharmachakra: **[Your First Helm Deployment](helm/first_deploy.md)**

      Deploy your first chart from a CI/CD pipeline or vendor repository.

    - :material-console: **[Essential Helm Commands](helm/commands.md)**

      Use `helm list`, `helm history`, `helm upgrade` and `helm rollback` to manage releases.

    - :material-lightbulb: **[Understanding What Helm Created](helm/understanding.md)**

      See how Helm translates values into Kubernetes resources under the hood.

    </div>

---

## The Philosophy

Throughout Day One, the emphasis is on **safety and confidence**. A development cluster is usually shared, so it helps to know from the start which commands only look and which ones change things:

!!! tip "Read-Only Commands Are Safe"

    These commands only read, so they can't change anything:

    - `kubectl get` - See what's running
    - `kubectl describe` - Inspect resources
    - `kubectl logs` - Read application logs
    - `kubectl explain` - Get documentation

Every command in Day One carries a label saying which kind it is.

!!! warning "Some Commands Need Care"

    These commands create, change or delete resources, so check which namespace they'll act on before running them:

    - `kubectl apply` - Creates or updates resources
    - `kubectl delete` - Removes resources, and there's no undo

The namespace is what keeps that care manageable. Companies commonly give each developer or team a namespace of their own (named something like `dev-yourname` or `team-frontend-dev`), and your permissions usually stop at its edge:

- **Your namespace** is where you create and delete your own work
- **Other namespaces** are off-limits unless you've been given access
- **Production namespaces** hold what customers use; a mistake there is an outage

Day One shows how to check which namespace a command will use, every time.

---

## Our Teaching Approach

Day One focuses on **practical, immediate needs**: what it takes to deploy your application today.

<div class="grid cards" markdown>

-   :material-lightbulb-on: **We Teach**

    ---

    **The "Why"** — Why Kubernetes exists, why this command, why it matters

    **Real Scenarios** — Deploying an app to dev, not abstract theory

    **Finding Answers** — How to help yourself when stuck (`kubectl explain`, `describe`, `logs`)

    **Safety Habits** — Namespace awareness, read-only vs destructive commands

</div>

---

## What's Next?

Once deploying and troubleshooting feel routine, the next step is **[Essentials](../essentials/overview.md)**. It explains how Pods, Services, ConfigMaps and the other building blocks work, whichever tool deployed them.

---

## Ready?

Start with **[What Is Kubernetes and Why?](what_is_kubernetes.md)**, which explains the problem Kubernetes solves before any commands appear.
