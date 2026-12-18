#!/bin/sh
# Écrit la clé du compte de service (reçue en base64) dans un fichier
# temporaire, puis lance la commande demandée.
set -e
if [ -z "$GOOGLE_APPLICATION_CREDENTIALS" ] && [ -n "$GCP_SA_KEY_B64" ]; then
    KEY_FILE="$(mktemp /tmp/gcp-key-XXXXXX.json)"
    echo "$GCP_SA_KEY_B64" | base64 -d > "$KEY_FILE"
    chmod 600 "$KEY_FILE"
    export GOOGLE_APPLICATION_CREDENTIALS="$KEY_FILE"
fi
exec "$@"
