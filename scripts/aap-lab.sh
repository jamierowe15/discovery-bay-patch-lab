#!/usr/bin/env bash
# AWX, the open-source project behind the Automation Platform controller, patching two RHEL 9 servers over SSH.
set -euo pipefail
cd "$(dirname "$0")/.."
export EVIDENCE=${EVIDENCE:-$PWD/evidence}/aap
work=${LAB_WORK:-$PWD/.work}
mkdir -p "$EVIDENCE" "$work"
lab() { python3 -m patchlab --evidence "$EVIDENCE" check "$@"; }
step() { printf '\n\033[1;36m=== %s ===\033[0m\n' "$1"; }

step 'Kubernetes'
kind create cluster --name dbay --wait 180s

step 'AWX (about 10 minutes)'
AWX_PASSWORD=$(openssl rand -hex 12); echo "::add-mask::$AWX_PASSWORD"; export AWX_PASSWORD
kubectl create namespace awx
kubectl -n awx create secret generic awx-admin-password --from-literal=password="$AWX_PASSWORD"
kubectl apply --server-side -k aap
kubectl wait --for=condition=established --timeout=120s crd/awxs.awx.ansible.com
kubectl -n awx rollout status deployment/awx-operator-controller-manager --timeout=600s
kubectl apply -f aap/awx.yaml
AWX_URL=http://$(docker inspect -f '{{.NetworkSettings.Networks.kind.IPAddress}}' dbay-control-plane):30080
export AWX_URL
ready=no
for i in $(seq 120); do
  # The page answers before the database is ready, so ask for something that needs a login.
  if curl -sf -u "admin:$AWX_PASSWORD" "$AWX_URL/api/v2/me/" >/dev/null 2>&1; then ready=yes; break; fi
  ((i % 12)) || kubectl -n awx get pods
  sleep 10
done
if [[ $ready == no ]]; then
  kubectl -n awx get pods,events | tail -40
  kubectl -n awx logs deployment/awx-operator-controller-manager -c awx-manager --tail=60 || true
fi
lab aap.installed "$([[ $ready == yes ]] && echo pass || echo fail)" "AWX $(curl -sf "$AWX_URL/api/v2/ping/" | jq -r .version) answers on Kubernetes"
[[ $ready == yes ]]

step 'Two out-of-date servers with SSH'
base=
for tag in 9.2 9.3 9.4 latest; do
  if docker pull -q registry.access.redhat.com/ubi9/ubi-init:$tag >/dev/null 2>&1; then base=registry.access.redhat.com/ubi9/ubi-init:$tag; break; fi
done
docker build -q -f fleet/Containerfile --build-arg "BASE=$base" -t dbay-el9 fleet >/dev/null
[[ -f $work/aap-key ]] || ssh-keygen -q -t ed25519 -N '' -f "$work/aap-key"
HOSTS=
for host in dbay-aap-web01 dbay-aap-web02; do
  docker rm -f $host >/dev/null 2>&1 || true
  docker run -d --name $host --hostname $host --network kind --privileged --cgroupns=private \
    --tmpfs /run --tmpfs /tmp -e container=docker dbay-el9 >/dev/null
  sleep 3
  docker exec $host dnf -y -q install openssh-server >/dev/null
  docker exec -i $host sh -c 'mkdir -p -m 700 /root/.ssh; cat > /root/.ssh/authorized_keys; chmod 600 /root/.ssh/authorized_keys
    rm -f /run/nologin; systemctl enable --now sshd' < "$work/aap-key.pub"
  HOSTS+="$host=$(docker inspect -f '{{.NetworkSettings.Networks.kind.IPAddress}}' $host) "
done
export HOSTS SSH_KEY=$work/aap-key

step 'Configure and run the patching workflow'
PYTHONPATH=. python3 aap/configure.py
