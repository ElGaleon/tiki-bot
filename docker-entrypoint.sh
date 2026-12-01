#!/bin/sh
set -e
alembic upgrade head
exec python -m ultimate_bot
