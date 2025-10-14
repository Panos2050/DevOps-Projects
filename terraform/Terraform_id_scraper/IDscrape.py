import boto3

def check_ami_exists(ami_id, region="us-east-1"):
    ec2 = boto3.client("ec2", region_name=region)
    try:
        response = ec2.describe_images(ImageIds=[ami_id])
        if response["Images"]:
            print(f"✅ AMI {ami_id} exists in {region}")
            return True
    except ec2.exceptions.ClientError as e:
        if "InvalidAMIID.NotFound" in str(e):
            print(f"❌ AMI {ami_id} does NOT exist in {region}")
            return False
        raise
    return False

if __name__ == "__main__":
    ami_id = "ami-03c89b290c1f0cf4e"
    check_ami_exists(ami_id)
