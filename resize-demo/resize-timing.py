#!/usr/bin/env python3
"""Ten idle grow/shrink cycles of pod-level memory (512Mi <-> 768Mi).
Time runs from just before the resize PATCH is sent until a GET of the pod
shows the new limit in .status.resources. Uses `kubectl proxy` to avoid
kubectl start-up time. Poll interval 5 ms."""
import http.client, json, statistics, subprocess, sys, time
PORT = 18765
p = subprocess.Popen(["kubectl", "--context", "kind-kcd-demo", "proxy", f"--port={PORT}"],
                     stdout=subprocess.PIPE, text=True)
p.stdout.readline()
c = http.client.HTTPConnection("127.0.0.1", PORT)
U = "/api/v1/namespaces/default/pods/shop"
def req(m, u, b=None):
    c.request(m, u, b, {"Content-Type": "application/merge-patch+json"} if b else {})
    r = c.getresponse(); d = json.loads(r.read())
    if r.status >= 300: sys.exit(f"HTTP {r.status}: {d.get('message')}")
    return d
def restarts(d): return [s["restartCount"] for s in d["status"]["containerStatuses"]]
def resize(v):
    b = json.dumps({"spec": {"resources": {"requests": {"memory": v}, "limits": {"memory": v}}}})
    t = time.monotonic(); req("PATCH", U + "/resize", b); acc = time.monotonic() - t
    while True:
        d = req("GET", U); el = time.monotonic() - t
        if ((d["status"].get("resources") or {}).get("limits") or {}).get("memory") == v:
            return acc, el, d
        if el > 180: sys.exit(f"timeout waiting for {v}: {json.dumps(d['status'].get('conditions'))}")
        time.sleep(0.005)
try:
    grows, shrinks = [], []
    print("run  grow_s  (patch_accepted_s)  shrink_s  restarts")
    for i in range(1, 11):
        a, g, _ = resize("768Mi"); time.sleep(1)
        _, s, d = resize("512Mi"); time.sleep(1)
        grows.append(g); shrinks.append(s)
        print(f"{i:>3}  {g:6.3f}  ({a:.3f})  {s:6.3f}  {restarts(d)}", flush=True)
    print(f"grow   median {statistics.median(grows):.3f}s  min {min(grows):.3f}s  max {max(grows):.3f}s")
    print(f"shrink median {statistics.median(shrinks):.3f}s  min {min(shrinks):.3f}s  max {max(shrinks):.3f}s")
finally:
    p.terminate()
