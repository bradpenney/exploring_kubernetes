---
date: "2026-02-08 15:51"
title: What Is Kubernetes and Why Does It Matter?
description: An easy-to-understand introduction to Kubernetes (K8s) for beginners. Learn about container orchestration, why it exists, and the benefits of using it.
---
# What Is Kubernetes and Why?

!!! tip "Part of Day One: Getting Started"
    This is the first article in [Day One: Getting Started](overview.md). Start here if you're brand new to Kubernetes.

Kubernetes turns up in job descriptions, architecture diagrams and stand-up meetings ("we're deploying to K8s now"), usually with no explanation attached. This article supplies the explanation: what problem Kubernetes solves, how it solves it, and what it costs you in return. (K8s is shorthand: the K, the eight letters in between, and the s.)

!!! info "What You'll Learn"
    By the end of this article, you'll understand:

    - **What Kubernetes is** - Container orchestration at scale
    - **Why it exists** - The problem it solves (managing thousands of containers)
    - **Why your company uses it** - Real-world benefits (reliability, scaling, zero-downtime deploys)
    - **What problems it doesn't solve** - Setting realistic expectations
    - **Whether you need to learn it** - Yes, if your code is deployed to it

## The Container Orchestration Challenge

A few containers on one machine are easy to look after. Spread the same work across a hundred servers and someone has to keep track of every container, all the time.

<figure markdown>
![Three panels. On a laptop, four containers run on one machine and docker compose up starts them: easy. With 100 servers managed by hand, a sample of 12 servers shows crashed containers and one dead server, with three questions nobody can answer fast enough. With Kubernetes, a control plane connected to every server keeps 90 containers running out of 90 desired, restarting crashes and moving work off dead servers.](../images/what_is_kubernetes/scale.svg){ width="900" }
<figcaption>The same containers at three scales. On one machine you can manage them yourself; across 100 servers, the Kubernetes control plane (the programs that run the cluster) watches every one and closes the gap between what you asked for and what is running.</figcaption>
</figure>

## The Problem: Too Many Containers, Not Enough Hands

Take an application that has been containerized: each part is packaged as a container image (its code plus everything it needs to run) and runs as an isolated process called a container. The next section has a box comparing images, containers and Pods. This application has four parts:

- A frontend container (a React web app)
- A backend container (an API server)
- A cache container (Redis, an in-memory data store)
- Possibly a message queue (RabbitMQ, which passes work between services)

**On a laptop:** Docker Compose, a tool that starts a set of containers from one file, handles this well. One `docker compose up` and everything runs.

??? info "New to Docker Compose?"
    Plenty of people come to Kubernetes without having used Docker Compose.

    **The key point:** On a single computer, managing a few containers is easy. Your company probably already has a solution for this (Docker Compose, single-server Docker, or even just running processes directly).

    **The problem Kubernetes solves** is managing *hundreds or thousands* of containers across *dozens or hundreds* of servers. Running a few on one machine was never the hard part. At that larger scale, managing them by hand stops being practical.

    **You can learn Kubernetes without Docker Compose experience.** The concepts transfer: containers need to run, they need to talk to each other, they need to restart when they crash. Kubernetes does those same jobs across many machines.

**In production:** the same application might run as 50 frontend containers and 30 backend containers spread over 100 servers. Now someone has to:

- Ensure containers are running (and restart them if they crash)
- Decide which server each container runs on (scheduling)
- Connect them together (networking)
- Handle traffic spikes (scaling up/down)
- Deploy updates without downtime
- Monitor everything

**Doing this by hand doesn't scale.** A person can't watch thousands of containers around the clock and react within seconds. That gap is why Kubernetes exists.

---

## What Kubernetes Actually Is

**Kubernetes (K8s)** is a **container orchestration platform**. It's software that manages containers for you.

Think of it like an operating system for a data center:

- Your laptop's OS manages processes, memory, and files
- Kubernetes manages containers, servers, and networking

**The key idea:** You tell Kubernetes what you want ("I want 3 copies of my API running"), and Kubernetes works continuously to make the cluster match. When a container crashes or a server dies, the running state drifts from what you asked for, and Kubernetes acts to close the gap. That loop of compare-then-correct is called *reconciliation*, and almost everything in Kubernetes is built on it.

