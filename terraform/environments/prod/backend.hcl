# Remote state for the prod environment.
#   terraform init -reconfigure -backend-config=environments/prod/backend.hcl
# The bucket is created by terraform/bootstrap (name = <project>-tfstate-<account id>).
bucket       = "mlops-sentiment-tfstate-735395977162"
key          = "prod/terraform.tfstate"
region       = "ap-south-1"
encrypt      = true
use_lockfile = true
