#!/usr/bin/env bash
# Envoie les flux du dossier orchestration/flows à l'API de Kestra.
# Crée le flux s'il n'existe pas, le met à jour sinon.
set -euo pipefail

URL="${KESTRA_URL:-http://localhost:8080}"
AUTH="${KESTRA_USER:-admin@mbongo.local}:${KESTRA_PASSWORD:-ChangeMe123}"

# Kestra 0.x : /api/v1 ; Kestra 1.x : /api/v1/<tenant>
BASE=""
for candidate in /api/v1/main /api/v1; do
  code=$(curl -s -o /dev/null -w '%{http_code}' -u "$AUTH" "$URL$candidate/flows/search?size=1")
  if [ "$code" = "200" ]; then BASE="$candidate"; break; fi
done
if [ -z "$BASE" ]; then
  echo "API Kestra injoignable sur $URL" >&2
  exit 1
fi

status=0
for file in orchestration/flows/*.yml; do
  ns=$(grep -m1 '^namespace:' "$file" | awk '{print $2}')
  id=$(grep -m1 '^id:' "$file" | awk '{print $2}')
  exists=$(curl -s -o /dev/null -w '%{http_code}' -u "$AUTH" "$URL$BASE/flows/$ns/$id")
  if [ "$exists" = "200" ]; then
    method=PUT; target="$URL$BASE/flows/$ns/$id"
  else
    method=POST; target="$URL$BASE/flows"
  fi
  code=$(curl -s -o /tmp/kestra_deploy.json -w '%{http_code}' -u "$AUTH" -X "$method" \
    -H "Content-Type: application/x-yaml" --data-binary "@$file" "$target")
  if [ "$code" = "200" ]; then
    echo "OK  $ns.$id ($method)"
  else
    echo "ERREUR $code pour $file :" >&2
    cat /tmp/kestra_deploy.json >&2; echo >&2
    status=1
  fi
done
echo "BASE=$BASE"
exit $status
