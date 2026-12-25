# KCD Pune 2027 demo results

Run on 2026-12-25 on a laptop, in a new single-node kind cluster called `kcd-demo`.

## Summary

| Item | Result |
|---|---|
| Kubernetes | v1.38.0 (API server and node), containerd 2.3.4, cgroup v2 |
| Client tools | kubectl v1.37.1, kind v0.33.0, Docker 29.1.3, gh 2.63.2 |
| RESTARTS before and after growing 512Mi to 768Mi | 0 and 0 |
| Grow time, ten idle runs (s) | 0.177, 0.166, 0.164, 0.173, 0.177, 0.175, 0.168, 0.167, 0.159, 0.170 |
| **Grow time, median** | **0.169 s** (min 0.159, max 0.177) |
| Shrink time, median, idle | 0.174 s (min 0.167, max 0.196) |
| Shrink to 256Mi with about 300Mi in use | Not applied: `PodResizeInProgress` with reason `Error`, `ResizeError` event, no restart. Applied after the memory was released |
| Remove pod-level limits | Refused by the API server |
| `logs` with no limit, allocates 600Mi | `logs` OOMKilled (exit 137) and restarted once; `app` restarts = 0 |
| `logs` with a 128Mi limit, allocates 600Mi | `logs` OOMKilled (exit 137) and restarted once; `app` restarts = 0 |
| Privileged Pod, Deny | Blocked |
| Privileged Pod, Warn and Audit | Warning shown, pod created |
| Privileged pod template in a Deployment, Deny | Deployment created, its pods blocked: 0/1 ready, `ReplicaFailure=True` |
| 5 replicas, limit 3 in `dev` and 10 in `prod` | Blocked in `dev`, created in `prod` |
| Mutating policies on `good` | `team=unassigned` and `pool: general` added; pod Pending |
| Naive policy without optional fields | Blocks an ordinary nginx pod: `no such key: securityContext` |
| hivecommons/hive issue 11776 | Closed, opened by onkar717 on 2026-10-14 |
| Merged PRs by onkar717 in hivecommons/hive | 35 |

## Differences from the READMEs, and notes

1. **Node image.** `kindest/node:v1.38.0` is not published. It was built locally with `kind build node-image v1.38.0 --image kindest/node:v1.38.0`.
2. **Grow, step 2.** Reading `.status.resources` straight after the patch still showed the old 512Mi limit, although the request already showed 768Mi. Three seconds later both showed 768Mi. On stage, wait a moment before reading it.
3. **Shrink, step 3.** `sleep 45` was used instead of `sleep 120` to shorten the test. The first read of the conditions showed only `PodResizeInProgress` with no reason. The error message was there on the next read, 15 seconds later. While the shrink was blocked, `.status.resources` showed a 256Mi request and a 768Mi limit.
4. **Deployment test (not in the README).** `kubectl apply` succeeds with no warning, because the policy matches only pods. The failure appears on the ReplicaSet and in the Deployment conditions.
5. **OOM tests (not in the README).** The allocation ran through `kubectl exec` in `logs`. With no limit of its own, `logs` had a cgroup `memory.max` of 536870912 (512Mi), the same as the pod. The app survived in both cases, so these runs do not show the 128Mi limit protecting the app. Each case was run once. A search of the node's kernel log for OOM lines returned nothing, so the evidence is the container status.
6. **Added flags.** Every kubectl command has `--context kind-kcd-demo`. Some deletes use `--grace-period=1` and some waits have a timeout.
7. **Edited output.** The author's `name` field was removed from the `gh issue view` output below. All other output is as recorded.

## How the resize was timed

`resize-demo/resize-timing.py` starts the clock just before sending the resize PATCH. It stops when a GET shows the new memory limit in `.status.resources`. It polls every 5 ms through `kubectl proxy`, so kubectl start-up time is not included. The pod was idle, with a one-second pause between resizes.

The first timing run is kept below but not used. The pod was already at 768Mi, so its first "grow" (0.022 s) changed nothing. The numbers above come from the second run, which started at 512Mi.

## Added files

- `resize-demo/shop-logs-nolimit.yaml`
- `resize-demo/shop-logs-128mi.yaml`
- `resize-demo/resize-timing.py`
- `cel-demo/bad-deploy.yaml`

## Commands and exact output

A line such as `[exit code 1]` was added by the recording script when a command failed. Lines in round brackets are also from the script. Resize 3 and the OOM tests ran at the same time, on different pods.

### Tools

```text

$ docker version --format 'client {{.Client.Version}} server {{.Server.Version}}'
client 29.1.3 server 29.1.3

$ docker info --format 'cgroup v{{.CgroupVersion}} driver {{.CgroupDriver}}'
cgroup v2 driver systemd

$ stat -fc %T /sys/fs/cgroup
cgroup2fs

$ kind version
kind v0.33.0 go1.26.5 linux/amd64

$ gh --version
gh version 2.63.2 (2024-12-05)
https://github.com/cli/cli/releases/tag/v2.63.2

$ docker manifest inspect kindest/node:v1.38.0
no such manifest: docker.io/kindest/node:v1.38.0
[exit code 1]

```

### Versions

```text

$ kubectl --context kind-kcd-demo version
Client Version: v1.37.1
Kustomize Version: v5.8.1
Server Version: v1.38.0

$ kubectl --context kind-kcd-demo get nodes -o wide
NAME                     STATUS   ROLES           AGE   VERSION   INTERNAL-IP   EXTERNAL-IP   OS-IMAGE                       KERNEL-VERSION             CONTAINER-RUNTIME
kcd-demo-control-plane   Ready    control-plane   23s   v1.38.0   172.18.0.4    <none>        Debian GNU/Linux 13 (trixie)   7.0.0-44-generic (amd64)   containerd://2.3.4

$ docker exec kcd-demo-control-plane stat -fc %T /sys/fs/cgroup
cgroup2fs

```

### Resize 1: start the pod

```text

$ kubectl --context kind-kcd-demo apply -f shop.yaml
pod/shop created

$ kubectl --context kind-kcd-demo wait --for=condition=Ready pod/shop --timeout=180s
pod/shop condition met

$ kubectl --context kind-kcd-demo get pod shop
NAME   READY   STATUS    RESTARTS   AGE
shop   3/3     Running   0          25s

```

### Resize 2: grow the memory

