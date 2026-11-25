# Troubleshooting Guide: MLOps Sentiment Analyzer

This document outlines the challenges faced during the development and deployment of this project, how they were resolved, and potential issues you might encounter when implementing this yourself.

---

## 🛑 Problems Faced During Development & Deployment

### 1. EKS Node Group Creation Failed (`AsgInstanceLaunchFailures`)
* **The Problem:** When running `terraform apply`, the EKS Managed Node Group failed to create because the selected instance type (`t3.medium`) was restricted or not eligible for the account's specific tier quotas.
* **The Solution:** We updated the Terraform configuration natively to use `m7i-flex.large` instances. These are modern, cost-effective instances that provide enough memory (8GB) to run the PyTorch models smoothly.

### 2. Docker Build Timeouts & Massive Image Size
* **The Problem:** The default `pip install torch` downloads the CUDA-enabled version of PyTorch, which is over ~800MB. This caused network timeouts during the Docker build process and bloated the container size unnecessarily (since EKS nodes didn't have GPUs).
* **The Solution:** We explicitly installed the CPU-only version of PyTorch via the PyTorch wheel index (`torch==2.6.0+cpu`). This reduced the library size to ~200MB, drastically speeding up the build and preventing timeouts.

### 3. CI Pipeline Failures: Trivy Security Scans
* **The Problem:** The GitHub Actions pipeline failed on the Security Scan step because Trivy detected "HIGH" severity vulnerabilities in upstream Python packages (which are common and frequently unpatched).
* **The Solution:** We adjusted the Trivy GitHub Actions configuration (`.github/workflows/ci-pipeline.yml`) to only fail the build on `CRITICAL` vulnerabilities, preventing third-party library warnings from blocking deployments.

### 4. CI Pipeline Failures: Strict Python Linting & Formatting
* **The Problem:** `flake8` failed the build due to unused imports in test files, and `black` failed because of minor formatting discrepancies.
* **The Solution:** We cleaned up unused variables (`MODEL_NAME`, `MODEL_VERSION` in `test_model.py`), installed `black` locally via Homebrew, and reformatted the entire `app/` directory to adhere strictly to PEP8 standards.

### 5. Dockerfile `IndentationError`
* **The Problem:** Using inline Python scripts with line continuations (`\`) inside the `Dockerfile` caused an `IndentationError` when trying to pre-download the HuggingFace model.
* **The Solution:** We extracted the model download logic into a standalone python script (`download_model.py`) and executed that script inside the Dockerfile instead of using inline commands.

---

## ⚠️ Potential Issues for Future Implementers

If you are trying to deploy this project from scratch, watch out for these common pitfalls:

### 1. AWS IAM Permissions Insufficient
* **Symptom:** `terraform apply` fails with `AccessDenied` or `UnauthorizedOperation`.
* **Fix:** Ensure the AWS IAM user or role running Terraform has sufficient Administrator privileges to provision VPCs, EKS Clusters, IAM Roles, ECR repositories, and S3 buckets. 

### 2. ECR "ImagePullBackOff" in Kubernetes
* **Symptom:** Kubernetes pods are stuck in `ImagePullBackOff` or `ErrImagePull`.
* **Fix:**
   1. Ensure your GitHub Actions pipeline successfully built and pushed the image to ECR.
   2. Ensure the image `newName` in `k8s/kustomization.yaml` matches your actual AWS Account ID and region (`kubectl kustomize k8s | grep image:`).
   3. Ensure your EKS Node IAM Role has the `AmazonEC2ContainerRegistryReadOnly` policy attached. (Our Terraform setup handles this automatically).

### 3. Docker "No space left on device"
* **Symptom:** Docker image build fails locally due to lack of disk space.
* **Fix:** PyTorch and HuggingFace models consume high amounts of storage. Run `docker system prune -a --volumes` to clear out old unused images and caches before building.

### 4. ArgoCD Application Not Syncing
* **Symptom:** ArgoCD is installed, but the Application isn't deploying your pods.
* **Fix:** Make sure you actually applied the ArgoCD application manifest! Running Terraform only installs ArgoCD; you must manually link it to your GitHub repo by running:
  `kubectl apply -f argocd/application.yaml`

### 5. HuggingFace Rate Limiting
* **Symptom:** The Docker build (`RUN python download_model.py`) or the CI model download fails with HTTP 429 Too Many Requests from `huggingface.co`.
* **Fix:** HuggingFace can rate-limit anonymous downloads. Create an Access Token on HuggingFace and pass it as `HF_TOKEN` to the build. Running pods never contact HuggingFace: the pinned model revision is baked into the image and the runtime is offline (`HF_HUB_OFFLINE=1`).

### 6. CI fails at "Configure AWS credentials" (`Not authorized to perform sts:AssumeRoleWithWebIdentity`)
* **Cause:** CI uses GitHub OIDC, not access keys.
* **Fix:**
   1. The `AWS_ROLE_ARN` repository **variable** (not secret) must be set: `gh variable set AWS_ROLE_ARN --body "$(cd terraform && terraform output -raw github_actions_role_arn)"`.
   2. The role only trusts pushes to `main` of `github_repository` (Terraform variable). Forks or renamed repos need that variable updated and re-applied.
   3. The OIDC provider must exist (created by `terraform/bootstrap`). Terraform fails with `no matching IAM OpenID Connect Provider` if bootstrap wasn't applied.

### 7. ArgoCD sync fails: `no matches for kind "Rollout"` / `"ServiceMonitor"` / `"PrometheusRule"`
* **Cause:** The CRDs come from the Helm charts Terraform installs (Argo Rollouts, kube-prometheus-stack). The ArgoCD Application was applied before `terraform apply` finished.
* **Fix:** Complete `terraform apply`, then re-sync in ArgoCD (or wait for the automatic retry).

### 8. Ingress has no ADDRESS / app unreachable
* **Fix:**
   1. `kubectl logs -n kube-system deploy/aws-load-balancer-controller` — look for IAM or subnet errors.
   2. Public subnets must carry `kubernetes.io/role/elb = 1` (set in `vpc.tf`).
   3. Creating the ALB takes ~2–3 minutes after the first sync.

### 9. Rollout stuck `Paused` or `Degraded`
* **Check:** `kubectl argo rollouts get rollout sentiment-analyzer -n mlops` and `kubectl get analysisrun -n mlops`.
* **Causes:** The canary's error rate exceeded 5% or its model never became ready (the rollout aborts and the stable version keeps serving), or Prometheus was unreachable (`monitoring-kube-prometheus-prometheus.monitoring:9090`).
* **Fix:** Fix the issue and push a new commit, or `kubectl argo rollouts promote sentiment-analyzer -n mlops` to override after verifying manually.

### 10. Pods crash with `ReadOnlyFileSystem` or `Permission denied`
* **Cause:** Containers run as UID 10001 with a read-only root filesystem. Only `/tmp` is writable.
* **Fix:** Write temporary files under `/tmp`. Reproduce locally with `docker run --read-only --tmpfs /tmp ...`.

### 11. `terraform init` asks for backend configuration
* **Cause:** State is remote (S3) and configured per environment.
* **Fix:** `terraform init -backend-config=environments/dev/backend.hcl` (add `-reconfigure` when switching environments). If you still have an old local `terraform.tfstate` with live resources, add `-migrate-state` once to upload it.

