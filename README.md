# 🤖 MLOps Sentiment Analyzer — End-to-End AI DevOps Pipeline

> **Write-up:** [how this project is built, decision by decision](https://ajayautade.com/projects/mlops-sentiment-analyzer) · **Related:** [Shrinking a PyTorch Docker image with a multi-stage build](https://ajayautade.com/blog/shrink-ml-docker-image-multi-stage-build)


> Production-grade MLOps pipeline deploying a HuggingFace AI model on **AWS EKS** with **ArgoCD GitOps**, **Terraform IaC**, **Docker**, **GitHub Actions CI/CD**, and **Prometheus/Grafana monitoring**.

![Architecture](https://img.shields.io/badge/Architecture-MLOps-blue)
![Terraform](https://img.shields.io/badge/IaC-Terraform-7b42bc)
![Kubernetes](https://img.shields.io/badge/Orchestration-Kubernetes-326ce5)
![ArgoCD](https://img.shields.io/badge/CD-ArgoCD-ef7b4d)
![Docker](https://img.shields.io/badge/Container-Docker-2496ed)
![Python](https://img.shields.io/badge/Python-3.12-3776ab)
![FastAPI](https://img.shields.io/badge/API-FastAPI-009688)
![HuggingFace](https://img.shields.io/badge/AI-HuggingFace-FFD21E)

---

## 📖 Table of Contents

- [What This Project Does](#-what-this-project-does)
- [Architecture Overview](#-architecture-overview)
- [Detailed Project Workflow](#-detailed-project-workflow)
- [Tech Stack](#-tech-stack)
- [Project Structure](#-project-structure)
- [Getting Started](#-getting-started)
- [API Endpoints](#-api-endpoints)
- [CI/CD Pipeline Details](#-cicd-pipeline-details)
- [Kubernetes Deployment Details](#-kubernetes-deployment-details)
- [Monitoring & Observability](#-monitoring--observability)
- [Terraform Infrastructure Details](#-terraform-infrastructure-details)
- [GitHub Actions Setup](#-github-actions-setup)
- [Cleanup](#-cleanup)

---

## 🌟 What This Project Does

This project demonstrates a **complete AI DevOps (MLOps) pipeline** by deploying a real AI model to production using industry-standard DevOps tools. It showcases how to take an AI model from code to production with:

- **AI Model Serving** — A pre-trained HuggingFace DistilBERT sentiment analysis model served via a FastAPI REST API
- **Containerization** — Multi-stage Docker build optimized for ML workloads (~800MB vs 3GB naive build)
- **Infrastructure as Code** — All AWS resources (VPC, EKS, ECR, ALB controller, S3, IAM) provisioned through Terraform with remote, locked state
- **GitOps Continuous Delivery** — ArgoCD watches the GitHub repo and auto-deploys any changes to the K8s cluster
- **Progressive Delivery** — Argo Rollouts ships each release as a canary and rolls back automatically if Prometheus analysis fails
- **CI Pipeline** — GitHub Actions runs tests, linting, security scanning, builds, and pushes images on every commit — authenticated to AWS via OIDC, no stored keys
- **Interactive Web GUI** — A beautifully designed, glassmorphism-styled frontend built with Tailwind CSS and Vanilla JS to interact with the AI instantaneously from your browser window!
- **Auto-Scaling** — Horizontal Pod Autoscaler scales AI pods 2→10 based on real-time CPU usage
- **Monitoring & Alerting** — Prometheus scrapes custom AI metrics, alerts on errors, latency and confidence drift, and a Git-provisioned Grafana dashboard visualizes them
- **Troubleshooting Guide** — Comprehensive documentation of real-world deployment issues mapping solutions for EKS constraints, disk limits, and Docker builds: [TROUBLESHOOTING.md](TROUBLESHOOTING.md)

### Why This Project Stands Out

| Traditional DevOps Project | This AI DevOps Project |
|---------------------------|----------------------|
| Deploys a static web app | Deploys a real AI model with inference logic |
| Basic health checks | AI-specific probes (model loaded? inference working?) |
| Fixed resource allocation | HPA tuned for ML workload patterns |
| Standard Docker builds | Multi-stage builds optimized for ML libraries (PyTorch, Transformers) |
| Simple CI/CD | CI includes model tests + Trivy security scanning |
| Basic uptime monitoring | ML model performance dashboards (latency p95, confidence distribution) |

---

## 🏗️ Architecture Overview

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                          DEVELOPER WORKFLOW                                  │
│                                                                              │
│   Developer ──push──► GitHub Repo (Single Source of Truth)                   │
│                          │                                                   │
│                          ├── app/         (AI Model Application)              │
│                          ├── k8s/         (Kubernetes Manifests)              │
│                          ├── terraform/   (Infrastructure as Code)            │
│                          ├── argocd/      (GitOps Application)               │
│                          └── .github/     (CI Pipeline)                      │
└─────────────────────────────────────────────────────────────────────────────┘
                                    │
                          ┌────────▼────────┐
                          │  GitHub Actions  │
                          │   CI Pipeline    │
                          └────────┬────────┘
                                   │
              ┌────────────────────┼────────────────────┐
              ▼                    ▼                     ▼
        ┌──────────┐      ┌──────────────┐      ┌──────────────┐
        │  pytest   │      │ Trivy Scan   │      │  flake8 +    │
        │  Tests    │      │ (Security)   │      │  Black Lint  │
        └────┬─────┘      └──────┬───────┘      └──────┬───────┘
             │                   │                      │
             └───────────────────┼──────────────────────┘
                                 ▼
                    ┌────────────────────────┐
                    │  Docker Build & Push   │
                    │  ► AWS ECR (immutable) │
                    └──────────┬─────────────┘
                               │
                               ▼
                    ┌────────────────────────┐
                    │  Update image tag in   │
                    │  k8s/kustomization.yaml│
                    │  (Git Commit)          │
                    └──────────┬─────────────┘
                               │
                               ▼
┌─────────────────────────────────────────────────────────────────────────────┐
│                          AWS CLOUD (Terraform Managed)                       │
│                                                                              │
│  ┌──────────────────────────── VPC ────────────────────────────┐             │
│  │                                                              │             │
│  │  ┌──────────────── EKS Cluster (Kubernetes) ──────────────┐ │             │
│  │  │                                                          │ │             │
│  │  │   ┌─────────────────────────────────────────────────┐   │ │             │
│  │  │   │  ArgoCD (GitOps Controller)                      │   │ │             │
│  │  │   │  ► Watches GitHub repo for changes               │   │ │             │
│  │  │   │  ► Auto-syncs K8s manifests to cluster           │   │ │             │
│  │  │   └─────────────────────────────────────────────────┘   │ │             │
│  │  │                          │                                │ │             │
│  │  │                  detects change                           │ │             │
│  │  │                          ▼                                │ │             │
│  │  │   ┌─────────────────────────────────────────────────┐   │ │             │
│  │  │   │  AI Model Rollout (canary, 2-10 pods via HPA)   │   │ │             │
│  │  │   │  ► FastAPI + HuggingFace DistilBERT             │   │ │             │
│  │  │   │  ► POST /predict → Sentiment Analysis           │   │ │             │
│  │  │   │  ► GET /metrics → Prometheus Metrics            │   │ │             │
│  │  │   └─────────────────────┬───────────────────────────┘   │ │             │
│  │  │                         │                                 │ │             │
│  │  │                   scrapes /metrics                        │ │             │
│  │  │                         ▼                                 │ │             │
│  │  │   ┌─────────────────────────────────────────────────┐   │ │             │
│  │  │   │  Prometheus + Grafana (Monitoring Stack)         │   │ │             │
│  │  │   │  ► Prediction latency (p50, p95, p99)           │   │ │             │
│  │  │   │  ► Confidence score distribution                 │   │ │             │
│  │  │   │  ► Request throughput & error rates              │   │ │             │
│  │  │   │  ► Pod CPU/Memory & HPA replica count            │   │ │             │
│  │  │   └─────────────────────────────────────────────────┘   │ │             │
│  │  │                                                          │ │             │
│  │  └──────────────────────────────────────────────────────────┘ │             │
│  │                                                              │             │
│  │  ┌────────────┐     ┌────────────┐                           │             │
│  │  │ S3 Bucket  │     │ ECR Repo   │                           │             │
│  │  │ (Model     │     │ (Docker    │                           │             │
│  │  │ Artifacts) │     │ Images)    │                           │             │
│  │  └────────────┘     └────────────┘                           │             │
│  └──────────────────────────────────────────────────────────────┘             │
│                                                                              │
└─────────────────────────────────────────────────────────────────────────────┘
```

---

## 🔄 Detailed Project Workflow

This section explains **exactly how the entire pipeline works**, step by step, from a developer making a code change to the AI model being deployed in production.

### Step 1: Developer Pushes Code to GitHub

```
Developer → git push → GitHub (main branch)
```

The developer makes a change — it could be:
- Updating the AI model version
- Fixing a bug in the FastAPI app
- Changing a Kubernetes configuration
- Updating resource limits

**GitHub is the single source of truth.** Every configuration, manifest, and application code lives in this one repository.

### Step 2: GitHub Actions CI Pipeline Triggers

When code is pushed to `main`, GitHub Actions runs three checks in parallel, then builds and deploys:

```
Push to main
    │
    ├── 🔍 LINT ────────── black --check + flake8
    ├── 🧪 TEST ────────── unit tests (fake model, seconds)
    │                      + integration tests (real pinned model, cached)
    ├── 🔒 SCAN ────────── Trivy: CRITICAL vulnerabilities + leaked secrets
    │
    ▼ (all three pass)
    🐳 BUILD & PUSH
    │   ├── Authenticate to AWS via GitHub OIDC (no stored keys)
    │   ├── Buildx build with layer cache
    │   ├── Trivy scan of the built image
    │   └── Push <account>.dkr.ecr.ap-south-1.amazonaws.com/mlops-sentiment-api:<commit-sha>
    │
    ▼
    🔄 UPDATE K8s MANIFESTS
        ├── kustomize edit set image (k8s/kustomization.yaml)
        ├── Git commit: "ci: deploy image abc1234"
        └── Git push (THIS triggers ArgoCD!)
```

### Step 3: ArgoCD Detects the Git Change

ArgoCD is running inside the EKS cluster and is configured to watch this GitHub repository:

```yaml
# argocd/application.yaml
source:
  repoURL: https://github.com/ajayautade/mlops-sentiment-analyzer.git
  targetRevision: main
  path: k8s  # Watches this directory for changes
```

ArgoCD continuously polls the repo (every ~3 minutes by default) and renders `k8s/` with Kustomize. When it sees the new image tag in `kustomization.yaml`:

1. **Detect Drift** — ArgoCD compares Git state vs. cluster state
2. **Auto-Sync** — Since `automated.selfHeal: true`, ArgoCD automatically applies the changes
3. **Prune** — Removes any resources deleted from Git (`prune: true`)

### Step 4: Canary Release with Automated Analysis

The app runs as an **Argo Rollout**, so a new version is never shipped to all pods at once:

```
Current State: 2 pods running v1 (stable)
                    │
                    ▼
Step 1: setWeight 25% → 1 canary pod with v2 starts
        (startup probe waits for the model to load; ALB readiness gate
         waits until the ALB sees the pod as healthy)
        [v1] [v1] [v2-canary]
                    │  pause 2 min
                    ▼
Step 2: Analysis — Prometheus queries for the CANARY pods only:
        error rate < 5%?   model_ready == 1?   (3 checks, 30s apart)
        ├── ❌ fails → rollout aborted, canary removed, v1 keeps serving
        └── ✅ passes
                    ▼
Step 3: setWeight 50% → pause 2 min → analysis again
                    │
                    ▼
Step 4: Promote: all pods run v2, old ReplicaSet scaled down
        [v2] [v2] ✅ Zero downtime, automatic rollback on failure
```

### Step 5: AI Model Serves Predictions

The FastAPI application is now running on EKS with the new version:

```bash
# User sends a prediction request
curl -X POST http://<ALB_HOSTNAME>/predict \
  -H "Content-Type: application/json" \
  -d '{"text": "I am so grateful and happy with my name Ajay"}'

# Response
{
  "text": "I am so grateful and happy with my name Ajay",
  "sentiment": "POSITIVE",
  "confidence": 0.9998,
  "model_name": "distilbert/distilbert-base-uncased-finetuned-sst-2-english",
  "model_version": "1.0.0",
  "latency_ms": 12.45,
  "timestamp": "2026-03-23T14:00:00.000Z"
}
```

### Step 6: HPA Auto-Scales Based on Load

When traffic increases, the Horizontal Pod Autoscaler kicks in:

```
Low Traffic:   [pod1] [pod2]                         (2 replicas - min)
                        │
                   CPU > 70%
                        ▼
Medium Traffic: [pod1] [pod2] [pod3] [pod4]          (4 replicas)
                        │
                   CPU still > 70%
                        ▼
High Traffic:  [pod1] [pod2] [pod3] ... [pod10]      (10 replicas - max)
                        │
                   CPU drops < 70%
                   (wait 5 min stabilization)
                        ▼
Scale Down:    [pod1] [pod2] [pod3]                  (gradual, 1 pod/2min)
```

### Step 7: Prometheus Scrapes AI Metrics

Every 15 seconds, Prometheus scrapes the `/metrics` endpoint of each pod:

```
Metrics collected:
├── prediction_requests_total      — How many predictions served?
├── prediction_latency_seconds     — How fast is inference? (p50, p95, p99)
├── prediction_confidence_score    — How confident is the model?
├── prediction_errors_total        — Any inference failures?
├── model_ready                    — Is the model loaded? (1 or 0)
├── model_load_time_seconds        — How long did model loading take?
├── request_text_length_chars      — Distribution of input text lengths
└── batch_request_size             — Batch sizes being processed
```

### Step 8: Grafana Visualizes Everything

Grafana dashboards show real-time visualizations:

```
┌─────────────────────────────────────────────────────────┐
│                 AI Model Dashboard                       │
│                                                         │
│  ┌─────────────┐  ┌─────────────┐  ┌────────────────┐  │
│  │ Predictions  │  │ Avg Latency │  │ Model Status   │  │
│  │  1,245/min  │  │   12.3ms    │  │  ✅ HEALTHY    │  │
│  └─────────────┘  └─────────────┘  └────────────────┘  │
│                                                         │
│  ┌──────────────────────────────────────────────────┐   │
│  │  Inference Latency Over Time                      │   │
│  │  p50: ████████░░░░░ 10ms                         │   │
│  │  p95: ████████████░ 25ms                         │   │
│  │  p99: █████████████ 45ms                         │   │
│  └──────────────────────────────────────────────────┘   │
│                                                         │
│  ┌──────────────────────────────────────────────────┐   │
│  │  HPA Replica Count                                │   │
│  │  ▁▁▁▃▅▇█████▇▅▃▁▁ (scaled 2→8→3 during spike)  │   │
│  └──────────────────────────────────────────────────┘   │
│                                                         │
│  ┌─────────────┐  ┌──────────────────────────────┐     │
│  │ Sentiment   │  │  Confidence Distribution      │     │
│  │ POSITIVE 67%│  │  >95%: ████████████░ 89%     │     │
│  │ NEGATIVE 33%│  │  >90%: █████████████ 96%     │     │
│  └─────────────┘  └──────────────────────────────┘     │
└─────────────────────────────────────────────────────────┘
```

---

### Complete End-to-End Timeline

```
T+0s    Developer runs: git push origin main
T+5s    GitHub Actions workflow starts
T+60s   Lint, unit + integration tests, Trivy scan pass (in parallel)
T+240s  Image built (layer cache), scanned and pushed to ECR
T+260s  kustomization.yaml updated with the new image tag, committed to Git
T+440s  ArgoCD detects the change (polls every 3 min) and syncs
T+470s  Canary pod starts, model loads, passes readiness
T+590s  First analysis passes → 50% of pods on the new version
T+740s  Second analysis passes → promoted to 100%
T+770s  ✅ DEPLOYMENT COMPLETE — zero downtime, auto-rollback armed
```

**Total time from code push to fully promoted: ~13 minutes** (most of it deliberate canary bake time)

---

## 🛠️ Tech Stack

| Category | Technology | Version | Purpose |
|----------|-----------|---------|---------|
| **AI/ML** | HuggingFace Transformers | 4.49.0 | Pre-trained sentiment model, pinned to an exact HF commit |
| **ML Backend** | PyTorch (CPU build) | 2.6.0 | Inference engine |
| **API Framework** | FastAPI | 0.115.8 | REST API; inference runs in a threadpool |
| **ASGI Server** | Uvicorn | 0.34.0 | Production Python server |
| **Validation** | Pydantic V2 | 2.10.6 | Request/response schema validation |
| **Container** | Docker | Multi-stage | Non-root, read-only-rootfs compatible, model baked in |
| **IaC** | Terraform | >= 1.10 | AWS infrastructure, S3 remote state with lockfile locking |
| **Cloud** | AWS | EKS, ECR, ALB, S3, VPC, IAM | Managed Kubernetes, registry, load balancing |
| **K8s Version** | Kubernetes | 1.35 | Container orchestration |
| **GitOps CD** | ArgoCD + Kustomize | chart 7.7.12 | Declarative continuous delivery |
| **Progressive Delivery** | Argo Rollouts | v1.10 (chart 2.43.12) | Canary releases with automated Prometheus analysis |
| **Ingress** | AWS Load Balancer Controller | v2.17.1 | Internet-facing ALB → pod IPs |
| **CI** | GitHub Actions + OIDC | — | Test, scan, build and deploy without stored AWS keys |
| **Monitoring** | Prometheus + Alertmanager | kube-prometheus-stack 68.4.0 | Metrics, recording rules and alerts |
| **Dashboards** | Grafana | kube-prometheus-stack 68.4.0 | Dashboard provisioned from Git |
| **Security** | Trivy | action v0.36.0 | Vulnerability + secret scanning |
| **Testing** | pytest | 8.3.5 | Fast unit tests (fake model) + integration tests (real model) |

---

## 📁 Project Structure

```
mlops-sentiment-analyzer/
│
├── app/                              # ── AI Model Application ──
│   ├── main.py                       # create_app() factory + endpoints:
│   │                                 #   POST /predict, /predict/batch → inference (API-key + rate-limit guarded)
│   │                                 #   GET  /health  → readiness (200 only once the model is loaded)
│   │                                 #   GET  /livez   → liveness (process responsive)
│   │                                 #   GET  /model/info, /metrics, /api/info, /docs, /  (Web GUI)
│   ├── config.py                     # All settings from env vars (model name + pinned revision, limits, keys)
│   ├── model.py                      # SentimentModel: load, batched inference, metrics, thread-safety
│   ├── security.py                   # Per-client rate limiter + optional X-API-Key auth
│   ├── schemas.py                    # Pydantic V2 request/response models
│   ├── metrics.py                    # Prometheus metrics (model + HTTP + rejections)
│   ├── static/index.html             # Web GUI
│   └── tests/
│       ├── conftest.py               # FakePipeline + fixtures
│       ├── test_unit.py              # Fast tests, no model download
│       ├── test_api.py               # Integration: API against the real model
│       └── test_model.py             # Integration: model loading + inference
│
├── k8s/                              # ── Everything ArgoCD deploys (Kustomize) ──
│   ├── kustomization.yaml            # Resource list, generated ConfigMap, image tag (set by CI)
│   ├── config.env                    # App config → hashed ConfigMap (edits auto-roll pods)
│   ├── rollout.yaml                  # Argo Rollout: canary strategy, hardened pod spec
│   ├── analysis-template.yaml        # Canary checks (error rate, model ready) via Prometheus
│   ├── service.yaml                  # ClusterIP service
│   ├── ingress.yaml                  # Internet-facing ALB (blocks /metrics)
│   ├── hpa.yaml                      # CPU-based autoscaling of the Rollout (2-10 pods)
│   ├── pdb.yaml                      # PodDisruptionBudget (minAvailable: 1)
│   ├── service-monitor.yaml          # Prometheus scrape config
│   ├── prometheus-rules.yaml         # Alerts + recording rules (incl. confidence drift)
│   ├── dashboards/                   # Grafana dashboard JSON (loaded by the Grafana sidecar)
│   ├── kustomizeconfig/              # Teaches kustomize about the Rollout CRD
│   └── namespace.yaml
│
├── terraform/                        # ── Infrastructure as Code ──
│   ├── bootstrap/                    # One-time: state bucket + GitHub OIDC provider
│   ├── vpc.tf / eks.tf / ecr.tf / s3.tf
│   ├── alb-controller.tf             # AWS Load Balancer Controller (IRSA, official IAM policy)
│   ├── argo-rollouts.tf              # Argo Rollouts controller
│   ├── argocd.tf / monitoring.tf     # ArgoCD, Prometheus/Grafana/Alertmanager
│   ├── github-oidc.tf                # CI role (ECR push only, main branch only)
│   ├── policies/                     # Vendored IAM policy for the LB controller
│   └── environments/{dev,prod}/      # terraform.tfvars + backend.hcl per environment
│
├── argocd/application.yaml           # ArgoCD Application (auto-sync, self-heal, prune)
├── .github/workflows/
│   ├── ci-pipeline.yml               # lint → test → scan → build/push → update k8s
│   └── validate-infra.yml            # kubeconform, terraform validate, actionlint
├── Dockerfile                        # Multi-stage build, CPU torch, model baked + verified offline
├── download_model.py                 # Downloads the pinned model revision at build time
├── requirements.txt                  # Runtime dependencies (pinned)
├── requirements-dev.txt              # + pytest, httpx, flake8, black (pinned)
└── pyproject.toml / .flake8          # Tool configuration shared by local runs and CI
```

---

## 🚀 Getting Started

### Prerequisites

- Python 3.12
- Docker
- AWS CLI (configured with credentials)
- Terraform >= 1.10
- kubectl (+ optional [`kubectl-argo-rollouts`](https://argoproj.github.io/argo-rollouts/installation/#kubectl-plugin-installation) plugin)

### 1. Clone the Repository

```bash
git clone https://github.com/ajayautade/mlops-sentiment-analyzer.git
cd mlops-sentiment-analyzer
```

### 2. Run the AI App Locally

```bash
python3.12 -m venv .venv
source .venv/bin/activate
pip install -r requirements-dev.txt

# Start the API server (the pinned model downloads on first run)
uvicorn app.main:app --host 0.0.0.0 --port 8080

# http://localhost:8080       → Web GUI
# http://localhost:8080/docs  → Swagger UI
```

All configuration is read from environment variables (see `app/config.py` and `k8s/config.env`), e.g.
`RATE_LIMIT_PER_MINUTE=60 API_KEYS=dev-key uvicorn app.main:app --port 8080`.

### 3. Test a Prediction

```bash
curl -X POST http://localhost:8080/predict \
  -H "Content-Type: application/json" \
  -d '{"text": "I am so grateful and happy with my name Ajay"}'
```

**Response:**
```json
{
  "text": "I am so grateful and happy with my name Ajay",
  "sentiment": "POSITIVE",
  "confidence": 0.9998,
  "model_name": "distilbert/distilbert-base-uncased-finetuned-sst-2-english",
  "model_version": "1.0.0",
  "latency_ms": 12.45,
  "timestamp": "2026-03-23T14:00:00.000000Z"
}
```

### 4. Run Tests & Linters

```bash
pytest -m "not integration"        # unit tests — seconds, no model download
pytest                             # everything, including the real model
pytest app/tests/test_unit.py::TestRateLimiter -v   # a single class/test
black --check app/ download_model.py && flake8 app/ download_model.py
```

### 5. Docker Build & Run

```bash
docker build -t mlops-sentiment-analyzer:latest .
# Same hardening as Kubernetes: read-only root filesystem, writable /tmp only
docker run --rm -p 8080:8080 --read-only --tmpfs /tmp mlops-sentiment-analyzer:latest
```

### 6. Deploy AWS Infrastructure

```bash
# a) One-time per AWS account: Terraform state bucket + GitHub OIDC provider
cd terraform/bootstrap
terraform init && terraform apply
#    (if the bucket name it prints differs from environments/*/backend.hcl, update those files)

# b) The environment (VPC, EKS, ECR, ALB controller, ArgoCD, Argo Rollouts, monitoring)
cd ..
terraform init -backend-config=environments/dev/backend.hcl
terraform plan  -var-file=environments/dev/terraform.tfvars
terraform apply -var-file=environments/dev/terraform.tfvars

# c) Connect kubectl and let CI push images (GitHub OIDC role → repo variable)
aws eks --region ap-south-1 update-kubeconfig --name mlops-sentiment-dev
gh variable set AWS_ROLE_ARN --body "$(terraform output -raw github_actions_role_arn)"
```

> Switching between environments: `terraform init -reconfigure -backend-config=environments/prod/backend.hcl`.
> Dev and prod have separate state files; prod reuses dev's ECR repository (`create_ecr_repository = false`).

### 7. Deploy via ArgoCD

```bash
# Register the app with ArgoCD (Terraform installs ArgoCD but not the Application)
kubectl apply -f argocd/application.yaml

# ArgoCD UI → http://localhost:8080 (user: admin)
kubectl -n argocd get secret argocd-initial-admin-secret -o jsonpath="{.data.password}" | base64 -d; echo
kubectl port-forward -n argocd svc/argocd-server 8080:80

# Public URL of the app (ALB, ready ~2 minutes after the first sync)
kubectl get ingress -n mlops sentiment-analyzer -o jsonpath='{.status.loadBalancer.ingress[0].hostname}'; echo
```

**Optional — require API keys:** the app accepts keys from an optional Secret that is deliberately not in Git:

```bash
kubectl create secret generic sentiment-analyzer-secrets -n mlops --from-literal=API_KEYS='key-one,key-two'
kubectl argo rollouts restart sentiment-analyzer -n mlops
```

---

## 📡 API Endpoints

| Method | Endpoint | Description |
|--------|----------|-------------|
| `GET` | `/` | Web GUI |
| `POST` | `/predict` | Sentiment of a single text (≤ 5000 chars) |
| `POST` | `/predict/batch` | Up to 32 texts in one batched forward pass |
| `GET` | `/health` | Readiness: `200` once the model is loaded, `503` before |
| `GET` | `/livez` | Liveness: the process is responsive |
| `GET` | `/model/info` | Model name, pinned revision, version, device, prediction count |
| `GET` | `/metrics` | Prometheus metrics (blocked at the ALB, in-cluster only) |
| `GET` | `/api/info` | Service metadata (incl. whether auth is required) |
| `GET` | `/docs`, `/redoc` | Interactive API documentation |

**Guards on `/predict*`** (both off by default, configured in `k8s/config.env` / the Secret):
- **Rate limiting** — `RATE_LIMIT_PER_MINUTE` per client IP per pod → `429` with `Retry-After`
- **API keys** — when `API_KEYS` is set, requests need an `X-API-Key` header → otherwise `401`

Probes, metrics and docs are never rate limited or authenticated.

### Web GUI Interface

The project includes an **Interactive Web Dashboard** natively served by the FastAPI application.
Open the ALB hostname or `http://localhost:8080/` to access the dark-mode GUI.
- Type any sentence into the text box and click **Analyze**.
- Displays inference latency in `ms`, real-time `POSITIVE/NEGATIVE` status, and confidence percentage bars.
- If the server requires an API key, the GUI asks for it once and remembers it in the browser.

### Single Prediction via Terminal

```bash
curl -X POST http://localhost:8080/predict \
  -H "Content-Type: application/json" \
  -d '{"text": "This movie was absolutely terrible and a waste of time."}'
# with API keys enabled, add:  -H "X-API-Key: key-one"
```

```json
{
  "text": "This movie was absolutely terrible and a waste of time.",
  "sentiment": "NEGATIVE",
  "confidence": 0.9997,
  "model_name": "distilbert/distilbert-base-uncased-finetuned-sst-2-english",
  "model_version": "1.0.0",
  "latency_ms": 11.23
}
```

### Batch Prediction

```bash
curl -X POST http://localhost:8080/predict/batch \
  -H "Content-Type: application/json" \
  -d '{
    "texts": [
      "I love this product!",
      "Worst purchase ever.",
      "Its okay, nothing special."
    ]
  }'
```

```json
{
  "results": [
    {"text": "I love this product!", "sentiment": "POSITIVE", "confidence": 0.9998, "latency_ms": 10.2},
    {"text": "Worst purchase ever.", "sentiment": "NEGATIVE", "confidence": 0.9996, "latency_ms": 10.2},
    {"text": "Its okay, nothing special.", "sentiment": "POSITIVE", "confidence": 0.6234, "latency_ms": 10.2}
  ],
  "total_texts": 3,
  "total_latency_ms": 30.7
}
```

Per-text `latency_ms` in a batch is the batch inference time divided by the number of texts.

---

## ⚙️ CI/CD Pipeline Details

### GitHub Actions Workflow (`.github/workflows/ci-pipeline.yml`)

| Job | What It Does | Fails If |
|-----|-------------|----------|
| 🔍 **Lint** | `black --check` + `flake8` (versions pinned in `requirements-dev.txt`) | Style violations |
| 🧪 **Test** | Unit tests with a fake model, then integration tests on the real pinned model (HF cache restored) | Any test fails |
| 🔒 **Security Scan** | Trivy filesystem scan (vulnerabilities + leaked secrets) | CRITICAL CVE or secret found |
| 🐳 **Build & Push** | Buildx build with GitHub layer cache → Trivy image scan → push `:<commit-sha>` to ECR (+ Docker Hub if configured) | Build fails or CRITICAL CVE in image |
| 🔄 **Update K8s** | `kustomize edit set image` in `k8s/` → commit to `main` | Manifests no longer render |

Lint, test and scan run in parallel; build waits for all three. **The last job is the GitOps trigger:** ArgoCD sees the new tag in `k8s/kustomization.yaml` and Argo Rollouts starts a canary.

### Validation Workflow (`.github/workflows/validate-infra.yml`)

Runs on any change to `k8s/`, `argocd/`, `terraform/` or workflows: renders the kustomization and validates every manifest (CRDs included) with **kubeconform**, runs `terraform fmt -check` + `validate` on both stacks, and lints workflows with **actionlint**. Nothing touches AWS.

### Trigger Rules
- **CI runs on:** pushes and PRs to `main` (and manual dispatch)
- **CI skips:** changes only to docs, `k8s/`, `argocd/`, `terraform/` — those are validated by `validate-infra.yml`; ArgoCD applies manifest changes without a rebuild
- **Build & deploy only on:** `main` (never on PRs)
- **Concurrency:** runs on `main` queue in order; a new push to a PR cancels its stale run
- **Re-runs are safe:** if the commit's image already exists in ECR (tags are immutable), the build is skipped

---

## ☸️ Kubernetes Deployment Details

### Progressive Delivery (Argo Rollouts canary)

```
new image ─► 25% of pods ─► 2 min ─► analysis ─► 50% ─► 2 min ─► analysis ─► 100%
                                         │                          │
                                         └──── fails? ──────────────┴──► automatic rollback
```

The `AnalysisTemplate` queries Prometheus for the **canary pods only** (by `rollouts-pod-template-hash`):

| Check | Passes When |
|-------|-------------|
| Error rate | `< 5%` of the canary's predictions failed |
| Model ready | every canary pod reports `model_ready == 1` |

```bash
kubectl argo rollouts get rollout sentiment-analyzer -n mlops --watch
kubectl argo rollouts promote sentiment-analyzer -n mlops   # skip remaining steps
kubectl argo rollouts abort sentiment-analyzer -n mlops     # roll back now
```

### Pod Configuration

| Setting | Value | Why |
|---------|-------|-----|
| Replicas | owned by the HPA (2–10) | Not set in Git, so ArgoCD never fights the autoscaler |
| CPU Request / Limit | 500m / 1000m | DistilBERT inference is CPU-bound; `OMP_NUM_THREADS=1` matches the limit |
| Memory Request / Limit | 1Gi / 1536Mi | PyTorch + model use ~600–800Mi |
| Security | non-root UID 10001, read-only root FS, no capabilities, seccomp `RuntimeDefault` | Least privilege |
| Disruptions | `PodDisruptionBudget minAvailable: 1` | Node upgrades never take all pods down |
| Shutdown | `preStop sleep 10` + ALB readiness gate | No dropped requests during rollouts |
| Config | `config.env` → hashed ConfigMap | Editing config rolls out new pods automatically |

### Health Probes

| Probe | Path | Purpose |
|-------|------|---------|
| **Startup** | `/health` | Up to 3 minutes for the model to load |
| **Readiness** | `/health` | Only route traffic once the model is loaded |
| **Liveness** | `/livez` | Restart only if the process itself hangs (never because of a slow model) |

### Traffic

`Ingress` (ALB, `target-type: ip`) → `Service` (ClusterIP) → pods. `/metrics` returns 404 at the ALB.
For HTTPS, add an ACM certificate ARN to the commented annotations in `k8s/ingress.yaml`.

### HPA Auto-Scaling

| Metric | Target | Scale Range |
|--------|--------|-------------|
| CPU Utilization | 70% | 2 → 10 pods |
| Scale Up | +2 pods per 60s | Fast response to traffic spikes |
| Scale Down | -1 pod per 120s | Slow scale-down (5 min stabilization) |

Memory is intentionally not a scaling signal: model memory is constant regardless of load.

---

## 📊 Monitoring & Observability

### Custom Metrics (Prometheus)

| Metric Name | Type | Description |
|-------------|------|-------------|
| `prediction_requests_total` | Counter | Predictions by sentiment label & status |
| `prediction_latency_seconds` | Histogram | Model inference time by endpoint |
| `prediction_confidence_score` | Histogram | Model confidence distribution |
| `prediction_errors_total` | Counter | Inference / model-load failures |
| `http_requests_total` | Counter | All requests by method, route template and status |
| `http_request_duration_seconds` | Histogram | End-to-end latency incl. queueing |
| `requests_rejected_total` | Counter | Rejections by reason (`rate_limited`, `unauthorized`) |
| `model_ready` | Gauge | 1 once the model is loaded |
| `model_load_time_seconds` | Gauge | Model load duration |
| `request_text_length_chars` | Histogram | Input text length distribution |
| `batch_request_size` | Gauge | Size of the last batch request |
| `ai_model_info` | Info | Model name, revision, version, task, device |

### Alerts (`k8s/prometheus-rules.yaml`)

| Alert | Fires When | Severity |
|-------|-----------|----------|
| `SentimentAnalyzerDown` | No healthy scrape target for 5m | critical |
| `SentimentModelNotReady` | A pod's model isn't loaded for 5m | critical |
| `SentimentAnalyzerHighErrorRate` | > 5% of requests return 5xx for 5m | critical |
| `SentimentAnalyzerHighLatency` | p95 inference > 500ms for 10m | warning |
| `SentimentAnalyzerHPAMaxedOut` | HPA at max replicas for 15m | warning |
| `SentimentModelConfidenceDrop` | 1h mean confidence < 0.80 (drift signal) | warning |
| `SentimentModelLowConfidenceShare` | > 25% of predictions have confidence ≤ 0.7 | warning |
| `SentimentAnalyzerRequestsRejected` | Sustained rate limiting / auth failures | info |

Alerts show in Prometheus/Alertmanager; add an Alertmanager receiver (Slack, PagerDuty, email) to get notified.

### Grafana Dashboard

`k8s/dashboards/sentiment-analyzer.json` is deployed as a ConfigMap and loaded automatically ("MLOps Sentiment Analyzer"): throughput, error rate, p50/p95/p99 latency, confidence heatmap and drift, HPA replicas, pod CPU/memory, rejections.

```bash
kubectl port-forward -n monitoring svc/monitoring-grafana 3000:80   # http://localhost:3000
cd terraform && terraform output -raw grafana_admin_password          # user: admin
```

---

## 🏗️ Terraform Infrastructure Details

### Resources Created

| Resource | Terraform File | Purpose |
|----------|---------------|---------|
| State bucket + GitHub OIDC provider | `bootstrap/main.tf` | One-time account setup |
| VPC + Subnets + NAT | `vpc.tf` | 2 AZs; subnets derived from `vpc_cidr` |
| EKS Cluster + Node Group | `eks.tf` | Kubernetes 1.35, AL2023 nodes, EBS CSI via IRSA |
| ECR Repository | `ecr.tf` | Immutable tags, scan-on-push, keeps last 30 images |
| S3 Bucket | `s3.tf` | Model artifact storage (versioned, encrypted, private) |
| AWS Load Balancer Controller | `alb-controller.tf` | ALB for the Ingress (IRSA, official IAM policy) |
| Argo Rollouts | `argo-rollouts.tf` | Canary controller |
| ArgoCD | `argocd.tf` | GitOps controller (ClusterIP; port-forward to access) |
| Prometheus + Grafana + Alertmanager | `monitoring.tf` | Random Grafana password, picks up app rules & dashboard |
| GitHub Actions CI role | `github-oidc.tf` | OIDC, `main` branch only, ECR push only |

### Environment Configurations

| Setting | Dev | Prod |
|---------|-----|------|
| Cluster Name | `mlops-sentiment-dev` | `mlops-sentiment-prod` |
| Instance Type | m7i-flex.large (8GB RAM) | m7i-flex.xlarge (16GB RAM) |
| Min / Desired / Max Nodes | 1 / 2 / 3 | 2 / 3 / 5 |
| VPC CIDR | 10.0.0.0/16 | 10.1.0.0/16 |
| State key | `dev/terraform.tfstate` | `prod/terraform.tfstate` |
| Owns ECR repo + CI role | yes | no (reuses dev's images) |

Set `expose_dashboards_publicly = true` to give ArgoCD and Grafana public load balancers instead of port-forwarding.

---

## ✅ Project Success & Validation

### 🟢 Automated CI/CD Pipeline
The entire pipeline (Lint -> Test -> Security -> Build -> Deploy) is fully automated with GitHub Actions.
![CI Success](docs/screenshots/github_actions_ci_success.png)
![Workflow History](docs/screenshots/github_actions_workflow_history.png)

### 🟢 Terminal API Validation
Inference results showing high-confidence sentiment predictions via `curl`.
![Terminal API Positive](docs/screenshots/terminal_api_test_positive.png)
![Terminal API Negative](docs/screenshots/terminal_api_test_negative.png)

### 🟢 Interactive AI Web GUI
The final "Nexus AI" interface in action, designed by **Ajay Autade**.
![GUI Positive](docs/screenshots/gui_sentiment_positive_example.png)
![GUI Negative](docs/screenshots/gui_sentiment_negative_example.png)

---

## 📸 Infrastructure Screenshots

### AWS EKS Cluster
Live status of the Managed Kubernetes Cluster in `ap-south-1`.
![EKS Cluster Active](docs/screenshots/aws_eks_cluster_active.png)
![EKS Node Compute](docs/screenshots/aws_eks_node_compute_status.png)
![EKS Node Group Details](docs/screenshots/aws_eks_node_group_details.png)
![EKS Node Instance Types](docs/screenshots/aws_eks_node_instance_types.png)

### AWS ECR Repository & Images
Private Docker registry with automated lifecycle management.
![ECR Private Repo](docs/screenshots/aws_ecr_private_repo.png)
![ECR Image List](docs/screenshots/aws_ecr_image_list.png)

### ECR Lifecycle & Governance
Infrastructure-as-Code (Terraform) managed policies for container rotation and tagging.
![ECR Lifecycle](docs/screenshots/aws_ecr_lifecycle_policy.png)
![ECR Repository Tags](docs/screenshots/aws_ecr_repository_tags.png)

---

## 🔑 GitHub Actions Setup

CI authenticates to AWS with **OIDC** — no AWS keys are stored in GitHub.
Set these in your GitHub repo → Settings → Secrets and variables → Actions:

| Name | Kind | Description |
|------|------|-------------|
| `AWS_ROLE_ARN` | **Variable** | `terraform output -raw github_actions_role_arn` (or `gh variable set AWS_ROLE_ARN --body ...`) |
| `DOCKERHUB_USERNAME` | Secret (optional) | Also publish images to Docker Hub |
| `DOCKERHUB_TOKEN` | Secret (optional) | Docker Hub → Account Settings → Security → New Access Token |

The role can only be assumed by workflows running on `main` of `github_repository` (a Terraform variable) and can only push to the app's ECR repository. Old `AWS_ACCESS_KEY_ID` / `AWS_SECRET_ACCESS_KEY` secrets are no longer used — delete them and deactivate the IAM user's keys.

---

## 🧹 Cleanup

```bash
# 1. Remove the app FIRST so the controller deletes the ALB it created
#    (an orphaned ALB blocks VPC deletion)
kubectl delete -f argocd/application.yaml
kubectl delete namespace mlops
kubectl get ingress -A   # wait until nothing is listed

# 2. Destroy the environment
cd terraform
terraform destroy -var-file=environments/dev/terraform.tfvars
```

The bootstrap stack (state bucket, OIDC provider) costs ~nothing and is normally kept; its bucket has `prevent_destroy` set.

> ⚠️ **Important:** Always destroy Terraform resources when not in use to avoid unexpected AWS charges. EKS costs ~$0.10/hour + EC2 nodes + NAT gateway + ALB.

---

## 👤 Author

**Ajay Autade** — [GitHub](https://github.com/ajayautade)

---

## 📄 License

This project is open source and available under the [MIT License](LICENSE).
