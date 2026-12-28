#!/usr/bin/env bash
# Only on a disposable GitHub-hosted runner. Never use the caller's kubeconfig.
set -euo pipefail
[[ "${GITHUB_ACTIONS:-}" == true && "${MAPLE_RUNNER_ENVIRONMENT:-}" == github-hosted ]] || exit 1
[[ "${RUNNER_OS:-}" == Linux && -n "${RUNNER_TEMP:-}" ]] || exit 1
unset DOCKER_HOST DOCKER_CONTEXT
test "$(docker context show)" = default
umask 077
root=$(mktemp -d "$RUNNER_TEMP/maple-install.XXXXXXXX")
export KUBECONFIG="$root/config"
cluster="maple-$GITHUB_RUN_ID-$GITHUB_RUN_ATTEMPT"
context="kind-$cluster"
node=kindest/node:v1.37.0@sha256:a1ed56cfb0e7b93589bdf97c8cd566405a265939e3620fc4f5de89adff580ae5
kubelab() {
  kubectl --kubeconfig "$KUBECONFIG" --context "$context" --request-timeout=120s "$@"
}
wheel=(dist/maple_oss-*.whl)
[[ ${#wheel[@]} == 1 && -f "${wheel[0]}" ]]
mkdir "$root/image"
cp tests/installation/{Dockerfile,smoke.py} "$root/image/"
cp tools/{connect_qualification.py,_connect_probe.py,_enterprise_delivery.py} "$root/image/"
python -m pip download --only-binary=:all: -c tools/durable-ci.lock -d "$root/image/wheels" "${wheel[0]}"
docker build --provenance=false --network=none --tag maple-core:local-ci "$root/image"
timeout 60 docker run --rm --read-only --cap-drop=ALL --network=none \
  --security-opt=no-new-privileges --memory=256m --pids-limit=32 --cpus=.5 \
  maple-core:local-ci > "$root/docker.json"
cat "$root/docker.json"
test -s "$root/docker.json"
# The wheel supplies MAPLE. Only disposable synthetic snapshots need writes.
printf '%s\n' '{"checks":9,"connectors":3,"passed":true}' > "$root/connect.expected"
timeout 60 docker run --rm --pull=never --read-only --cap-drop=ALL --network=none \
  --security-opt=no-new-privileges --memory=256m --pids-limit=32 --cpus=.5 \
  --tmpfs /tmp:rw,noexec,nosuid,nodev,size=8m,mode=0700,uid=65532,gid=65532 \
  --entrypoint=python maple-core:local-ci -I -B /opt/tools/connect_qualification.py \
  > "$root/connect.json" 2> "$root/connect.err"
test ! -s "$root/connect.err"
cmp -s "$root/connect.expected" "$root/connect.json"
cat "$root/connect.json"
kind get clusters > "$root/clusters"
if grep -Fxq "$cluster" "$root/clusters"; then exit 1; fi
trap 'kind delete cluster --name "$cluster" --kubeconfig "$KUBECONFIG"' EXIT
kind create cluster --name "$cluster" --image "$node" --kubeconfig "$KUBECONFIG" --wait 120s
kind load docker-image --name "$cluster" maple-core:local-ci
kubelab create namespace maple-test
kubelab label namespace maple-test pod-security.kubernetes.io/enforce=restricted
kubelab create -f tests/installation/job.json
kubelab -n maple-test wait --for=condition=complete job/maple-installed --timeout=100s || {
  kubelab -n maple-test describe job/maple-installed
  kubelab -n maple-test get pods
  kubelab -n maple-test logs job/maple-installed
  exit 1
}
kubelab -n maple-test logs job/maple-installed > "$root/kind.json"
cmp "$root/docker.json" "$root/kind.json"
echo "Installed Docker and restricted Kubernetes checks matched"
