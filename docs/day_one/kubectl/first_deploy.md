---
date: "2026-02-08 15:51"
title: Your First Kubernetes Deployment - Using kubectl
description: Deploy your first containerized application to Kubernetes with kubectl. Step-by-step guide covering Pods, Services, and troubleshooting common issues.
---
# Your First Deployment

!!! tip "Part of Day One: Getting Started"
    This is the third article in [Day One: Getting Started](../overview.md). Make sure you've completed [Getting kubectl Access](access.md) first.

Deploying to Kubernetes means writing down what should run, in a file, and handing that file to the cluster. Kubernetes then creates whatever is needed to make it true and keeps it true. This article does that once, end to end, with a small web server: write the file, apply it, give it a stable address, test it, scale it, and remove it. Everything happens in your own namespace, so a mistake stays there.

!!! info "What You'll Learn"

    By the end of this article, you'll know how to:

    - **Write a Deployment manifest** - A file that describes what should run
    - **Apply it to your cluster** - Use `kubectl apply` to deploy
    - **Give it a Service** - One stable name and address for your Pods
    - **Test and verify** - Reach the app from your laptop and from inside the cluster
    - **Scale your application** - Change the number of copies through the file
    - **Clean up resources** - Remove what you've created

## The Deployment Journey

Everything in this article starts with one command and one file. Here is what that single `kubectl apply` sets in motion:

<figure markdown>
![kubectl apply sends one file. It creates a Deployment named my-first-app, which keeps 2 replicas of nginx:1.21. The Deployment creates a ReplicaSet, which keeps the Pod count at 2, and the ReplicaSet creates Pod 1 and Pod 2, each running an nginx container.](../../images/kubectl_first_deploy/what_apply_creates.svg){ width="900" }
<figcaption>You write the Deployment. Kubernetes creates the ReplicaSet and the Pods for you, and keeps them at the count you asked for.</figcaption>
</figure>

---

## Your First Deployment

The whole deployment is one file, read first and then applied.

### Understanding the YAML

The example is `nginx`, a small, widely used web server. It's a convenient first deployment because it starts in a second, needs no configuration, and answers in a browser with a recognizable welcome page. Your own application goes through exactly the same steps later.

A **manifest** is a YAML file describing one or more Kubernetes objects. This one describes a **Deployment**: an object that keeps a chosen number of identical **Pods** running, where a Pod is Kubernetes' wrapper around one or more containers.

``` yaml title="nginx-deployment.yaml" linenums="1"
apiVersion: apps/v1  # (1)!
kind: Deployment  # (2)!
metadata:
  name: my-first-app  # (3)!
  labels:
    app: nginx
spec:
  replicas: 2  # (4)!
  selector:
    matchLabels:
      app: nginx  # (5)!
  template:
    metadata:
      labels:
        app: nginx  # (6)!
    spec:
      containers:
      - name: nginx
        image: nginx:1.21  # (7)!
        ports:
        - containerPort: 80  # (8)!
        resources:  # (9)!
          requests:
            cpu: 50m
            memory: 64Mi
          limits:
            memory: 128Mi
```

1. The API group and version that defines Deployments
2. The kind of object: a Deployment, which manages Pods for you
3. Must be unique among Deployments in your namespace
4. How many copies of the Pod to keep running; if one disappears, a replacement is created
5. How the Deployment recognizes its Pods: any Pod carrying the label `app: nginx`
6. The label every new Pod gets. It must satisfy the selector above, or the cluster rejects the file
7. The container image and its version tag. Pin a version; `:latest` changes underneath you and makes two Pods of the "same" Deployment differ
8. The port the container listens on, recorded for people and tools to read
9. How much CPU and memory to reserve for each Pod (`50m` is 5% of one CPU core), and a memory ceiling. Many company namespaces refuse Pods without these. [Resource Requests and Limits](../../essentials/resource_requests_limits.md) explains what each number promises

These field names aren't a convention of this site: everything under `spec` is defined by one short Go struct in the Kubernetes source, [`DeploymentSpec`, apps/v1/types.go](https://github.com/kubernetes/api/blob/v0.36.2/apps/v1/types.go#L378-L421).

