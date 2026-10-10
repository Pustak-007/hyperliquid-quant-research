#!/usr/bin/env bash
# One-shot AWS setup for the L2 recorder. Run on YOUR Mac, using YOUR AWS credentials (aws configure).
# Creates: private S3 bucket, EC2 role (S3 access only to that bucket), SSH-from-your-IP-only security group,
# key pair, one t3.small Ubuntu instance; then copies the project up and starts the recorder.
set -euo pipefail

REGION="${REGION:-ap-northeast-1}"
export AWS_DEFAULT_REGION="$REGION"
ACCT="$(aws sts get-caller-identity --query Account --output text)"
BUCKET="${BUCKET:-hl-data-$ACCT}"
ROLE=hl-recorder-role; PROFILE=hl-recorder-profile; SG_NAME=hl-recorder-sg; KEY=hl-key; NAME=hl-recorder
KEYFILE="$HOME/.ssh/$KEY.pem"
PROJECT_DIR="$(cd "$(dirname "$0")/.." && pwd)"
MYIP="$(curl -fsS https://checkip.amazonaws.com | tr -d '[:space:]')"

cat <<PLAN
About to create in account $ACCT, region $REGION:
  - S3 bucket (private):          $BUCKET
  - IAM role + instance profile:  $ROLE (can only read/write that bucket)
  - Security group:               $SG_NAME (SSH port 22 from $MYIP only)
  - Key pair:                     $KEY  -> saved to $KEYFILE
  - EC2 instance:                 t3.small, Ubuntu 24.04, 20GB   (~\$17/mo, covered by credits if you have them)
Then: copy $PROJECT_DIR to the instance, start the recorder, install hourly S3 sync.
PLAN
read -r -p "Proceed? [y/N] " ok
[[ "$ok" == "y" ]] || { echo "aborted"; exit 1; }

echo "== S3 bucket"
if ! aws s3api head-bucket --bucket "$BUCKET" 2>/dev/null; then
  if [[ "$REGION" == "us-east-1" ]]; then aws s3api create-bucket --bucket "$BUCKET" >/dev/null
  else aws s3api create-bucket --bucket "$BUCKET" --create-bucket-configuration LocationConstraint="$REGION" >/dev/null; fi
fi
aws s3api put-public-access-block --bucket "$BUCKET" \
  --public-access-block-configuration BlockPublicAcls=true,IgnorePublicAcls=true,BlockPublicPolicy=true,RestrictPublicBuckets=true

echo "== IAM role"
aws iam get-role --role-name "$ROLE" >/dev/null 2>&1 || aws iam create-role --role-name "$ROLE" \
  --assume-role-policy-document '{"Version":"2012-10-17","Statement":[{"Effect":"Allow","Principal":{"Service":"ec2.amazonaws.com"},"Action":"sts:AssumeRole"}]}' >/dev/null
aws iam put-role-policy --role-name "$ROLE" --policy-name s3-bucket-only --policy-document \
  "$(sed "s/YOUR-BUCKET-NAME/$BUCKET/g" "$PROJECT_DIR/deploy/iam_policy.json")"
aws iam get-instance-profile --instance-profile-name "$PROFILE" >/dev/null 2>&1 || {
  aws iam create-instance-profile --instance-profile-name "$PROFILE" >/dev/null
  aws iam add-role-to-instance-profile --instance-profile-name "$PROFILE" --role-name "$ROLE"
  echo "waiting for IAM to propagate..."; sleep 15; }

echo "== Security group"
VPC="$(aws ec2 describe-vpcs --filters Name=isDefault,Values=true --query 'Vpcs[0].VpcId' --output text)"
SG="$(aws ec2 describe-security-groups --filters Name=group-name,Values=$SG_NAME Name=vpc-id,Values=$VPC --query 'SecurityGroups[0].GroupId' --output text)"
if [[ "$SG" == "None" ]]; then
  SG="$(aws ec2 create-security-group --group-name "$SG_NAME" --description "SSH from owner IP" --vpc-id "$VPC" --query GroupId --output text)"
fi
aws ec2 authorize-security-group-ingress --group-id "$SG" --protocol tcp --port 22 --cidr "$MYIP/32" 2>/dev/null || true

echo "== Key pair"
mkdir -p "$HOME/.ssh"
if [[ ! -f "$KEYFILE" ]]; then
  aws ec2 describe-key-pairs --key-names "$KEY" >/dev/null 2>&1 && { echo "key pair $KEY exists in AWS but $KEYFILE is missing; delete it in the console or set another name"; exit 1; }
  aws ec2 create-key-pair --key-name "$KEY" --query KeyMaterial --output text > "$KEYFILE"
  chmod 400 "$KEYFILE"
fi

echo "== Launch instance"
AMI="$(aws ssm get-parameter --name /aws/service/canonical/ubuntu/server/24.04/stable/current/amd64/hvm/ebs-gp3/ami-id --query Parameter.Value --output text)"
IID="$(aws ec2 run-instances --image-id "$AMI" --instance-type t3.small --key-name "$KEY" \
  --security-group-ids "$SG" --iam-instance-profile Name="$PROFILE" \
  --block-device-mappings 'DeviceName=/dev/sda1,Ebs={VolumeSize=20,VolumeType=gp3}' \
  --metadata-options HttpTokens=required \
  --tag-specifications "ResourceType=instance,Tags=[{Key=Name,Value=$NAME}]" \
  --query 'Instances[0].InstanceId' --output text)"
aws ec2 wait instance-running --instance-ids "$IID"
IP="$(aws ec2 describe-instances --instance-ids "$IID" --query 'Reservations[0].Instances[0].PublicIpAddress' --output text)"
echo "instance $IID at $IP"

SSH=(ssh -i "$KEYFILE" -o StrictHostKeyChecking=accept-new -o ConnectTimeout=5 "ubuntu@$IP")
echo "== Waiting for SSH"
for _ in $(seq 1 30); do "${SSH[@]}" true 2>/dev/null && break || sleep 5; done

echo "== Copying project + starting recorder"
rsync -a --exclude data --exclude .venv --exclude __pycache__ -e "ssh -i $KEYFILE -o StrictHostKeyChecking=accept-new" "$PROJECT_DIR" "ubuntu@$IP:~/"
"${SSH[@]}" "cd ~/stat-arb-claude && ./deploy/setup_ec2.sh"
"${SSH[@]}" "(crontab -l 2>/dev/null | grep -v hl-recorder-cron; \
  echo '0 * * * * BUCKET=$BUCKET /home/ubuntu/stat-arb-claude/deploy/sync_to_s3.sh >> /home/ubuntu/sync.log 2>&1 # hl-recorder-cron'; \
  echo '30 3 * * * cd /home/ubuntu/stat-arb-claude && .venv/bin/python scripts/pull_history.py >> /home/ubuntu/pull.log 2>&1 # hl-recorder-cron') | crontab -"

cat <<DONE

Done. Instance $IID ($IP), bucket s3://$BUCKET
  check:  ssh -i $KEYFILE ubuntu@$IP 'systemctl status hl-recorder --no-pager; tail -5 ~/recorder.log'
  stop:   aws ec2 stop-instances --instance-ids $IID      (pauses cost; recorder only collects while running)
If your home IP changes, re-run this script or edit the security group's SSH rule.
Set a billing alert in the console (Billing -> Budgets) so cost can't surprise you.
DONE
