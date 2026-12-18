---
date: "2026-07-19 09:00"
title: "Kubernetes Jobs vs CronJobs: Batch Processing Explained"
description: "Run tasks to completion instead of forever: migrations, scheduled housekeeping and batch work with Kubernetes Jobs and CronJobs, retries and all."
---
# Jobs and CronJobs: Batch and Scheduled Tasks

<!-- PATHWAY_ROADMAP:START -->
<div class="pathway-pills" markdown>
:material-map-marker-path: <span class="pathway-pills__label">Part of a deep dive:</span> [Workloads](deployments.md){: .pathway-pill }
</div>

??? abstract ":material-map-legend: Consult the map"

    <div class="grid cards" markdown>

    -   :material-rocket-launch-outline: __Workloads__ — step 3 of 5

        ---

        ← [ReplicaSets Under the Hood](replicasets.md) · **you are here** · [Resource Requests and Limits](resource_requests_limits.md) →

        [Start the deep dive →](deployments.md)

    </div>
<!-- PATHWAY_ROADMAP:END -->

A Deployment exists to keep something running forever. A schema migration, a nightly report or a batch of image resizing has the opposite goal: run, finish, stop. For a Job, *not* finishing is the failure, and everything below follows from that inversion. Once a resource's purpose is to finish, three questions define its features: how many times does it need to succeed, on what schedule, and what happens when it doesn't?

---

## Jobs vs Deployments

<div class="grid cards two-col" markdown>

-   **Deployment**

    ---
    **Purpose:** Keep an application running forever

    **Behavior:** Restarts Pods if they exit

    **Success:** Pod stays `Running`

-   **Job**

    ---
    **Purpose:** Run a task to completion

    **Behavior:** Creates Pods, waits for a successful exit

    **Success:** Pod exits with status `0`

</div>

