# Task 3 & 4: MySQL Read Replicas, RBAC, NetworkPolicy & Helm

This task extends the Task 2 stack (FastAPI guestbook + MySQL) with:

- MySQL split into `mysql-write` (1 replica, source) and `mysql-read` (2 replicas, replicas of the source)
- New `task3` images and a new ConfigMap (`MYSQL_WRITE_HOST`, `MYSQL_READ_HOST`)
- A cluster user `dev-user` (group `webapp-devs`) with rights only in the `webapp-stack` namespace
- A NetworkPolicy that allows MySQL traffic only from the app and from the MySQL Pods (replication)
- A single Helm chart (`webapp-stack`) installed as release `webapp` by `dev-user`

## Folder structure

```
Task-3/
├── webapp/            # FastAPI app (provided), image webapp-api:task3
├── mysql/             # MySQL image (provided), image webapp-mysql:task3
├── rbac.yaml          # Role, RoleBinding, ClusterRole, ClusterRoleBinding
├── webapp-stack/      # Helm chart
│   ├── Chart.yaml
│   ├── values.yaml
│   └── templates/
│       ├── secret.yaml
│       ├── webapp-config.yaml
│       ├── pv-pvc.yaml
│       ├── mysql-write.yaml
│       ├── mysql-read.yaml
│       ├── webapp.yaml
│       ├── networkpolicy.yaml
│       └── ingress.yaml
└── screenshots/
```

## Architecture

- `webapp-api` (2 replicas) sends writes to the `mysql-write` Service and reads to the `mysql-read` Service.
- `mysql-write` and `mysql-read` use the same PVC (`mysql-pvc`, 2Gi hostPath PV pinned to `minikube-m02`). Each server has its own folder through `subPath` / `subPathExpr` (`write`, `read/<pod-name>`).
- The read servers copy every change from the write server using MySQL replication.
- `mysql-allow-app` NetworkPolicy selects Pods with `app: mysql` and allows TCP 3306 only from Pods with `app: webapp-api` and from Pods with `app: mysql` (replication).
- Traffic enters through the NGINX Ingress on path `/`.

| Resource | Name |
|---|---|
| Namespace | `webapp-stack` |
| Images | `webapp-api:task3`, `webapp-mysql:task3` |
| User / group | `dev-user` / `webapp-devs` |
| Role / RoleBinding | `webapp-developer` / `webapp-developer-binding` |
| ClusterRole / ClusterRoleBinding | `pv-manager` / `pv-manager-binding` |
| kubeconfig cluster / context | `k8s-lab` / `dev-user@k8s-lab` |
| Secret / ConfigMap / Ingress | `mysql-secret` / `webapp-config` / `webapp-ingress` |
| PV / PVC | `mysql-pv` / `mysql-pvc` |
| Deployments + Services | `mysql-write`, `mysql-read`, `webapp-api` |
| NetworkPolicy | `mysql-allow-app` |
| Helm chart / release | `webapp-stack` / `webapp` |

## Steps

### 1. Prepare the cluster (admin)

```bash
minikube start --nodes 2 --cni=calico --driver=docker
minikube addons enable ingress
kubectl get nodes
kubectl get pods -n kube-system -l k8s-app=calico-node
kubectl create namespace webapp-stack
```

Calico is required, because the default minikube CNI does not enforce NetworkPolicy.

### 2. Build and load the task3 images

```bash
docker build -t webapp-api:task3 ./webapp
docker build -t webapp-mysql:task3 ./mysql
minikube image load webapp-api:task3
minikube image load webapp-mysql:task3
minikube image ls | findstr task3
```

### 3. Create the user `dev-user`

```bash
openssl genrsa -out dev-user.key 2048
openssl req -new -key dev-user.key -out dev-user.csr -subj "/CN=dev-user/O=webapp-devs"
```

A CertificateSigningRequest named `dev-user` (signer `kubernetes.io/kube-apiserver-client`, usage `client auth`) was created from the base64 of `dev-user.csr`, approved, and the signed certificate saved as `dev-user.crt`:

```bash
kubectl certificate approve dev-user
kubectl get csr
kubectl get csr dev-user -o jsonpath='{.status.certificate}' | base64 -d > dev-user.crt
```

### 4. Give the user rights (admin)

```bash
kubectl apply -f rbac.yaml
kubectl auth can-i create deployments -n webapp-stack --as dev-user
kubectl auth can-i create persistentvolumes --as dev-user
kubectl auth can-i get nodes --as dev-user
```

### 5. Add the user to the kubeconfig

