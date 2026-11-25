# ==============================================================================
# Terraform Configuration & Providers
# ==============================================================================
# Defines required providers with version constraints and authentication
# for AWS, Kubernetes, and Helm.
# ==============================================================================

terraform {
  required_version = ">= 1.10.0" # S3 native state locking (use_lockfile)

  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 5.40"
    }
    kubernetes = {
      source  = "hashicorp/kubernetes"
      version = "~> 2.27"
    }
    helm = {
      source  = "hashicorp/helm"
      version = "~> 2.12"
    }
    random = {
      source  = "hashicorp/random"
      version = "~> 3.6"
    }
  }

  # Remote state in S3 with native lockfile locking (no DynamoDB needed).
  # Settings come from a per-environment file so dev and prod never share a
  # state file:
  #   terraform init -backend-config=environments/dev/backend.hcl
  # The bucket is created once by the stack in bootstrap/ (see README).
  backend "s3" {}
}

# ──────────────────────── AWS Provider ────────────────────────

provider "aws" {
  region = var.aws_region

  default_tags {
    tags = {
      Project     = "mlops-sentiment-analyzer"
      ManagedBy   = "terraform"
      Environment = var.environment
    }
  }
}

# ──────────────────────── Kubernetes Provider ────────────────────────
# Authenticates with EKS using aws eks get-token (no hardcoded creds)

provider "kubernetes" {
  host                   = module.eks.cluster_endpoint
  cluster_ca_certificate = base64decode(module.eks.cluster_certificate_authority_data)

  exec {
    api_version = "client.authentication.k8s.io/v1beta1"
    command     = "aws"
    args        = ["eks", "get-token", "--cluster-name", module.eks.cluster_name]
  }
}

# ──────────────────────── Helm Provider ────────────────────────
# Used for installing ArgoCD and monitoring stack via Helm charts

provider "helm" {
  kubernetes {
    host                   = module.eks.cluster_endpoint
    cluster_ca_certificate = base64decode(module.eks.cluster_certificate_authority_data)

    exec {
      api_version = "client.authentication.k8s.io/v1beta1"
      command     = "aws"
      args        = ["eks", "get-token", "--cluster-name", module.eks.cluster_name]
    }
  }
}
