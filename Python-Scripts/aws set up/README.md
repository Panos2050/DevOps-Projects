# Setup: ALB + EC2 (httpd) with boto3

This project contains a Python script that launches an **EC2 instance** with Apache `httpd` installed, then creates an **Application Load Balancer (ALB)** and registers the instance to it.

---

## 🔑 Prerequisites

Before running the script, make sure you have the following ready:

### 1. AWS CLI & Credentials
- Install the AWS CLI and configure your credentials:
  ```bash
  aws configure

    Or set environment variables:

    export AWS_ACCESS_KEY_ID=your_key
    export AWS_SECRET_ACCESS_KEY=your_secret
    export AWS_DEFAULT_REGION=us-east-1

2. Python Dependencies

Install required packages:

pip install boto3

3. Key Pair

    Create an EC2 Key Pair in the AWS Console → EC2 → Key Pairs.

    Save the .pem file to your machine.

    Use the key name in the script (e.g., my-keypair).

4. Amazon Linux 2 AMI

Find the latest Amazon Linux 2 AMI ID for your region:

aws ec2 describe-images \
    --owners amazon \
    --filters "Name=name,Values=amzn2-ami-hvm-*-x86_64-gp2" \
    --query "Images[*].[ImageId,CreationDate]" \
    --output text | sort -k2 -r | head -n1

Example (us-east-1): ami-0c55b159cbfafe1f0
5. VPC & Subnets

    You need at least two subnets in different Availability Zones.

    List subnets:

    aws ec2 describe-subnets --query 'Subnets[*].[SubnetId,AvailabilityZone]' --output table

6. Security Group

    Create or reuse a Security Group.

    Must allow inbound:

        Port 80 (HTTP) from 0.0.0.0/0

        Port 22 (SSH) if you want to log in

Example:

aws ec2 create-security-group --group-name httpd-sg --description "Allow HTTP and SSH"
aws ec2 authorize-security-group-ingress --group-name httpd-sg --protocol tcp --port 80 --cidr 0.0.0.0/0
aws ec2 authorize-security-group-ingress --group-name httpd-sg --protocol tcp --port 22 --cidr 0.0.0.0/0

How to Run

In your Python script, edit the usage section:

setup_alb_with_new_instance(
    ami_id='ami-xxxxxxxx',                   # Amazon Linux 2 AMI for your region
    instance_type='t2.micro',
    key_name='my-keypair',                   # Your key pair name
    subnet_ids=['subnet-xxxxxx1', 'subnet-xxxxxx2'],  # Two subnets in different AZs
    security_group_id='sg-xxxxxxxx',         # Security group ID
    alb_name='toolplate-alb',
    tg_name='toolplate-tg'
)

Run the script:

python your_script.py
