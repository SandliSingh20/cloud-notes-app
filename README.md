# ☁️ CloudNotes — Cloud Services & Web App Deployment (Module 03)

A small Flask web application deployed on **AWS** to demonstrate the full cloud deployment pipeline:

**Application Code → Cloud Compute (EC2) → Database/Storage (RDS PostgreSQL) → Networking (VPC, Security Groups, Nginx) → Live Web Application**

🌐 **Live website:** `http://SandliSingh20-EC2-PUBLIC-IP`  *(replace before submitting)*
📝 **LinkedIn post:** `YOUR-LINKEDIN-POST-URL`  *(replace before submitting)*

---

## Features
- Add, list and delete notes (web UI + `/api/notes` JSON endpoint)
- `/health` endpoint for monitoring and health checks
- Configuration through **environment variables** (no secrets in code)
- Structured **application logging** to stdout (captured by journald / CloudWatch)
- App-level **resource quota** (`MAX_NOTES`) and input length limit

## Architecture

```
User ──HTTP/80──▶ Security Group ──▶ EC2 (Ubuntu)
                                      ├─ Nginx (reverse proxy :80)
                                      └─ Gunicorn → Flask app (:8000)
                                                    │  DATABASE_URL (env)
                                                    ▼
                                      RDS PostgreSQL (private, port 5432,
                                      only reachable from the EC2 security group)
Logs/metrics ──▶ CloudWatch      Secrets ──▶ AWS Secrets Manager / env file
Permissions  ──▶ IAM role attached to EC2 (least privilege)
```

## Cloud services used (mapped to the module objectives)

| Objective | Service | How it is used |
|---|---|---|
| Compute | Amazon EC2 (t2/t3.micro, free tier) | Runs Nginx + Gunicorn + Flask |
| Object storage | Amazon S3 | Bucket for database backups / static assets |
| Managed database | Amazon RDS (PostgreSQL) | Stores notes via `DATABASE_URL` |
| Virtual networking | VPC, subnets, Security Groups | Port 80/22 open to EC2; 5432 only from EC2 SG |
| IAM | IAM role + policy (`deploy/iam-policy.json`) | EC2 can read one secret and write logs only |
| Monitoring | CloudWatch (metrics, logs, alarm) | CPU alarm + app logs |

## Run locally

```bash
git clone https://github.com/YOUR-USERNAME/cloud-notes-app.git
cd cloud-notes-app
python3 -m venv venv && source venv/bin/activate
pip install -r requirements.txt
python app.py            # http://localhost:5000 (uses SQLite)
pytest                   # run tests
```

## Deployment guide (AWS, step by step)

### 1. Network & security groups
1. Use the default VPC (or create one) in your region.
2. Create **`web-sg`**: inbound HTTP 80 from `0.0.0.0/0`, SSH 22 from **My IP only**.
3. Create **`db-sg`**: inbound PostgreSQL 5432 **only from `web-sg`**.

### 2. Managed database (RDS)
1. RDS → Create database → PostgreSQL → **Free tier** template, `db.t3.micro`.
2. DB name `cloudnotes`, set master username/password, attach `db-sg`, **Public access: No**.
3. Copy the endpoint, e.g. `cloudnotes.xxxx.ap-south-1.rds.amazonaws.com`.

### 3. IAM role
1. IAM → Roles → Create role for EC2 → attach custom policy from `deploy/iam-policy.json`
   (replace `REGION` and `ACCOUNT_ID`) plus `CloudWatchAgentServerPolicy`.

### 4. Compute (EC2)
1. Launch Ubuntu 22.04 `t2.micro`, key pair, security group `web-sg`, IAM role from step 3.
2. SSH in: `ssh -i key.pem ubuntu@EC2_PUBLIC_IP`

### 5. Install and deploy the app
```bash
sudo apt update && sudo apt install -y python3-venv python3-pip nginx git
git clone https://github.com/YOUR-USERNAME/cloud-notes-app.git
cd cloud-notes-app
python3 -m venv venv && source venv/bin/activate
pip install -r requirements.txt
```

### 6. Environment variables & secrets
```bash
sudo nano /etc/cloudnotes.env      # never commit this file
```
```
SECRET_KEY=<long-random-string>        # python3 -c "import secrets;print(secrets.token_hex(32))"
APP_ENV=production
DATABASE_URL=postgresql://USER:PASSWORD@RDS-ENDPOINT:5432/cloudnotes
LOG_LEVEL=INFO
MAX_NOTES=200
```
```bash
sudo chmod 600 /etc/cloudnotes.env && sudo chown root:root /etc/cloudnotes.env
```
*(Stronger option: store the values in AWS Secrets Manager under `cloudnotes/*` and fetch them with the IAM role.)*

### 7. Run as a service
```bash
sudo cp deploy/cloudnotes.service /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl enable --now cloudnotes
sudo systemctl status cloudnotes
```

### 8. Nginx reverse proxy
```bash
sudo cp deploy/nginx.conf /etc/nginx/sites-available/cloudnotes
sudo ln -s /etc/nginx/sites-available/cloudnotes /etc/nginx/sites-enabled/
sudo rm /etc/nginx/sites-enabled/default
sudo nginx -t && sudo systemctl restart nginx
```

### 9. Test
```bash
curl http://localhost/health                 # {"env":"production","status":"ok"}
```
Open `http://EC2_PUBLIC_IP` in a browser — the live web app should load.

### 10. Logging & monitoring
- App logs: `sudo journalctl -u cloudnotes -f`
- Install the CloudWatch agent to ship `/var/log/nginx/*` and journald logs to a CloudWatch Log Group.
- Create a CloudWatch **alarm**: EC2 `CPUUtilization > 70%` for 5 minutes → SNS email.

### 11. Quotas & cost safety
- Application quota: `MAX_NOTES` and `MAX_NOTE_LENGTH` env variables.
- Cloud: set an **AWS Budget** (e.g. $1 alert) and check Service Quotas for EC2/RDS limits.
- Delete EC2, RDS and unused Elastic IPs after evaluation to avoid charges.

## Docker (optional)
```bash
docker build -t cloudnotes .
docker run -p 8000:8000 --env-file .env cloudnotes
```

## Security practices followed
- No secrets in Git (`.env` ignored, `.env.example` provided)
- DB not publicly accessible; only the app's security group can reach port 5432
- SSH restricted to my IP; least-privilege IAM role
- Secret file permissions `600`

## Screenshots
Add screenshots here: `docs/live-app.png`, `docs/ec2.png`, `docs/rds.png`, `docs/security-groups.png`, `docs/cloudwatch.png`.

## Author
**Pranav Vashistha** — Cloud Computing Internship, Module 03