<figure markdown>
![Two lifecycles. A Deployment's Pod runs, exits, and is restarted every time, because it should never stop. A Job's Pod runs and succeeds, and the Job is complete; the finished Pod stays so you can read its logs. If the Job's Pod fails, it is retried, up to backoffLimit, which is 4 in this example.](../images/essentials_jobs_cronjobs/lifecycles.svg){ width="900" }
<figcaption>Same Pods, opposite goals. A Deployment treats an exit as a fault; a Job treats a clean exit as success.</figcaption>
</figure>

A Deployment treats "the container exited" as a failure to fix; a Job treats a clean exit as success. Underneath, both are a controller creating Pods from a template; only the definition of done is inverted.

---

## Job Anatomy

Before the three questions, the base case: what "run once, then stop" looks like as a manifest.

```yaml title="simple-job.yaml" linenums="1"
apiVersion: batch/v1
kind: Job
metadata:
  name: pi-calculation
spec:
  template:  # (1)!
    spec:
      containers:
      - name: pi
        image: perl:5.34
        command: ["perl", "-Mbignum=bpi", "-wle", "print bpi(2000)"]  # (2)!
      restartPolicy: Never  # (3)!
  backoffLimit: 4  # (4)!
```

1. The Pod template. There's no `replicas` field, because a Job isn't holding a count steady.
2. Calculate π to 2000 digits, then exit.
3. **Required** for Jobs: `Never` or `OnFailure`. `Always` (the Pod default) would restart the container after it finished, so it could never be "done."
4. Allow up to 4 retries before marking the Job failed.

`template`, `backoffLimit`, and the completion/parallelism fields covered below all live on one real Go struct: [`JobSpec`, batch/v1/types.go](https://github.com/kubernetes/api/blob/v0.36.2/batch/v1/types.go#L302-L474) in the Kubernetes API source.

⚠️ **Caution (Modifies Resources):**

```bash title="Run the Job and read its output"
kubectl apply -f simple-job.yaml

kubectl get jobs -w
# NAME             STATUS     COMPLETIONS   DURATION   AGE
# pi-calculation   Running    0/1           5s         5s
# pi-calculation   Complete   1/1           10s        10s

kubectl logs job/pi-calculation
# 3.141592653589793238462643383279502884197...
```

That's a Job that succeeds exactly once. The first question, how many times it needs to succeed, is answered by two more fields: `completions` and `parallelism`.

---

## Job Patterns

`completions` and `parallelism` combine into four shapes, depending on how many successes you need and how many can run at once:

<div class="grid cards two-col" markdown>

-   **Single Completion** (default)

    ---
    ```yaml
    completions: 1
    parallelism: 1
    ```
    One Pod, run once, done. Schema migrations, one-off setup.

-   **Sequential**

    ---
    ```yaml
    completions: 5
    parallelism: 1
    ```
    Run the task 5 times, one after another.

-   **Parallel**

    ---
    ```yaml
    completions: 10
    parallelism: 3
    ```
    Need 10 successes; run 3 Pods at a time until you get there.

-   **Work Queue**

    ---
    ```yaml
    completions: null
    parallelism: 5
    ```
    No fixed count: Pods pull work from a queue and exit when it's empty. The application, not the Job spec, decides when the work is done.

</div>

---

## Real-World Example: Database Migration

The first question, in the case most teams meet: a schema change to the application's database (a managed service, outside the cluster) that must run once, and must succeed before the new version of the application starts.

```yaml title="db-migration-job.yaml" linenums="1"
apiVersion: batch/v1
kind: Job
metadata:
  name: db-migration
  labels:
    app: myapp
    component: migration
spec:
  template:
    metadata:
      labels:
        app: myapp
        component: migration
    spec:
      containers:
      - name: migrate
        image: myapp:v2.0  # (1)!
        command: ["python", "manage.py", "migrate"]  # (2)!
        env:
        - name: DATABASE_URL
          valueFrom:
            secretKeyRef:
              name: db-credentials
              key: url
      restartPolicy: Never  # (3)!
  backoffLimit: 3  # (4)!
```

1. The same image as the application, which already contains the migration code.
2. Run the migration, then exit.
3. Don't restart the container on failure; retries are handled by `backoffLimit` instead.
4. Retry up to 3 times if the migration fails.

By hand, the sequence is apply, wait, read:

⚠️ **Caution (Modifies Resources):**

```bash title="Run the migration and wait for it"
kubectl apply -f db-migration-job.yaml

kubectl wait --for=condition=complete --timeout=300s job/db-migration

kubectl logs job/db-migration
# Applying users.0001_initial... OK
# Applying users.0002_add_email... OK
```

**The order matters**: the migration must finish before the new Deployment rolls out, or new Pods query a schema that doesn't exist yet. Because the new code then runs against the migrated schema while old Pods are still draining, migrations that can run *before* the code change ships (adding a column rather than renaming one) keep a rolling update safe.

Under GitOps, Flux applies the migration too, and enforces the order. The [Flux guide to running Jobs](https://fluxcd.io/flux/use-cases/running-jobs/) puts the migration Job in its own Flux Kustomization with `wait: true`, so Flux waits for it to complete, and `force: true`, because a Job's template can't be changed: a new image tag means Flux deletes the old Job and creates a new one, which runs the migration again. The application's Kustomization lists the migration's in `dependsOn`, so the new Deployment is applied only after the migration succeeds, and not at all if it fails.

---

## CronJobs: Scheduled Jobs

The second question is the schedule, and a CronJob answers it directly: it creates an ordinary Job from a template, on a timer. Here it runs a nightly housekeeping command from the application's own image:

```yaml title="nightly-cleanup-cronjob.yaml" linenums="1"
apiVersion: batch/v1
kind: CronJob
metadata:
  name: nightly-cleanup
spec:
  schedule: "0 2 * * *"  # (1)!
  timeZone: "America/Halifax"  # (2)!
  concurrencyPolicy: Forbid  # (3)!
  jobTemplate:  # (4)!
    spec:
      backoffLimit: 2
      template:
        spec:
          containers:
          - name: cleanup
            image: registry.example.com/my-team/myapp:2.0
            command: ["python", "manage.py", "clearsessions"]
            env:
            - name: DATABASE_URL
              valueFrom:
                secretKeyRef:
                  name: db-credentials
                  key: url
          restartPolicy: Never
  successfulJobsHistoryLimit: 3  # (5)!
  failedJobsHistoryLimit: 1  # (6)!
```

1. Standard cron syntax: minute, hour, day of month, month, day of week. `0 2 * * *` is 2 AM daily.
2. The time zone the schedule is read in. Without it, the schedule follows the control plane's clock, which is usually UTC.
3. Don't start a new run while the last one is still going ([below](#concurrency-policy)).
4. A complete Job spec, nested: the CronJob stamps it out on schedule.
5. Keep the last 3 successful Jobs, for their logs.
6. Keep the last failed Job, for debugging.

`schedule`, `jobTemplate`, `concurrencyPolicy` and the history limits are all fields on [`CronJobSpec`, batch/v1/types.go](https://github.com/kubernetes/api/blob/v0.36.2/batch/v1/types.go#L714-L765), a much smaller struct than `JobSpec`, since a CronJob is a thin scheduling wrapper around one.

Unlike the migration Job, a CronJob stays in the cluster permanently, so it's managed like a Deployment: in Git, reconciled by Flux. `kubectl apply` here is for learning, as the GitOps note in [Deployments](deployments.md) explains.

| Schedule | Meaning |
|----------|---------|
| `* * * * *` | Every minute |
| `0 * * * *` | Every hour |
| `0 2 * * *` | 2 AM daily |
| `0 0 * * 0` | Midnight every Sunday |
| `*/15 * * * *` | Every 15 minutes |
| `0 9-17 * * 1-5` | Hourly, 9 AM–5 PM, weekdays |

[crontab.guru](https://crontab.guru) translates a cron expression into words, which is worth doing before committing one.

### Concurrency Policy

A schedule creates a problem a one-off Job never has: what happens if the previous run is still going when the next one is due?

=== "Allow (default)"
    ```yaml
    concurrencyPolicy: Allow
    ```
    Runs may overlap. Fine only when runs are independent and safe to run at the same time.

=== "Forbid"
    ```yaml
    concurrencyPolicy: Forbid
    ```
    Skips the new run if the previous one is still active. Use it when overlap would cause a real problem: two exports writing the same file, two cleanups deleting the same rows.

=== "Replace"
    ```yaml
    concurrencyPolicy: Replace
    ```
    Stops the running Job and starts the new one. Use it when only the latest run's result matters.

**Blast radius:** `Allow` is the API's default, but it's the wrong default for most work. On a job that assumes it runs alone, such as a cleanup that takes a lock, a slow run plus the next scheduled one means two Jobs racing over the same rows. Set `Forbid` unless you've confirmed concurrent runs are safe.

### Suspend, Resume, and History

Concurrency policy handles overlap. To stop the schedule entirely without deleting the CronJob, set `suspend: true` in its manifest and apply it: no new Jobs are created, and any running Job still finishes. Setting it back to `false` resumes the schedule. As a one-off on a cluster you apply by hand:

⚠️ **Caution (Modifies Resources):**

```bash title="Pause and resume a CronJob"
kubectl patch cronjob nightly-cleanup -p '{"spec":{"suspend":true}}'
kubectl patch cronjob nightly-cleanup -p '{"spec":{"suspend":false}}'
```

Under Flux, a patch like this is reverted at the next reconcile, so the change belongs in Git.

---

## Job Failure Handling

The last question is what happens when a Job doesn't finish. Three fields on the Job answer it:

```yaml title="Retries, a deadline, and cleanup"
spec:
  backoffLimit: 6  # (1)!
  activeDeadlineSeconds: 600  # (2)!
  ttlSecondsAfterFinished: 86400  # (3)!
  template:
    spec:
      restartPolicy: OnFailure
```

1. Allow up to 6 retries, with exponential backoff between them (10s, 20s, 40s, up to 6 minutes). With `OnFailure`, a retry restarts the container in the same Pod; with `Never`, it's a new Pod, which keeps the failed Pod's logs readable.
2. Fail the Job if it's still running after 10 minutes, retries included: a safety net against a task that hangs instead of failing. This wins over `backoffLimit`.
3. Delete the Job, and its Pods, 24 hours after it finishes, so completed Jobs don't pile up. (A CronJob's Jobs are cleaned up by its history limits instead.)

---

## Troubleshooting

Each of those failure modes leaves a trace in a different place.

### Job Never Completes

The Pod is running, but the completion count never goes up:

✅ **Safe (Read-Only):**

```bash title="A Job that never finishes"
kubectl get job my-job
# NAME     STATUS    COMPLETIONS   DURATION   AGE
# my-job   Running   0/1           5m         5m

kubectl get pods -l job-name=my-job
# READY   STATUS    RESTARTS   AGE
# 1/1     Running   0          5m
```

Likely causes: the process never exits (stuck in a loop, or a long-running server started by mistake), or it's blocked waiting on something external. `kubectl logs job/my-job` is the first move. Setting `activeDeadlineSeconds` turns a hang like this into a visible failure.

### Job Fails Repeatedly

The opposite problem: it exits, but never successfully.

✅ **Safe (Read-Only):**

```bash title="A Job that keeps failing"
kubectl describe job my-job
# Events:
#   Warning  BackoffLimitExceeded  Job has reached the specified backoff limit
```

Read the failed Pods' logs (`kubectl logs <pod-name>`; with `OnFailure`, add `--previous`), not just the Job's events: the Job only knows that a Pod failed, not why.

### CronJob Not Running

Common causes: the schedule string is wrong, the time zone isn't the one you assumed, the CronJob is suspended, or `concurrencyPolicy: Forbid` is skipping runs because the previous one never finished. Starting a run by hand separates schedule problems from application problems:

⚠️ **Caution (Modifies Resources):** runs the job now.

```bash title="Run a CronJob's Job immediately"
kubectl create job --from=cronjob/nightly-cleanup manual-cleanup-1
kubectl get job manual-cleanup-1
```

---

## Practice Exercises

??? question "Exercise 1: Run a One-Time Job"
    Create a Job that prints "Hello Kubernetes" and exits.

    ??? tip "Solution"
        ```yaml title="hello-job.yaml"
        apiVersion: batch/v1
        kind: Job
        metadata:
          name: hello-job
        spec:
          template:
            spec:
              containers:
              - name: hello
                image: busybox:1.37
                command: ['echo', 'Hello Kubernetes']
              restartPolicy: Never
          backoffLimit: 2
        ```

        ```bash title="Run it, read it, remove it"
        kubectl apply -f hello-job.yaml
        kubectl wait --for=condition=complete job/hello-job
        kubectl logs job/hello-job
        # Hello Kubernetes
        kubectl delete job hello-job  # 🚨 deletes the Job and its Pod
        ```

??? question "Exercise 2: Create a Scheduled Backup"
    Create a CronJob that runs a stand-in backup command every hour, never overlaps itself, and keeps only the last two successful runs. Then run it once without waiting for the hour.

    ??? tip "Solution"
        ```yaml title="hourly-backup-cronjob.yaml"
        apiVersion: batch/v1
        kind: CronJob
        metadata:
          name: hourly-backup
        spec:
          schedule: "0 * * * *"
          concurrencyPolicy: Forbid
          jobTemplate:
            spec:
              template:
                spec:
                  containers:
                  - name: backup
                    image: busybox:1.37
                    command:
                    - sh
                    - -c
                    - |
                      echo "Running backup at $(date)"
                      echo "Backup complete"
                  restartPolicy: OnFailure
          successfulJobsHistoryLimit: 2
          failedJobsHistoryLimit: 1
        ```

        ```bash title="Apply, trigger, clean up"
        kubectl apply -f hourly-backup-cronjob.yaml
        kubectl create job --from=cronjob/hourly-backup test-backup   # run now, don't wait an hour
        kubectl logs job/test-backup
        kubectl delete job test-backup        # 🚨
        kubectl delete cronjob hourly-backup  # 🚨
        ```

---

## Quick Recap

| Concept | Explanation |
|---------|-------------|
| **Job** | Runs Pods to completion, not forever |
| **completions** | How many successful Pods are needed |
| **parallelism** | How many Pods run at once |
| **backoffLimit** | Retries allowed on failure |
| **CronJob** | Creates Jobs on a schedule |
| **concurrencyPolicy** | `Allow` (the default), `Forbid` (usually right), or `Replace` for overlapping runs |
| **timeZone** | The zone a CronJob's schedule is read in; without it, usually UTC |
| **activeDeadlineSeconds** | A hard time limit that turns a hang into a failure |
| **Migrations under Flux** | Their own Kustomization with `wait` and `force`; the app's `dependsOn` it |

## What's Next?

A Job is three questions: how many times (`completions`, `parallelism`), on what schedule (a CronJob's `schedule` and `jobTemplate`), and what happens when it doesn't finish (`backoffLimit`, `activeDeadlineSeconds`, `concurrencyPolicy`). Seen as a resource whose purpose is to finish, none of those fields is arbitrary.

A Job's Pods need the same resource settings as a Deployment's: a batch job with no limits can starve everything else on its node. Readiness probes rarely matter for Jobs, since nothing routes traffic to a Pod that's meant to exit.

**Next:** [Resource Requests and Limits](resource_requests_limits.md): what the scheduler books for each container, and what the kernel enforces.

---

## Further Reading

### Official Documentation

- [Jobs](https://kubernetes.io/docs/concepts/workloads/controllers/job/) - Completions, parallelism, backoff and failure policies
- [CronJobs](https://kubernetes.io/docs/concepts/workloads/controllers/cron-jobs/) - Schedules, time zones, concurrency and history limits
- [Running Automated Tasks](https://kubernetes.io/docs/tasks/job/) - Task guides for Jobs and CronJobs

### Deep Dives

- [Parallel Processing with Jobs](https://kubernetes.io/docs/tasks/job/parallel-processing-expansion/) - One Job per work item, from a template
- [Coarse Parallel Processing Using a Work Queue](https://kubernetes.io/docs/tasks/job/coarse-parallel-processing-work-queue/) - The work-queue pattern end to end
- [Running Jobs with Flux](https://fluxcd.io/flux/use-cases/running-jobs/) - Pre- and post-deploy Jobs with `dependsOn`, `wait` and `force`

### Tools

- [Crontab Guru](https://crontab.guru) - Build and explain cron expressions

### Related Articles

- [Deployments](deployments.md) - For long-running applications
- [Resource Requests and Limits](resource_requests_limits.md) - Managing Job Pod resources
- [Pods](pods.md) - Init containers, for setup that runs before each Pod's main container
