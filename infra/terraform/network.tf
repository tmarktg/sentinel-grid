data "aws_vpc" "default" {
  default = true
}

# Not every AZ in a region supports every instance type/account combination
# (e.g. t3.micro isn't offered in every AZ for every account) -- filter
# subnets down to AZs that actually support var.instance_type instead of
# hardcoding a specific AZ list that could break in another account/region.
data "aws_ec2_instance_type_offerings" "available" {
  filter {
    name   = "instance-type"
    values = [var.instance_type]
  }
  location_type = "availability-zone"
}

data "aws_subnets" "default" {
  filter {
    name   = "vpc-id"
    values = [data.aws_vpc.default.id]
  }
  filter {
    name   = "availability-zone"
    values = data.aws_ec2_instance_type_offerings.available.locations
  }
}

data "aws_ami" "al2023" {
  most_recent = true
  owners      = ["amazon"]

  filter {
    name   = "name"
    values = ["al2023-ami-*-x86_64"]
  }
}

# No inbound SSH: instance access is via SSM Session Manager (see ADR 0006),
# so there's no SSH surface to open in the first place.
resource "aws_security_group" "app" {
  name        = "${var.project}-app"
  description = "Sentinel-Grid app instance: inbound frontend/API/ingestion/notifier only"
  vpc_id      = data.aws_vpc.default.id

  ingress {
    description = "frontend"
    from_port   = 80
    to_port     = 80
    protocol    = "tcp"
    cidr_blocks = [var.allowed_http_cidr]
  }

  ingress {
    description = "api"
    from_port   = 8000
    to_port     = 8000
    protocol    = "tcp"
    cidr_blocks = [var.allowed_http_cidr]
  }

  ingress {
    description = "ingestion"
    from_port   = 8001
    to_port     = 8001
    protocol    = "tcp"
    cidr_blocks = [var.allowed_http_cidr]
  }

  ingress {
    description = "notifier"
    from_port   = 8002
    to_port     = 8002
    protocol    = "tcp"
    cidr_blocks = [var.allowed_http_cidr]
  }

  egress {
    description = "all outbound (image pulls, package installs, SSM, CloudWatch)"
    from_port   = 0
    to_port     = 0
    protocol    = "-1"
    cidr_blocks = ["0.0.0.0/0"]
  }

  tags = {
    Name = "${var.project}-app"
  }
}
