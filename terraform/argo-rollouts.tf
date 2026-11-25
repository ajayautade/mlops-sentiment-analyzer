# ==============================================================================
# Argo Rollouts
# ==============================================================================
# Controller for the canary `Rollout` in k8s/rollout.yaml. Each new image goes
# to a slice of pods first and is promoted only if the Prometheus analysis in
# k8s/analysis-template.yaml passes; otherwise it is rolled back automatically.
#
# Watch a rollout (needs the kubectl plugin: `brew install argoproj/tap/kubectl-argo-rollouts`):
#   kubectl argo rollouts get rollout sentiment-analyzer -n mlops --watch
# ==============================================================================

resource "helm_release" "argo_rollouts" {
  name             = "argo-rollouts"
  repository       = "https://argoproj.github.io/argo-helm"
  chart            = "argo-rollouts"
  version          = "2.43.12" # Argo Rollouts v1.10.2
  namespace        = "argo-rollouts"
  create_namespace = true

  wait    = true
  timeout = 600

  depends_on = [module.eks]
}
