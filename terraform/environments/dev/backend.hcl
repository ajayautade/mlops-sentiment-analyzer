# Remote state for the dev environment.
#   terraform init -reconfigure -backend-config=environments/dev/backend.hcl
# The bucket is created by terraform/bootstrap (name = <project>-tfstate-<account id>).
bucket       = "mlops-sentiment-tfstate-735395977162"
key          = "dev/terraform.tfstate"
region       = "ap-south-1"
encrypt      = true
use_lockfile = true
