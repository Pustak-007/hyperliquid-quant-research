# Deploying the recorder on AWS (about 15 minutes)

Cost: one small instance (t4g.small or t3.small, ~$12-17/mo, covered by your credits) + a few GB/mo on S3.
Region: any; ap-northeast-1 (Tokyo) is reportedly nearest Hyperliquid, but this recorder is not latency-sensitive.

## 1. In the AWS console
1. **S3**: create a private bucket (e.g. `yourname-hl-data`), "Block all public access" ON.
2. **IAM**: create a policy from `deploy/iam_policy.json` (replace `YOUR-BUCKET-NAME`), attach it to a new
   **role for EC2**. This lets the instance write to S3 with NO access keys stored on the box.
3. **EC2**: launch Ubuntu 22.04/24.04, `t4g.small` (or `t3.small` if x86), 20-30 GB gp3 disk, attach the IAM role,
   security group allowing SSH (port 22) from **your IP only**. Create/download a key pair.

## 2. Copy the project up (from your Mac, in the project's parent folder)
```
rsync -av --exclude data --exclude .venv --exclude __pycache__ -e "ssh -i ~/path/key.pem" \
  stat-arb-claude ubuntu@<INSTANCE_PUBLIC_IP>:~/
```

## 3. On the instance
```
ssh -i ~/path/key.pem ubuntu@<INSTANCE_PUBLIC_IP>
cd ~/stat-arb-claude && ./deploy/setup_ec2.sh
```
Then add cron (`crontab -e`), replacing the bucket name:
```
0 * * * *  BUCKET=yourname-hl-data /home/ubuntu/stat-arb-claude/deploy/sync_to_s3.sh >> /home/ubuntu/sync.log 2>&1
30 3 * * * cd /home/ubuntu/stat-arb-claude && .venv/bin/python scripts/pull_history.py >> /home/ubuntu/pull.log 2>&1
```

## 4. Verify (do this after the first hour, and again after a day)
- `systemctl status hl-recorder` shows active; `tail ~/recorder.log` shows "flushed l2=... trades=..." lines.
- `aws s3 ls s3://yourname-hl-data/l2/ --recursive | tail` shows new files.
- Check the real snapshot rate per coin (my short test saw fewer than 1/s) and the disk growth per day.
