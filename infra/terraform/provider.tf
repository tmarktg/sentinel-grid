provider "aws" {
  region = var.aws_region

  default_tags {
    tags = {
      Project   = "sentinel-grid"
      ManagedBy = "terraform"
    }
  }
}
