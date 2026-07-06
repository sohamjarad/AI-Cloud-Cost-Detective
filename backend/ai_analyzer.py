import os
import json
from typing import List, Dict, Any
from openai import OpenAI

class OpenAIKeyMissingError(Exception):
    """Exception raised when OpenAI API Key is missing."""
    pass

class OpenAIAPIError(Exception):
    """Exception raised when OpenAI API calls fail."""
    pass

def generate_mock_analysis(resources: List[Dict[str, Any]], resource_group: str) -> Dict[str, Any]:
    """Generates realistic mock AWS cost optimization insights for demo purposes."""
    issues = []
    total_savings = 0.0

    if resource_group == "rg-dev-aws":
        issues = [
            {
                "resource_name": "dev-app-server",
                "resource_type": "AWS::EC2::Instance",
                "severity": "high",
                "description": "EC2 instance is configured as m5.2xlarge (8 vCPUs, 32 GiB RAM) but averages less than 2% CPU utilization. This is heavily over-provisioned for dev workloads.",
                "estimated_savings": "$140.00",
                "fix_command": "aws ec2 modify-instance-attribute --instance-id i-0abc1234devappvm --instance-type t3.medium"
            },
            {
                "resource_name": "dev-db-rds",
                "resource_type": "AWS::RDS::DBInstance",
                "severity": "medium",
                "description": "RDS PostgreSQL instance is running on db.r5.2xlarge with Multi-AZ high availability enabled. In a development environment, memory-optimized DB classes and secondary replication nodes are idle and unnecessary.",
                "estimated_savings": "$220.00",
                "fix_command": "aws rds modify-db-instance --db-instance-identifier dev-db-rds --db-instance-class db.t3.medium --no-multi-az --apply-immediately"
            },
            {
                "resource_name": "dev-web-service",
                "resource_type": "AWS::ECS::Service",
                "severity": "high",
                "description": "ECS Fargate tasks are configured with 4.0 vCPUs and 16 GB memory allocation. The task averages less than 5% resource utilization. Consider scaling down tasks.",
                "estimated_savings": "$110.00",
                "fix_command": "aws ecs update-service --cluster dev-cluster --service dev-web-service --task-definition dev-web-service-small"
            },
            {
                "resource_name": "eipalloc-devunusedip",
                "resource_type": "AWS::EC2::EIP",
                "severity": "low",
                "description": "An Elastic IP (EIP) address is allocated to your account but is not associated with any running network interface or EC2 instance, incurring hourly idle rates.",
                "estimated_savings": "$3.60",
                "fix_command": "aws ec2 release-address --allocation-id eipalloc-devunusedip"
            }
        ]
        total_savings = 473.60
    elif resource_group == "rg-prod-aws":
        issues = [
            {
                "resource_name": "prod-web-server1",
                "resource_type": "AWS::EC2::Instance",
                "severity": "medium",
                "description": "Compute-optimized EC2 instance c5.4xlarge has a historical CPU utilization of under 8%. Consider resizing to c5.xlarge or migrating to t3.xlarge burstable types.",
                "estimated_savings": "$290.00",
                "fix_command": "aws ec2 modify-instance-attribute --instance-id i-0prodwebserver1 --instance-type c5.xlarge"
            },
            {
                "resource_name": "prod-cold-backups",
                "resource_type": "AWS::S3::Bucket",
                "severity": "low",
                "description": "S3 bucket is configured with S3 Standard storage, but the access pattern indicates it is only used for cold backups. Moving backups to S3 Glacier Deep Archive saves significant storage fees.",
                "estimated_savings": "$85.00",
                "fix_command": "aws s3api put-bucket-lifecycle-configuration --bucket prod-cold-backups --lifecycle-configuration '{\"Rules\":[{\"ID\":\"MoveToGlacier\",\"Status\":\"Enabled\",\"Filter\":{},\"Transitions\":[{\"Days\":30,\"StorageClass\":\"DEEP_ARCHIVE\"}]}]}'"
            }
        ]
        total_savings = 375.00
    else:
        # Fallback generic AWS issues
        instance_id = next((r.get("id", "i-xxxxxx") for r in resources if "EC2" in r.get("type", "")), "i-xxxxxx")
        instance_name = next((r.get("name", "generic-instance") for r in resources if "EC2" in r.get("type", "")), "generic-instance")
        issues = [
            {
                "resource_name": instance_name,
                "resource_type": "AWS::EC2::Instance",
                "severity": "low",
                "description": f"The EC2 instance '{instance_name}' has no active instance tags or auto-stop schedules, suggesting potential waste.",
                "estimated_savings": "$35.00",
                "fix_command": f"aws ec2 create-tags --resources {instance_id} --tags Key=CostCenter,Value=Default"
            }
        ]
        total_savings = 35.00

    return {
        "summary": f"Demo Mode Cost Analysis for AWS resource group '{resource_group}'. These insights are generated using simulated AWS recommendations matching your scan layout.",
        "estimated_monthly_savings": f"${total_savings:.2f}",
        "issues": issues
    }

