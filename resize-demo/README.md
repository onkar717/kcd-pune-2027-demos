# Pod resize demo

Needs Kubernetes 1.38 on the API server and on the node, Linux and cgroup v2. Use a test cluster.
Check first: kubectl get nodes -o wide

Point kubectl at the demo cluster first, so nothing lands on another one:

    kubectl config use-context kind-kcd-demo

## 1. Start the pod
    kubectl apply -f shop.yaml
    kubectl wait --for=condition=Ready pod/shop
    kubectl get pod shop          # note RESTARTS

## 2. Grow the memory
    kubectl patch pod shop --subresource resize --type merge -p '{"spec":{"resources":{"requests":{"memory":"768Mi"},"limits":{"memory":"768Mi"}}}}'
    sleep 2                       # the first read can still show the old limit
    kubectl get pod shop -o jsonpath='{.status.resources}{"\n"}'
    kubectl get pod shop -o jsonpath='{.status.conditions}{"\n"}'
    kubectl get pod shop          # RESTARTS should be the same

## 3. Try to shrink below what is used
Fill about 300Mi in the logs container, then ask for 256Mi:

    kubectl exec shop -c logs -- sh -c 'head -c 300m /dev/zero | tail -c 300m | sleep 120' &
    sleep 5
    kubectl patch pod shop --subresource resize --type merge -p '{"spec":{"resources":{"requests":{"memory":"256Mi"},"limits":{"memory":"256Mi"}}}}'
    kubectl get pod shop -o jsonpath='{.status.conditions}{"\n"}'

Read it again after 15 seconds to see the error. If the memory is really in use, the resize should stay in progress. If it goes through, the
command above did not hold enough memory, so raise 300m.

## 4. Refused by the API server
    kubectl patch pod shop --subresource resize --type merge -p '{"spec":{"resources":{"limits":null}}}'

## 5. Time ten grow and shrink cycles
The pod must be at 512Mi, or the first run changes nothing. Delete and create it again first.

    python3 resize-timing.py

## 6. A sidecar that takes too much memory
    kubectl apply -f shop-logs-nolimit.yaml -f shop-logs-128mi.yaml
    kubectl wait --for=condition=Ready pod/shop-nolimit pod/shop-logs128
    kubectl exec shop-nolimit -c logs -- sh -c 'head -c 600m /dev/zero | tail -c 600m | sleep 20'
    kubectl exec shop-logs128 -c logs -- sh -c 'head -c 600m /dev/zero | tail -c 600m | sleep 20'
    kubectl get pods              # logs restarts once in each, app does not

## Clean up
    kubectl delete pod shop shop-nolimit shop-logs128

Our results are in ../RESULTS.md.
