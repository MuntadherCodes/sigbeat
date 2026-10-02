variable "do_token" {
  description = "DigitalOcean API token (export TF_VAR_do_token=...)"
  type        = string
  sensitive   = true
}

variable "region" {
  type    = string
  default = "fra1"
}

variable "vpc_cidr" {
  description = "Kill-test VPC. Ansible passes it to the campaign roles as private_net_cidr (chrony on c0 serves only this range)"
  type        = string
  default     = "10.130.0.0/20"
}

variable "image" {
  description = "Same image as the campaign droplets (Ubuntu 24.04: same kernel under the counters the test checks)"
  type        = string
  default     = "ubuntu-24-04-x64"
}

variable "ssh_key_name" {
  description = "Name of the SSH key already uploaded to DigitalOcean"
  type        = string
}

variable "ssh_user" {
  description = "Remote user of the kill-test tools (paths.ssh_user in killtest.yaml). The campaign runs everything as root"
  type        = string
  default     = "root"
}

variable "ssh_allow_cidrs" {
  description = "Where SSH may come from (your laptop's public IP /32 is best)"
  type        = list(string)
  default     = ["0.0.0.0/0", "::/0"]
}

variable "shared_nodes" {
  type    = list(string)
  default = ["n01", "n02", "n03"]
}

variable "dedicated_nodes" {
  type    = list(string)
  default = ["d01", "d02", "d03"]
}

variable "shared_size" {
  description = "Shared-CPU arm: the campaign hardware"
  type        = string
  default     = "s-2vcpu-4gb"
}

variable "dedicated_size" {
  description = "Dedicated-CPU arm: same vCPUs and RAM; 50 GB disk for the 20 GB loop file (PREREG.md A8; the plan had c-2)"
  type        = string
  default     = "c2-2vcpu-4gb"
}

variable "loadgen_shared" {
  type    = string
  default = "w1"
}

variable "loadgen_dedicated" {
  type    = string
  default = "w2"
}

variable "loadgen_size" {
  type    = string
  default = "s-4vcpu-8gb"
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