??? info "Wait, What's the Difference Between Container, Image, and Pod?"
    **If you're new to containers, these terms can be confusing.** Here's the relationship:

    **Container Image (the blueprint):**

    - A package holding your application code and everything it depends on
    - Like a `.zip` file or installer: it doesn't run by itself
    - Stored in a registry, a server that hosts images (Docker Hub, Amazon ECR, Google Artifact Registry)
    - Example: `nginx:1.21` is an image: the `nginx` web server, version 1.21, packaged up

    **Container (the running instance):**

    - A running instance of an image
    - Like opening an application after installing it: now it's executing
    - Has its own isolated view of the filesystem, processes, and network
    - Example: `docker run nginx:1.21` starts a **container** from the **image**

    **Pod (Kubernetes wrapper):**

    - Kubernetes doesn't manage containers one by one; it wraps them in **Pods**
    - A Pod is the smallest unit Kubernetes manages
    - Usually 1 container per Pod (but can have multiple containers that work together)
    - Example: Your nginx container runs **inside** a Pod managed by Kubernetes

    **The flow:**

    ![On the left, the container image nginx:1.21, packaged layers stored in a registry and not running. An arrow labeled pulled and started, done by the container runtime, leads to a running container inside a Pod. The Pod is what Kubernetes schedules, restarts and gives an IP address; there is usually one container per Pod.](../images/what_is_kubernetes/image_container_pod.svg){ width="900" }

    *The image is the package, the container is the running process, and the Pod is the wrapper Kubernetes manages.*

    **TL;DR:** Image = packaged app, Container = running app, Pod = Kubernetes' management unit for containers

??? example "What Does 'Telling Kubernetes What You Want' Look Like?"
    You interact with Kubernetes using the `kubectl` command-line tool.

    Here's what checking on your app looks like:

    ```bash title="Check running pods"
    kubectl get pods
    # NAME                       READY   STATUS    RESTARTS   AGE
    # my-app-7c5ddbdf54-abc123   1/1     Running   0          2m
    # my-app-7c5ddbdf54-def456   1/1     Running   0          2m
    # my-app-7c5ddbdf54-ghi789   1/1     Running   0          2m
    ```

    One command shows what's running: three copies of the app, all ready. The `READY` column counts ready containers out of the total in each Pod.

    If this looks foreign, that's expected. The next articles walk through these commands one at a time.

---

## The Shipping Container Analogy

The name "Kubernetes" comes from the Greek for "helmsman" (the person who steers a ship), and the logo is a ship's wheel. The nautical theme follows from the word **container**, which software borrowed from shipping.

**Before shipping containers (1950s):**

- Every cargo was different (boxes, barrels, crates)
- Loading/unloading was manual and slow
- Each port handled things differently

**After shipping containers:**

- Everything goes in standard 20-foot or 40-foot boxes
- The same cranes move every box
- Any port can handle any container
- Shipping became far cheaper and faster

**Kubernetes is the port's operations office:**

- Container images are the standardized boxes (their format is an open standard from the Open Container Initiative (OCI), not tied to Docker)
- Kubernetes decides where each box goes and keeps track of it
- What's inside a container doesn't matter; Kubernetes handles every one the same way

---

## Why Companies Adopt Kubernetes

<div class="grid cards" markdown>

-   :material-cloud-sync: **Run Anywhere**

    ---

    **Why it matters:** Less vendor lock-in, and the same skills everywhere

    The same Kubernetes API runs on:

    - AWS (EKS)
    - Google Cloud (GKE)
    - Azure (AKS)
    - Your company's data center
    - Your laptop (for development)

    **Benefit:** Your Deployments, Services and other manifests move between providers largely unchanged. The parts that touch the provider (load balancers, storage, identity) still differ, so a move is easier, not free.

