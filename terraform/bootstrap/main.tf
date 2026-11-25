# ==============================================================================
# Bootstrap — run ONCE per AWS account, before the main stack
# ==============================================================================
# Creates the account-level pieces the main stack depends on:
#   1. S3 bucket for Terraform remote state (versioned, encrypted, private,
#      TLS-only). Locking uses S3 lockfiles, so no DynamoDB table is needed.
#   2. GitHub Actions OIDC identity provider (one per account; the main stack
#      creates the CI role that trusts it).
#
# Usage:
#   cd terraform/bootstrap
#   terraform init && terraform apply
#
# This stack keeps its own small state locally (terraform.tfstate here,
# gitignored). If it is ever lost, re-import instead of re-creating:
#   terraform import aws_s3_bucket.tfstate <bucket-name>
#   terraform import 'aws_iam_openid_connect_provider.github[0]' <provider-arn>
# ==============================================================================

terraform {
  required_version = ">= 1.10.0"

  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 5.40"
    }
  }
}

variable "aws_region" {
  description = "Region for the state bucket"
  type        = string
  default     = "ap-south-1"
}

variable "project_name" {
  description = "Prefix for resource names"
  type        = string
  default     = "mlops-sentiment"
}

variable "create_github_oidc_provider" {
  description = "Set false if this account already has the token.actions.githubusercontent.com provider"
  type        = bool
  default     = true
}

provider "aws" {
  region = var.aws_region

  default_tags {
    tags = {
      Project   = "mlops-sentiment-analyzer"
      ManagedBy = "terraform"
      Stack     = "bootstrap"
    }
  }
}

data "aws_caller_identity" "current" {}

# ──────────────────────── Terraform state bucket ────────────────────────

resource "aws_s3_bucket" "tfstate" {
  bucket = "${var.project_name}-tfstate-${data.aws_caller_identity.current.account_id}"

  lifecycle {
    prevent_destroy = true # Losing this bucket means losing all infra state
  }
}

resource "aws_s3_bucket_versioning" "tfstate" {
  bucket = aws_s3_bucket.tfstate.id
  versioning_configuration {
    status = "Enabled"
  }
}

resource "aws_s3_bucket_server_side_encryption_configuration" "tfstate" {
  bucket = aws_s3_bucket.tfstate.id
  rule {
    apply_server_side_encryption_by_default {
      sse_algorithm = "AES256"
    }
  }
}

resource "aws_s3_bucket_public_access_block" "tfstate" {
  bucket                  = aws_s3_bucket.tfstate.id
  block_public_acls       = true
  block_public_policy     = true
  ignore_public_acls      = true
  restrict_public_buckets = true
}

resource "aws_s3_bucket_lifecycle_configuration" "tfstate" {
  bucket = aws_s3_bucket.tfstate.id

  rule {
    id     = "expire-old-state-versions"
    status = "Enabled"

    filter {}

    noncurrent_version_expiration {
      noncurrent_days = 90
    }
  }
}

data "aws_iam_policy_document" "tfstate_tls_only" {
  statement {
    sid     = "DenyInsecureTransport"
    effect  = "Deny"
    actions = ["s3:*"]
    resources = [
      aws_s3_bucket.tfstate.arn,
      "${aws_s3_bucket.tfstate.arn}/*",
    ]

    principals {
      type        = "*"
      identifiers = ["*"]
    }

    condition {
      test     = "Bool"
      variable = "aws:SecureTransport"
      values   = ["false"]
    }
  }
}

resource "aws_s3_bucket_policy" "tfstate" {
  bucket = aws_s3_bucket.tfstate.id
  policy = data.aws_iam_policy_document.tfstate_tls_only.json

  depends_on = [aws_s3_bucket_public_access_block.tfstate]
}

# ──────────────────────── GitHub Actions OIDC provider ────────────────────────

resource "aws_iam_openid_connect_provider" "github" {
  count = var.create_github_oidc_provider ? 1 : 0

  url            = "https://token.actions.githubusercontent.com"
  client_id_list = ["sts.amazonaws.com"]
  # AWS validates GitHub's certificate via its own trust store; the
  # thumbprints are still required by the API and are GitHub's published ones.
  thumbprint_list = [
    "6938fd4d98bab03faadb97b34396831e3780aea1",
    "1c58a3a8518e8759bf075b76b750d4f2df264fcd",
  ]
}

# ──────────────────────── Outputs ────────────────────────

output "tfstate_bucket" {
  description = "Put this in terraform/environments/*/backend.hcl (bucket = ...)"
  value       = aws_s3_bucket.tfstate.id
}