```text

$ kubectl --context kind-kcd-demo patch pod shop --subresource resize --type merge -p '{"spec":{"resources":{"requests":{"memory":"768Mi"},"limits":{"memory":"768Mi"}}}}'
pod/shop patched

$ kubectl --context kind-kcd-demo get pod shop -o jsonpath='{.status.resources}{"\n"}'
{"limits":{"cpu":"1","memory":"512Mi"},"requests":{"cpu":"600m","memory":"768Mi"}}

$ kubectl --context kind-kcd-demo get pod shop -o jsonpath='{.status.conditions}{"\n"}'
[{"lastProbeTime":null,"lastTransitionTime":"2026-12-25T09:43:56Z","observedGeneration":2,"status":"True","type":"PodReadyToStartContainers"},{"lastProbeTime":null,"lastTransitionTime":"2026-12-25T09:43:55Z","observedGeneration":2,"status":"True","type":"Initialized"},{"lastProbeTime":null,"lastTransitionTime":"2026-12-25T09:44:20Z","observedGeneration":2,"status":"True","type":"Ready"},{"lastProbeTime":null,"lastTransitionTime":"2026-12-25T09:44:20Z","observedGeneration":2,"status":"True","type":"ContainersReady"},{"lastProbeTime":null,"lastTransitionTime":"2026-12-25T09:43:55Z","observedGeneration":2,"status":"True","type":"PodScheduled"}]

(3 seconds later)
$ kubectl --context kind-kcd-demo get pod shop -o jsonpath='{.status.resources}{"\n"}'
{"limits":{"cpu":"1","memory":"768Mi"},"requests":{"cpu":"600m","memory":"768Mi"}}

$ kubectl --context kind-kcd-demo get pod shop -o jsonpath='{.status.conditions}{"\n"}'
[{"lastProbeTime":null,"lastTransitionTime":"2026-12-25T09:43:56Z","observedGeneration":2,"status":"True","type":"PodReadyToStartContainers"},{"lastProbeTime":null,"lastTransitionTime":"2026-12-25T09:43:55Z","observedGeneration":2,"status":"True","type":"Initialized"},{"lastProbeTime":null,"lastTransitionTime":"2026-12-25T09:44:20Z","observedGeneration":2,"status":"True","type":"Ready"},{"lastProbeTime":null,"lastTransitionTime":"2026-12-25T09:44:20Z","observedGeneration":2,"status":"True","type":"ContainersReady"},{"lastProbeTime":null,"lastTransitionTime":"2026-12-25T09:43:55Z","observedGeneration":2,"status":"True","type":"PodScheduled"}]

$ kubectl --context kind-kcd-demo get pod shop
NAME   READY   STATUS    RESTARTS   AGE
shop   3/3     Running   0          37s

$ kubectl --context kind-kcd-demo get pod shop -o jsonpath='{range .status.containerStatuses[*]}{.name}{" restarts="}{.restartCount}{" id="}{.containerID}{"\n"}{end}'
app restarts=0 id=containerd://7da2861a8ab540e659dc07329820014702fb7a51af7e963fa5a99b4f8571b072
logs restarts=0 id=containerd://2f3335b9892826402cb1192c624a3d3642d8e2fdb2ab1e904a5365339c0be6a0
proxy restarts=0 id=containerd://6d26f3fdfecefa86250d21940a5032de2cb53ffe3a2d9166886c77c678d45cad

```

### Resize timing: ten grow/shrink cycles, pod idle

```text

$ timeout 110 python3 resize-demo/resize-timing.py
run  grow_s  (patch_accepted_s)  shrink_s  restarts
  1   0.022  (0.019)   0.162  [0, 0, 0]
  2   0.162  (0.010)   0.210  [0, 0, 0]
  3   0.160  (0.010)   0.179  [0, 0, 0]
  4   0.170  (0.012)   0.172  [0, 0, 0]
  5   0.176  (0.011)   0.187  [0, 0, 0]
  6   0.175  (0.014)   0.268  [0, 0, 0]
  7   0.172  (0.016)   0.177  [0, 0, 0]
  8   0.158  (0.010)   0.210  [0, 0, 0]
  9   0.181  (0.010)   0.160  [0, 0, 0]
 10   0.156  (0.010)   0.171  [0, 0, 0]
grow   median 0.166s  min 0.022s  max 0.181s
shrink median 0.178s  min 0.160s  max 0.268s

$ kubectl --context kind-kcd-demo get pod shop
NAME   READY   STATUS    RESTARTS   AGE
shop   3/3     Running   0          61s

```

### Resize timing, second run (valid: starts at 512Mi)

```text

$ kubectl --context kind-kcd-demo get pod shop -o jsonpath='{.status.resources}{"\n"}'
{"limits":{"cpu":"1","memory":"512Mi"},"requests":{"cpu":"600m","memory":"512Mi"}}

$ timeout 110 python3 resize-demo/resize-timing.py
run  grow_s  (patch_accepted_s)  shrink_s  restarts
  1   0.177  (0.021)   0.168  [0, 0, 0]
  2   0.166  (0.012)   0.167  [0, 0, 0]
  3   0.164  (0.010)   0.190  [0, 0, 0]
  4   0.173  (0.014)   0.196  [0, 0, 0]
  5   0.177  (0.013)   0.179  [0, 0, 0]
  6   0.175  (0.010)   0.174  [0, 0, 0]
  7   0.168  (0.011)   0.173  [0, 0, 0]
  8   0.167  (0.011)   0.176  [0, 0, 0]
  9   0.159  (0.012)   0.175  [0, 0, 0]
 10   0.170  (0.010)   0.174  [0, 0, 0]
grow   median 0.169s  min 0.159s  max 0.177s
shrink median 0.174s  min 0.167s  max 0.196s

$ kubectl --context kind-kcd-demo get pod shop
NAME   READY   STATUS    RESTARTS   AGE
shop   3/3     Running   0          109s

```

### Resize 3: shrink below what is used

