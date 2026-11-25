# ==============================================================================
# GitHub Actions → AWS via OIDC (no long-lived access keys)
# ==============================================================================
# GitHub issues each workflow run a short-lived OIDC token; AWS STS exchanges
# it for temporary credentials of this role. The trust policy only accepts
# tokens from pushes to the main branch of var.github_repository, and the
# role can do nothing except push images to the app's ECR repository.
#
# The account-wide OIDC identity provider itself is created once by the
# bootstrap/ stack and only looked up here.
#
# After `terraform apply`, store the role ARN as a GitHub Actions *variable*:
#   gh variable set AWS_ROLE_ARN --body "$(terraform output -raw github_actions_role_arn)"
# ==============================================================================

data "aws_iam_openid_connect_provider" "github" {
  count = var.create_ecr_repository ? 1 : 0
  url   = "https://token.actions.githubusercontent.com"
}

data "aws_iam_policy_document" "github_actions_assume" {
  count = var.create_ecr_repository ? 1 : 0

  statement {
    actions = ["sts:AssumeRoleWithWebIdentity"]

    principals {
      type        = "Federated"
      identifiers = [data.aws_iam_openid_connect_provider.github[0].arn]
    }

    condition {
      test     = "StringEquals"
      variable = "token.actions.githubusercontent.com:aud"
      values   = ["sts.amazonaws.com"]
    }

    condition {
      test     = "StringEquals"
      variable = "token.actions.githubusercontent.com:sub"
      values   = ["repo:${var.github_repository}:ref:refs/heads/main"]
    }
  }
}

data "aws_iam_policy_document" "github_actions_ecr_push" {
  count = var.create_ecr_repository ? 1 : 0

  statement {
    sid       = "EcrLogin"
    actions   = ["ecr:GetAuthorizationToken"]
    resources = ["*"] # GetAuthorizationToken does not support resource scoping
  }

  statement {
    sid = "EcrPushPull"
    actions = [
      "ecr:BatchCheckLayerAvailability",
      "ecr:BatchGetImage",
      "ecr:CompleteLayerUpload",
      "ecr:DescribeImages",
      "ecr:GetDownloadUrlForLayer",
      "ecr:InitiateLayerUpload",
      "ecr:PutImage",
      "ecr:UploadLayerPart",
    ]
    resources = [local.ecr_repository_arn]
  }
}

resource "aws_iam_role" "github_actions" {
  count = var.create_ecr_repository ? 1 : 0

  name                 = "${local.name}-github-actions"
  description          = "Assumed by GitHub Actions (${var.github_repository}, main) to push images to ECR"
  assume_role_policy   = data.aws_iam_policy_document.github_actions_assume[0].json
  max_session_duration = 3600
}

resource "aws_iam_role_policy" "github_actions_ecr_push" {
  count = var.create_ecr_repository ? 1 : 0

  name   = "ecr-push"
  role   = aws_iam_role.github_actions[0].id
  policy = data.aws_iam_policy_document.github_actions_ecr_push[0].json
}
