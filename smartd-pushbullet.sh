#!/usr/bin/env bash
# Push a smartd alert to Pushbullet. Invoked by smartd via -M exec.
set -euo pipefail

TOKEN_FILE="${PUSHBULLET_TOKEN_FILE:-/etc/pushbullet.token}"
API_URL="https://api.pushbullet.com/v2/pushes"

if [[ ! -r "$TOKEN_FILE" ]]; then
  echo "smartd-pushbullet: token file $TOKEN_FILE is not readable" >&2
  exit 1
fi

token="$(<"$TOKEN_FILE")"
token="${token//[[:space:]]/}"
if [[ -z "$token" ]]; then
  echo "smartd-pushbullet: token file $TOKEN_FILE is empty" >&2
  exit 1
fi

if [[ "${1:-}" == "--test" ]]; then
  device="media-nas"
  subject="SMART test notification"
  body="Pushbullet alerts from smartd are working."
else
  device="${SMARTD_DEVICE:-unknown-device}"
  subject="${SMARTD_SUBJECT:-SMART alert}"
  body="${SMARTD_FULLMESSAGE:-${SMARTD_MESSAGE:-A SMART problem was detected on $device.}}"
fi
title="SMART $device: $subject"

payload="$(
  PB_TITLE="$title" PB_BODY="$body" python3 -c \
    'import json, os; print(json.dumps({"type": "note", "title": os.environ["PB_TITLE"][:200], "body": os.environ["PB_BODY"]}))'
)"

curl --silent --show-error --fail \
  --header "Access-Token: $token" \
  --header "Content-Type: application/json" \
  --data-binary "$payload" \
  "$API_URL" >/dev/null
