---
date: "2026-02-15 14:43"
title: Understanding Kubernetes Objects - Pods and Deployments
description: What kubectl apply really creates, and how Deployments, ReplicaSets, Pods and Services keep an app running, update it and find each other by label.
---
# Understanding What Happened

!!! tip "Part of Day One: Getting Started"
    This is the final article in [Day One: Getting Started](../overview.md). You should have completed [Your First Deployment](first_deploy.md) and learned the [Essential kubectl Commands](commands.md) before reading this.

One `kubectl apply` of a Deployment produces several objects, each with its own job: a Deployment, a ReplicaSet, a set of Pods, and, from a second file, a Service. Knowing what each one does is what turns `kubectl get` output from a list of names into an explanation, and it's what makes failures readable: a Pod stuck in `Pending`, a Service with no endpoints, and a rollout that never finishes are each a different object reporting its own problem.

!!! info "What You'll Learn"
    By the end of this article, you'll understand:

    - **What Kubernetes created** when you ran `kubectl apply`: the full resource hierarchy
    - **Deployments, ReplicaSets, and Pods**: what each one does and why all three exist
    - **How they work together**: the path from your YAML file to running containers, through the scheduler and the kubelet
    - **What happens when** you scale, a container crashes, you update the image, or you delete the Deployment
    - **Labels and selectors**: how Services find Pods and how Deployments keep track of theirs

The examples use the `my-first-app` Deployment and `my-first-app-svc` Service from [Your First Deployment](first_deploy.md), scaled to three replicas so there's more to see. To follow along, set `replicas: 3` in `nginx-deployment.yaml` and apply it (or apply both files again, if you cleaned them up).

## The Resource Hierarchy

Two files went into the cluster, and they meet at the Pods:

<figure markdown>
![Three Pods labeled app: nginx sit in the center. From above, kubectl apply of nginx-deployment.yaml creates a Deployment, which manages desired state and creates a ReplicaSet, which keeps the Pod count at 3 and creates the Pods. From below, kubectl apply of nginx-service.yaml creates a Service with selector app=nginx: a stable address that takes traffic from other apps in the cluster, and from outside through an Ingress, and routes it to the Pods by label.](../../images/kubectl_understanding/hierarchy.svg){ width="900" }
<figcaption>Two files, two jobs. The Deployment side keeps the right Pods running; the Service side gets traffic to them.</figcaption>
</figure>

**Pods are in the middle, with a flow on each side:**

- **From above (`nginx-deployment.yaml`):** you create a Deployment → it creates a ReplicaSet → the ReplicaSet creates the Pods
- **From below (`nginx-service.yaml`):** you create a Service separately → other applications send it requests → it passes them to Pods whose labels match its selector

**What the Service adds:**

- **A stable address** - Pods are replaced over time and each new one gets a new IP address; the Service's address and DNS name stay the same
- **Spreading** - Requests go to any of the matching Pods that are ready
- **Independence** - The Service selects by label alone, so it would also send traffic to matching Pods from a different Deployment

Pods don't know about the Service, and the Deployment doesn't know about it either. The two halves meet only through the label `app: nginx`.

## The Kubernetes Resources Explained