def analyze_resources(resources: List[Dict[str, Any]], resource_group: str) -> Dict[str, Any]:
    """
    Sends the list of resources to OpenAI GPT-4o for cost analysis.
    Returns a structured dictionary with analysis results.
    """
    api_key = os.getenv("OPENAI_API_KEY")
    is_missing = not api_key or api_key == "your_openai_api_key_here" or api_key.strip() == ""
    
    if is_missing:
        print("OpenAI API Key is missing. Generating simulated AWS cost analysis for demo/testing.")
        return generate_mock_analysis(resources, resource_group)
    
    try:
        client = OpenAI(api_key=api_key)
        
        # Check if there are no resources to analyze
        if not resources:
            return {
                "summary": f"No resources found in AWS resource group '{resource_group}'. Nothing to analyze.",
                "estimated_monthly_savings": "$0.00",
                "issues": []
            }
            
        # Prepare clean resource data for prompt representation to save tokens
        resources_summary = []
        for r in resources:
            resources_summary.append({
                "name": r.get("name"),
                "type": r.get("type"),
                "location": r.get("location"),
                "sku": r.get("sku"),
                "tags": r.get("tags")
            })
            
        system_prompt = (
            "You are an expert cloud cost optimization architect specializing in Amazon Web Services (AWS).\n"
            "Your task is to analyze the provided list of AWS resources in a resource group/tag list and identify cost-saving opportunities.\n"
            "Analyze the resources for:\n"
            "1. Over-provisioning (e.g., EC2 instances or RDS databases that are unnecessarily large)\n"
            "2. Unused or idle resources (e.g., unassociated Elastic IPs, unattached EBS volumes)\n"
            "3. Misconfigurations (e.g., wrong database instance classes, missing scaling policies, no S3 lifecycle transitions)\n"
            "4. Cost optimization opportunities (e.g., moving to cheaper instance families like T3/Graviton, using spot instances)\n\n"
            "You MUST return your response as a JSON object matching the following structure:\n"
            "{\n"
            '  "summary": "High-level summary of the cost analysis and key findings.",\n'
            '  "estimated_monthly_savings": "$XX.XX",\n'
            '  "issues": [\n'
            "    {\n"
            '      "resource_name": "Name of the resource",\n'
            '      "resource_type": "Type of the resource (e.g. AWS::EC2::Instance)",\n'
            '      "severity": "high" | "medium" | "low",\n'
            '      "description": "Explanation of the cost issue and why it is a problem.",\n'
            '      "estimated_savings": "$XX.XX",\n'
            '      "fix_command": "A valid, actionable AWS CLI command to resolve or investigate the issue."\n'
            "    }\n"
            "  ]\n"
            "}\n"
            "Ensure the fix_command field has realistic and useful AWS CLI commands, referring to parameters like --instance-id and --resource-group if possible."
        )
        
        user_prompt = f"Analyze these AWS resources in the group '{resource_group}':\n{json.dumps(resources_summary, indent=2)}"
        
        response = client.chat.completions.create(
            model="gpt-4o",
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt}
            ],
            response_format={"type": "json_object"},
            temperature=0.2
        )
        
        result_content = response.choices[0].message.content
        return json.loads(result_content)
    except Exception as e:
        print(f"OpenAI API request failed: {e}. Falling back to simulated AWS cost analysis.")
        return generate_mock_analysis(resources, resource_group)
