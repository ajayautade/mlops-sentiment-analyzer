# ==============================================================================
# Outputs
# ==============================================================================
# Important values displayed after terraform apply.
# Used for connecting kubectl, accessing ArgoCD, and CI/CD configuration.
# ==============================================================================

# ──────────────────────── EKS ────────────────────────

output "cluster_name" {
  description = "Name of the EKS cluster"
  value       = module.eks.cluster_name
}

output "cluster_endpoint" {
  description = "Endpoint for the EKS API server"
  value       = module.eks.cluster_endpoint
}

output "cluster_version" {
  description = "Kubernetes version running on EKS"
  value       = module.eks.cluster_version
}

output "configure_kubectl" {
  description = "Command to configure kubectl for the new cluster"
  value       = "aws eks --region ${var.aws_region} update-kubeconfig --name ${module.eks.cluster_name}"
}

# ──────────────────────── ECR ────────────────────────

output "ecr_repository_url" {
  description = "ECR repository URL — use this in Dockerfile push and K8s deployments"
  value       = local.ecr_repository_url
}

output "ecr_login_command" {
  description = "Command to authenticate Docker with ECR"
  value       = "aws ecr get-login-password --region ${var.aws_region} | docker login --username AWS --password-stdin ${split("/", local.ecr_repository_url)[0]}"
}

# ──────────────────────── S3 ────────────────────────

output "model_artifacts_bucket" {
  description = "S3 bucket name for AI model artifacts"
  value       = aws_s3_bucket.model_artifacts.id
}

# ──────────────────────── ArgoCD ────────────────────────

output "argocd_password_command" {
  description = "Command to get the default ArgoCD admin password"
  value       = "kubectl -n argocd get secret argocd-initial-admin-secret -o jsonpath=\"{.data.password}\" | base64 -d; echo"
}

output "argocd_ui_command" {
  description = "Open the ArgoCD UI at http://localhost:8080"
  value       = "kubectl port-forward -n argocd svc/argocd-server 8080:80"
}

# ──────────────────────── Monitoring ────────────────────────

output "grafana_ui_command" {
  description = "Open Grafana at http://localhost:3000 (user: admin, password: `terraform output -raw grafana_admin_password`)"
  value       = "kubectl port-forward -n monitoring svc/monitoring-grafana 3000:80"
}

output "grafana_admin_password" {
  description = "Grafana admin password"
  value       = random_password.grafana_admin.result
  sensitive   = true
}

# ──────────────────────── CI/CD & App ────────────────────────

output "github_actions_role_arn" {
  description = "IAM role for GitHub Actions — set it as the AWS_ROLE_ARN repository variable"
  value       = var.create_ecr_repository ? aws_iam_role.github_actions[0].arn : null
}

output "app_url_command" {
  description = "Prints the public ALB hostname of the app (after ArgoCD has synced)"
  value       = "kubectl get ingress -n mlops sentiment-analyzer -o jsonpath='{.status.loadBalancer.ingress[0].hostname}'; echo"
}

# ──────────────────────── VPC ────────────────────────

output "vpc_id" {
  description = "ID of the created VPC"
  value       = module.vpc.vpc_id
}
