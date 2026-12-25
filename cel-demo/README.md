# CEL policy demo

Needs Kubernetes 1.36 or newer (1.30 is enough for the validating rules). Use a test cluster.

    kubectl version

Point kubectl at the demo cluster first, so nothing lands on another one:

    kubectl config use-context kind-kcd-demo

## 1. Block privileged pods
    kubectl apply -f no-privileged.yaml
    sleep 5
    kubectl apply -f bad.yaml       # blocked

## 1b. The Deployment that gets through
    kubectl apply -f bad-deploy.yaml     # created, no warning
    kubectl get deploy bad-deploy        # 0/1 ready
    kubectl get deploy bad-deploy -o jsonpath='{range .status.conditions[*]}{.type}={.status} {.reason}: {.message}{"\n"}{end}'
    kubectl delete deploy bad-deploy

## 2. Warn instead of block
    kubectl patch validatingadmissionpolicybinding no-privileged --type merge -p '{"spec":{"validationActions":["Warn","Audit"]}}'
    sleep 5
    kubectl apply -f bad.yaml       # warning, pod created
    kubectl delete pod bad

## 3. Different limit per namespace
    kubectl create ns dev && kubectl create ns prod
    kubectl -n dev create configmap replica-limit --from-literal=max=3
    kubectl -n prod create configmap replica-limit --from-literal=max=10
    kubectl apply -f replica-limit.yaml
    sleep 5
    kubectl -n dev apply -f web.yaml    # blocked, limit is 3
    kubectl -n prod apply -f web.yaml   # created

## 4. Add a label and a nodeSelector
    kubectl apply -f default-team.yaml -f node-pool.yaml
    sleep 5
    kubectl apply -f good.yaml
    kubectl get pod good -o yaml        # team=unassigned, pool=general
    # good stays Pending unless a node has the label pool=general

## 5. The missing field mistake
    kubectl apply -f naive.yaml
    sleep 5
    kubectl run plain --image=nginx     # blocked by mistake
    kubectl delete -f naive.yaml

## Clean up
    kubectl delete -f no-privileged.yaml -f replica-limit.yaml -f default-team.yaml -f node-pool.yaml
    kubectl delete ns dev prod
    kubectl delete pod good
