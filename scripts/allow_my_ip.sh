#!/usr/bin/env bash
# USER-RUN (this changes the SSH firewall rule, i.e. an access setting - agents must not run it).
# Why: the security group allows SSH from exactly one address. A VPN's exit address changes between sessions, so after
# a reconnect SSH stops working. This sets the allow-list to the address you are exiting from RIGHT NOW (and removes
# stale SSH entries). Needs a valid `aws login`. Re-run it whenever SSH to the server stops working.
#   ./scripts/allow_my_ip.sh          replace the allow-list with the current address
#   ./scripts/allow_my_ip.sh --keep   add the current address but keep existing entries
set -euo pipefail
cd "$(dirname "$0")/.."
[[ -f .env.local ]] && { set -a; source .env.local; set +a; }
export AWS_DEFAULT_REGION="${HL_REGION:-ap-northeast-1}"
IP="$(curl -fsS --max-time 10 https://checkip.amazonaws.com | tr -d '[:space:]')"
SG="$(aws ec2 describe-security-groups --group-names hl-recorder-sg --query 'SecurityGroups[0].GroupId' --output text)"
OLD="$(aws ec2 describe-security-groups --group-ids "$SG" --query 'SecurityGroups[0].IpPermissions[?FromPort==`22`].IpRanges[].CidrIp' --output text)"
echo "current exit address: $IP"
echo "currently allowed for SSH: ${OLD:-<none>}"
if ! grep -qw "$IP/32" <<<"$OLD"; then
  aws ec2 authorize-security-group-ingress --group-id "$SG" --protocol tcp --port 22 --cidr "$IP/32" >/dev/null
  echo "added $IP/32"
fi
if [[ "${1:-}" != "--keep" ]]; then
  for c in $OLD; do
    [[ "$c" == "$IP/32" ]] && continue
    aws ec2 revoke-security-group-ingress --group-id "$SG" --protocol tcp --port 22 --cidr "$c" >/dev/null && echo "removed stale $c"
  done
fi
echo "done. SSH is now allowed from $IP only (unless --keep). Test: ./scripts/check_server.sh"
