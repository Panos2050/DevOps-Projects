# Define variables for AWS region, availability zone, SSH user, and AMI IDs

variable "region" {
  description = "The AWS region to deploy resources in"
  type        = string
  default     = "us-east-1"
}

variable "zone1" {
  description = "The availability zone to deploy resources in"
  type        = string
  default     = "us-east-1a"
}

variable "webuser" {
  description = "The user to ssh into the instance"
  type        = string
  default     = "ubuntu"
}

variable "amiID" {
  description = "The AMI ID to use for the instance"
  type        = map(any)
  default = {
    us-east-2 = "ami-0cfde0ea8edd312d4"
    us-east-1 = "ami-0360c520857e3138f"
  }
}