```text

$ kubectl --context kind-kcd-demo patch pod shop --subresource resize --type merge -p '{"spec":{"resources":{"requests":{"memory":"768Mi"},"limits":{"memory":"768Mi"}}}}'
pod/shop patched

$ kubectl --context kind-kcd-demo exec shop -c logs -- sh -c 'head -c 300m /dev/zero | tail -c 300m | sleep 45' &
$ kubectl --context kind-kcd-demo exec shop -c logs -- cat /sys/fs/cgroup/memory.current
321413120

$ kubectl --context kind-kcd-demo patch pod shop --subresource resize --type merge -p '{"spec":{"resources":{"requests":{"memory":"256Mi"},"limits":{"memory":"256Mi"}}}}'
pod/shop patched

$ kubectl --context kind-kcd-demo get pod shop -o jsonpath='{.status.conditions}{"\n"}'
[{"lastProbeTime":"2026-12-25T09:46:02Z","lastTransitionTime":"2026-12-25T09:46:02Z","observedGeneration":43,"status":"True","type":"PodResizeInProgress"},{"lastProbeTime":null,"lastTransitionTime":"2026-12-25T09:43:56Z","observedGeneration":43,"status":"True","type":"PodReadyToStartContainers"},{"lastProbeTime":null,"lastTransitionTime":"2026-12-25T09:43:55Z","observedGeneration":43,"status":"True","type":"Initialized"},{"lastProbeTime":null,"lastTransitionTime":"2026-12-25T09:44:20Z","observedGeneration":43,"status":"True","type":"Ready"},{"lastProbeTime":null,"lastTransitionTime":"2026-12-25T09:44:20Z","observedGeneration":43,"status":"True","type":"ContainersReady"},{"lastProbeTime":null,"lastTransitionTime":"2026-12-25T09:43:55Z","observedGeneration":43,"status":"True","type":"PodScheduled"}]

(15 seconds later)
$ kubectl --context kind-kcd-demo get pod shop -o jsonpath='{.status.conditions}{"\n"}'
[{"lastProbeTime":"2026-12-25T09:46:13Z","lastTransitionTime":"2026-12-25T09:46:02Z","message":"cannot decrease memory limits: attempting to set container \"logs\" memory limit (268435456) below current usage (317227008)","observedGeneration":43,"reason":"Error","status":"True","type":"PodResizeInProgress"},{"lastProbeTime":null,"lastTransitionTime":"2026-12-25T09:43:56Z","observedGeneration":43,"status":"True","type":"PodReadyToStartContainers"},{"lastProbeTime":null,"lastTransitionTime":"2026-12-25T09:43:55Z","observedGeneration":43,"status":"True","type":"Initialized"},{"lastProbeTime":null,"lastTransitionTime":"2026-12-25T09:44:20Z","observedGeneration":43,"status":"True","type":"Ready"},{"lastProbeTime":null,"lastTransitionTime":"2026-12-25T09:44:20Z","observedGeneration":43,"status":"True","type":"ContainersReady"},{"lastProbeTime":null,"lastTransitionTime":"2026-12-25T09:43:55Z","observedGeneration":43,"status":"True","type":"PodScheduled"}]

$ kubectl --context kind-kcd-demo get pod shop -o jsonpath='{.status.resources}{"\n"}'
{"limits":{"cpu":"1","memory":"768Mi"},"requests":{"cpu":"600m","memory":"256Mi"}}

$ kubectl --context kind-kcd-demo get pod shop
NAME   READY   STATUS    RESTARTS   AGE
shop   3/3     Running   0          2m22s

$ kubectl --context kind-kcd-demo get events --field-selector involvedObject.name=shop --sort-by=.lastTimestamp
LAST SEEN   TYPE      REASON            OBJECT     MESSAGE
2m22s       Normal    Scheduled         pod/shop   Successfully assigned default/shop to kcd-demo-control-plane
2m21s       Normal    Pulling           pod/shop   Pulling image "nginx"
2m3s        Normal    Pulled            pod/shop   Successfully pulled image "nginx" in 18.334s (18.334s including waiting). Image size: 64056696 bytes.
2m2s        Normal    Created           pod/shop   Container created
2m2s        Normal    Started           pod/shop   Container started
2m2s        Normal    Pulling           pod/shop   Pulling image "busybox"
118s        Normal    Pulled            pod/shop   Successfully pulled image "busybox" in 4.246s (4.246s including waiting). Image size: 2236246 bytes.
118s        Normal    Created           pod/shop   Container created
118s        Normal    Started           pod/shop   Container started
118s        Normal    Pulling           pod/shop   Pulling image "busybox"
117s        Normal    Pulled            pod/shop   Successfully pulled image "busybox" in 1.295s (1.295s including waiting). Image size: 2236246 bytes.
117s        Normal    Created           pod/shop   Container created
117s        Normal    Started           pod/shop   Container started
108s        Normal    ResizeStarted     pod/shop   Pod resize started: {"containers":[{"name":"app","resources":{}},{"name":"proxy","resources":{}},{"name":"logs","resources":{}}],"generation":2}
108s        Normal    ResizeCompleted   pod/shop   Pod resize completed: {"containers":[{"name":"app","resources":{}},{"name":"proxy","resources":{}},{"name":"logs","resources":{}}],"generation":2}
103s        Normal    ResizeStarted     pod/shop   Pod resize started: {"containers":[{"name":"app","resources":{}},{"name":"proxy","resources":{}},{"name":"logs","resources":{}}],"generation":3}
103s        Normal    ResizeCompleted   pod/shop   Pod resize completed: {"containers":[{"name":"app","resources":{}},{"name":"proxy","resources":{}},{"name":"logs","resources":{}}],"generation":3}
102s        Normal    ResizeStarted     pod/shop   Pod resize started: {"containers":[{"name":"app","resources":{}},{"name":"proxy","resources":{}},{"name":"logs","resources":{}}],"generation":4}
102s        Normal    ResizeCompleted   pod/shop   Pod resize completed: {"containers":[{"name":"app","resources":{}},{"name":"proxy","resources":{}},{"name":"logs","resources":{}}],"generation":4}
101s        Normal    ResizeStarted     pod/shop   Pod resize started: {"containers":[{"name":"app","resources":{}},{"name":"proxy","resources":{}},{"name":"logs","resources":{}}],"generation":5}
101s        Normal    ResizeCompleted   pod/shop   Pod resize completed: {"containers":[{"name":"app","resources":{}},{"name":"proxy","resources":{}},{"name":"logs","resources":{}}],"generation":5}
100s        Normal    ResizeStarted     pod/shop   Pod resize started: {"containers":[{"name":"app","resources":{}},{"name":"proxy","resources":{}},{"name":"logs","resources":{}}],"generation":6}
100s        Normal    ResizeCompleted   pod/shop   Pod resize completed: {"containers":[{"name":"app","resources":{}},{"name":"proxy","resources":{}},{"name":"logs","resources":{}}],"generation":6}
99s         Normal    ResizeStarted     pod/shop   Pod resize started: {"containers":[{"name":"app","resources":{}},{"name":"proxy","resources":{}},{"name":"logs","resources":{}}],"generation":7}
99s         Normal    ResizeCompleted   pod/shop   Pod resize completed: {"containers":[{"name":"app","resources":{}},{"name":"proxy","resources":{}},{"name":"logs","resources":{}}],"generation":7}
97s         Normal    ResizeStarted     pod/shop   Pod resize started: {"containers":[{"name":"app","resources":{}},{"name":"proxy","resources":{}},{"name":"logs","resources":{}}],"generation":8}
15s         Warning   ResizeError       pod/shop   Pod resize error: {"containers":[{"name":"app","resources":{}},{"name":"proxy","resources":{}},{"name":"logs","resources":{}}],"generation":43,"error":"cannot decrease memory limits: attempting to set container \"logs\" memory limit (268435456) below current usage (317227008)"}
4s          Warning   ResizeError       pod/shop   Pod resize error: {"containers":[{"name":"app","resources":{}},{"name":"proxy","resources":{}},{"name":"logs","resources":{}}],"generation":43,"error":"cannot decrease memory limits: [attempting to set pod memory limit (268435456) below current usage (325660672), attempting to set container \"logs\" memory limit (268435456) below current usage (317071360)]"}

(background exec finished: exec exit 0)
$ kubectl --context kind-kcd-demo exec shop -c logs -- cat /sys/fs/cgroup/memory.current
5120000

(waited up to 15 seconds after release)
$ kubectl --context kind-kcd-demo get pod shop -o jsonpath='{.status.resources}{"\n"}'
{"limits":{"cpu":"1","memory":"256Mi"},"requests":{"cpu":"600m","memory":"256Mi"}}

$ kubectl --context kind-kcd-demo get pod shop -o jsonpath='{.status.conditions}{"\n"}'
[{"lastProbeTime":null,"lastTransitionTime":"2026-12-25T09:43:56Z","observedGeneration":43,"status":"True","type":"PodReadyToStartContainers"},{"lastProbeTime":null,"lastTransitionTime":"2026-12-25T09:43:55Z","observedGeneration":43,"status":"True","type":"Initialized"},{"lastProbeTime":null,"lastTransitionTime":"2026-12-25T09:44:20Z","observedGeneration":43,"status":"True","type":"Ready"},{"lastProbeTime":null,"lastTransitionTime":"2026-12-25T09:44:20Z","observedGeneration":43,"status":"True","type":"ContainersReady"},{"lastProbeTime":null,"lastTransitionTime":"2026-12-25T09:43:55Z","observedGeneration":43,"status":"True","type":"PodScheduled"}]

$ kubectl --context kind-kcd-demo get pod shop
NAME   READY   STATUS    RESTARTS   AGE
shop   3/3     Running   0          3m

$ kubectl --context kind-kcd-demo get events --field-selector involvedObject.name=shop --sort-by=.lastTimestamp
LAST SEEN   TYPE      REASON            OBJECT     MESSAGE
3m          Normal    Scheduled         pod/shop   Successfully assigned default/shop to kcd-demo-control-plane
2m59s       Normal    Pulling           pod/shop   Pulling image "nginx"
2m41s       Normal    Pulled            pod/shop   Successfully pulled image "nginx" in 18.334s (18.334s including waiting). Image size: 64056696 bytes.
2m40s       Normal    Created           pod/shop   Container created
2m40s       Normal    Started           pod/shop   Container started
2m40s       Normal    Pulling           pod/shop   Pulling image "busybox"
2m36s       Normal    Pulled            pod/shop   Successfully pulled image "busybox" in 4.246s (4.246s including waiting). Image size: 2236246 bytes.
2m36s       Normal    Created           pod/shop   Container created
2m36s       Normal    Started           pod/shop   Container started
2m36s       Normal    Pulling           pod/shop   Pulling image "busybox"
2m35s       Normal    Pulled            pod/shop   Successfully pulled image "busybox" in 1.295s (1.295s including waiting). Image size: 2236246 bytes.
2m35s       Normal    Created           pod/shop   Container created
2m35s       Normal    Started           pod/shop   Container started
2m26s       Normal    ResizeStarted     pod/shop   Pod resize started: {"containers":[{"name":"app","resources":{}},{"name":"proxy","resources":{}},{"name":"logs","resources":{}}],"generation":2}
2m26s       Normal    ResizeCompleted   pod/shop   Pod resize completed: {"containers":[{"name":"app","resources":{}},{"name":"proxy","resources":{}},{"name":"logs","resources":{}}],"generation":2}
2m21s       Normal    ResizeStarted     pod/shop   Pod resize started: {"containers":[{"name":"app","resources":{}},{"name":"proxy","resources":{}},{"name":"logs","resources":{}}],"generation":3}
2m21s       Normal    ResizeCompleted   pod/shop   Pod resize completed: {"containers":[{"name":"app","resources":{}},{"name":"proxy","resources":{}},{"name":"logs","resources":{}}],"generation":3}
2m20s       Normal    ResizeStarted     pod/shop   Pod resize started: {"containers":[{"name":"app","resources":{}},{"name":"proxy","resources":{}},{"name":"logs","resources":{}}],"generation":4}
2m20s       Normal    ResizeCompleted   pod/shop   Pod resize completed: {"containers":[{"name":"app","resources":{}},{"name":"proxy","resources":{}},{"name":"logs","resources":{}}],"generation":4}
2m19s       Normal    ResizeStarted     pod/shop   Pod resize started: {"containers":[{"name":"app","resources":{}},{"name":"proxy","resources":{}},{"name":"logs","resources":{}}],"generation":5}
2m19s       Normal    ResizeCompleted   pod/shop   Pod resize completed: {"containers":[{"name":"app","resources":{}},{"name":"proxy","resources":{}},{"name":"logs","resources":{}}],"generation":5}
2m18s       Normal    ResizeStarted     pod/shop   Pod resize started: {"containers":[{"name":"app","resources":{}},{"name":"proxy","resources":{}},{"name":"logs","resources":{}}],"generation":6}
2m18s       Normal    ResizeCompleted   pod/shop   Pod resize completed: {"containers":[{"name":"app","resources":{}},{"name":"proxy","resources":{}},{"name":"logs","resources":{}}],"generation":6}
2m17s       Normal    ResizeStarted     pod/shop   Pod resize started: {"containers":[{"name":"app","resources":{}},{"name":"proxy","resources":{}},{"name":"logs","resources":{}}],"generation":7}
2m17s       Normal    ResizeCompleted   pod/shop   Pod resize completed: {"containers":[{"name":"app","resources":{}},{"name":"proxy","resources":{}},{"name":"logs","resources":{}}],"generation":7}
2m15s       Normal    ResizeStarted     pod/shop   Pod resize started: {"containers":[{"name":"app","resources":{}},{"name":"proxy","resources":{}},{"name":"logs","resources":{}}],"generation":8}
53s         Warning   ResizeError       pod/shop   Pod resize error: {"containers":[{"name":"app","resources":{}},{"name":"proxy","resources":{}},{"name":"logs","resources":{}}],"generation":43,"error":"cannot decrease memory limits: attempting to set container \"logs\" memory limit (268435456) below current usage (317227008)"}
42s         Warning   ResizeError       pod/shop   Pod resize error: {"containers":[{"name":"app","resources":{}},{"name":"proxy","resources":{}},{"name":"logs","resources":{}}],"generation":43,"error":"cannot decrease memory limits: [attempting to set pod memory limit (268435456) below current usage (325660672), attempting to set container \"logs\" memory limit (268435456) below current usage (317071360)]"}

$ docker exec kcd-demo-control-plane journalctl -u kubelet --no-pager -o cat --since '2026-12-25 09:45:57 UTC' | grep -iE 'resize|shrink|memory' | grep shop | head -12
E1225 09:46:02.296633     777 kuberuntime_manager.go:1212] "Allocated pod resize is not currently feasible" err="cannot decrease memory limits: attempting to set container \"logs\" memory limit (268435456) below current usage (317227008)" pod="default/shop"
E1225 09:46:02.296863     777 pod_workers.go:1379] "Error syncing pod, skipping" err="failed to \"ResizePodInPlace\" for \"shop_default(b4ed218f-7e69-4450-bf3f-f187732a7962)\" with ResizePodInPlaceError: \"cannot decrease memory limits: attempting to set container \\\"logs\\\" memory limit (268435456) below current usage (317227008)\"" pod="default/shop" podUID="b4ed218f-7e69-4450-bf3f-f187732a7962"
E1225 09:46:13.305328     777 kuberuntime_manager.go:1212] "Allocated pod resize is not currently feasible" err="cannot decrease memory limits: [attempting to set pod memory limit (268435456) below current usage (325660672), attempting to set container \"logs\" memory limit (268435456) below current usage (317071360)]" pod="default/shop"
E1225 09:46:13.305684     777 pod_workers.go:1379] "Error syncing pod, skipping" err="failed to \"ResizePodInPlace\" for \"shop_default(b4ed218f-7e69-4450-bf3f-f187732a7962)\" with ResizePodInPlaceError: \"cannot decrease memory limits: [attempting to set pod memory limit (268435456) below current usage (325660672), attempting to set container \\\"logs\\\" memory limit (268435456) below current usage (317071360)]\"" pod="default/shop" podUID="b4ed218f-7e69-4450-bf3f-f187732a7962"
E1225 09:46:28.299972     777 kuberuntime_manager.go:1212] "Allocated pod resize is not currently feasible" err="cannot decrease memory limits: [attempting to set pod memory limit (268435456) below current usage (325660672), attempting to set container \"logs\" memory limit (268435456) below current usage (317071360)]" pod="default/shop"
E1225 09:46:28.300036     777 pod_workers.go:1379] "Error syncing pod, skipping" err="failed to \"ResizePodInPlace\" for \"shop_default(b4ed218f-7e69-4450-bf3f-f187732a7962)\" with ResizePodInPlaceError: \"cannot decrease memory limits: [attempting to set pod memory limit (268435456) below current usage (325660672), attempting to set container \\\"logs\\\" memory limit (268435456) below current usage (317071360)]\"" pod="default/shop" podUID="b4ed218f-7e69-4450-bf3f-f187732a7962"
E1225 09:46:41.305744     777 kuberuntime_manager.go:1212] "Allocated pod resize is not currently feasible" err="cannot decrease memory limits: [attempting to set pod memory limit (268435456) below current usage (325660672), attempting to set container \"logs\" memory limit (268435456) below current usage (317071360)]" pod="default/shop"
E1225 09:46:41.305880     777 pod_workers.go:1379] "Error syncing pod, skipping" err="failed to \"ResizePodInPlace\" for \"shop_default(b4ed218f-7e69-4450-bf3f-f187732a7962)\" with ResizePodInPlaceError: \"cannot decrease memory limits: [attempting to set pod memory limit (268435456) below current usage (325660672), attempting to set container \\\"logs\\\" memory limit (268435456) below current usage (317071360)]\"" pod="default/shop" podUID="b4ed218f-7e69-4450-bf3f-f187732a7962"

```

