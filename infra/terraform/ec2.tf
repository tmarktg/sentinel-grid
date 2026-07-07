locals {
  ecr_registry = "${data.aws_caller_identity.current.account_id}.dkr.ecr.${var.aws_region}.amazonaws.com"
}

resource "aws_instance" "app" {
  ami                    = data.aws_ami.al2023.id
  instance_type          = var.instance_type
  subnet_id              = data.aws_subnets.default.ids[0]
  vpc_security_group_ids = [aws_security_group.app.id]
  iam_instance_profile   = aws_iam_instance_profile.instance.name

  # EC2 instances don't get a real disk to persist a Postgres data directory
  # by default -- size the root volume up from the AMI's minimal default so
  # TimescaleDB's data has real room to grow rather than filling the disk.
  root_block_device {
    # The AL2023 AMI's snapshot requires at least 30GB; 30GB is also
    # exactly the free-tier EBS allowance, so this stays free-tier eligible.
    volume_size = 30
    volume_type = "gp3"
  }

  user_data = templatefile("${path.module}/templates/user_data.sh.tpl", {
    docker_compose_b64    = base64encode(file("${path.module}/../docker-compose.prod.yml"))
    db_password_parameter = aws_ssm_parameter.db_password.name
    aws_region            = var.aws_region
    ecr_registry          = local.ecr_registry
  })

  tags = {
    Name = "${var.project}-app"
  }
}

resource "aws_eip" "app" {
  instance = aws_instance.app.id
  domain   = "vpc"

  tags = {
    Name = "${var.project}-app"
  }
}
