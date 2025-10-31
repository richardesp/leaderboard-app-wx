#!/usr/bin/env bash
set -euo pipefail

INSTANCE_NAME="${POSTGRESQL_SERVICE_NAME:-leaderboard_db_instance}"

echo "Waiting for PostgreSQL instance '$INSTANCE_NAME' to reach 100% or become active..."

while true; do
  OUTPUT=$(ibmcloud resource service-instance "$INSTANCE_NAME")

  MESSAGE=$(echo "$OUTPUT" | awk '/Message/{getline; print $0}')

  STATE=$(echo "$OUTPUT" | awk '/State:/ {print $2}')

  if [[ -n "$MESSAGE" ]]; then
    echo "   → $MESSAGE"
  else
    echo "   → (waiting for provisioning info...)"
  fi

  if [[ "$MESSAGE" == *"(100%)"* || "$STATE" == "active" ]]; then
    echo "✅ PostgreSQL instance '$INSTANCE_NAME' is ready!"
    break
  fi

  sleep 20
done