### Resize 4: refused by the API server

```text

$ kubectl --context kind-kcd-demo patch pod shop --subresource resize --type merge -p '{"spec":{"resources":{"limits":null}}}'
The Pod "shop" is invalid: spec.resources.limits: Forbidden: pod-level resource limits cannot be removed
[exit code 1]

```

### OOM test: shop-logs-nolimit.yaml

```text

$ kubectl --context kind-kcd-demo apply -f shop-logs-nolimit.yaml
pod/shop-nolimit created

$ kubectl --context kind-kcd-demo wait --for=condition=Ready pod/shop-nolimit --timeout=120s
pod/shop-nolimit condition met

$ kubectl --context kind-kcd-demo get pod shop-nolimit -o jsonpath='{range .status.containerStatuses[*]}{.name}{" restarts="}{.restartCount}{" last="}{.lastState.terminated.reason}{" exit="}{.lastState.terminated.exitCode}{" started="}{.state.running.startedAt}{"\n"}{end}'
app restarts=0 last= exit= started=2026-12-25T09:46:57Z
logs restarts=0 last= exit= started=2026-12-25T09:47:00Z
proxy restarts=0 last= exit= started=2026-12-25T09:46:59Z

$ kubectl --context kind-kcd-demo exec shop-nolimit -c logs -- cat /sys/fs/cgroup/memory.max
536870912

$ kubectl --context kind-kcd-demo exec shop-nolimit -c logs -- sh -c 'head -c 600m /dev/zero | tail -c 600m | sleep 20'
command terminated with exit code 137
[exit code 137]

$ kubectl --context kind-kcd-demo get pod shop-nolimit
NAME           READY   STATUS    RESTARTS     AGE
shop-nolimit   3/3     Running   1 (6s ago)   16s

$ kubectl --context kind-kcd-demo get pod shop-nolimit -o jsonpath='{range .status.containerStatuses[*]}{.name}{" restarts="}{.restartCount}{" last="}{.lastState.terminated.reason}{" exit="}{.lastState.terminated.exitCode}{" started="}{.state.running.startedAt}{"\n"}{end}'
app restarts=0 last= exit= started=2026-12-25T09:46:57Z
logs restarts=1 last=OOMKilled exit=137 started=2026-12-25T09:47:07Z
proxy restarts=0 last= exit= started=2026-12-25T09:46:59Z

$ kubectl --context kind-kcd-demo get events --field-selector involvedObject.name=shop-nolimit --sort-by=.lastTimestamp
LAST SEEN   TYPE     REASON      OBJECT             MESSAGE
16s         Normal   Scheduled   pod/shop-nolimit   Successfully assigned default/shop-nolimit to kcd-demo-control-plane
15s         Normal   Pulling     pod/shop-nolimit   Pulling image "nginx"
14s         Normal   Pulled      pod/shop-nolimit   Successfully pulled image "nginx" in 1.402s (1.402s including waiting). Image size: 64056696 bytes.
14s         Normal   Created     pod/shop-nolimit   Container created
14s         Normal   Started     pod/shop-nolimit   Container started
14s         Normal   Pulling     pod/shop-nolimit   Pulling image "busybox"
13s         Normal   Pulled      pod/shop-nolimit   Successfully pulled image "busybox" in 1.329s (1.329s including waiting). Image size: 2236246 bytes.
12s         Normal   Created     pod/shop-nolimit   Container created
12s         Normal   Started     pod/shop-nolimit   Container started
11s         Normal   Pulled      pod/shop-nolimit   Successfully pulled image "busybox" in 1.333s (1.333s including waiting). Image size: 2236246 bytes.
6s          Normal   Pulling     pod/shop-nolimit   Pulling image "busybox"
4s          Normal   Created     pod/shop-nolimit   Container created
4s          Normal   Started     pod/shop-nolimit   Container started
4s          Normal   Pulled      pod/shop-nolimit   Successfully pulled image "busybox" in 1.393s (1.393s including waiting). Image size: 2236246 bytes.

```

