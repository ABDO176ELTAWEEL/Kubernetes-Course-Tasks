# Task 2: FastAPI + MySQL with ConfigMap, Secret & Ingress

Guestbook app (FastAPI, 2 replicas) backed by MySQL with a 2Gi hostPath PV/PVC pinned to minikube-m02, config in ConfigMap `webapp-config`, credentials in Secret `mysql-secret`, exposed through the NGINX Ingress on path `/`.

## Bound PV/PVC
![PV PVC](screenshots/1-pv-pvc.png)
The PV and PVC are Bound; the PV has node affinity to minikube-m02.

## Pods and Ingress
![Pods](screenshots/2-pods-ingress.png)
MySQL runs on minikube-m02, webapp-api runs 2 replicas.

## Ingress access
![Info](screenshots/3-api-info.png)
![Messages](screenshots/4-messages.png)
`/api/info` and `/api/messages` are reachable through the Ingress.

## Data persistence after Pod restart
![Delete](screenshots/5-delete-mysql.png)
![Persisted](screenshots/6-persistence.png)
After deleting the MySQL Pod, the new Pod mounted the same volume and all messages were still there.
