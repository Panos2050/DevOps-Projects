import boto3
import requests
import time
import botocore

# -------------------------
# Discover Default VPC + Subnets
# -------------------------
def get_default_vpc_and_subnets(region_name="us-east-1"):
    ec2 = boto3.client("ec2", region_name=region_name)

    # Find default VPC
    vpcs = ec2.describe_vpcs(Filters=[{"Name": "isDefault", "Values": ["true"]}])["Vpcs"]
    if not vpcs:
        raise Exception("No default VPC found in this region!")
    vpc_id = vpcs[0]["VpcId"]

    # Get subnets with AZ info
    subnets = ec2.describe_subnets(Filters=[{"Name": "vpc-id", "Values": [vpc_id]}])["Subnets"]

    # Filter only available subnets for t3.micro
    available_subnets = [s["SubnetId"] for s in subnets if not s["AvailabilityZone"].endswith("e")]

    print(f"✅ Default VPC ID: {vpc_id}")
    print(f"✅ Subnet IDs: {available_subnets}")
    return vpc_id, available_subnets

# -------------------------
# Key Pair
# -------------------------
def create_key_pair(key_name, region_name='us-east-1', save_to_file=True):
    ec2 = boto3.client('ec2', region_name=region_name)
    try:
        response = ec2.create_key_pair(KeyName=key_name)
        private_key = response['KeyMaterial']
        if save_to_file:
            with open(f"{key_name}.pem", 'w') as f:
                f.write(private_key)
            print(f"🔑 Key pair '{key_name}' created and saved to {key_name}.pem")
        return private_key
    except botocore.exceptions.ClientError as e:
        if "InvalidKeyPair.Duplicate" in str(e):
            print(f"⚠️ Key pair '{key_name}' already exists. Reusing it.")
            return None
        raise

# -------------------------
# Security Group
# -------------------------
def create_security_group(group_name, description, vpc_id, region_name='us-east-1'):
    ec2 = boto3.client('ec2', region_name=region_name)
    try:
        response = ec2.create_security_group(GroupName=group_name, Description=description, VpcId=vpc_id)
        sg_id = response['GroupId']
        my_ip = requests.get('https://api.ipify.org').text + '/32'
        ec2.authorize_security_group_ingress(
            GroupId=sg_id,
            IpPermissions=[
                {'IpProtocol': 'tcp', 'FromPort': 22, 'ToPort': 22, 'IpRanges': [{'CidrIp': my_ip}]},
                {'IpProtocol': 'tcp', 'FromPort': 80, 'ToPort': 80, 'IpRanges': [{'CidrIp': '0.0.0.0/0'}]}
            ]
        )
        print(f"🛡️ Security group '{group_name}' created with ID {sg_id}")
        return sg_id
    except botocore.exceptions.ClientError as e:
        if "InvalidGroup.Duplicate" in str(e):
            existing = ec2.describe_security_groups(Filters=[{"Name": "group-name", "Values": [group_name]}, {"Name": "vpc-id", "Values": [vpc_id]}])
            sg_id = existing["SecurityGroups"][0]["GroupId"]
            print(f"⚠️ Security group '{group_name}' already exists. Reusing ID {sg_id}")
            return sg_id
        raise

# -------------------------
# EC2 Instance
# -------------------------
def launch_ec2_instance(key_name, security_group_id, subnet_id, region_name='us-east-1'):
    ec2 = boto3.resource('ec2', region_name=region_name)
    user_data_script = """#!/bin/bash
    yum update -y
    yum install -y httpd unzip curl
    systemctl start httpd
    systemctl enable httpd
    cd /var/www/html
    curl -L https://www.tooplate.com/zip-templates/2141_minimal_white.zip -o template.zip
    unzip -o template.zip
    rm -f template.zip
    chown -R apache:apache /var/www/html
    chmod -R 755 /var/www/html
    systemctl restart httpd
    """
    instances = ec2.create_instances(
        ImageId='ami-0c101f26f147fa7fd',
        InstanceType='t3.micro',
        KeyName=key_name,
        SecurityGroupIds=[security_group_id],
        SubnetId=subnet_id,
        MinCount=1,
        MaxCount=1,
        UserData=user_data_script,
        TagSpecifications=[{'ResourceType': 'instance', 'Tags':[{'Key':'Name','Value':'WebServer'}]}]
    )
    instance = instances[0]
    print(f"🚀 EC2 instance '{instance.id}' launched. Waiting until running...")
    instance.wait_until_running()
    instance.reload()
    print(f"✅ Instance {instance.id} running with public IP {instance.public_ip_address}")
    return instance.id