### OOM test: shop-logs-128mi.yaml

```text

$ kubectl --context kind-kcd-demo apply -f shop-logs-128mi.yaml
pod/shop-logs128 created

$ kubectl --context kind-kcd-demo wait --for=condition=Ready pod/shop-logs128 --timeout=120s
pod/shop-logs128 condition met

$ kubectl --context kind-kcd-demo get pod shop-logs128 -o jsonpath='{range .status.containerStatuses[*]}{.name}{" restarts="}{.restartCount}{" last="}{.lastState.terminated.reason}{" exit="}{.lastState.terminated.exitCode}{" started="}{.state.running.startedAt}{"\n"}{end}'
app restarts=0 last= exit= started=2026-12-25T09:47:13Z
logs restarts=0 last= exit= started=2026-12-25T09:47:16Z
proxy restarts=0 last= exit= started=2026-12-25T09:47:15Z

$ kubectl --context kind-kcd-demo exec shop-logs128 -c logs -- cat /sys/fs/cgroup/memory.max
134217728

$ kubectl --context kind-kcd-demo exec shop-logs128 -c logs -- sh -c 'head -c 600m /dev/zero | tail -c 600m | sleep 20'
command terminated with exit code 137
[exit code 137]

$ kubectl --context kind-kcd-demo get pod shop-logs128
NAME           READY   STATUS    RESTARTS     AGE
shop-logs128   3/3     Running   1 (6s ago)   13s

$ kubectl --context kind-kcd-demo get pod shop-logs128 -o jsonpath='{range .status.containerStatuses[*]}{.name}{" restarts="}{.restartCount}{" last="}{.lastState.terminated.reason}{" exit="}{.lastState.terminated.exitCode}{" started="}{.state.running.startedAt}{"\n"}{end}'
app restarts=0 last= exit= started=2026-12-25T09:47:13Z
logs restarts=1 last=OOMKilled exit=137 started=2026-12-25T09:47:20Z
proxy restarts=0 last= exit= started=2026-12-25T09:47:15Z

$ kubectl --context kind-kcd-demo get events --field-selector involvedObject.name=shop-logs128 --sort-by=.lastTimestamp
LAST SEEN   TYPE     REASON      OBJECT             MESSAGE
13s         Normal   Scheduled   pod/shop-logs128   Successfully assigned default/shop-logs128 to kcd-demo-control-plane
12s         Normal   Pulling     pod/shop-logs128   Pulling image "nginx"
11s         Normal   Pulled      pod/shop-logs128   Successfully pulled image "nginx" in 1.353s (1.353s including waiting). Image size: 64056696 bytes.
11s         Normal   Created     pod/shop-logs128   Container created
11s         Normal   Started     pod/shop-logs128   Container started
11s         Normal   Pulling     pod/shop-logs128   Pulling image "busybox"
9s          Normal   Pulled      pod/shop-logs128   Successfully pulled image "busybox" in 1.363s (1.363s including waiting). Image size: 2236246 bytes.
9s          Normal   Created     pod/shop-logs128   Container created
9s          Normal   Started     pod/shop-logs128   Container started
8s          Normal   Pulled      pod/shop-logs128   Successfully pulled image "busybox" in 1.41s (1.41s including waiting). Image size: 2236246 bytes.
6s          Normal   Pulling     pod/shop-logs128   Pulling image "busybox"
4s          Normal   Created     pod/shop-logs128   Container created
4s          Normal   Started     pod/shop-logs128   Container started
4s          Normal   Pulled      pod/shop-logs128   Successfully pulled image "busybox" in 1.395s (1.395s including waiting). Image size: 2236246 bytes.

$ docker exec kcd-demo-control-plane journalctl -k --no-pager -o cat --since '-3min' | grep -iE 'oom-kill|Killed process|Memory cgroup out' | tail -12

```

