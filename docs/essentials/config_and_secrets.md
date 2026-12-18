---
date: "2026-02-08 15:51"
title: "ConfigMaps and Secrets: Decoupling Config in Kubernetes"
description: "How ConfigMaps and Secrets keep configuration out of container images: env vars vs files, how updates reach Pods, and what a Secret protects."
---
# ConfigMaps and Secrets: Configuration as a First-Class Object

<!-- PATHWAY_ROADMAP:START -->
<div class="pathway-pills" markdown>
:material-map-marker-path: <span class="pathway-pills__label">Part of a deep dive:</span> [Core Primitives](pods.md){: .pathway-pill }
</div>

??? abstract ":material-map-legend: Consult the map"

    <div class="grid cards" markdown>

    -   :material-cube-outline: __Core Primitives__ — step 3 of 5

        ---

        ← [Services - Stable Networking for Pods](services.md) · **you are here** · [Namespaces](namespaces.md) →

        [Start the deep dive →](pods.md)

    </div>
<!-- PATHWAY_ROADMAP:END -->

A container image should be **environment-agnostic**. The same `myapp:v1.4.2` artifact that runs in dev should run in staging and production unchanged: same bytes, same SHA. The only thing that differs is configuration: the database URL, the log level, the feature flags, the API credentials.

Configuration baked into the image breaks that. Promoting to production then means rebuilding, every environment runs a different artifact, and any credential in the image sits in a layer that anyone allowed to pull the image can extract.

**ConfigMaps and Secrets keep configuration out of the image.** They're objects in the cluster whose contents are injected into a container when it starts: ConfigMaps for non-sensitive settings, Secrets for credentials. This article covers how each is created and consumed, how changes reach running Pods, and what a Secret does and doesn't protect.

!!! info "What You'll Learn"
    By the end of this article, you'll understand:

    - **Why configuration is externalized** from the image, and what that buys you operationally
    - **ConfigMaps**: defining them declaratively, in Git
    - **Two ways to consume config**, environment variables or mounted files, and what each costs
    - **Secrets**: what they are, and why base64 isn't encryption
    - **Update propagation**: why an env-var change needs a restart and a mounted file usually doesn't
    - **The security model**: who can read a Secret, encryption at rest, and keeping credentials in a secret manager instead of Git

---

<figure markdown>
![A ConfigMap, for non-sensitive settings, and a Secret, for sensitive values, can each reach your container two ways. As environment variables, such as LOG_LEVEL and DB_PASSWORD, which are read once at process start, so a change needs a Pod restart. Or as mounted files, such as /etc/config/app.yaml and /etc/secrets/db, which the kubelet updates in place, eventually, so an app that re-reads its config picks up changes with no restart.](../images/essentials_config_and_secrets/delivery.svg){ width="900" }
<figcaption>How you deliver config decides what a change costs: a restart for env vars, nothing for files the app re-reads.</figcaption>
</figure>

---

## Why Externalize Configuration?

The principle predates Kubernetes: it's factor III of the [Twelve-Factor App](https://12factor.net/config), keep configuration in the environment rather than the code. Kubernetes provides objects to hold it.

The payoff is concrete:

| Benefit | What it gives you |
| :--- | :--- |
| **One artifact, every environment** | The image you tested is the image you promote; the differences live in ConfigMaps and Secrets. |
| **Config changes without a rebuild** | Changing a setting means changing an object and rolling the workload, not building a new image. |
| **Separation of duties** | Configuration, credentials and application code can be owned by different people. On a GitOps-managed cluster, settings live in the config repository and credentials in a secret manager. |
| **Auditability** | Configuration is a versioned object, not a value buried in an image layer. |

ConfigMaps and Secrets are nearly identical mechanically. The split exists so that sensitive values can be handled differently: readable by fewer people, encrypted where the cluster stores them, kept out of Git. That only works if the data goes in the right one; a password in a ConfigMap gets none of it.

---

## ConfigMaps: Non-Sensitive Configuration

A ConfigMap is a set of string keys and values that lives in a namespace, up to 1 MiB in total. It takes the place of the `.env` file or `config.yaml` that would otherwise be baked into the image.

### Define It Declaratively (the default)

Non-sensitive configuration belongs in version control next to the other manifests, so a ConfigMap is written as YAML:

``` yaml title="app-config.yaml" linenums="1"
apiVersion: v1
kind: ConfigMap
metadata:
  name: app-config
data:  # (1)!
  LOG_LEVEL: "info"
  FEATURE_NEW_CHECKOUT: "true"  # (2)!
  CACHE_URL: "redis://redis-svc:6379"
  app.properties: |  # (3)!
    server.port=8080
    server.timeout=30s
```

