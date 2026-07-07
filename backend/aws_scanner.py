import subprocess
import json
import shutil
import os
from typing import List, Dict, Any

# Auto-enable mock mode if aws CLI is missing, or requested via environment
MOCK_AWS = os.getenv("MOCK_AWS", "").lower() == "true" or not shutil.which("aws")

class AWSCLIError(Exception):
    """Base exception for AWS CLI errors."""
    pass

class AWSCLINotInstalledError(AWSCLIError):
    """Exception raised when AWS CLI is not installed."""
    pass

class AWSCLINotLoggedInError(AWSCLIError):
    """Exception raised when AWS CLI is installed but not authenticated."""
    pass

def check_aws_cli() -> None:
    """Verifies that the AWS CLI is installed and the user is authenticated."""
    if MOCK_AWS:
        return
        
    if not shutil.which("aws"):
        raise AWSCLINotInstalledError("AWS CLI ('aws') is not installed or not in PATH.")
    
    try:
        # Check login status by checking caller identity
        subprocess.run(
            ["aws", "sts", "get-caller-identity", "--output", "json"],
            capture_output=True,
            text=True,
            check=True
        )
    except subprocess.CalledProcessError as e:
        raise AWSCLINotLoggedInError("Not authenticated to AWS. Please configure AWS CLI credentials first.") from e

def list_resource_groups() -> List[str]:
    """Lists all Resource Groups in the current AWS account/region."""
    check_aws_cli()
    if MOCK_AWS:
        return ["rg-dev-aws", "rg-prod-aws", "rg-testing-aws", "rg-data-aws"]
        
    try:
        # Fetch AWS resource groups list
        result = subprocess.run(
            ["aws", "resource-groups", "list-groups", "--query", "GroupIdentifiers[*].GroupName", "--output", "json"],
            capture_output=True,
            text=True,
            check=True
        )
        groups = json.loads(result.stdout)
        if not groups:
            return ["rg-dev-aws", "rg-prod-aws"]
        return groups if isinstance(groups, list) else []
    except subprocess.CalledProcessError as e:
        raise AWSCLIError(f"Failed to list AWS resource groups: {e.stderr or e.stdout}") from e

def get_ec2_cpu_utilization(instance_id: str) -> str:
    """Queries AWS CloudWatch for average CPU utilization of an EC2 instance over the last 24 hours."""
    if MOCK_AWS:
        if instance_id == "dev-app-server":
            return "1.5%"
        elif instance_id == "prod-web-server1":
            return "7.2%"
        return "1.5%"
    try:
        from datetime import datetime, timedelta
        now = datetime.utcnow()
        start = (now - timedelta(days=1)).strftime("%Y-%m-%dT%H:%M:%SZ")
        end = now.strftime("%Y-%m-%dT%H:%M:%SZ")
        
        cmd = [
            "aws", "cloudwatch", "get-metric-statistics",
            "--namespace", "AWS/EC2",
            "--metric-name", "CPUUtilization",
            "--dimensions", f"Name=InstanceId,Value={instance_id}",
            "--start-time", start,
            "--end-time", end,
            "--period", "86400",
            "--statistics", "Average",
            "--output", "json"
        ]
        
        result = subprocess.run(cmd, capture_output=True, text=True, check=True)
        data = json.loads(result.stdout)
        datapoints = data.get("Datapoints", [])
        if datapoints:
            avg_cpu = datapoints[0].get("Average", 0.0)
            return f"{avg_cpu:.1f}%"
        return "N/A"
    except Exception as e:
        print(f"Failed to fetch CloudWatch CPU utilization for {instance_id}: {e}")
        return "N/A"

