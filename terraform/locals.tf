# ==============================================================================
# Shared locals
# ==============================================================================

locals {
  # Prefix for account-global names (IAM roles/policies, S3 buckets) so dev
  # and prod can live in the same AWS account without collisions.
  name = "${var.project_name}-${var.environment}"

  # ECR repository: created here (create_ecr_repository = true) or looked up
  ecr_repository_name = "${var.project_name}-api"
  ecr_repository_arn  = var.create_ecr_repository ? aws_ecr_repository.app[0].arn : data.aws_ecr_repository.app[0].arn
  ecr_repository_url  = var.create_ecr_repository ? aws_ecr_repository.app[0].repository_url : data.aws_ecr_repository.app[0].repository_url
}