1. Every value is a string. `"true"` is quoted because YAML would otherwise read it as a boolean, which the API rejects in `data`.
2. Feature flags are a typical use: change behavior without a rebuild.
3. A value can be a whole file. The `|` block scalar keeps the newlines, so `app.properties` mounts as a real multi-line file.

Unlike Deployments or Services, a ConfigMap has no `spec`: `data` sits directly on the object. That's visible in the real struct: [`ConfigMap`, core/v1/types.go](https://github.com/kubernetes/api/blob/v0.36.2/core/v1/types.go#L8077-L8109) in the Kubernetes API source.

⚠️ **Caution (Modifies Resources):**

``` bash title="Apply the ConfigMap"
kubectl apply -f app-config.yaml
# configmap/app-config created
```

`kubectl create configmap app-config --from-literal=LOG_LEVEL=info` builds the same kind of object from the command line. It leaves nothing in Git for anyone to review or reapply, so it's for scratch experiments only.

---

## Consuming Config in a Pod

A ConfigMap's data reaches a container in one of two ways, and the choice decides what happens when the data changes (covered [below](#update-propagation-the-gotcha-that-bites-everyone)).

=== "As environment variables"

    ``` yaml title="pod-config-env.yaml" linenums="1"
    apiVersion: v1
    kind: Pod
    metadata:
      name: myapp
    spec:
      containers:
      - name: app
        image: myapp:1.4.2
        env:
        - name: LOG_LEVEL  # (1)!
          valueFrom:
            configMapKeyRef:
              name: app-config
              key: LOG_LEVEL
        envFrom:  # (2)!
        - configMapRef:
            name: app-config
    ```

    1. Map one key to one environment variable, which can have a different name from the key.
    2. Turn **every** key into an environment variable at once. Convenient, but it includes keys like `app.properties`, which becomes an awkward multi-line variable.

    **Tradeoff:** the simplest option for apps that already read their settings from the environment. But environment variables are **set once, when the container starts**: a ConfigMap change does nothing until the Pod is replaced.

=== "As mounted files"

    ``` yaml title="pod-config-volume.yaml" linenums="1"
    apiVersion: v1
    kind: Pod
    metadata:
      name: myapp
    spec:
      containers:
      - name: app
        image: myapp:1.4.2
        volumeMounts:
        - name: config
          mountPath: /etc/config  # (1)!
          readOnly: true
      volumes:
      - name: config
        configMap:
          name: app-config  # (2)!
    ```

    1. Each key becomes a file: `/etc/config/LOG_LEVEL`, `/etc/config/app.properties`, and so on.
    2. The whole ConfigMap appears as a read-only directory.

    **Tradeoff:** the `kubelet` **updates the files in place** when the ConfigMap changes, after a delay. An app that re-reads its configuration file, or watches it, picks up new values without a restart. One exception: a file mounted with `subPath`, to place a single key inside an existing directory, is never updated.

---

## Secrets: Same Mechanics, Different Trust

A Secret looks almost exactly like a ConfigMap and is consumed the same two ways. The difference is in how the cluster can treat it: access to Secrets can be granted separately from access to everything else, the API server can encrypt them where they're stored, and the `kubelet` keeps mounted Secrets in memory rather than writing them to the node's disk. Passwords, tokens and TLS keys belong in Secrets.

Those protections are only as good as the access rules around them. Anyone who can `get` a Secret can read it, and so can anyone who can `list` or `watch` Secrets, since a list returns full contents. Less obviously, anyone who can **create a Pod** in a namespace can read every Secret there: they mount it in a Pod and print it. On a shared cluster, the people allowed to deploy into a namespace are the people who can read its Secrets.

!!! danger "base64 is encoding, not encryption"
    A Secret's values are **base64-encoded**, so they survive being stored as text. Encoding hides nothing: `base64 -d` turns them back into plaintext. Anyone who can read the Secret through the API can read its contents, and so can anyone with access to the cluster's datastore, `etcd`, or its backups, unless encryption at rest is turned on. On a cluster you run yourself, it's off until an administrator configures it; managed services differ, so check your provider's documentation rather than assume. The protection is in the access rules and that encryption, never in the encoding.

### Creating Secrets

