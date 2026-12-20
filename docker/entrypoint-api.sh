#!/bin/sh
# The agent API. Oracle mode (the default) answers from the simulator's answer key, so it needs
# no model key and costs nothing. SR_API_MODE=live uses the real model (needs ANTHROPIC_API_KEY).
set -eu
if [ -z "${SRA_API_TOKEN:-}" ]; then
  echo "SRA_API_TOKEN is not set: add it to .env (a random string of 32 or more characters)" >&2
  exit 2
fi
case "${SR_API_MODE:-oracle}" in
  oracle) exec sr-evals serve-oracle --host 0.0.0.0 ;;
  live) exec sra serve --host 0.0.0.0 ;;
  *) echo "SR_API_MODE must be oracle or live" >&2; exit 2 ;;
esac
