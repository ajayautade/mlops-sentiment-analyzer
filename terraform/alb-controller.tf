# ==============================================================================
# AWS Load Balancer Controller
# ==============================================================================
# Turns the app's Ingress (k8s/ingress.yaml) into an internet-facing ALB that
# routes straight to pod IPs. Runs with its own IRSA role whose permissions
# are AWS's official policy for this exact controller version (vendored in
# policies/ — update the file together with the chart version).
#
# The Service mutator webhook is disabled so plain `type: LoadBalancer`
# Services (e.g. ArgoCD/Grafana when expose_dashboards_publicly = true) keep
# the default in-tree behaviour instead of silently becoming internal NLBs.
#
# DESTROY ORDER: delete the Ingress (remove the ArgoCD Application) BEFORE
# `terraform destroy`, otherwise the ALB it created is orphaned and blocks
# VPC deletion.
# ==============================================================================

locals {
  alb_controller_version     = "v2.17.1"
  alb_controller_chart       = "1.17.1"
  alb_controller_sa          = "aws-load-balancer-controller"
  alb_controller_policy_file = "${path.module}/policies/aws-load-balancer-controller-${local.alb_controller_version}.json"
}

resource "aws_iam_policy" "alb_controller" {
  name        = "${local.name}-alb-controller"
  description = "AWS Load Balancer Controller ${local.alb_controller_version} (official policy)"
  policy      = file(local.alb_controller_policy_file)
}

module "alb_controller_irsa" {
  source  = "terraform-aws-modules/iam/aws//modules/iam-role-for-service-accounts-eks"
  version = "~> 5.34"

  role_name = "${local.name}-alb-controller"

  role_policy_arns = {
    alb_controller = aws_iam_policy.alb_controller.arn
  }

  oidc_providers = {
    main = {
      provider_arn               = module.eks.oidc_provider_arn
      namespace_service_accounts = ["kube-system:${local.alb_controller_sa}"]
    }
  }
}

resource "helm_release" "alb_controller" {
  name       = "aws-load-balancer-controller"
  repository = "https://aws.github.io/eks-charts"
  chart      = "aws-load-balancer-controller"
  version    = local.alb_controller_chart
  namespace  = "kube-system"

  wait    = true
  timeout = 600

  set {
    name  = "clusterName"
    value = module.eks.cluster_name
  }

  set {
    name  = "region"
    value = var.aws_region
  }

  set {
    name  = "vpcId"
    value = module.vpc.vpc_id
  }

  set {
    name  = "serviceAccount.name"
    value = local.alb_controller_sa
  }

  set {
    name  = "serviceAccount.annotations.eks\\.amazonaws\\.com/role-arn"
    value = module.alb_controller_irsa.iam_role_arn
  }

  set {
    name  = "enableServiceMutatorWebhook"
    value = "false"
  }

  depends_on = [module.eks]
}
