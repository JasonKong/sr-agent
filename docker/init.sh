#!/bin/sh
# One-off setup, safe to run on every `docker compose up`: apply migrations and create the
# database roles, then seed the simulated world and embed its tickets and runbooks the first
# time only. SR_FORCE_SEED=1 seeds again.
set -eu
sr-db migrate
sr-db create-reader
sr-db create-auditor
if [ "${SR_FORCE_SEED:-0}" = "1" ] || [ ! -f var/sim/labels.json ]; then
  sim seed
  sr-ingest
else
  echo "init: the world is already seeded (SR_FORCE_SEED=1 to seed again)"
fi
# Policy documents come with the image, not with the seed; unchanged ones are skipped.
sr-ingest documents
