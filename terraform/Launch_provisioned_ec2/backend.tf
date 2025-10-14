# Configure the backend for Terraform state storage
# You need to create the S3 bucket manually before using this configuration

terraform {
  backend "s3" {
    bucket = "terraformstate2344"
    key    = "terraform/backend"
    region = "us-east-1"
  }
}