### Remove the resize pods

```text

$ kubectl --context kind-kcd-demo delete pod shop shop-nolimit shop-logs128 --grace-period=1
pod "shop" deleted from default namespace
pod "shop-nolimit" deleted from default namespace
pod "shop-logs128" deleted from default namespace

```

### CEL 1: block privileged pods

```text

$ kubectl --context kind-kcd-demo apply -f no-privileged.yaml
validatingadmissionpolicy.admissionregistration.k8s.io/no-privileged created
validatingadmissionpolicybinding.admissionregistration.k8s.io/no-privileged created

$ kubectl --context kind-kcd-demo apply -f bad.yaml
The pods "bad" is invalid: : ValidatingAdmissionPolicy 'no-privileged' with binding 'no-privileged' denied request: Privileged containers are not allowed
[exit code 1]

```

### Extra test: Deployment with a privileged pod template, no-privileged = Deny

```text

$ kubectl --context kind-kcd-demo get validatingadmissionpolicybinding no-privileged -o jsonpath='{.spec.validationActions}{"\n"}'
["Deny"]

$ kubectl --context kind-kcd-demo apply -f bad-deploy.yaml
deployment.apps/bad-deploy created

$ kubectl --context kind-kcd-demo get deploy,rs,pods -l app=bad-deploy
NAME                                    DESIRED   CURRENT   READY   AGE
replicaset.apps/bad-deploy-7874cc7567   1         0         0       5s

$ kubectl --context kind-kcd-demo get deploy bad-deploy
NAME         READY   UP-TO-DATE   AVAILABLE   AGE
bad-deploy   0/1     0            0           6s

$ kubectl --context kind-kcd-demo get rs
NAME                    DESIRED   CURRENT   READY   AGE
bad-deploy-7874cc7567   1         0         0       6s

$ kubectl --context kind-kcd-demo get deploy bad-deploy -o jsonpath='{range .status.conditions[*]}{.type}={.status} {.reason}: {.message}{"\n"}{end}'
Progressing=True NewReplicaSetCreated: Created new replica set "bad-deploy-7874cc7567"
Available=False MinimumReplicasUnavailable: Deployment does not have minimum availability.
ReplicaFailure=True FailedCreate: pods "bad-deploy-7874cc7567-rbg2f" is forbidden: ValidatingAdmissionPolicy 'no-privileged' with binding 'no-privileged' denied request: Privileged containers are not allowed

$ kubectl --context kind-kcd-demo get events --field-selector reason=FailedCreate
LAST SEEN   TYPE      REASON         OBJECT                             MESSAGE
6s          Warning   FailedCreate   replicaset/bad-deploy-7874cc7567   Error creating: pods "bad-deploy-7874cc7567-rbg2f" is forbidden: ValidatingAdmissionPolicy 'no-privileged' with binding 'no-privileged' denied request: Privileged containers are not allowed
6s          Warning   FailedCreate   replicaset/bad-deploy-7874cc7567   Error creating: pods "bad-deploy-7874cc7567-k9pz8" is forbidden: ValidatingAdmissionPolicy 'no-privileged' with binding 'no-privileged' denied request: Privileged containers are not allowed
6s          Warning   FailedCreate   replicaset/bad-deploy-7874cc7567   Error creating: pods "bad-deploy-7874cc7567-2s8xn" is forbidden: ValidatingAdmissionPolicy 'no-privileged' with binding 'no-privileged' denied request: Privileged containers are not allowed
6s          Warning   FailedCreate   replicaset/bad-deploy-7874cc7567   Error creating: pods "bad-deploy-7874cc7567-knmpt" is forbidden: ValidatingAdmissionPolicy 'no-privileged' with binding 'no-privileged' denied request: Privileged containers are not allowed
6s          Warning   FailedCreate   replicaset/bad-deploy-7874cc7567   Error creating: pods "bad-deploy-7874cc7567-lccz5" is forbidden: ValidatingAdmissionPolicy 'no-privileged' with binding 'no-privileged' denied request: Privileged containers are not allowed
5s          Warning   FailedCreate   replicaset/bad-deploy-7874cc7567   Error creating: pods "bad-deploy-7874cc7567-lv9xq" is forbidden: ValidatingAdmissionPolicy 'no-privileged' with binding 'no-privileged' denied request: Privileged containers are not allowed
5s          Warning   FailedCreate   replicaset/bad-deploy-7874cc7567   Error creating: pods "bad-deploy-7874cc7567-9klxk" is forbidden: ValidatingAdmissionPolicy 'no-privileged' with binding 'no-privileged' denied request: Privileged containers are not allowed
5s          Warning   FailedCreate   replicaset/bad-deploy-7874cc7567   Error creating: pods "bad-deploy-7874cc7567-qcppv" is forbidden: ValidatingAdmissionPolicy 'no-privileged' with binding 'no-privileged' denied request: Privileged containers are not allowed
4s          Warning   FailedCreate   replicaset/bad-deploy-7874cc7567   Error creating: pods "bad-deploy-7874cc7567-ntjln" is forbidden: ValidatingAdmissionPolicy 'no-privileged' with binding 'no-privileged' denied request: Privileged containers are not allowed
0s          Warning   FailedCreate   replicaset/bad-deploy-7874cc7567   (combined from similar events): Error creating: pods "bad-deploy-7874cc7567-49j7s" is forbidden: ValidatingAdmissionPolicy 'no-privileged' with binding 'no-privileged' denied request: Privileged containers are not allowed

$ kubectl --context kind-kcd-demo delete deploy bad-deploy
deployment.apps "bad-deploy" deleted from default namespace

```

