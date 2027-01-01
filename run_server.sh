#!/usr/bin/env bash
set -e
export CSMS_SECRET_KEY="${CSMS_SECRET_KEY:-replace-this-with-a-long-random-secret-before-use}"
exec uvicorn app.main:app --host 0.0.0.0 --port 8000
