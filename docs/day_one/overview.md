---
date: "2026-02-08 15:51"
title: Getting Started with Kubernetes - Day One Guide
description: Developer-focused introduction to Kubernetes. Learn what K8s is, deploy your first application, and master essential kubectl commands with confidence.
---
# Day One: Getting Started with Kubernetes

!!! tip "Your First Day with Kubernetes"
    You just got access to your company's dev cluster. You have an application to deploy. You're probably thinking: *What is this? How do I use it? Will I break something?*

## Welcome to Kubernetes

This is your first time working with Kubernetes, and you're probably feeling one of two ways:

- **Curious:** "Everyone talks about Kubernetes. Time to see what it's about!"
- **Nervous:** "I just got cluster access and need to deploy my app. No idea where to start..."

**Both are valid. You're in the right place.**

This guide is for application developers who need to deploy their code to a Kubernetes cluster. Not infrastructure engineers (yet)—just developers who need to ship their applications.

!!! info "What You'll Learn"
    By the end of Day One, you'll know how to:

    - **Understand Kubernetes** - What it is, why your company uses it, what problem it solves
    - **Connect to your cluster** - Authentication, contexts, and namespaces
    - **Deploy your first application** - From container image to running pods
    - **Use essential commands** - The tools you'll use daily for deployment and troubleshooting
    - **Understand what you just did** - What actually happens when you deploy
    - **Explore safely** - Read-only vs. destructive operations, troubleshooting basics

## Your First Day: The Journey

Day One offers two paths depending on how your team works with Kubernetes:

- **kubectl Path (From Scratch)**: Write YAML manifests manually and deploy with `kubectl apply` commands
- **Helm Path (Package Manager)**: Use packaged charts, deploy with `helm install`, and customize through a values file instead of raw YAML

Both paths follow a similar pattern and reach the same destination—a deployed application. The difference is in the tools you use. The map below shows where they split and where they meet again:

<figure markdown>
![A route map of the two Day One paths. Both start the same way: get credentials from your platform team, then connect with a kubeconfig context and check your namespace, which Helm uses too. The route then forks. The kubectl path writes the YAML and runs kubectl apply. The Helm path installs the helm CLI and runs helm install with a chart. Both rejoin to watch the Pods start with kubectl get pods and read them with kubectl logs, ending at a running application.](../images/day_one_overview/two_paths.svg){ width="900" }
<figcaption>Only the middle of the journey differs. Both paths connect with the same credentials, and both end in ordinary Pods that you check with <code>kubectl</code>.</figcaption>
</figure>

## Understanding Your Context

This guide is written for a specific situation—one that's incredibly common but rarely addressed directly in Kubernetes tutorials.

<div class="grid cards" markdown>

