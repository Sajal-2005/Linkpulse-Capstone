output "profile" {
  value = terraform_data.cluster.output.profile
}

output "kubernetes_version" {
  value = terraform_data.cluster.output.kubernetes_version
}

output "kubeconfig_command" {
  value = "minikube update-context --profile ${var.profile} && kubectl config use-context ${var.profile}"
}

output "addons" {
  value = sort(var.addons)
}
