# The cluster itself is a local Minikube profile. terraform_data keeps the
# lifecycle inside Terraform without requiring a provider download.
resource "terraform_data" "cluster" {
  input = {
    profile            = var.profile
    kubernetes_version = var.kubernetes_version
    cpus               = var.cpus
    memory             = var.memory
    driver             = var.driver
  }

  provisioner "local-exec" {
    command = <<-EOT
      minikube start \
        --profile "${var.profile}" \
        --kubernetes-version "${var.kubernetes_version}" \
        --cpus "${var.cpus}" \
        --memory "${var.memory}" \
        --driver "${var.driver}"
    EOT
  }

  provisioner "local-exec" {
    when    = destroy
    command = "minikube delete --profile ${self.input.profile}"
  }
}

resource "terraform_data" "addons" {
  for_each = toset(var.addons)

  triggers_replace = [terraform_data.cluster.id, each.value]

  provisioner "local-exec" {
    command = "minikube addons enable ${each.value} --profile ${var.profile}"
  }

  depends_on = [terraform_data.cluster]
}
