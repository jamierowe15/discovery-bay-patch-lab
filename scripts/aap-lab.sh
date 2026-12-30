#!/usr/bin/env bash
# SPDX-License-Identifier: MIT
# AWX, the open-source project behind the Automation Platform controller, patching two servers over SSH.
set -euo pipefail
cd "$(dirname "$0")/.."
source scripts/images.sh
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
  # It must be JSON too: during setup AWX sends a "please wait" web page with status 200 to every address.
  if curl -sf -u "admin:$AWX_PASSWORD" "$AWX_URL/api/v2/me/" 2>/dev/null | jq -e '.count == 1' >/dev/null 2>&1; then ready=yes; break; fi
  ((i % 12)) || kubectl -n awx get pods
  sleep 10
done
if [[ $ready == no ]]; then
  kubectl -n awx get pods,events | tail -40
  kubectl -n awx logs deployment/awx-operator-controller-manager -c awx-manager --tail=60 || true
fi
lab aap.installed "$([[ $ready == yes ]] && echo pass || echo fail)" "AWX $(curl -sf "$AWX_URL/api/v2/ping/" | jq -r .version) answers on Kubernetes"
[[ $ready == yes ]]
# The web page can answer while the part that runs jobs is still starting
kubectl -n awx rollout status deployment/awx-task --timeout=600s

step 'Two out-of-date servers with SSH'
base=$(old_image 9)
build_server 9 "$base" "$(key_address 9)"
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