Everything else in a GitOps repository is committed as a manifest; a Secret's values can't be. **Plaintext or base64 Secret values must never reach Git**: a committed Secret is a leaked credential for everyone who can clone the repository, and it stays in the history after it's deleted. The production patterns keep the declarative workflow and move the values somewhere else.

=== "Production: External Secrets"

    In production, nobody writes Secret YAML by hand. A controller such as the [External Secrets Operator](https://external-secrets.io/) reads values from a secret manager (HashiCorp Vault, AWS Secrets Manager, Google Secret Manager, Azure Key Vault) and creates the Kubernetes Secret from them. Git holds only an `ExternalSecret` object, which names *where* the value is, not the value. The secret manager stays the source of truth: it can rotate the value, and it records who read it.

    The other common pattern encrypts the values before they're committed: SOPS (Secrets OPerationS) encrypts the values in the manifest, Flux holds the key that decrypts them, and it decrypts them as it applies the manifest. Either way, Git holds nothing an attacker could use.

=== "Scratch work: imperative"

    ⚠️ **Caution (Modifies Resources):**

    ``` bash title="Create a Secret from files, on a scratch cluster"
    kubectl create secret generic db-credentials \
      --from-file=username=./username.txt \
      --from-file=password=./password.txt
    ```

    For experiments on a scratch cluster only: nothing is committed, so nothing can be reviewed or recreated. Reading the values from files keeps them out of your shell history, which `--from-literal=password=...` would not; delete the files afterwards.

=== "The object itself"

    This is what the object looks like, whichever tool creates it:

    ``` yaml title="secret.yaml (shape only, never commit real values)" linenums="1"
    apiVersion: v1
    kind: Secret
    metadata:
      name: db-credentials
    type: Opaque  # (1)!
    stringData:  # (2)!
      username: appuser
      password: s3cr3t-do-not-commit
    ```

    1. `Opaque` is the generic type, for any keys and values. Specialized types are listed [below](#secret-types).
    2. `stringData` takes plaintext, and the API server base64-encodes it into `data` when it stores the object. It saves hand-encoding, but the file still holds the credential in plain text.

    Like a ConfigMap, a Secret has no `spec`: `type`, `data` and `stringData` sit directly on the object, as the real struct shows: [`Secret`, core/v1/types.go](https://github.com/kubernetes/api/blob/v0.36.2/core/v1/types.go#L7933-L7968) in the Kubernetes API source. The comment above it states the size limit: the values must total less than `MaxSecretSize`, which is 1 MiB.

### Consuming Secrets — prefer files over env vars

Secrets reach a container the same two ways as ConfigMaps, but here the choice decides where a credential can leak to. A file is the safer one:

``` yaml title="pod-secret-volume.yaml" linenums="1"
apiVersion: v1
kind: Pod
metadata:
  name: myapp
spec:
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    fsGroup: 10001  # (1)!
  containers:
  - name: app
    image: myapp:1.4.2
    volumeMounts:
    - name: creds
      mountPath: /etc/secrets
      readOnly: true  # (2)!
  volumes:
  - name: creds
    secret:
      secretName: db-credentials
      defaultMode: 0440  # (3)!
```

1. Mounted Secret files are owned by `root`. `fsGroup` makes them group-owned by group 10001 as well, which is how a container running as a non-root user gets to read them
2. The container can't modify the mounted files
3. Read-only for the owner (`root`) and the group (10001), nothing for anyone else. With `0400` and no `fsGroup`, a non-root container couldn't read its own credentials

!!! warning "Why mounted files beat env vars for secrets"
    Environment variables leak. `kubectl exec <pod> -- env` prints them all, every child process inherits them, and crash reporters and debugging tools often capture the whole environment into logs. A mounted file is read only by the code that opens it, and its permissions can be restricted. Mount Secrets as files, and use environment variables only for apps that can't read a credential from a path.

---

## Secret Types

`Opaque` covers most cases. Typed Secrets exist so that other components know which keys to expect, and the API server checks those keys are present:

| Type | Use Case | Key Fields |
|------|----------|-----------|
| `Opaque` | Generic credentials, tokens | arbitrary keys |
| `kubernetes.io/tls` | TLS cert + key (e.g. for Ingress) | `tls.crt`, `tls.key` |
| `kubernetes.io/dockerconfigjson` | Pull from a private registry | `.dockerconfigjson` |
| `kubernetes.io/basic-auth` | Basic-auth credentials | `username`, `password` |
| `kubernetes.io/ssh-auth` | SSH private key | `ssh-privatekey` |
| `kubernetes.io/service-account-token` | Long-lived service account token (legacy) | filled in by the cluster |

The last type is a leftover: Pods now receive short-lived service account tokens automatically, which expire and rotate, so a long-lived token Secret is only for tools outside the cluster that can't use anything else.

Registry credentials come up most often: a Pod whose image is in a private registry needs an `imagePullSecrets` entry naming a `dockerconfigjson` Secret, or it sits in `ImagePullBackOff`:

``` yaml title="private-image-pull.yaml" linenums="1"
spec:
  imagePullSecrets:
  - name: my-registry  # (1)!
  containers:
  - name: app
    image: registry.example.com/myapp:1.4.2
```

1. A `kubernetes.io/dockerconfigjson` Secret in the same namespace, created the same way as any other Secret: by External Secrets in production. Often it's attached to the namespace's service account instead, so every Pod gets it without listing it

---

## Update Propagation: the Gotcha That Bites Everyone

What happens when a ConfigMap or Secret changes depends entirely on *how it's consumed*, and mixing the two up is a common source of "I changed the config and nothing happened":

| Consumed as | What happens on update |
|-------------|------------------------|
| **Environment variable** | **Nothing.** Variables are set when the container starts; the running Pod keeps the old value until it's replaced. |
| **Mounted file** | The `kubelet` updates the file, usually within a minute or two: its sync period plus a short cache delay. The app sees the new value *if it re-reads the file*. Files mounted with `subPath` never update. |

So a configuration change usually needs new Pods. The quick way to get them is a restart:

⚠️ **Caution (Modifies Resources):**

``` bash title="Replace a Deployment's Pods"
kubectl rollout restart deployment/myapp
```

This isn't a separate kind of operation: it **edits the Deployment**, setting a `kubectl.kubernetes.io/restartedAt` annotation on its Pod template. The template changed, so the Deployment rolls out new Pods using its normal rollout strategy, and the new Pods read the current ConfigMap and Secret. Whether users notice depends on that strategy and on the Pods' readiness probes ([Health Checks and Probes](probes.md)). On a cluster that Flux manages, it's also a change that exists only in the cluster, not in Git.

!!! tip "Let the configuration change trigger the rollout"
    The declarative fix is to make the Pod template change whenever the configuration does. Kustomize's `configMapGenerator` and `secretGenerator` add a hash of the contents to the object's name (`app-config-7h2fk9bc6t`) and update every reference to it, so a new configuration is a new name, a changed Pod template, and a normal rollout, recorded in Git. It also means the old Pods keep the old ConfigMap until they're replaced, which makes a rollback clean. Generated objects pair well with `immutable: true`, which stops anyone editing a ConfigMap or Secret in place and saves the `kubelet` from watching it for changes.

---

## Common Pitfalls

The three symptoms that trace straight back to something covered above:

??? warning "ConfigMap or Secret not found: Pod stuck in `CreateContainerConfigError`"
    The Pod references a ConfigMap or Secret that doesn't exist in **its own namespace**. Both are namespaced objects (see [Namespaces](namespaces.md)), and a Pod can only use the ones in its namespace: a Pod in `dev` can't mount a Secret from `staging`. Check the name for typos too, and the key, if the Pod references one.

    ```bash title="Diagnose"
    kubectl describe pod <pod-name>
    # Events: ... configmap "app-config" not found
    ```

??? warning "Updated the ConfigMap, app still uses the old value"
    It's consumed as an **environment variable**, or as a file mounted with `subPath`; neither updates. Let a content-hashed name trigger a rollout, or switch to a whole-directory mount if the app re-reads its file. `kubectl rollout restart` works as a one-off.

??? warning "Treated a Secret as if it were encrypted"
    It isn't. If a base64 value ended up somewhere it shouldn't (a committed manifest, a chat message, a log line), treat the credential as **compromised and rotate it**: issue a new one and revoke the old. Deleting the message or rewriting the Git history doesn't undo a copy someone already has.

---

## Practice Exercises

??? question "Exercise 1: One config, two consumption styles"
    Create a ConfigMap `app-config` with `LOG_LEVEL=debug` and `app.properties` containing `server.port=8080`. Mount it into a Pod **as files** and confirm the container sees them. Then change `LOG_LEVEL` to `info`, apply the ConfigMap again, and find out how long the file takes to change.

    ??? tip "Solution"
        ``` yaml title="app-config.yaml"
        apiVersion: v1
        kind: ConfigMap
        metadata:
          name: app-config
        data:
          LOG_LEVEL: "debug"
          app.properties: |
            server.port=8080
        ```

        ``` yaml title="pod.yaml"
        apiVersion: v1
        kind: Pod
        metadata:
          name: cfg-demo
        spec:
          containers:
          - name: app
            image: busybox:1.37
            command: ['sh', '-c', 'cat /etc/config/LOG_LEVEL; cat /etc/config/app.properties; sleep 3600']
            volumeMounts:
            - name: config
              mountPath: /etc/config
              readOnly: true
          volumes:
          - name: config
            configMap:
              name: app-config
        ```

        ``` bash
        kubectl apply -f app-config.yaml
        kubectl apply -f pod.yaml
        kubectl logs cfg-demo
        # debug
        # server.port=8080
        ```

        Now edit `LOG_LEVEL: "info"` in `app-config.yaml`, apply it, and read the file until it changes:

        ``` bash
        kubectl apply -f app-config.yaml
        kubectl exec cfg-demo -- cat /etc/config/LOG_LEVEL
        # debug   (repeat; within a minute or two it reads: info)
        ```

        The file changed with no Pod restart. The container's own output didn't: `kubectl logs cfg-demo` still shows `debug`, because the container read the file once, at startup. That's the difference between the file updating and the app noticing.

??? question "Exercise 2: Prove that base64 isn't security"
    Create a Secret with `kubectl create secret generic demo --from-literal=token=hunter2`, then recover the plaintext using only `kubectl`.

    ??? tip "Solution"
        ``` bash
        kubectl create secret generic demo --from-literal=token=hunter2

        kubectl get secret demo -o jsonpath='{.data.token}' | base64 -d
        # hunter2
        ```

        Anyone allowed to `get`, `list` or `watch` Secrets in the namespace can do this, and so can anyone allowed to create Pods there. The protection is the set of access rules deciding who can do those things, not the encoding. (On a shared cluster you may not be allowed to read Secrets at all; the `Forbidden` error is the access rules working.) Clean up with `kubectl delete secret demo` (🚨 deletes the Secret).

---

## Quick Recap

| Concept | What to Know |
|---------|-------------|
| **ConfigMap** | Non-sensitive string keys and values; committed to Git as YAML |
| **Secret** | Credentials; **base64-encoded, not encrypted**; values never in Git |
| **Environment variables** | Simple; set once at container start; never update; leak easily |
| **Mounted files** | Updated in place after a minute or two (not with `subPath`); permissions can be restricted; preferred for Secrets |
| **Rolling out a change** | A content-hashed name (Kustomize generators) changes the Pod template; `rollout restart` is the manual way |
| **Who can read a Secret** | Anyone with `get`, `list` or `watch` on Secrets, and anyone who can create Pods in the namespace |
| **Real protection** | Access rules, encryption at rest, and a secret manager as the source of truth |

## What's Next?

ConfigMaps and Secrets, like most of what's been covered so far, live inside a namespace, and the namespace is where access rules and resource limits apply.

**Next:** [Namespaces](namespaces.md): what a namespace separates, what it doesn't, and the quotas and limits that make several teams on one cluster workable.

---

## Further Reading

### Official Documentation

- [ConfigMaps](https://kubernetes.io/docs/concepts/configuration/configmap/) - Concept and API reference
- [Secrets](https://kubernetes.io/docs/concepts/configuration/secret/) - Including built-in types
- [Secrets Good Practices](https://kubernetes.io/docs/concepts/security/secrets-good-practices/) - The official hardening guidance
- [Encrypting Secret Data at Rest](https://kubernetes.io/docs/tasks/administer-cluster/encrypt-data/) - Making etcd storage actually encrypted

### Deep Dives

- [The Twelve-Factor App: Config](https://12factor.net/config) - The principle this all implements
- [External Secrets Operator](https://external-secrets.io/) - Creating Secrets from Vault and cloud secret managers
- [Manage Kubernetes Secrets with SOPS](https://fluxcd.io/flux/guides/mozilla-sops/) - Flux's guide to committing encrypted Secret values
- [Kustomize: configMapGenerator](https://kubectl.docs.kubernetes.io/references/kustomize/kustomization/configmapgenerator/) - Generated ConfigMaps with content-hashed names

### Related Articles

- [Pods: What Actually Runs Your Application](pods.md) - Where these objects get mounted
- [Namespaces](namespaces.md) - ConfigMaps and Secrets are namespace-scoped
- [Labels and Selectors](labels_selectors.md) - Organizing and querying these objects

