terraform {
  required_version = ">= 1.5.0"

  # No external providers are required: the cluster is created with the
  # minikube CLI through terraform_data, so `terraform init` works offline.
}
