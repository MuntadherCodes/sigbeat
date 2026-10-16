variable "do_token" {
  description = "DigitalOcean API token (export TF_VAR_do_token=...)"
  type        = string
  sensitive   = true
}

variable "region" {
  type    = string
  default = "lon1"   # A10 Deviations, 16 Oct 2026: c2-2vcpu-4gb no longer offered in fra1
}

variable "vpc_cidr" {
  description = "Confirmatory-test VPC, apart from the kill test's 10.130.0.0/20. Ansible passes it to the campaign roles as private_net_cidr"
  type        = string
  default     = "10.131.0.0/20"
}

variable "image" {
  description = "Same image as the kill test and the campaign (Ubuntu 24.04)"
  type        = string
  default     = "ubuntu-24-04-x64"
}

variable "ssh_key_name" {
  description = "Name of the SSH key already uploaded to DigitalOcean"
  type        = string
}

variable "ssh_key_fingerprint" {
  description = "The key's MD5 fingerprint (DigitalOcean accepts it in place of the key's ID); set, the plan needs no API lookup"
  type        = string
  default     = null
}

variable "ssh_user" {
  description = "Remote user of the tools (paths.ssh_user in confirm.yaml). The campaign runs everything as root"
  type        = string
  default     = "root"
}

variable "ssh_allow_cidrs" {
  description = "Where SSH may come from (A10 9.7: check your public IP against this before provisioning)"
  type        = list(string)
}

variable "nodes" {
  description = "A10 section 7: one arm of six dedicated nodes"
  type        = list(string)
  default     = ["d01", "d02", "d03", "d04", "d05", "d06"]
  validation {
    condition     = length(var.nodes) == 6
    error_message = "A10 fixes six Cassandra nodes."
  }
}

variable "node_size" {
  description = "c2-2vcpu-4gb: dedicated vCPU, 4 GB, 50 GB disk for the 25 GiB loop file (A10 section 7)"
  type        = string
  default     = "c2-2vcpu-4gb"
}

variable "loadgen" {
  type    = string
  default = "w1"
}

variable "loadgen_size" {
  description = "s-4vcpu-8gb; resized to c-4 before the healthy run if its CPU passes 0.70 at the 95% step (pre-agreed in A10, costs money: the user's go)"
  type        = string
  default     = "s-4vcpu-8gb"
}

variable "controller" {
  type    = string
  default = "c0"
}

variable "controller_size" {
  type    = string
  default = "s-1vcpu-2gb"
}

variable "ansible_user" {
  description = "User Ansible connects as (root, as in the campaign)"
  type        = string
  default     = "root"
}
