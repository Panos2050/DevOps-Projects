# Create an EC2 key pair

resource "aws_key_pair" "dove-key" {
  key_name   = "dove-key"
  public_key = "ssh-ed25519 AAAAC3NzaC1lZDI1NTE5AAAAIED6Ui3R5Dy5xgl1nv5mYs7gr9SiBjmBIYx+N5sKUzaj panos@panos-K55A"
}