!!! tip "Labels Are the Glue"
    `app: nginx` appears three times in that file, and only two of them have to agree:

    1. **Deployment metadata** (line 6) labels the Deployment object itself. Nothing selects on it; it's there for people and tools filtering lists
    2. **Selector** (line 11) is what the Deployment looks for
    3. **Pod template labels** (line 15) are what every new Pod carries

    The selector and the template labels must match. If they don't, `kubectl apply` fails with `` `selector` does not match template `labels` `` and nothing is created. The Service in the next step selects Pods the same way, but nothing checks it for you: a Service whose selector matches no Pods is accepted and silently sends traffic nowhere. [Understanding What Happened](understanding.md#labels-the-glue) goes further.

    ![Two Pods wear the label app: nginx and a third wears app: redis. The Deployment's selector app: nginx and the Service's selector app: nginx both point to the two nginx Pods: the Deployment manages them and the Service sends incoming traffic to them. No selector matches the redis Pod, so both ignore it.](../../images/kubectl_first_deploy/labels_glue.svg){ width="900" }

    *Both selectors look for the same label. A Pod without it is invisible to them, whatever its name.*

    Labels only *find* Pods. Which Deployment actually owns a Pod is recorded separately, in the Pod's `ownerReferences` field.

### Deploying It

Deploying is three steps: save the file, apply it, and watch the Pods start.

<div class="grid cards" markdown>

-   :material-file-edit: **Step 1: Create the File**

    ---

    Create `nginx-deployment.yaml` with the content above. You can use any text editor (`nano`, `vim`, or your IDE).

    **Why this matters:** The file is the record of what should run. Keeping it means you can apply it again, change it, or delete exactly what it created.