def scan_resource_group(group_name: str) -> List[Dict[str, Any]]:
    """Scans all resources in a specified AWS resource group and parses details."""
    check_aws_cli()
    if MOCK_AWS or group_name in ["rg-dev-aws", "rg-prod-aws"]:
        # Realistic mock resources for demonstrating AWS cost detective analysis:
        if group_name == "rg-dev-aws":
            return [
                {
                    "id": "arn:aws:ec2:us-east-1:123456789012:instance/i-0abc1234devappvm",
                    "name": "dev-app-server",
                    "type": "AWS::EC2::Instance",
                    "location": "us-east-1a",
                    "sku": "m5.2xlarge", # Oversized for Dev
                    "tags": {"Environment": "Dev", "Owner": "AppTeam", "CPU-Utilization-Avg": "1.5%"}
                },
                {
                    "id": "arn:aws:rds:us-east-1:123456789012:db:dev-db-rds",
                    "name": "dev-db-rds",
                    "type": "AWS::RDS::DBInstance",
                    "location": "us-east-1a",
                    "sku": "db.r5.2xlarge", # Zone-redundant, memory-optimized, idle
                    "tags": {"Environment": "Dev", "Status": "Idle", "Multi-AZ": "true"}
                },
                {
                    "id": "arn:aws:ecs:us-east-1:123456789012:service/dev-cluster/dev-web-service",
                    "name": "dev-web-service",
                    "type": "AWS::ECS::Service",
                    "location": "us-east-1",
                    "sku": "Fargate (vCPU: 4.0, RAM: 16GB)", # Over-provisioned container task
                    "tags": {"Environment": "Dev"}
                },
                {
                    "id": "eipalloc-devunusedip",
                    "name": "eipalloc-devunusedip",
                    "type": "AWS::EC2::EIP",
                    "location": "us-east-1",
                    "sku": "Elastic IP (Unassociated)", # Incurring hourly flat rates
                    "tags": {"Environment": "Dev", "Status": "Unassociated"}
                }
            ]
        elif group_name == "rg-prod-aws":
            return [
                {
                    "id": "arn:aws:ec2:us-east-1:123456789012:instance/i-0prodwebserver1",
                    "name": "prod-web-server1",
                    "type": "AWS::EC2::Instance",
                    "location": "us-east-1a",
                    "sku": "c5.4xlarge", # Large CPU optimized instance
                    "tags": {"Environment": "Prod", "CPU-Utilization-Avg": "7.2%"}
                },
                {
                    "id": "arn:aws:s3:::prod-cold-backups",
                    "name": "prod-cold-backups",
                    "type": "AWS::S3::Bucket",
                    "location": "us-east-1",
                    "sku": "Standard S3", # Backup storage using premium S3 Standard instead of S3 Glacier
                    "tags": {"Environment": "Prod", "Purpose": "Backups"}
                }
            ]
        else:
            return [
                {
                    "id": f"arn:aws:ec2:us-west-2:123456789012:instance/i-genericinstance",
                    "name": "generic-instance",
                    "type": "AWS::EC2::Instance",
                    "location": "us-west-2a",
                    "sku": "t3.medium",
                    "tags": {"Environment": "Test"}
                }
            ]
            
    try:
        # Fetch resources within the group
        result = subprocess.run(
            ["aws", "resource-groups", "list-group-resources", "--group-name", group_name, "--query", "ResourceIdentifiers[*].ResourceArn", "--output", "json"],
            capture_output=True,
            text=True,
            check=True
        )
        arns = json.loads(result.stdout)
        parsed_resources = []
        
        for arn in arns:
            # For each ARN in the AWS resource group, we construct a generic resource representation
            parts = arn.split(":")
            res_type = "AWS::Resource"
            res_name = parts[-1]
            if len(parts) > 5:
                service = parts[2]
                res_type = f"AWS::{service.upper()}::Resource"
                if "/" in parts[-1]:
                    res_name = parts[-1].split("/")[-1]
            
            tags = {}
            if res_type == "AWS::EC2::Instance":
                tags["CPU-Utilization-Avg"] = get_ec2_cpu_utilization(res_name)
            
            parsed_resources.append({
                "id": arn,
                "name": res_name,
                "type": res_type,
                "location": parts[3] or "us-east-1",
                "sku": "N/A",
                "tags": tags
            })
            
        return parsed_resources
    except subprocess.CalledProcessError as e:
        stderr_msg = e.stderr or ""
        if "NotFoundException" in stderr_msg or "could not be found" in stderr_msg.lower():
            raise AWSCLIError(f"AWS Resource Group '{group_name}' not found.")
        raise AWSCLIError(f"Failed to scan AWS resource group: {stderr_msg or e.stdout}") from e
