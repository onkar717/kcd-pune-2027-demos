# KCD Pune 2027 demos

YAML and results for two talk proposals by Onkar Shelke and Vaishnav Kale.

| Folder | Talk |
|---|---|
| [cel-demo](cel-demo/) | Goodbye Policy Engine? What Kubernetes CEL Policies Can and Can't Do |
| [resize-demo](resize-demo/) | Resize a Running Pod, Zero Restarts: What's New in Kubernetes 1.38 |

[RESULTS.md](RESULTS.md) has every command we ran and its output, on kind with Kubernetes 1.38.0.

## Set up

There was no ready kindest/node image for 1.38.0 when we ran this, so build it:

    kind build node-image v1.38.0 --image kindest/node:v1.38.0
    kind create cluster --name kcd-demo --image kindest/node:v1.38.0

Use a throwaway cluster. The policies apply to every namespace.

## Clean up

    kind delete cluster --name kcd-demo
