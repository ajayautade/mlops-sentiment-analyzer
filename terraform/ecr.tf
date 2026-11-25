# ==============================================================================
# ECR (Elastic Container Registry)
# ==============================================================================
# Private container registry to store our Docker images.
# GitHub Actions CI pushes images here; EKS pulls from here.
# ==============================================================================

resource "aws_ecr_repository" "app" {
  count = var.create_ecr_repository ? 1 : 0

  name = local.ecr_repository_name
  # Tags are git commit SHAs and must never be overwritten: what's deployed
  # under a tag is exactly what was built and scanned. (CI therefore pushes
  # no :latest tag to ECR.)
  image_tag_mutability = "IMMUTABLE"
  force_delete         = true # Allow deletion even with images (for dev cleanup)

  image_scanning_configuration {
    scan_on_push = true # Automatically scan for vulnerabilities on push
  }

  encryption_configuration {
    encryption_type = "AES256"
  }

  tags = {
    Name = "${var.project_name}-ecr"
  }
}

# Lifecycle policy — keep the 30 most recent images (enough to roll back a
# few weeks of deploys) and clean up untagged layers. Tags are commit SHAs,
# so rules match on push order, not tag prefixes.
resource "aws_ecr_lifecycle_policy" "app" {
  count = var.create_ecr_repository ? 1 : 0

  repository = aws_ecr_repository.app[0].name

  policy = jsonencode({
    rules = [
      {
        rulePriority = 1
        description  = "Remove untagged images after 7 days"
        selection = {
          tagStatus   = "untagged"
          countType   = "sinceImagePushed"
          countUnit   = "days"
          countNumber = 7
        }
        action = {
          type = "expire"
        }
      },
      {
        # tagStatus "any" must be the lowest-priority (highest number) rule
        rulePriority = 2
        description  = "Keep only the 30 most recent images"
        selection = {
          tagStatus   = "any"
          countType   = "imageCountMoreThan"
          countNumber = 30
        }
        action = {
          type = "expire"
        }
      }
    ]
  })
}

# Environments that don't own the repository (prod) look it up instead
data "aws_ecr_repository" "app" {
  count = var.create_ecr_repository ? 0 : 1
  name  = local.ecr_repository_name
}
