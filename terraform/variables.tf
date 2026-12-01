variable "profile" {
  description = "Minikube profile name for this capstone cluster."
  type        = string
  default     = "linkpulse-capstone"
}

variable "kubernetes_version" {
  description = "Kubernetes version pinned for reproducible clusters."
  type        = string
  default     = "v1.31.0"
}

variable "cpus" {
  type    = number
  default = 2
}

variable "memory" {
  description = "Memory assigned to the cluster, e.g. 4096mb."
  type        = string
  default     = "4096mb"
}

variable "driver" {
  description = "Minikube driver: docker, hyperkit or qemu."
  type        = string
  default     = "docker"
}

variable "addons" {
  description = "Addons enabled after the cluster is running."
  type        = list(string)
  default     = ["ingress", "metrics-server"]
}