-   :material-heart-pulse: **Self-Healing**

    ---

    **Why it matters:** Fewer middle-of-the-night alerts, because common failures recover without a person

    Kubernetes handles these failures on its own:

    - Container crashes → Kubernetes restarts it
    - Server dies → Kubernetes replaces its Pods on healthy servers, after a short wait (five minutes by default) to be sure the server is really gone
    - Traffic spike → Kubernetes adds copies, *if* autoscaling has been configured (it's off by default)

    **Benefit:** The routine failures stop needing a human.

-   :material-file-code: **Declarative Configuration**

    ---

    **Why it matters:** Infrastructure as Code (configuration kept in files and version control, not typed by hand)

    **Traditional approach:** Imperative scripts

    ```bash title="Imperative (fragile)"
    # Run these commands in this exact order...
    docker run container-a
    sleep 5
    docker run container-b
    # Hope nothing breaks!
    ```

    **Kubernetes approach:** Declarative YAML

    ```yaml title="Declarative (Kubernetes way)"
    # Describe the desired state; Kubernetes works out how
    apiVersion: apps/v1
    kind: Deployment
    metadata:
      name: my-app
    spec:
      replicas: 3  # I want 3 running
      selector:
        matchLabels:
          app: my-app
      template:
        metadata:
          labels:
            app: my-app
        spec:
          containers:
            - name: my-app
              image: registry.example.com/my-app:1.4.2
    ```

    The file is written in YAML, a plain-text format for structured data. Don't worry about each field yet; [Your First Deployment](kubectl/first_deploy.md) walks through them.

    **Benefit:** Git tracks every change, a rollback is a revert, and there's no step order to get wrong.

-   :material-update: **Rolling Updates**

    ---

    **Why it matters:** Deploy at any time, with no maintenance window (a scheduled period of planned downtime)

    Update your app from v1 to v2 without downtime:

    1. Kubernetes starts new v2 containers
    2. Waits for them to report ready
    3. Gradually stops v1 containers
    4. If v2 never becomes ready, the rollout stops and the v1 copies keep serving

    Kubernetes doesn't roll back on its own. A stalled rollout is only reported as a status condition ([Deployment docs: Failed Deployment](https://kubernetes.io/docs/concepts/workloads/controllers/deployment/#failed-deployment)); someone runs the rollback, or a deployment tool does. And "ready" only means something if the app defines a readiness check, covered in [Health Checks and Probes](../essentials/probes.md).

    **Benefit:** With those checks in place, deploys can happen during business hours without users noticing.

</div>

---

## What Kubernetes Isn't

**Kubernetes is NOT:**

- ❌ A container runtime. It hands containers to one (usually `containerd` or CRI-O), which does the actual running
- ❌ A cloud provider. It runs on clouds, and in data centers
- ❌ Easy. It has many moving parts
- ❌ Required for small projects, where it's often more machinery than the problem needs

**Kubernetes IS:**

- ✅ An orchestrator for containers
- ✅ A platform for running systems spread across many machines
- ✅ Offered as a managed service by every major cloud provider
- ✅ Worth learning if your software runs on it

---

## The Trade-Off

**Complexity vs. Capability**

Kubernetes adds complexity:

- New concepts to learn (Pods, Services, Deployments)
- YAML configuration everywhere
- More moving parts

Kubernetes adds capability:

- Automatic healing, and automatic scaling once it's configured
- Deployments without downtime, when the app reports its readiness
- Runs on any major cloud or on your own hardware
- A design that descends from Borg, the system Google built to run its own services (see Further Reading)

**When it's worth it:** Teams that ship many services, need high availability, or run at large scale.

**When it's not:** Single-server apps, hobby projects, and teams with no one experienced enough to operate it.

---

## Your Company Probably Uses Kubernetes If...

<div class="grid cards" markdown>

-   :material-apps: **Microservices Architecture**

    ---

    Many independent services, each deployed on its own, rather than one large application (a *monolith*)

-   :material-chart-line: **High Availability Requirements**

    ---

    An availability target such as 99.9% (about 8.8 hours of downtime a year), which leaves no room for long outages

-   :material-rocket-launch: **Frequent Deployments**

    ---

    Many deployments a day, so releasing has to be fast and routine

-   :material-cloud: **Major Cloud Provider**

    ---

    Running on AWS, Google Cloud or Azure, which all offer managed Kubernetes

-   :material-server-network: **Platform/DevOps Team**

    ---

    A dedicated team runs the infrastructure the developers build on

</div>

These are the usual reasons an organization takes on Kubernetes. The more of them apply, the more the complexity pays for itself.

**What this means for you:**
You don't need to learn how to *install* Kubernetes (that's the platform team's job). You need to learn how to *use* Kubernetes to deploy your applications.

That's what Day One is about.

---

## What You'll Actually Do with Kubernetes

Remember the scenarios from the overview? Here's how Kubernetes addresses them:

- **Deploy your app** → `kubectl apply` sends your YAML to the cluster
- **Check logs** → `kubectl logs` shows what a container has printed
- **Update config** → ConfigMaps and Secrets (Kubernetes objects that hold settings and sensitive values) supply environment variables and files
- **Roll back** → `kubectl rollout undo` returns a Deployment to its previous version
- **Scale** → change `replicas` in the YAML and apply it again

We'll cover each of these in Day One, Essentials, and Efficiency.

!!! tip "Is Your Company Using GitOps?"
    Many production Kubernetes environments use a GitOps controller such as Flux, which watches a Git repository and applies it to the cluster. There you deploy by merging a pull request, not by running `kubectl apply`. If that's your situation, [Exploring GitOps](https://gitops.bradpenney.io/day_one/what_is_gitops/) explains the paradigm.

---

## Reflection Questions

These aren't hands-on exercises (those start in the next article), but they connect what you've read to your own workplace:

??? question "Exercise 1: Identify Your Scenario"
    Which of these describes your company?

    - Monolithic application on a single server
    - Microservices architecture (many independently deployed services)
    - High availability requirements (a target such as 99.9%)
    - Multiple deployments per day
    - Running on major cloud provider (AWS, GCP, Azure)

    **How many apply?** The more that do, the more Kubernetes earns its complexity.

    ??? tip "Why This Matters"
        Knowing *why* your company adopted Kubernetes makes the complexity trade-off concrete. If you're running 50 microservices across 100 servers, the overhead of learning Kubernetes is worth it. If you have 1 app on 1 server, maybe not.

??? question "Exercise 2: Match the Problem to the Solution"
    We listed 6 orchestration challenges earlier. Can you match each problem to the Kubernetes feature that solves it?

    **Problems:**

    1. Containers crash and need to restart automatically
    2. Incoming requests need to be shared among many copies of the app
    3. Services need to find and talk to each other
    4. Traffic spikes require spinning up more instances quickly
    5. Updates need to happen without taking the app offline
    6. Need to monitor health across hundreds of containers

    **Kubernetes Features:** Self-healing, Load balancing, Service discovery, Scaling, Rolling updates, Health checks

    ??? tip "Answers"

        1. **Self-healing** - Kubernetes restarts crashed containers automatically
        2. **Load balancing** - Services spread traffic across Pods
        3. **Service discovery** - The cluster's built-in DNS (Domain Name System, the name-lookup service) lets services find each other by name
        4. **Scaling** - Deployments can raise or lower the number of copies (*replicas*) on demand
        5. **Rolling updates** - Gradual replacement of old containers with new ones
        6. **Health checks** - Probes continuously monitor container health

        **The pattern:** Every `kubectl` command in the next articles maps back to one of these problems.

??? question "Exercise 3: What's Your Current Deploy Process?"
    Before Kubernetes (or right now, if you haven't deployed yet):

    **How does your team currently deploy applications?**

    - Log in to servers over SSH (Secure Shell) and run commands?
    - A CI/CD pipeline (continuous integration and delivery: an automated build-and-deploy system) that deploys to virtual machines?
    - Docker Compose on a single server?
    - Already using Kubernetes (but you don't understand it yet)?

    **Write down 2-3 pain points with your current process.**

    ??? tip "Why This Exercise Matters"
        When you deploy your first application in [Your First Deployment](kubectl/first_deploy.md), you'll be able to compare:

        **Before:** Manual logins, forgotten steps, downtime during deploys

        **After:** `kubectl apply -f deployment.yaml` and Kubernetes handles the rest

        Understanding your current pain points helps you appreciate what Kubernetes solves.

---

## Quick Recap

| Question | Answer |
|----------|--------|
| **What is Kubernetes?** | Container orchestration platform |
| **Why does it exist?** | Managing thousands of containers by hand doesn't scale |
| **What problem does it solve?** | Automated deployment, scaling, healing, and updates |
| **Do I need to learn it?** | If your software runs on it, yes |

## What's Next?

With the why in place, the next step is connecting: **[Getting kubectl Access](kubectl/access.md)** shows how to reach your company's cluster and check that you're ready to deploy.

---

## Further Reading

### Official Documentation

- [What is Kubernetes?](https://kubernetes.io/docs/concepts/overview/what-is-kubernetes/) - Official overview
- [Kubernetes Components](https://kubernetes.io/docs/concepts/overview/components/) - Architecture overview

### Deep Dives

- [The Illustrated Children's Guide to Kubernetes](https://www.cncf.io/phippy/the-childrens-illustrated-guide-to-kubernetes/) - Visual story explaining K8s concepts
- [The Kubernetes Origin Story](https://cloud.google.com/blog/products/containers-kubernetes/from-google-to-the-world-the-kubernetes-origin-story) - How Google's Borg became Kubernetes
- [Borg: The Predecessor to Kubernetes](https://kubernetes.io/blog/2015/04/borg-predecessor-to-kubernetes/) - Official Kubernetes blog on Borg history

### Related Learning

- [Finite State Machines](https://cs.bradpenney.io/efficiency/finite_state_machines/) - The CS concept behind Kubernetes' reconciliation loop: constantly comparing desired state to actual state and acting to close the gap
- [Why HTTP APIs Forget You: Statelessness](https://cs.bradpenney.io/efficiency/web/http_statelessness/) - The application property that makes self-healing and autoscaling possible: stateless apps can be freely replaced and replicated without losing anyone's session

### Related Articles

- [Day One: Getting Started](overview.md) - Complete learning path overview