-   :material-account-check: **Your Setup**

    ---

    **You have:**

    - A containerized application (Docker image in a registry)
    - Cluster access configured (IT/ops gave you credentials)
    - Access to a development Kubernetes cluster (real cluster, not minikube)
    - A namespace you can deploy to
    - Basic understanding that containers exist
    - Either `kubectl` for manual YAML or Helm charts from your CI/CD pipeline

    **You don't have:**

    - Deep Kubernetes knowledge (that's why you're here!)
    - Infrastructure or ops responsibilities (yet)
    - A cluster to manage (you're using an existing one)
    - Command line confidence (we'll fix that)

    **You are:**

    - An application developer
    - Possibly intimidated by the terminal
    - Responsible for getting your app running in dev/staging
    - Learning Kubernetes because your company adopted it

-   :material-account-group: **The Team Reality**

    ---

    Let's be honest about what's probably happening at your company:

    - **Your manager said "we're using Kubernetes now"** but doesn't know how it works either
    - **Your teammates are figuring this out alongside you** - nobody on the team is a Kubernetes expert
    - **The platform/ops team gave you access** but can't hand-hold through every deployment
    - **Nobody expects you to become a Kubernetes expert** - just functional enough to deploy your app
    - **You're learning by necessity, not choice** - this wasn't on your career roadmap, but here you are

    **This guide gets you unblocked.** Not certified, not expert-level—just competent enough to ship code and debug when things break.

    **You're not alone.** Thousands of application developers are in the exact same situation: handed cluster credentials and told "figure it out." This guide is for all of you.

</div>

---

## Common Developer Scenarios

Why are you really here? Probably one of these situations (examples show both paths):

=== ":material-rocket-launch: Deploy My App to Dev"

    **Your situation:** QA needs to test your latest build. You have a Docker image. Now what?

    === "kubectl Path"

        **What you need to learn:**

        - How to write a deployment YAML (or modify the existing one)
        - `kubectl apply -f deployment.yaml` - push your changes
        - `kubectl get pods` - verify it's running
        - `kubectl rollout status` - watch the deployment happen

    === "Helm Path"

        **What you need to learn:**

        - How to customize your chart's `values.yaml` file
        - `helm install my-app ./chart` - deploy your application
        - `kubectl get pods` - verify it's running (same as kubectl path!)
        - `helm status my-app` - check deployment status

    **Day One gets you here.** By the end, you'll deploy confidently.

=== ":material-bug: Check Logs When Bug Reported"

    **Your situation:** QA says "it's broken in dev" or "I'm seeing weird errors." You need to investigate.

    **What you need to learn (same for both paths):**

    - `kubectl get pods` - find your pod name
    - `kubectl logs pod-name-xyz` - see what's failing
    - `kubectl logs -f pod-name-xyz` - follow logs live
    - `kubectl describe pod pod-name-xyz` - see why it crashed

    !!! info "Both Paths Use kubectl for Debugging"
        Even Helm users rely on `kubectl` commands for troubleshooting. Helm deploys resources, but you inspect and debug them with kubectl.

    **Essential Commands teaches this.** Debugging becomes routine.

=== ":material-cog: Update Environment Variable"

    **Your situation:** Need to point to a different database, change an API key, or update a config value.

    === "kubectl Path"

        **What you need to learn:**

        - ConfigMaps and Secrets (where config lives)
        - How to update them with `kubectl apply`
        - How to restart your deployment to pick up changes
        - How to verify the new value is being used

    === "Helm Path"

        **What you need to learn:**

        - How values flow from `values.yaml` to ConfigMaps/Secrets
        - Update `values.yaml` with new configuration
        - Run `helm upgrade my-app ./chart` to apply changes
        - How to verify the new value is being used

    **Essentials: ConfigMaps and Secrets covers this.** Configuration management made clear.

=== ":material-undo: Roll Back Bad Deploy"

    **Your situation:** You deployed something and now dev is broken. You need to undo it. Fast.

    === "kubectl Path"

        **What you need to learn:**

        - `kubectl rollout undo deployment/yourapp` - instant rollback
        - `kubectl rollout history` - see what versions exist
        - How to verify you're back to the working version

    === "Helm Path"

        **What you need to learn:**

        - `helm rollback my-app` - instant rollback to previous release
        - `helm history my-app` - see all release versions
        - How to verify you're back to the working version

    **Day One and the Efficiency tier cover this.** Rollbacks become your safety net.

=== ":material-scale-balance: Scale Up for Load Testing"

    **Your situation:** Performance team wants to load test. You need more instances running.

    === "kubectl Path"

        **What you need to learn:**

        - Edit `replicas:` in your YAML and `kubectl apply` — scaling declaratively
        - How to verify all replicas are running
        - How to scale back down when done

    === "Helm Path"

        **What you need to learn:**

        - Update `replicas: 10` in your `values.yaml`
        - Run `helm upgrade my-app ./chart` to apply new scale
        - How to verify all replicas are running
        - Update values and upgrade again to scale back down

    **Efficiency: Deployments covers scaling.** It's easier than you think.

**Sound familiar?** These are the real-world tasks you'll master. Not theoretical Kubernetes architecture—practical skills for shipping code.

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

    - Your CI/CD pipeline generates Helm charts for you
    - You need to deploy vendor charts (Prometheus, Grafana, Redis, etc.)
    - Your team standardizes on Helm for all deployments
    - You were told "just run `helm install`"

</div>

---

## The Articles

### Shared Foundation
- :material-help-circle: **[What Is Kubernetes and Why?](what_is_kubernetes.md)** - Understand the problem Kubernetes solves.

=== "kubectl Path (From Scratch)"

    <div class="grid cards" markdown>

    - :material-connection: **[Getting kubectl Access](kubectl/access.md)**
      Connect to your company's cluster and verify access.

    - :material-rocket-launch: **[Your First Deployment](kubectl/first_deploy.md)**
      Deploy a simple application from a YAML file.

    - :material-console: **[Essential kubectl Commands](kubectl/commands.md)**
      The 10 commands you'll use every single day.

    - :material-lightbulb: **[Understanding What Happened](kubectl/understanding.md)**
      Learn about Pods, ReplicaSets, and how they fit together.

    </div>

=== "Helm Path (Package Manager)"

    The Helm path focuses on using a package manager rather than writing raw YAML. It's the standard for teams that use CI/CD pipelines or vendor-provided software.

    <div class="grid cards" markdown>

    - :material-connection: **[Getting Helm Access](helm/access.md)**

      Install the `helm` CLI and connect to your cluster using existing `kubectl` credentials.

    - :material-dharmachakra: **[Your First Helm Deployment](helm/first_deploy.md)**

      Deploy your first chart from a CI/CD pipeline or vendor repository.

    - :material-console: **[Essential Helm Commands](helm/commands.md)**

      Master `helm list`, `helm history`, `helm upgrade`, `helm rollback`, and release management.

    - :material-lightbulb: **[Understanding What Helm Created](helm/understanding.md)**

      See how Helm translates values into Kubernetes resources under the hood.

    </div>

!!! success "Day One Paths Available"
    **kubectl Path:** Complete! All four articles published.

    **Helm Path:** Complete! All four articles published.

    Start with **[What Is Kubernetes?](what_is_kubernetes.md)** then choose your path!

---

## The Philosophy

Throughout Day One, we emphasize **safety and confidence**. You're working on a shared development cluster:

!!! tip "Read-Only Commands Are Safe"

    These commands won't hurt anything—explore freely:

    - `kubectl get` - See what's running
    - `kubectl describe` - Inspect resources
    - `kubectl logs` - Read application logs
    - `kubectl explain` - Get documentation

!!! warning "Some Commands Need Care"

    These commands modify or delete resources—use with namespace awareness:

    - `kubectl apply` - Creates/updates resources (stay in your namespace!)
    - `kubectl delete` - Removes resources (yours, hopefully!)

    **We'll clearly label which is which** throughout the articles.

!!! info "Your Namespace Is Your Sandbox"

    Your company likely gave you a namespace (like `dev-yourname` or `team-frontend-dev`). Think of it as your personal workspace:

    - **You can create/delete freely in YOUR namespace**
    - **Other namespaces are off-limits** (unless you're explicitly given access)
    - **Production namespaces require extra caution** (healthy respect for production!)

    We'll teach you to always check which namespace you're working in.

---

## Our Teaching Approach

Day One focuses on **practical, immediate needs**—the skills you need to deploy your application today.

<div class="grid cards" markdown>

-   :material-lightbulb-on: **We Teach**

    ---

    **The "Why"** — Why Kubernetes exists, why this command, why it matters

    **Real Scenarios** — "You need to deploy your app to dev" not abstract theory

    **Finding Answers** — How to help yourself when stuck (`kubectl explain`, `describe`, `logs`)

    **Safety Habits** — Namespace awareness, read-only vs destructive commands

</div>

---

## What's Next?

Once you're comfortable deploying applications and troubleshooting them, you're ready for **Essentials: Core Primitives**. That's where you'll dive deeper into Pods, Services, ConfigMaps, and the fundamental building blocks of Kubernetes—regardless of whether you deployed them with kubectl or Helm.

But first, let's get you deploying applications. That's what Day One is all about.

---

## Ready?

Start with **[What Is Kubernetes and Why?](what_is_kubernetes.md)** to understand what you're working with and why it matters.

Your journey from intimidated app developer to confident Kubernetes user starts here. Let's get you deploying.