### CEL 2: warn instead of block

```text

$ kubectl --context kind-kcd-demo patch validatingadmissionpolicybinding no-privileged --type merge -p '{"spec":{"validationActions":["Warn","Audit"]}}'
validatingadmissionpolicybinding.admissionregistration.k8s.io/no-privileged patched

$ kubectl --context kind-kcd-demo apply -f bad.yaml
Warning: Validation failed for ValidatingAdmissionPolicy 'no-privileged' with binding 'no-privileged': Privileged containers are not allowed
pod/bad created

$ kubectl --context kind-kcd-demo get pod bad
NAME   READY   STATUS    RESTARTS   AGE
bad    0/1     Pending   0          0s

$ kubectl --context kind-kcd-demo delete pod bad --grace-period=1
pod "bad" deleted from default namespace

```

### CEL 3: different limit per namespace

```text

$ kubectl --context kind-kcd-demo create ns dev && kubectl --context kind-kcd-demo create ns prod
namespace/dev created
namespace/prod created

$ kubectl --context kind-kcd-demo -n dev create configmap replica-limit --from-literal=max=3
configmap/replica-limit created

$ kubectl --context kind-kcd-demo -n prod create configmap replica-limit --from-literal=max=10
configmap/replica-limit created

$ kubectl --context kind-kcd-demo apply -f replica-limit.yaml
validatingadmissionpolicy.admissionregistration.k8s.io/replica-limit created
validatingadmissionpolicybinding.admissionregistration.k8s.io/replica-limit created

$ kubectl --context kind-kcd-demo -n dev apply -f web.yaml
The deployments "web" is invalid: : ValidatingAdmissionPolicy 'replica-limit' with binding 'replica-limit' denied request: You asked for 5 replicas, the limit here is 3
[exit code 1]

$ kubectl --context kind-kcd-demo -n prod apply -f web.yaml
deployment.apps/web created

$ kubectl --context kind-kcd-demo -n prod get deploy web
NAME   READY   UP-TO-DATE   AVAILABLE   AGE
web    0/5     5            0           0s

```

### CEL 4: add a label and a nodeSelector