-   :material-rocket-launch: **Step 2: Apply It**

    ---

    ⚠️ **Caution (Modifies Resources):**

    ``` bash title="Apply the Deployment"
    kubectl apply -f nginx-deployment.yaml
    # deployment.apps/my-first-app created
    ```

    `apply` sends the file to the cluster, which records it as the desired state and starts creating Pods. It lands in your current namespace; [Getting kubectl Access](access.md#step-2-check-your-namespace) showed how to check which one that is.

    In your own dev namespace, the blast radius is your own work. If something goes wrong, `kubectl delete -f nginx-deployment.yaml` removes it and you apply again.

-   :material-eye-check: **Step 3: Watch It Come Up**

    ---

    ✅ **Safe (Read-Only):**

    ``` bash title="Check Pod Status"
    kubectl get pods
    # NAME                            READY   STATUS              RESTARTS   AGE
    # my-first-app-7c5ddbdf54-2xkqn   0/1     ContainerCreating   0          5s
    # my-first-app-7c5ddbdf54-8mz4p   0/1     ContainerCreating   0          5s
    ```

    `ContainerCreating` means the image is downloading and the container is starting. `rollout status` waits until every Pod is ready, then returns:

    ``` bash title="Wait for the rollout"
    kubectl rollout status deployment/my-first-app
    # deployment "my-first-app" successfully rolled out

    kubectl get pods
    # NAME                            READY   STATUS    RESTARTS   AGE
    # my-first-app-7c5ddbdf54-2xkqn   1/1     Running   0          20s
    # my-first-app-7c5ddbdf54-8mz4p   1/1     Running   0          20s
    ```

    `READY 1/1` means one of one containers in the Pod is ready. The random suffixes in the names come from Kubernetes, which is why later commands refer to the Deployment rather than a Pod name where they can.

</div>

### Making It Accessible

Each Pod has its own IP address inside the cluster, but there are two of them, and the addresses change whenever a Pod is replaced. Nothing should depend on a Pod's address. A **Service** gives the group one stable name and address, and spreads traffic across whichever matching Pods exist right now.

``` yaml title="nginx-service.yaml" linenums="1"
apiVersion: v1  # (1)!
kind: Service  # (2)!
metadata:
  name: my-first-app-svc  # (3)!
spec:
  type: ClusterIP  # (4)!
  selector:
    app: nginx  # (5)!
  ports:
  - port: 80  # (6)!
    targetPort: 80  # (7)!
```

1. Services are part of the core API, version `v1`
2. The kind of object: a Service
3. The Service's name, which also becomes its DNS name inside the cluster
4. `ClusterIP`, the default, gives an address reachable only from inside the cluster. That's the right choice here: you'll reach it from your laptop through `kubectl` in the next step, without opening anything to the network
5. Traffic goes to every Pod whose labels match this selector
6. The port the Service listens on
7. The port on the Pod to send traffic to (the container's port 80)

The Service's fields come from [`ServiceSpec`, core/v1/types.go](https://github.com/kubernetes/api/blob/v0.36.2/core/v1/types.go#L5979-L6227). Services that accept traffic from outside the cluster (`NodePort`, `LoadBalancer`) affect everyone sharing it, so they're usually a platform team decision. [Services](../../essentials/services.md) compares the types.

**Apply the Service:**

⚠️ **Caution (Modifies Resources):**

```bash title="Create the Service"
kubectl apply -f nginx-service.yaml
# service/my-first-app-svc created
```

✅ **Safe (Read-Only):**

```bash title="Verify Service Created"
kubectl get service my-first-app-svc
# NAME               TYPE        CLUSTER-IP     EXTERNAL-IP   PORT(S)   AGE
# my-first-app-svc   ClusterIP   10.96.123.45   <none>        80/TCP    10s
```

### Testing It

There are two useful views of the Service: from your laptop, the way you'll check your own work, and from inside the cluster, the way other applications will reach it.

=== "Option 1: Port Forward (Easiest)"

    **Goal:** Reach the Service from your own machine without exposing it to anyone else.

    ✅ **Safe (Creates Temporary Tunnel):**

    ``` bash title="Forward Local Port to Service"
    kubectl port-forward service/my-first-app-svc 8080:80
    # Forwarding from 127.0.0.1:8080 -> 80
    ```

    `kubectl` opens a tunnel from port 8080 on your machine, through the API server, to one of the Service's Pods. Only you can use it, and it closes when you stop the command. Open `http://localhost:8080` in your browser and you should see the "Welcome to nginx!" page. Press `Ctrl+C` to stop.

=== "Option 2: From Inside the Cluster"

    **Goal:** Reach the Service by name, the way another application in your namespace would.

    ⚠️ **Caution (Creates Temporary Pod):**

    ``` bash title="Create Test Pod"
    kubectl run test --image=busybox:1.37 --restart=Never -it --rm -- sh   # (1)!
    ```

    1. Starts a throwaway Pod running `busybox`, a tiny image with basic network tools, and opens a shell in it. `--rm` deletes the Pod when you exit, and `--restart=Never` stops Kubernetes from restarting it in the meantime. If your cluster only allows images from your company's registry, this is refused; Option 1 is enough on its own.

    ✅ **Safe (Read-Only from Inside Pod):**

    ``` bash title="Test Service from Inside Cluster"
    # Once inside the pod prompt:
    wget -O- http://my-first-app-svc
    # <!DOCTYPE html> ... <title>Welcome to nginx!</title> ...
    exit
    ```

    `my-first-app-svc` resolves because the cluster's DNS gives every Service a name. From another namespace, the name would be `my-first-app-svc.<your-namespace>`.

---

## Understanding What Happened

Think of a **Deployment like a Factory Manager**. You hand the Manager a blueprint (your YAML) and say "I want 2 copies running." The Manager appoints a Supervisor (a **ReplicaSet**) to watch the factory floor and keep exactly 2 machines (**Pods**) running.

The Service is the reception desk: visitors ask for it by name, and it sends them to whichever machines are working right now.

You declared the result you wanted; Kubernetes worked out the steps, and keeps checking that the result still holds. [Understanding What Happened](understanding.md), the last Day One article, follows the same deployment through the cluster's components step by step.

### Common Pitfalls

These are the problems a first deployment most often hits. Each one names the command that shows the cause; [Essential kubectl Commands](commands.md) covers those commands in depth.

??? question "Pods Stuck in 'ImagePullBackOff'"
    **Problem:** Kubernetes can't download your container image. `ErrImagePull` is the first failure; `ImagePullBackOff` means it's now waiting longer between retries.

    **Check it:**

    ```bash title="See detailed error"
    kubectl describe pod my-first-app-7c5ddbdf54-2xkqn
    # The Events section at the bottom gives the reason
    ```

    **Common causes:**

    - **Typo in image name** - `nginx:1.21` not `nginx:121`
    - **Image doesn't exist** - Check the registry
    - **Private registry without credentials** - See below
    - **Registry unreachable or limiting you** - The cluster can't reach Docker Hub, or has hit its pull rate limit

    **Fix:** Correct the image name in your YAML and reapply.

    ??? warning "Private Registry Authentication (Common in Companies)"
        **If your company uses a private container registry** (AWS ECR, Google Artifact Registry, Azure Container Registry, or self-hosted), Kubernetes needs permission to pull from it.

        **How to tell if this is your issue:**

        ```bash title="Check the error message"
        kubectl describe pod my-app-7c5ddbdf54-2xkqn
        # Events:
        #   Warning  Failed   10s  Failed to pull image "mycompany.azurecr.io/my-app:1.4.2": ... unauthorized
        #   Warning  Failed   10s  Error: ErrImagePull
        ```

        **Ask first.** On the cloud registries, pulls are usually authorized through the cluster's own cloud identity, so no secret is needed at all, and many platform teams pre-install a pull secret in each namespace. If you're told to create one yourself, it's an **imagePullSecret**: a Secret holding registry credentials that a Pod names when pulling.

        Create it without typing the password on the command line, where it would land in your shell history and be visible to other processes. `podman login` prompts for the password and writes it to a file, and the Secret is built from that file:

        ```bash title="1. Create the imagePullSecret from a login file"
        podman login mycompany.azurecr.io --authfile ./registry-auth.json   # (1)!
        kubectl create secret generic my-registry-secret \
          --type=kubernetes.io/dockerconfigjson \
          --from-file=.dockerconfigjson=./registry-auth.json
        # secret/my-registry-secret created
        rm ./registry-auth.json   # (2)!
        ```

        1. Prompts for the username and password your platform team gave you, and saves them in the standard registry-login format Kubernetes reads.
        2. The Secret now holds the credentials; the local copy is no longer needed.

        ```yaml title="2. Reference the secret in your Deployment"
        apiVersion: apps/v1
        kind: Deployment
        metadata:
          name: my-app
        spec:
          replicas: 2
          selector:
            matchLabels:
              app: my-app
          template:
            metadata:
              labels:
                app: my-app
            spec:
              imagePullSecrets:  # Add this
              - name: my-registry-secret  # Reference the secret
              containers:
              - name: my-app
                image: mycompany.azurecr.io/my-app:1.4.2  # Private image
                ports:
                - containerPort: 80
        ```

        ```bash title="3. Reapply the Deployment"
        kubectl apply -f deployment.yaml
        # Now Kubernetes can authenticate and pull the private image
        ```

        The Deployment names only the Secret, never the credentials themselves, so the manifest stays safe to keep in Git. The question to bring your platform team: "Do I need a pull secret for our registry, and is one already in my namespace?"

??? question "Deployment Shows '0/2 Ready'"
    **Problem:** The Deployment exists, but its Pods aren't running.

    **Check it:**

    ```bash title="See what's wrong"
    kubectl get pods
    kubectl describe deployment my-first-app
    ```

    What `kubectl get pods` shows points to the cause:

    - **No Pods at all** - The namespace refused them, most often because of a quota (a cap on the namespace's total CPU and memory). `kubectl get events --sort-by=.metadata.creationTimestamp` shows a message containing `exceeded quota` or `must specify` requests or limits
    - **`Pending`** - No node has enough unreserved CPU or memory for the Pod's requests. `kubectl describe pod <pod-name>` says `Insufficient cpu` or `Insufficient memory`
    - **`ImagePullBackOff`** - See the entry above
    - **`CrashLoopBackOff`** - The container starts and then exits. `kubectl logs <pod-name>` shows why

??? question "Service Can't Find Pods (no endpoints)"
    **Problem:** The Service exists, but requests to it fail: `port-forward` can't find a Pod to connect to, and a request from inside the cluster is refused.

    **Check it:** A Service records the Pods it found in EndpointSlice objects, which you can list by the Service's name:

    ```bash title="Check which Pods the Service found"
    kubectl get endpointslices -l kubernetes.io/service-name=my-first-app-svc
    # NAME                     ADDRESSTYPE   PORTS   ENDPOINTS               AGE
    # my-first-app-svc-x7k2p   IPv4          80      10.244.1.12,10.244.2.7  1m
    ```

    `ENDPOINTS` lists the Pod addresses. If it says `<unset>`, the Service's selector matches no running Pods: compare `selector` in `nginx-service.yaml` with the Pod template labels in `nginx-deployment.yaml`, character for character.

??? question "Changes to YAML Don't Apply"
    **Problem:** You edited the YAML but nothing changed, or `apply` returned an error.

    **Common causes:**

    - **Forgot to save the file** - Check your editor
    - **Applied a different file** - Check the filename in the command
    - **Changed a field that can't be changed** - `apply` fails with `field is immutable`. On a Deployment, the selector is the usual one

    **Fix:** Save, check the filename, and apply again. For an immutable field in a dev namespace, delete the object with `kubectl delete -f` and apply the new file.

When the cause isn't obvious, the same four commands, in this order, narrow most problems down: `kubectl get pods` for the status, `kubectl describe pod <name>` for the events, `kubectl logs <pod-name>` for what the application said, and `kubectl get events --sort-by=.metadata.creationTimestamp` for everything that happened in the namespace recently.

---

## Working With Your Deployment

Once the Deployment is running, the day-to-day work is reading its state, changing the file, and eventually removing it.

### Exploring Your Deployment

These commands look without changing anything.

✅ **Safe (Read-Only):**

```bash title="See All Resources"
kubectl get all
# Shows Deployments, ReplicaSets, Pods and Services
# (despite the name, not ConfigMaps, Secrets or Ingresses)
```

```bash title="Detailed Deployment Info"
kubectl describe deployment my-first-app
# Shows: replicas, strategy, events, conditions
```

```bash title="View Pod Logs"
kubectl logs deployment/my-first-app   # (1)!
# nginx's access and error log lines
kubectl logs -f deployment/my-first-app   # (2)!
```

1. Naming the Deployment saves looking up a Pod name; `kubectl` picks one of its Pods. Name a Pod directly when you need a specific one.
2. `-f` follows the log live. Press `Ctrl+C` to stop.

`kubectl exec` runs a command inside a running container. It's labeled with care because it acts inside your live application, with the container's access to its data and secrets, even when the command itself only reads:

⚠️ **Caution (Runs Inside the Container):**

```bash title="Execute Command in Pod"
kubectl exec deployment/my-first-app -- nginx -v
# nginx version: nginx/1.21.6
```

### Scaling Up

Scaling means changing `replicas:` in the file and applying it again. The file stays the record of what should run, so the next `apply` won't quietly undo the change.

⚠️ **Caution (Modifies Resources):**

Edit `nginx-deployment.yaml` and change `replicas: 2` to `replicas: 5`, then:

```bash title="Apply the Updated Deployment"
kubectl apply -f nginx-deployment.yaml
# deployment.apps/my-first-app configured
```

✅ **Safe (Read-Only):**

```bash title="Verify Scaling"
kubectl get pods
# NAME                            READY   STATUS    RESTARTS   AGE
# my-first-app-7c5ddbdf54-2xkqn   1/1     Running   0          5m
# my-first-app-7c5ddbdf54-8mz4p   1/1     Running   0          5m
# my-first-app-7c5ddbdf54-kx9qw   1/1     Running   0          10s
# my-first-app-7c5ddbdf54-p2mzn   1/1     Running   0          10s
# my-first-app-7c5ddbdf54-w4r7t   1/1     Running   0          10s
```

Kubernetes compared the new count with the existing two Pods and created three more. Scaling down works the same way: lower the number, apply, and the extra Pods are removed.

### Cleaning Up

Deleting through the same files you applied removes exactly what they created:

🚨 **DANGER (Destructive):**

```bash title="Delete Resources from Files"
kubectl delete -f nginx-deployment.yaml
# deployment.apps "my-first-app" deleted
kubectl delete -f nginx-service.yaml
# service "my-first-app-svc" deleted
```

Deleting by type and name does the same: `kubectl delete deployment my-first-app` and `kubectl delete service my-first-app-svc`.

!!! warning "There's No Undo"
    Deleting a Deployment also deletes its ReplicaSet and its Pods, which get a short grace period to shut down and are then gone. In your dev namespace that's the point of cleaning up. Anywhere shared, confirm your context and namespace before you press Enter.

---

## Practice Exercise

The exercise repeats the whole cycle with new names, from an empty namespace to an empty namespace again.

??? question "Exercise: Deploy and Remove a Second App"
    **Goal:** Deploy nginx with 3 replicas under new names, give it a Service, reach it, scale it, and remove it.

    **Steps:**

    1. Create deployment YAML with 3 replicas
    2. Apply it
    3. Create service YAML
    4. Apply it
    5. Access it with port-forward
    6. Scale to 5 replicas
    7. Clean up

    ??? tip "Solution"
        **Step 1: Create Deployment YAML**

        Create `my-deployment.yaml`:

        ``` yaml title="my-deployment.yaml" linenums="1"
        apiVersion: apps/v1
        kind: Deployment
        metadata:
          name: practice-app
          labels:
            app: practice
        spec:
          replicas: 3
          selector:
            matchLabels:
              app: practice
          template:
            metadata:
              labels:
                app: practice
            spec:
              containers:
              - name: nginx
                image: nginx:1.21
                ports:
                - containerPort: 80
                resources:
                  requests:
                    cpu: 50m
                    memory: 64Mi
                  limits:
                    memory: 128Mi
        ```

        **Step 2: Apply Deployment**

        ```bash title="Apply deployment"
        kubectl apply -f my-deployment.yaml
        # deployment.apps/practice-app created

        kubectl rollout status deployment/practice-app
        # deployment "practice-app" successfully rolled out
        ```

        **Step 3: Create Service YAML**

        Create `my-service.yaml`:

        ``` yaml title="my-service.yaml" linenums="1"
        apiVersion: v1
        kind: Service
        metadata:
          name: practice-svc
        spec:
          type: ClusterIP
          selector:
            app: practice
          ports:
          - port: 80
            targetPort: 80
        ```

        **Step 4: Apply Service**

        ```bash title="Apply service"
        kubectl apply -f my-service.yaml
        # service/practice-svc created

        kubectl get endpointslices -l kubernetes.io/service-name=practice-svc
        # ENDPOINTS should list three Pod addresses
        ```

        **Step 5: Access with Port Forward**

        ```bash title="Port-forward to test locally"
        kubectl port-forward service/practice-svc 8080:80
        # Forwarding from 127.0.0.1:8080 -> 80
        ```

        Open `http://localhost:8080` in a browser: you should see the nginx welcome page. Press `Ctrl+C` to stop port forwarding.

        **Step 6: Scale to 5 Replicas**

        Edit `my-deployment.yaml` and change `replicas: 3` to `replicas: 5`, then:

        ```bash title="Apply updated replica count"
        kubectl apply -f my-deployment.yaml
        # deployment.apps/practice-app configured

        kubectl get pods
        # Should show 5 pods now
        ```

        **Step 7: Clean Up**

        ```bash title="Delete resources"
        kubectl delete -f my-deployment.yaml
        kubectl delete -f my-service.yaml
        ```

        **What you practiced:** writing both manifests from scratch, checking that the Service found its Pods, reaching the app through port-forward, scaling through the file, and cleaning up through the same files.

---

## Quick Recap

Every step in this article, and the command behind it:

| What You Did | Command |
|--------------|---------|
| **Created Deployment** | `kubectl apply -f nginx-deployment.yaml` |
| **Waited for it** | `kubectl rollout status deployment/my-first-app` |
| **Created Service** | `kubectl apply -f nginx-service.yaml` |
| **Checked the Service found Pods** | `kubectl get endpointslices -l kubernetes.io/service-name=my-first-app-svc` |
| **Accessed App** | `kubectl port-forward service/my-first-app-svc 8080:80` |
| **Scaled** | Edit `replicas:` in the file → `kubectl apply -f` |
| **Cleaned Up** | `kubectl delete -f` with the same files |

## What's Next?

Two Day One articles build on this deployment, and a third, on the GitOps site, shows what replaces it in production:

- **[Essential kubectl Commands](commands.md)** - The commands for inspecting, debugging and changing what you deployed
- **[Understanding What Happened](understanding.md)** - What the Deployment, ReplicaSet and Pods are, and how they relate
- **[What Is GitOps?](https://gitops.bradpenney.io/day_one/what_is_gitops/)** - In production, the `kubectl apply` you just ran is usually replaced by a Git commit that the cluster applies itself

The [Day One Overview](../overview.md) shows the complete path.

---

## Further Reading

### Official Documentation

- [Kubernetes Docs: Deployments](https://kubernetes.io/docs/concepts/workloads/controllers/deployment/) - Complete Deployment reference with examples
- [Kubernetes Docs: Services](https://kubernetes.io/docs/concepts/services-networking/service/) - Service types and networking concepts
- [kubectl apply](https://kubernetes.io/docs/reference/kubectl/generated/kubectl_apply/) - Every flag of `kubectl apply`
- [kubectl get](https://kubernetes.io/docs/reference/kubectl/generated/kubectl_get/) - Every flag of `kubectl get`

### Deep Dives

- [Understanding Kubernetes Objects](https://kubernetes.io/docs/concepts/overview/working-with-objects/) - How Kubernetes represents resources
- [Kubernetes API Concepts](https://kubernetes.io/docs/reference/using-api/api-concepts/) - Understanding `apiVersion`, `kind`, and `metadata`

### Related Learning

- [Reading and Modifying YAML in Python](https://python.bradpenney.io/essentials/yaml/) - Reading, changing and writing YAML from code, including multi-document files like Kubernetes manifests

### Related Articles

- [Day One Overview](../overview.md) - See all Day One articles
- [Getting kubectl Access](access.md) - Review how to connect to your cluster
- [What Is Kubernetes?](../what_is_kubernetes.md) - Understanding Kubernetes fundamentals