[Your First Deployment](first_deploy.md#understanding-what-happened) described this as a factory: a Manager (the Deployment), a Supervisor (the ReplicaSet) and the machines on the floor (the Pods). Here is what each one actually is, and what `kubectl get` shows you about it.

<div class="grid cards" markdown>

-   :material-folder-cog: **Deployment: The Manager**

    ---

    **Why it matters:** The Deployment is the object you write and change. It records what you want: which Pod template, how many copies, and how to roll out changes.

    ```bash title="See Your Deployment"
    kubectl get deployments
    # NAME           READY   UP-TO-DATE   AVAILABLE   AGE
    # my-first-app   3/3     3            3           5m
    ```

    **What to notice:**

    - `READY`: ready Pods out of the number you asked for (3/3 means all of them)
    - `UP-TO-DATE`: Pods running the current version of the template
    - `AVAILABLE`: Pods that have been ready long enough to count as serving

    Updates, rollbacks and scaling all happen through the Deployment. `kubectl rollout` and `kubectl scale` act on it.

-   :material-checkbox-multiple-marked: **ReplicaSet: The Supervisor**

    ---

    **Why it matters:** The ReplicaSet keeps a fixed number of Pods from one template in existence. If one of its Pods disappears, it creates another.

    ```bash title="See Your ReplicaSet"
    kubectl get replicasets
    # NAME                      DESIRED   CURRENT   READY   AGE
    # my-first-app-7c5ddbdf54   3         3         3       5m
    ```

    **What to notice:**

    - The name ends in a hash (`7c5ddbdf54`) computed from the Pod template, so each version of the template gets its own ReplicaSet
    - `DESIRED`: how many Pods the Deployment asked it for
    - `CURRENT`: how many Pods exist right now
    - `READY`: how many of them are ready to receive traffic

    You rarely touch a ReplicaSet yourself; the Deployment manages it. Old ReplicaSets with 0 Pods are earlier versions of your template, kept so a rollback has something to return to.

-   :material-cube: **Pods: The Workers**

    ---

    **Why it matters:** Pods are where your containers run. Everything else exists to manage them. Logs, `exec` and network problems are all about Pods.

    ```bash title="See Your Pods"
    kubectl get pods
    # NAME                            READY   STATUS    RESTARTS   AGE
    # my-first-app-7c5ddbdf54-8kp2m   1/1     Running   0          5m
    # my-first-app-7c5ddbdf54-j9xvq   1/1     Running   0          5m
    # my-first-app-7c5ddbdf54-wnr4k   1/1     Running   0          5m
    ```

    **What to notice:**

    - Each Pod's name is the ReplicaSet's name plus a random suffix
    - `READY`: ready containers out of the containers in the Pod (1/1 means 1 of 1)
    - `STATUS`: `Running` is good; `Pending`, `CrashLoopBackOff` or `Error` need investigating
    - `RESTARTS`: how many times a container in the Pod has been restarted in place

    Pods are disposable. Any one of them can be replaced at any time, with a new name and a new IP address, so nothing should depend on a particular Pod existing. That is what the Deployment and the Service are for.

-   :material-network: **Service: The Router (Separate YAML!)**

    ---

    **Why it matters:** A Service gives a changing set of Pods one stable address, so other applications never need to know which Pods exist right now.

    The Deployment doesn't create the Service. It came from its own file, and it finds Pods purely by label.

    ```bash title="See Your Service"
    kubectl get services
    # NAME               TYPE        CLUSTER-IP     EXTERNAL-IP   PORT(S)   AGE
    # my-first-app-svc   ClusterIP   10.96.123.45   <none>        80/TCP    5m
    ```

    **What to notice:**

    - `TYPE`: how the Service is reached (`ClusterIP` means from inside the cluster only)
    - `CLUSTER-IP`: the stable internal address
    - `PORT(S)`: the port the Service listens on

    **When you need one:** anything that receives requests (a web server, an API, a cache) needs a Service. A batch job that runs and exits usually doesn't.

</div>

## Investigating with kubectl

`kubectl describe` shows the full story of one object: its settings, its current state, and the recent events that got it there. Each tab is one object from this deployment.

=== "Describe Your Deployment"

    ✅ **Safe (Read-Only):**

    ```bash title="Get Detailed Deployment Info"
    kubectl describe deployment my-first-app
    ```

    **What you'll see:**

    - **Selector:** the labels the Deployment uses to find its Pods
    - **Replicas:** desired, updated, available and unavailable counts
    - **Pod Template:** the blueprint for every Pod (image, ports, resources)
    - **Events:** what the Deployment did, such as `ScalingReplicaSet` when it grew or shrank a ReplicaSet

    **Why it matters:** the events are the Deployment's timeline. A rollout that's stuck shows up here first.

=== "Describe a Pod"

    ✅ **Safe (Read-Only):**

    ```bash title="Get Detailed Pod Info"
    kubectl describe pod my-first-app-7c5ddbdf54-8kp2m
    ```

    **What you'll see:**

    - **Node:** which server in the cluster is running the Pod
    - **Status:** the current phase and, if something is wrong, the reason
    - **IP:** the Pod's own address inside the cluster
    - **Containers:** image, ports, resource requests and limits, and each container's state and restart count
    - **Events:** the Pod's lifecycle (scheduled, image pulled, container created and started)

    **Why it matters:** if a Pod won't start, the events say why: an image that can't be pulled, no node with room for its requests, or a container that keeps crashing.

=== "Describe a Service"

    ✅ **Safe (Read-Only):**

    ```bash title="Get Detailed Service Info"
    kubectl describe service my-first-app-svc
    ```

    **What you'll see:**

    - **Selector:** the labels the Service looks for
    - **Type:** `ClusterIP`, `NodePort` or `LoadBalancer`
    - **Endpoints:** the addresses of the ready Pods it currently sends traffic to
    - **Events:** any problems the cluster had setting the Service up

    **Why it matters:** an empty endpoints list means no ready Pod matches the selector, which is the first thing to check when a Service doesn't answer.

## How They Work Together

Every step below is done by a **controller**: a loop in the cluster's control plane (or, for the last steps, on each server) that compares what you asked for with what exists and acts on the difference. The six steps run in order the first time you apply the file:

??? info "Step 1: You create a Deployment"
    ```yaml title="nginx-deployment.yaml (the parts that matter here)" linenums="1"
    apiVersion: apps/v1
    kind: Deployment
    metadata:
      name: my-first-app
    spec:
      replicas: 3  # (1)!
      selector:
        matchLabels:
          app: nginx  # (2)!
      template:
        metadata:
          labels:
            app: nginx  # (3)!
        spec:
          containers:
          - name: nginx
            image: nginx:1.21
            ports:
            - containerPort: 80
    ```

    1. "I want 3 copies running"
    2. "My Pods are the ones carrying this label"
    3. "Give every Pod you create this label"

    `kubectl apply` sends this to the **API server**, the front door of the cluster, which stores it. Nothing has run yet; the cluster has only recorded what you want.

??? info "Step 2: The Deployment creates a ReplicaSet"
    The Deployment controller sees a Deployment with no ReplicaSet for its current template, and creates one: same template, 3 replicas.

    The ReplicaSet's name is the Deployment's name plus a hash of the Pod template. Change the template (a new image, for example) and the hash changes, so the Deployment creates a second ReplicaSet for the new version. Two versions side by side is what makes rolling updates and rollbacks possible.

??? info "Step 3: The ReplicaSet creates Pods"
    The ReplicaSet controller sees a ReplicaSet that wants 3 Pods and has none, and creates 3 Pod objects from the template.

    Each Pod is named after the ReplicaSet plus a random suffix, for example `my-first-app-7c5ddbdf54-8kp2m`, and carries the template's labels. At this point the Pods exist only as records in the API server; none is running anywhere.

??? info "Step 4: Kubernetes schedules the Pods"
    The **scheduler** picks a node (a server in the cluster) for each new Pod. It considers each node's free capacity against the Pod's resource requests, plus any placement rules, and writes its choice into the Pod.

    A Pod that no node can take stays `Pending`, and its events say why.

??? info "Step 5: Container runtime starts the containers"
    On each chosen node, the **kubelet**, the agent that runs on every node, sees a Pod assigned to it. It asks the node's **container runtime** (usually containerd or CRI-O) to pull the image and start the container, then reports the Pod's status back to the API server.

    Docker isn't involved, even if Docker built the image: Kubernetes removed its Docker integration in version 1.24. Any image built to the OCI standard (Open Container Initiative) runs the same way.

??? info "Step 6: The Service routes traffic (separate YAML you created)"
    The Service from `nginx-service.yaml` is watched by another controller, which keeps a list of the addresses of every **ready** Pod matching its selector (stored in EndpointSlice objects). Traffic sent to the Service's address is spread across that list, and as Pods come and go, the list follows.

    **Key insight:** the Deployment never told the Service anything. The two are independent objects that meet only through the label `app: nginx`.

## What Happens When...

The same controllers handle every later change. Four common ones:

<div class="grid cards" markdown>

-   :material-refresh: **You scale the Deployment**

    ---

    **Why it matters:** capacity changes by editing one number.

    ⚠️ **Caution (Modifies Resources):**

    Edit `nginx-deployment.yaml` to change `replicas: 3` to `replicas: 5`, then apply:

    ```bash title="Scale to 5 Replicas"
    kubectl apply -f nginx-deployment.yaml
    # deployment.apps/my-first-app configured
    ```

    **The flow:**

    1. The Deployment's desired count becomes 5
    2. The Deployment sets its current ReplicaSet to 5
    3. The ReplicaSet sees 3 Pods and creates 2 more
    4. The scheduler places them; the kubelets start them
    5. Once each new Pod is ready, it's added to the Service's endpoints

    **Result:** 5 Pods, with traffic reaching the new ones as soon as they're ready.

-   :material-delete: **A container crashes**

    ---

    **The flow:**

    1. The container exits unexpectedly (a bug, or it ran out of memory)
    2. The **kubelet** on that node restarts it **inside the same Pod**: same name, same IP, `RESTARTS` goes up by one
    3. While it's down, the Pod isn't ready, so the Service stops sending it traffic
    4. If it keeps crashing, the kubelet waits longer between attempts, and the status shows `CrashLoopBackOff`

    The ReplicaSet doesn't get involved: its Pod still exists. The ReplicaSet replaces a Pod only when the Pod itself is gone, because it was deleted, evicted, or its node failed ([Pod lifecycle: container restarts](https://kubernetes.io/docs/concepts/workloads/pods/pod-lifecycle/#container-restarts)).

    **Result:** two layers of self-healing. The kubelet restarts containers; the ReplicaSet replaces missing Pods.

-   :material-update: **You update the image**

    ---

    **Why it matters:** this is how every new version of your code reaches the cluster.

    ⚠️ **Caution (Modifies Resources):**

    Change `image: nginx:1.21` to `image: nginx:1.22` in `nginx-deployment.yaml`, then:

    ```bash title="Apply the new image"
    kubectl apply -f nginx-deployment.yaml
    # deployment.apps/my-first-app configured
    ```

    **The flow:**

    1. The Pod template changed, so its hash changed
    2. The Deployment creates a **new** ReplicaSet for the new template
    3. It scales the new ReplicaSet up and the old one down, a few Pods at a time (a **rolling update**)
    4. The Service sends traffic to whichever Pods are ready, old or new

    **Result:** some Pods keep serving throughout. Whether users actually see no errors depends on two things this Deployment doesn't have yet: a readiness probe, so a new Pod gets traffic only once it can handle it, and a clean shutdown in the old Pods. [Health Checks and Probes](../../essentials/probes.md) covers both. The old ReplicaSet stays behind at 0 Pods, ready for a rollback.

-   :material-trash-can: **You delete the Deployment**

    ---

    **Why it matters:** cleanup removes everything the Deployment created, but nothing it didn't.

    🚨 **DANGER (Destructive):**

    ```bash title="Delete the Deployment"
    kubectl delete -f nginx-deployment.yaml
    ```

    **The flow:**

    1. The Deployment is deleted
    2. Its ReplicaSets name it as their owner, so the cluster's garbage collector deletes them next ([cascading deletion](https://kubernetes.io/docs/concepts/architecture/garbage-collection/#cascading-deletion))
    3. The Pods name the ReplicaSets as their owner, so they go too, after a short grace period to shut down
    4. The Service remains, with an empty endpoints list

    **Result:** everything the Deployment created is gone. The Service came from its own file, so it's deleted with its own command.

</div>

## Labels: The Glue

Everything above connects through **labels**: key-value pairs attached to objects. [Your First Deployment](first_deploy.md#understanding-the-yaml) showed where `app: nginx` appears in the two files. Three details complete the picture.

**The selector and the template must agree, and the cluster checks it.** A Deployment whose `selector` doesn't match its template's labels is rejected when you apply it. A Service is never checked against anything: a selector that matches no Pods is valid, and the Service just has no endpoints.

**Kubernetes adds a label of its own.** Every Pod a Deployment creates also carries `pod-template-hash`, the same hash that's in the ReplicaSet's name:

```bash title="See every label on the Pods"
kubectl get pods --show-labels
# NAME                            READY   STATUS    RESTARTS   AGE   LABELS
# my-first-app-7c5ddbdf54-8kp2m   1/1     Running   0          10m   app=nginx,pod-template-hash=7c5ddbdf54
```

Each ReplicaSet's selector includes its own hash. During a rolling update, the old and new ReplicaSets therefore each count only their own Pods, while the Service, which selects only `app: nginx`, sends traffic to both.

**Selection is by label, never by ownership.** Which ReplicaSet owns a Pod is recorded separately, in the Pod's `metadata.ownerReferences`. A Service has no owner relationship at all. That's why it can select Pods from two different Deployments that share a label, which is the basis of canary releases, and also why an unrelated app that happens to use the same label would receive your traffic.

!!! warning "Label Mismatches Are a Common Issue"
    If your Service has no endpoints, compare its selector with the Pods' labels: `kubectl describe service <name>` shows the selector, and `kubectl get pods --show-labels` shows the labels. They must match exactly, key and value.

## You've Completed Day One

Day One covered the path from an empty namespace to a running, reachable application: what Kubernetes is for, connecting with your own credentials, deploying from a file, the commands for inspecting and changing what you deployed, and, here, the objects behind it and how they behave when things change or fail.

That's enough to deploy and look after an application in a development namespace, and to describe a problem to a platform team in terms they'll recognize. A production service needs more than Day One covered, and each of these has its own Essentials article:

- [Health Checks and Probes](../../essentials/probes.md), so traffic only reaches Pods that can handle it, and updates don't drop requests
- [Resource Requests and Limits](../../essentials/resource_requests_limits.md), for setting the numbers in `resources:` from real usage
- [ConfigMaps and Secrets](../../essentials/config_and_secrets.md), for configuration and credentials kept out of the image
- [Deployments](../../essentials/deployments.md), for controlling rollout speed, and rolling back

## Practice Exercises

The exercises use the three-replica `my-first-app` from the top of this article.

??? question "Exercise 1: Trace Your Deployment"

    Trace the full hierarchy from the Deployment down to its Pods.

    **Goal:** see the ownership chain in the names.

    **Steps:**

    1. List the Deployments, ReplicaSets and Pods
    2. Identify which ReplicaSet belongs to your Deployment
    3. Identify which Pods belong to that ReplicaSet
    4. Confirm one Pod's owner from the Pod itself

    ??? tip "Solution"

        ```bash title="See the Full Chain"
        # 1. Your Deployment
        kubectl get deployments
        # NAME           READY   UP-TO-DATE   AVAILABLE   AGE
        # my-first-app   3/3     3            3           1m

        # 2. The ReplicaSet it created: Deployment name + template hash
        kubectl get replicasets
        # NAME                      DESIRED   CURRENT   READY   AGE
        # my-first-app-7c5ddbdf54   3         3         3       1m

        # 3. The Pods the ReplicaSet created: ReplicaSet name + random suffix
        kubectl get pods
        # NAME                            READY   STATUS    RESTARTS   AGE
        # my-first-app-7c5ddbdf54-8kp2m   1/1     Running   0          1m
        # my-first-app-7c5ddbdf54-j9xvq   1/1     Running   0          1m
        # my-first-app-7c5ddbdf54-wnr4k   1/1     Running   0          1m
        ```

        ```bash title="4. Ask a Pod who owns it"
        kubectl get pod my-first-app-7c5ddbdf54-8kp2m -o jsonpath='{.metadata.ownerReferences[0].kind}/{.metadata.ownerReferences[0].name}{"\n"}'
        # ReplicaSet/my-first-app-7c5ddbdf54
        ```

        **What you practiced:** the names make the hierarchy visible, but the names are a convention. The `ownerReferences` field is the actual record, and it's what cascading deletion follows.

??? question "Exercise 2: Watch Self-Healing in Action"

    Delete a Pod and watch the ReplicaSet replace it.

    **Goal:** see the ReplicaSet's half of self-healing.

    **Hint:** start `kubectl get pods --watch` in one terminal, then delete a Pod from another.

    ??? tip "Solution"

        In the first terminal:

        ```bash title="Watch Pods"
        kubectl get pods --watch
        ```

        In the second, delete one Pod:

        ⚠️ **Caution (Deletes a Pod, which is replaced):**

        ```bash title="Delete One Pod"
        kubectl delete pod my-first-app-7c5ddbdf54-8kp2m
        ```

        The first terminal shows:

        ```bash title="What the Watch Prints"
        # NAME                            READY   STATUS              RESTARTS   AGE
        # my-first-app-7c5ddbdf54-8kp2m   1/1     Terminating         0          5m
        # my-first-app-7c5ddbdf54-x7d4q   0/1     Pending             0          0s
        # my-first-app-7c5ddbdf54-x7d4q   0/1     ContainerCreating   0          1s
        # my-first-app-7c5ddbdf54-x7d4q   1/1     Running             0          3s
        ```

        **What you see:**

        1. The deleted Pod enters `Terminating`
        2. The ReplicaSet immediately creates a replacement with a new name (`Pending`)
        3. The scheduler places it and the kubelet starts it (`ContainerCreating`)
        4. It becomes `Running`, and the count is back to 3

        **What you practiced:** the ReplicaSet compares the Pods that exist with the number it wants, and makes up the difference. Deleting the Pod removed it entirely, which is the ReplicaSet's case; a container that crashes inside a Pod that still exists is the kubelet's, and only its restart count changes.

??? question "Exercise 3: Understand ReplicaSet Versioning"

    Update the image and watch the Deployment create a new ReplicaSet while keeping the old one.

    **Goal:** see how one Deployment manages several ReplicaSets.

    **Hint:** change `nginx:1.21` to `nginx:1.22` in `nginx-deployment.yaml`, then apply it.

    ??? tip "Solution"

        Check the ReplicaSets before the change:

        ```bash title="Before Update"
        kubectl get replicasets
        # NAME                      DESIRED   CURRENT   READY   AGE
        # my-first-app-7c5ddbdf54   3         3         3       10m
        ```

        Change the image in the file, then apply and watch:

        ```bash title="Apply and Watch the Update"
        kubectl apply -f nginx-deployment.yaml
        # deployment.apps/my-first-app configured

        kubectl rollout status deployment/my-first-app
        # Waiting for deployment "my-first-app" rollout to finish: 1 out of 3 new replicas have been updated...
        # Waiting for deployment "my-first-app" rollout to finish: 2 out of 3 new replicas have been updated...
        # deployment "my-first-app" successfully rolled out
        ```

        Check the ReplicaSets again:

        ```bash title="After Update"
        kubectl get replicasets
        # NAME                      DESIRED   CURRENT   READY   AGE
        # my-first-app-7c5ddbdf54   0         0         0       15m
        # my-first-app-556d429bd4   3         3         3       2m
        ```

        **What you see:**

        - **Old ReplicaSet** (`7c5ddbdf54`): scaled to 0, but still there
        - **New ReplicaSet** (`556d429bd4`): running all 3 Pods with the new image
        - Different template, different hash, different ReplicaSet

        Now roll back:

        ```bash title="Rollback to Previous Version"
        kubectl rollout undo deployment/my-first-app
        kubectl get replicasets
        # my-first-app-7c5ddbdf54 is back to 3; my-first-app-556d429bd4 is at 0
        ```

        The rollback is another rolling update, this time back to the old template, and the old ReplicaSet is reused for it. Your file still says `nginx:1.22`, so change it back to `nginx:1.21` before the next `apply`, or that `apply` will undo the rollback.

        **What you practiced:** each version of the Pod template has its own ReplicaSet, and moving between versions in either direction means scaling one up and the other down.

??? question "Exercise 4: Investigate Label Connections"

    Confirm that the Service found your Pods, then break and repair the connection.

    **Goal:** see that the label is the only link between a Service and its Pods.

    **Steps:**

    1. Show the Pods' labels
    2. Check which Pods the Service found
    3. Change the Service's selector to `app: nginx-typo`, apply it, and check again
    4. Put the selector back

    ??? tip "Solution"

        ```bash title="1. Show Pod Labels"
        kubectl get pods --show-labels
        # NAME                            READY   STATUS    RESTARTS   AGE   LABELS
        # my-first-app-7c5ddbdf54-8kp2m   1/1     Running   0          10m   app=nginx,pod-template-hash=7c5ddbdf54
        # my-first-app-7c5ddbdf54-j9xvq   1/1     Running   0          10m   app=nginx,pod-template-hash=7c5ddbdf54
        # my-first-app-7c5ddbdf54-wnr4k   1/1     Running   0          10m   app=nginx,pod-template-hash=7c5ddbdf54
        ```

        ```bash title="2. Check the Service"
        kubectl describe service my-first-app-svc
        # Name:              my-first-app-svc
        # Namespace:         dev-yourteam
        # Selector:          app=nginx
        # Type:              ClusterIP
        # IP:                10.96.123.45
        # Port:              <unset>  80/TCP
        # TargetPort:        80/TCP
        # Endpoints:         10.244.1.5:80,10.244.1.6:80,10.244.2.7:80
        # ...
        ```

        ⚠️ **Caution (Modifies the Service):** edit `nginx-service.yaml` so the selector reads `app: nginx-typo`, then:

        ```bash title="3. Break the Selector"
        kubectl apply -f nginx-service.yaml
        # service/my-first-app-svc configured

        kubectl describe service my-first-app-svc | grep Endpoints
        # Endpoints:         <none>
        ```

        The apply succeeded: nothing checks that a Service's selector matches anything. Change the selector back to `app: nginx`, apply again, and the three endpoints return.

        **What you practiced:** a Service doesn't know about Deployments. It looks for Pods carrying its selector's labels, and a typo there fails silently.

## Quick Recap

The four objects behind one deployment, and how often you'll deal with each directly:

| Resource | Job | You Interact With It? |
|----------|-----|-----------------------|
| **Deployment** | Holds the desired state (template, replicas, rollout) | ✅ Yes - for scaling, updates, rollbacks |
| **ReplicaSet** | Keeps the right number of Pods from one template | ⚠️ Rarely - the Deployment manages it |
| **Pod** | Runs your container(s) | ✅ Yes - for logs, debugging, troubleshooting |
| **Service** | Gives the Pods one stable address | ✅ Yes - for reaching your application |

**Key Insights:**

- One `apply` creates a chain: Deployment → ReplicaSet → Pods; the Service comes from its own file
- Controllers do the work, each comparing what you asked for with what exists
- Self-healing has two layers: the kubelet restarts crashed containers, and the ReplicaSet replaces missing Pods
- Each template version gets its own ReplicaSet, which is how rolling updates and rollbacks work
- Labels connect the pieces; ownership is recorded separately
- `kubectl describe` shows what happened, in the events

## What's Next

Essentials goes through each of these objects in depth, starting with the one everything else exists to run:

- **[Pods](../../essentials/pods.md)** - What a Pod really is, multi-container Pods, and the Pod lifecycle
- **[Essentials Overview](../../essentials/overview.md)** - The full Essentials tier and its reading order
- **[Your First Helm Deployment](../helm/first_deploy.md)** - Day One's other path, for applications that arrive as a Helm chart

## Further Reading

### Official Documentation

- [Kubernetes Concepts: Workloads](https://kubernetes.io/docs/concepts/workloads/) - Official overview of Pods, Controllers, and Workloads
- [Deployments](https://kubernetes.io/docs/concepts/workloads/controllers/deployment/) - How the Deployment controller rolls out, scales and rolls back
- [ReplicaSets](https://kubernetes.io/docs/concepts/workloads/controllers/replicaset/) - Understanding ReplicaSets and when you'd use them directly
- [Pods](https://kubernetes.io/docs/concepts/workloads/pods/) - The atomic unit of Kubernetes
- [Services, Load Balancing, and Networking](https://kubernetes.io/docs/concepts/services-networking/) - How networking works in Kubernetes

### Deep Dives

- [Objects In Kubernetes](https://kubernetes.io/docs/concepts/overview/working-with-objects/) - How Kubernetes represents resources (spec, status, metadata)
- [Labels and Selectors](https://kubernetes.io/docs/concepts/overview/working-with-objects/labels/) - How resources find each other
- [Garbage Collection](https://kubernetes.io/docs/concepts/architecture/garbage-collection/) - Owner references and cascading deletion
- [Kubernetes Components](https://kubernetes.io/docs/concepts/overview/components/) - Control plane and node components explained

### Related Learning

- [Finite State Machines](https://cs.bradpenney.io/efficiency/finite_state_machines/) - The formal model behind a controller: a loop that moves the actual state toward the desired one
- [What Is GitOps?](https://gitops.bradpenney.io/day_one/what_is_gitops/) - The same desired-state idea one level up: a controller makes the cluster match a Git repository

### Related Articles

- [What Is Kubernetes?](../what_is_kubernetes.md) - Review the fundamentals and the problem Kubernetes solves
- [Your First Deployment](first_deploy.md) - Revisit the deployment process with your new understanding
- [Essential kubectl Commands](commands.md) - Commands for investigating resource relationships
- [Day One Overview](../overview.md) - All Day One articles, kubectl and Helm paths
