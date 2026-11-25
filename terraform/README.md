# Terraform Infrastructure

Two stacks:

| Stack | Run | Creates |
|-------|-----|---------|
| `bootstrap/` | once per AWS account | S3 bucket for remote state (versioned, encrypted, TLS-only), GitHub Actions OIDC provider |
| `.` (this dir) | per environment | Everything below |

## Quick Start

```bash
# 1. One-time account bootstrap (keeps its own small local state, gitignored)
cd bootstrap && terraform init && terraform apply && cd ..
#    If the printed bucket name differs from environments/*/backend.hcl, update those files.

# 2. Environment (state: s3://<bucket>/dev/terraform.tfstate, S3 lockfile locking)
terraform init -backend-config=environments/dev/backend.hcl
terraform plan  -var-file=environments/dev/terraform.tfvars
terraform apply -var-file=environments/dev/terraform.tfvars

# 3. Connect kubectl, wire up CI, deploy the app
aws eks --region ap-south-1 update-kubeconfig --name mlops-sentiment-dev
gh variable set AWS_ROLE_ARN --body "$(terraform output -raw github_actions_role_arn)"
kubectl apply -f ../argocd/application.yaml
```

Switch environments with `terraform init -reconfigure -backend-config=environments/prod/backend.hcl`
(each environment has its own state file, so a prod apply can never touch dev).

## What Gets Created

| Resource | File | Notes |
|----------|------|-------|
| VPC, 2 AZs, NAT | `vpc.tf` | Subnets derived from `vpc_cidr` |
| EKS 1.35 + managed node group | `eks.tf` | AL2023, EBS CSI via IRSA |
| ECR repository | `ecr.tf` | Immutable tags, scan on push, keep last 30 images. Only where `create_ecr_repository = true` (dev) |
| S3 model-artifacts bucket | `s3.tf` | Versioned, encrypted, private |
| AWS Load Balancer Controller | `alb-controller.tf` | IRSA + official IAM policy in `policies/` (bump both together) |
| Argo Rollouts | `argo-rollouts.tf` | Canary controller for `k8s/rollout.yaml` |
| ArgoCD | `argocd.tf` | GitOps; ClusterIP unless `expose_dashboards_publicly` |
| kube-prometheus-stack | `monitoring.tf` | Prometheus, Alertmanager, Grafana (random admin password) |
| GitHub Actions role | `github-oidc.tf` | OIDC, `main` branch only, ECR push only |

Names of account-global resources (IAM roles/policies, S3 buckets) include the environment, so dev and prod can share one AWS account.

## Useful Outputs

```bash
terraform output configure_kubectl
terraform output -raw github_actions_role_arn
terraform output -raw grafana_admin_password
terraform output argocd_ui_command
terraform output app_url_command
```

## Destroy

Delete the app first so the load balancer controller removes the ALB it created (an orphaned ALB blocks VPC deletion):

```bash
kubectl delete -f ../argocd/application.yaml
kubectl delete namespace mlops        # wait until `kubectl get ingress -A` is empty
terraform destroy -var-file=environments/dev/terraform.tfvars
```