```bash
kubectl config set-cluster k8s-lab --server=<API_SERVER> --certificate-authority=<CA_CRT> --embed-certs=true
kubectl config set-credentials dev-user --client-certificate=dev-user.crt --client-key=dev-user.key --embed-certs=true
kubectl config set-context dev-user@k8s-lab --cluster=k8s-lab --user=dev-user --namespace=webapp-stack
kubectl config use-context dev-user@k8s-lab
kubectl auth whoami
```

### 6. Helm chart

The chart `webapp-stack` contains the Secret, ConfigMap, PV/PVC, `mysql-write`, `mysql-read`, `webapp-api`, NetworkPolicy and Ingress. Replicas, images, passwords and storage sizes are values in `values.yaml`.

```bash
helm lint webapp-stack
helm template webapp webapp-stack -n webapp-stack
```

### 7. Install the chart as `dev-user`

```bash
kubectl config current-context        # dev-user@k8s-lab
helm install webapp ./webapp-stack -n webapp-stack
helm list -n webapp-stack
kubectl get pods -n webapp-stack
```

## Verification and screenshots

### Identity and rights

```bash
kubectl auth whoami
kubectl auth can-i create deployments -n webapp-stack --as dev-user
kubectl auth can-i create persistentvolumes --as dev-user
kubectl get nodes
```

![auth](screenshots/01-auth.png)

### Helm release and objects

```bash
helm list -n webapp-stack
kubectl get deploy,svc,pvc,secret,configmap,ingress,networkpolicy -n webapp-stack
kubectl get deploy -n webapp-stack -o wide
```

![helm-list](screenshots/02-helm-list.png)
![objects](screenshots/03-objects.png)

### Bound PV/PVC and data folders

```bash
kubectl get pv
minikube ssh -n minikube-m02 -- ls /data/webapp-mysql /data/webapp-mysql/read
```

![pv-pvc](screenshots/04-pv-pvc-folders.png)

### Replication

```bash
kubectl exec -n webapp-stack <mysql-read-pod> -- sh -c "mysql -uroot -p$MYSQL_ROOT_PASSWORD -e 'SHOW REPLICA STATUS\G'"
```

`Replica_IO_Running` and `Replica_SQL_Running` should both be `Yes`, for both read Pods.

![replication](screenshots/05-replication.png)

### Read servers are read-only

```bash
kubectl exec -n webapp-stack <mysql-read-pod> -- sh -c "mysql -uroot -p$MYSQL_ROOT_PASSWORD -e 'CREATE DATABASE test'"
```

![read-only](screenshots/06-read-only.png)

### App configuration

```bash
kubectl exec -n webapp-stack deploy/webapp-api -- env
```

`MYSQL_WRITE_HOST` and `MYSQL_READ_HOST` are set and `MYSQL_HOST` is not.

![env](screenshots/07-app-env.png)

### Write and read through the Ingress

```bash
kubectl --context minikube port-forward -n ingress-nginx svc/ingress-nginx-controller 8080:80
curl.exe http://localhost:8080/api/info
curl.exe -X POST http://localhost:8080/api/messages -H "Content-Type: application/json" -d "{\"author\":\"student\",\"content\":\"hello\"}"
curl.exe http://localhost:8080/api/messages
```

![api-info](screenshots/08-api-info.png)
![api-messages](screenshots/09-api-messages.png)

### NetworkPolicy

The app can reach `mysql-write`, while a Pod without the app label is blocked:

```bash
kubectl exec -n webapp-stack deploy/webapp-api -- python -c "import socket; socket.create_connection(('mysql-write', 3306), 3); print('connected')"
kubectl run nettest -n webapp-stack --rm -it --restart=Never --image=busybox:1.36 -- nc -zv -w 3 mysql-write 3306
```

![networkpolicy](screenshots/10-networkpolicy.png)

### Helm upgrade

```bash
helm upgrade webapp ./webapp-stack -n webapp-stack --set app.replicaCount=3
kubectl get deploy webapp-api -n webapp-stack
helm upgrade webapp ./webapp-stack -n webapp-stack --set app.replicaCount=2
```

![helm-upgrade](screenshots/11-helm-upgrade.png)

## Notes

- The provided `mysql/initdb/01-setup.sh` failed at first with `/bin/bash^M: bad interpreter`, because Git on Windows converted the line endings to CRLF. The fix was to convert the files to LF (`sed -i 's/\r$//'`), add a `.gitattributes` file with `eol=lf` for `*.sh`, `*.cnf` and `*.sql`, rebuild the image, and start again with an empty data folder. The init script runs only once, on an empty data directory.
- The write server was installed first with `--set mysql.read.replicaCount=0`, then `helm upgrade` added the 2 read servers, so that three MySQL servers do not initialize at the same time on a laptop.
- `dev-user.key`, `dev-user.crt` and `dev-user.csr` are not committed to the repository.