```text

$ kubectl --context kind-kcd-demo apply -f default-team.yaml -f node-pool.yaml
mutatingadmissionpolicy.admissionregistration.k8s.io/default-team created
mutatingadmissionpolicybinding.admissionregistration.k8s.io/default-team created
mutatingadmissionpolicy.admissionregistration.k8s.io/node-pool created
mutatingadmissionpolicybinding.admissionregistration.k8s.io/node-pool created

$ kubectl --context kind-kcd-demo apply -f good.yaml
pod/good created

$ kubectl --context kind-kcd-demo get pod good -o yaml
apiVersion: v1
kind: Pod
metadata:
  annotations:
    kubectl.kubernetes.io/last-applied-configuration: |
      {"apiVersion":"v1","kind":"Pod","metadata":{"annotations":{},"name":"good","namespace":"default"},"spec":{"containers":[{"image":"nginx","name":"app"}]}}
  creationTimestamp: "2026-12-25T09:48:09Z"
  generation: 1
  labels:
    team: unassigned
  name: good
  namespace: default
  resourceVersion: "1196"
  uid: 7dfb0455-b53b-4901-8710-d104ac391fd7
spec:
  containers:
  - image: nginx
    imagePullPolicy: Always
    name: app
    resources: {}
    terminationMessagePath: /dev/termination-log
    terminationMessagePolicy: File
    volumeMounts:
    - mountPath: /var/run/secrets/kubernetes.io/serviceaccount
      name: kube-api-access-6wnrk
      readOnly: true
  dnsPolicy: ClusterFirst
  enableServiceLinks: true
  nodeSelector:
    pool: general
  preemptionPolicy: PreemptLowerPriority
  priority: 0
  restartPolicy: Always
  schedulerName: default-scheduler
  securityContext: {}
  serviceAccount: default
  serviceAccountName: default
  terminationGracePeriodSeconds: 30
  tolerations:
  - effect: NoExecute
    key: node.kubernetes.io/not-ready
    operator: Exists
    tolerationSeconds: 300
  - effect: NoExecute
    key: node.kubernetes.io/unreachable
    operator: Exists
    tolerationSeconds: 300
  volumes:
  - name: kube-api-access-6wnrk
    projected:
      defaultMode: 420
      sources:
      - serviceAccountToken:
          expirationSeconds: 3607
          path: token
      - configMap:
          items:
          - key: ca.crt
            path: ca.crt
          name: kube-root-ca.crt
      - downwardAPI:
          items:
          - fieldRef:
              apiVersion: v1
              fieldPath: metadata.namespace
            path: namespace
status:
  conditions:
  - lastProbeTime: null
    lastTransitionTime: "2026-12-25T09:48:09Z"
    message: '0/1 nodes are available: 1 node(s) didn''t match Pod''s node affinity/selector.
      preemption: 0/1 nodes are available: 1 Preemption is not helpful for scheduling.'
    observedGeneration: 1
    reason: Unschedulable
    status: "False"
    type: PodScheduled
  phase: Pending
  qosClass: BestEffort

$ kubectl --context kind-kcd-demo get pod good --show-labels
NAME   READY   STATUS    RESTARTS   AGE   LABELS
good   0/1     Pending   0          0s    team=unassigned

```

### CEL 5: the missing field mistake

```text

$ kubectl --context kind-kcd-demo apply -f naive.yaml
validatingadmissionpolicy.admissionregistration.k8s.io/naive created
validatingadmissionpolicybinding.admissionregistration.k8s.io/naive created

$ kubectl --context kind-kcd-demo run plain --image=nginx
The pods "plain" is invalid: : ValidatingAdmissionPolicy 'naive' with binding 'naive' denied request: expression '(object.spec.containers) .all(c, !c.securityContext.privileged)' resulted in error: no such key: securityContext
[exit code 1]

$ kubectl --context kind-kcd-demo delete -f naive.yaml
validatingadmissionpolicy.admissionregistration.k8s.io "naive" deleted
validatingadmissionpolicybinding.admissionregistration.k8s.io "naive" deleted

```

### CEL clean up

```text

$ kubectl --context kind-kcd-demo delete -f no-privileged.yaml -f replica-limit.yaml -f default-team.yaml -f node-pool.yaml
validatingadmissionpolicy.admissionregistration.k8s.io "no-privileged" deleted
validatingadmissionpolicybinding.admissionregistration.k8s.io "no-privileged" deleted
validatingadmissionpolicy.admissionregistration.k8s.io "replica-limit" deleted
validatingadmissionpolicybinding.admissionregistration.k8s.io "replica-limit" deleted
mutatingadmissionpolicy.admissionregistration.k8s.io "default-team" deleted
mutatingadmissionpolicybinding.admissionregistration.k8s.io "default-team" deleted
mutatingadmissionpolicy.admissionregistration.k8s.io "node-pool" deleted
mutatingadmissionpolicybinding.admissionregistration.k8s.io "node-pool" deleted

$ kubectl --context kind-kcd-demo delete ns dev prod
namespace "dev" deleted
namespace "prod" deleted

$ kubectl --context kind-kcd-demo delete pod good
pod "good" deleted from default namespace

$ kubectl --context kind-kcd-demo get pods,deploy -A
NAMESPACE            NAME                                                 READY   STATUS    RESTARTS   AGE
kube-system          pod/coredns-5bd47d7fd4-668wr                         1/1     Running   0          4m44s
kube-system          pod/coredns-5bd47d7fd4-lnhck                         1/1     Running   0          4m44s
kube-system          pod/etcd-kcd-demo-control-plane                      1/1     Running   0          4m54s
kube-system          pod/kindnet-jvqd9                                    1/1     Running   0          4m45s
kube-system          pod/kube-apiserver-kcd-demo-control-plane            1/1     Running   0          4m54s
kube-system          pod/kube-controller-manager-kcd-demo-control-plane   1/1     Running   0          4m54s
kube-system          pod/kube-proxy-fgfsj                                 1/1     Running   0          4m45s
kube-system          pod/kube-scheduler-kcd-demo-control-plane            1/1     Running   0          4m54s
local-path-storage   pod/local-path-provisioner-f8db87c5c-kv5ht           1/1     Running   0          4m44s

NAMESPACE            NAME                                     READY   UP-TO-DATE   AVAILABLE   AGE
kube-system          deployment.apps/coredns                  2/2     2            2           4m53s
local-path-storage   deployment.apps/local-path-provisioner   1/1     1            1           4m51s

```

### GitHub (read only)

```text

$ gh issue view 11776 -R hivecommons/hive --json title,author,state,createdAt,closedAt,url
{"author":{"id":"U_kgDOCJ2L3A","is_bot":false,"login":"onkar717"},"closedAt":"2026-10-14T16:58:33Z","createdAt":"2026-10-14T12:14:34Z","state":"CLOSED","title":"[v6] 🐛 Re-running kubectl apply -k wipes the keys in hive-secrets","url":"https://github.com/hivecommons/hive/issues/11776"}

$ gh search prs --repo hivecommons/hive --author onkar717 --merged --limit 1000 --json number --jq length
35

```

