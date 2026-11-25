# ==============================================================================
# Monitoring Stack — Prometheus + Grafana
# ==============================================================================
# Installs the kube-prometheus-stack Helm chart which bundles:
# - Prometheus (metrics collection)
# - Grafana (dashboards & visualization)
# - Alertmanager (alerting)
# - Node Exporter & kube-state-metrics
# ==============================================================================

resource "helm_release" "monitoring" {
  name             = "monitoring"
  repository       = "https://prometheus-community.github.io/helm-charts"
  chart            = "kube-prometheus-stack"
  version          = "68.4.0"
  namespace        = "monitoring"
  create_namespace = true

  wait    = true
  timeout = 600

  # ──────────── Grafana Configuration ────────────

  # Internal by default; reach it with:
  #   kubectl port-forward -n monitoring svc/monitoring-grafana 3000:80
  set {
    name  = "grafana.service.type"
    value = var.expose_dashboards_publicly ? "LoadBalancer" : "ClusterIP"
  }

  # Random admin password, kept out of the repo:
  #   terraform output -raw grafana_admin_password
  set {
    name  = "grafana.adminUser"
    value = "admin"
  }

  set_sensitive {
    name  = "grafana.adminPassword"
    value = random_password.grafana_admin.result
  }

  # Load dashboards from ConfigMaps labelled grafana_dashboard=1 in ANY
  # namespace (the app ships its dashboard from k8s/dashboards/)
  set {
    name  = "grafana.sidecar.dashboards.searchNamespace"
    value = "ALL"
  }

  # ──────────── Prometheus Configuration ────────────

  # Enable pod monitors for scraping our AI app /metrics endpoint
  set {
    name  = "prometheus.prometheusSpec.podMonitorSelectorNilUsesHelmValues"
    value = "false"
  }

  # Pick up PrometheusRule alerts from any namespace (k8s/prometheus-rules.yaml)
  set {
    name  = "prometheus.prometheusSpec.ruleSelectorNilUsesHelmValues"
    value = "false"
  }

  set {
    name  = "prometheus.prometheusSpec.serviceMonitorSelectorNilUsesHelmValues"
    value = "false"
  }

  # Resource limits for Prometheus (AI metrics can be memory-heavy)
  set {
    name  = "prometheus.prometheusSpec.resources.requests.memory"
    value = "512Mi"
  }

  set {
    name  = "prometheus.prometheusSpec.resources.requests.cpu"
    value = "250m"
  }

  depends_on = [module.eks]
}

resource "random_password" "grafana_admin" {
  length  = 24
  special = false
}