# -------------------------
# ALB
# -------------------------
def create_alb_and_register_instance(name_prefix, vpc_id, subnet_ids, instance_id, region_name='us-east-1'):
    elbv2 = boto3.client('elbv2', region_name=region_name)
    ec2 = boto3.client('ec2', region_name=region_name)

    # ALB Security Group
    try:
        alb_sg = ec2.create_security_group(GroupName=f"{name_prefix}-alb-sg", Description="ALB SG", VpcId=vpc_id)['GroupId']
        ec2.authorize_security_group_ingress(GroupId=alb_sg, IpPermissions=[{'IpProtocol':'tcp','FromPort':80,'ToPort':80,'IpRanges':[{'CidrIp':'0.0.0.0/0'}]}])
        print(f"🛡️ ALB Security Group created with ID {alb_sg}")
    except botocore.exceptions.ClientError as e:
        if "InvalidGroup.Duplicate" in str(e):
            existing = ec2.describe_security_groups(Filters=[{"Name":"group-name","Values":[f"{name_prefix}-alb-sg"]},{"Name":"vpc-id","Values":[vpc_id]}])
            alb_sg = existing["SecurityGroups"][0]["GroupId"]
            print(f"⚠️ ALB Security Group already exists. Reusing ID {alb_sg}")
        else:
            raise

    # Target Group
    tg_response = elbv2.create_target_group(Name=f"{name_prefix}-tg", Protocol='HTTP', Port=80, VpcId=vpc_id, TargetType='instance')
    tg_arn = tg_response['TargetGroups'][0]['TargetGroupArn']

    # Register instance
    elbv2.register_targets(TargetGroupArn=tg_arn, Targets=[{'Id':instance_id}])

    # Load Balancer
    alb_response = elbv2.create_load_balancer(Name=f"{name_prefix}-alb", Subnets=subnet_ids, SecurityGroups=[alb_sg], Scheme='internet-facing', Type='application', IpAddressType='ipv4')
    alb_arn = alb_response['LoadBalancers'][0]['LoadBalancerArn']
    alb_dns = alb_response['LoadBalancers'][0]['DNSName']

    # Listener
    elbv2.create_listener(LoadBalancerArn=alb_arn, Protocol='HTTP', Port=80, DefaultActions=[{'Type':'forward','TargetGroupArn':tg_arn}])
    print(f"🌐 ALB created: {alb_dns}")
    return alb_dns

# -------------------------
# Full Stack Setup
# -------------------------
def setup_full_stack(name_prefix, key_name, region_name='us-east-1'):
    vpc_id, subnet_ids = get_default_vpc_and_subnets(region_name)
    create_key_pair(key_name, region_name)
    sg_id = create_security_group(f"{name_prefix}-sg", "Allow SSH/HTTP", vpc_id, region_name)
    instance_id = launch_ec2_instance(key_name, sg_id, subnet_ids[0], region_name)
    alb_dns = create_alb_and_register_instance(name_prefix, vpc_id, subnet_ids, instance_id, region_name)
    print(f"✅ Setup complete. Access your app at http://{alb_dns}")
    return alb_dns

# -------------------------
# Cleanup Function
# -------------------------
def cleanup_full_stack(name_prefix, key_name, region_name='us-east-1'):
    ec2_client = boto3.client('ec2', region_name=region_name)
    elbv2_client = boto3.client('elbv2', region_name=region_name)

    # Delete ALB and Target Group
    try:
        lbs = elbv2_client.describe_load_balancers(Names=[f"{name_prefix}-alb"])['LoadBalancers']
        if lbs:
            lb_arn = lbs[0]['LoadBalancerArn']
            listeners = elbv2_client.describe_listeners(LoadBalancerArn=lb_arn)['Listeners']
            for listener in listeners:
                elbv2_client.delete_listener(ListenerArn=listener['ListenerArn'])
            elbv2_client.delete_load_balancer(LoadBalancerArn=lb_arn)
            print(f"🗑️ Deleted ALB {name_prefix}-alb")
            tgs = elbv2_client.describe_target_groups(Names=[f"{name_prefix}-tg"])['TargetGroups']
            for tg in tgs:
                elbv2_client.delete_target_group(TargetGroupArn=tg['TargetGroupArn'])
                print(f"🗑️ Deleted Target Group {tg['TargetGroupName']}")
    except elbv2_client.exceptions.LoadBalancerNotFoundException:
        print("⚠️ ALB not found, skipping deletion.")

    # Terminate EC2 instances
    try:
        instances = ec2_client.describe_instances(Filters=[{'Name':'tag:Name','Values':['WebServer']}])['Reservations']
        instance_ids = [i['InstanceId'] for r in instances for i in r['Instances']]
        if instance_ids:
            ec2_client.terminate_instances(InstanceIds=instance_ids)
            print(f"🗑️ Terminating EC2 instances: {instance_ids}")
            waiter = ec2_client.get_waiter('instance_terminated')
            waiter.wait(InstanceIds=instance_ids)
            print("✅ EC2 instances terminated.")
    except Exception as e:
        print(f"⚠️ Error terminating EC2 instances: {e}")

    # Delete Security Groups
    for sg_name in [f"{name_prefix}-sg", f"{name_prefix}-alb-sg"]:
        try:
            sgs = ec2_client.describe_security_groups(Filters=[{'Name':'group-name','Values':[sg_name]}])['SecurityGroups']
            for sg in sgs:
                ec2_client.delete_security_group(GroupId=sg['GroupId'])
                print(f"🗑️ Deleted Security Group {sg_name}")
        except Exception as e:
            print(f"⚠️ Could not delete security group {sg_name}: {e}")

    # Delete Key Pair
    try:
        ec2_client.delete_key_pair(KeyName=key_name)
        print(f"🗑️ Deleted Key Pair {key_name}")
    except Exception as e:
        print(f"⚠️ Could not delete key pair {key_name}: {e}")

# -------------------------
# Main
# -------------------------
if __name__ == "__main__":
    # ⚡ Setup
    # alb_dns = setup_full_stack(name_prefix="myapp", key_name="my-auto-key", region_name="us-east-1")
    
    # # ⚡ Optional Cleanup
    cleanup_full_stack("myapp", "my-auto-key", "us-east-1")
