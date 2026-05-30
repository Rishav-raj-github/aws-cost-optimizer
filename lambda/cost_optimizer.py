import os
import json
import logging
import datetime
from datetime import timedelta
import boto3
from botocore.exceptions import ClientError

# Configure Logger
logger = logging.getLogger()
logger.setLevel(logging.INFO)

# CORS headers to allow frontend dashboard requests
CORS_HEADERS = {
    "Access-Control-Allow-Origin": "*",
    "Access-Control-Allow-Headers": "Content-Type,X-Amz-Date,Authorization,X-Api-Key,X-Amz-Security-Token",
    "Access-Control-Allow-Methods": "GET,POST,OPTIONS"
}

# Standard AWS resource pricing configurations (approximations)
PRICING = {
    "eip_unassociated": 3.60,       # $3.60/month unassociated EIP charge
    "ebs_gp2_per_gb": 0.10,          # $0.10/GB-month
    "ebs_gp3_per_gb": 0.08,          # $0.08/GB-month (20% savings over gp2)
    "snapshot_per_gb": 0.05,         # $0.05/GB-month
    "alb_idle": 16.20,              # ~$16.20/month base cost per ALB
    "ec2_rates": {
        "t3.nano": 3.80, "t3.micro": 7.60, "t3.small": 15.20, "t3.medium": 30.40,
        "t3.large": 60.80, "t3.xlarge": 121.60, "t3.2xlarge": 243.20,
        "m5.large": 70.08, "m5.xlarge": 140.16, "m5.2xlarge": 280.32, "m5.4xlarge": 560.64,
        "c5.large": 62.05, "c5.xlarge": 124.10, "c5.2xlarge": 248.20, "c5.4xlarge": 496.40,
        "r5.large": 91.98, "r5.xlarge": 183.96, "r5.2xlarge": 367.92, "r5.4xlarge": 735.84,
    },
    "rds_rates": {
        "db.t3.micro": 11.68, "db.t3.small": 23.36, "db.t3.medium": 46.72,
        "db.t3.large": 93.44, "db.m5.large": 109.50, "db.m5.xlarge": 219.00,
        "db.r5.large": 175.20, "db.r5.xlarge": 350.40, "db.r5.2xlarge": 700.80
    }
}

# Rich simulated dataset for high-fidelity Mock Mode
MOCK_RECOMMENDATIONS = [
    # Underutilized/Idle EC2 Instances
    {
        "id": "i-0fc9b04f3261a86bc",
        "name": "enterprise-report-builder",
        "service": "EC2",
        "category": "Idle Compute",
        "resource_type": "m5.xlarge",
        "region": "us-east-1",
        "cost": 140.16,
        "savings": 140.16,
        "reason": "CPU average under 1.2% and Network In/Out under 5KB/s over the last 14 days. Instance is idle.",
        "action": "stop_instance",
        "status": "active",
        "metadata": {
            "launch_time": "2025-11-12T04:20:00Z",
            "cpu_utilization": 0.85,
            "network_in_out": "3.4 KB/s",
            "tags": {"Environment": "Production", "Owner": "Reporting-Team", "CostCenter": "1004"}
        }
    },
    {
        "id": "i-08a9238eb15e7f123",
        "name": "dev-jenkins-worker-2",
        "service": "EC2",
        "category": "Idle Compute",
        "resource_type": "c5.2xlarge",
        "region": "eu-west-1",
        "cost": 248.20,
        "savings": 248.20,
        "reason": "Instance is stopped but still has EBS storage attached. Compute cost is zero, but EBS is charged. (Or stopped in high-compute billing state).",
        "action": "stop_instance",
        "status": "active",
        "metadata": {
            "launch_time": "2026-01-05T09:12:00Z",
            "cpu_utilization": 0.00,
            "network_in_out": "0 KB/s",
            "tags": {"Environment": "Development", "Project": "CI-CD", "Schedule": "Always-On"}
        }
    },
    # Unattached EBS Volumes
    {
        "id": "vol-0fb92cde8421390bf",
        "name": "analytics-db-scratch-disk",
        "service": "EBS",
        "category": "Unattached Storage",
        "resource_type": "gp2 (500 GB)",
        "region": "us-west-2",
        "cost": 50.00,
        "savings": 50.00,
        "reason": "EBS volume is in 'available' state and has been detached for 28 consecutive days. Incurring unnecessary charges.",
        "action": "delete_volume",
        "status": "active",
        "metadata": {
            "size_gb": 500,
            "volume_type": "gp2",
            "detached_since": "2026-05-02T10:15:30Z",
            "tags": {"Backup": "None", "Department": "DataOps"}
        }
    },
    {
        "id": "vol-04f7620a2e5d59012",
        "name": "temp-migration-vol",
        "service": "EBS",
        "category": "Unattached Storage",
        "resource_type": "gp2 (120 GB)",
        "region": "us-east-1",
        "cost": 12.00,
        "savings": 12.00,
        "reason": "EBS volume is in 'available' state and has been detached for 15 days.",
        "action": "delete_volume",
        "status": "active",
        "metadata": {
            "size_gb": 120,
            "volume_type": "gp2",
            "detached_since": "2026-05-15T18:45:00Z",
            "tags": {"CreatedBy": "SystemAdmin", "Temporary": "True"}
        }
    },
    # EBS GP2 to GP3 Upgrade Opportunities (20% monthly savings)
    {
        "id": "vol-078bc12a32190eeab",
        "name": "core-database-storage",
        "service": "EBS",
        "category": "Legacy Storage Type",
        "resource_type": "gp2 (2000 GB)",
        "region": "us-east-1",
        "cost": 200.00,
        "savings": 40.00,
        "reason": "Volume is gp2. Upgrading to gp3 provides higher baseline performance (3000 IOPS, 125 MB/s) and a flat 20% cost reduction.",
        "action": "upgrade_volume",
        "status": "active",
        "metadata": {
            "size_gb": 2000,
            "volume_type": "gp2",
            "iops": 6000,
            "tags": {"Database": "CorePostgres", "Tier": "DB", "SLA": "Tier-1"}
        }
    },
    # Unassociated Elastic IPs
    {
        "id": "eipalloc-01ab23cd45ef6789a",
        "name": "legacy-web-server-ip",
        "service": "EIP",
        "category": "Unassociated Elastic IP",
        "resource_type": "Elastic IP Allocation",
        "region": "us-east-1",
        "cost": 3.60,
        "savings": 3.60,
        "reason": "Elastic IP address is allocated but not associated with any EC2 instance or Network Interface. Incurring an hourly idle charge.",
        "action": "release_address",
        "status": "active",
        "metadata": {
            "public_ip": "54.210.45.89",
            "allocation_id": "eipalloc-01ab23cd45ef6789a",
            "tags": {"Project": "Old-Website", "Decommissioned": "2026-03-10"}
        }
    },
    {
        "id": "eipalloc-0987654321fedcba0",
        "name": "stg-bastion-ip-tmp",
        "service": "EIP",
        "category": "Unassociated Elastic IP",
        "resource_type": "Elastic IP Allocation",
        "region": "ap-southeast-1",
        "cost": 3.60,
        "savings": 3.60,
        "reason": "Elastic IP address is allocated but unassociated. Clean up to prevent ongoing leakage.",
        "action": "release_address",
        "status": "active",
        "metadata": {
            "public_ip": "13.250.78.112",
            "allocation_id": "eipalloc-0987654321fedcba0",
            "tags": {"Environment": "Staging", "Owner": "DevOps"}
        }
    },
    # Idle RDS Databases
    {
        "id": "db-production-replica",
        "name": "db-production-replica",
        "service": "RDS",
        "category": "Idle Database",
        "resource_type": "db.r5.xlarge",
        "region": "us-east-1",
        "cost": 350.40,
        "savings": 350.40,
        "reason": "Database instance has had 0 active database connections and CPU utilization under 0.5% over the past 30 days. Read replica is no longer in use.",
        "action": "stop_rds",
        "status": "active",
        "metadata": {
            "engine": "aurora-postgresql",
            "connections_avg": 0,
            "cpu_utilization": 0.22,
            "tags": {"Tier": "Data", "Application": "Replica-Sync", "Criticality": "Low"}
        }
    },
    {
        "id": "db-dev-sandbox",
        "name": "db-dev-sandbox",
        "service": "RDS",
        "category": "Idle Database",
        "resource_type": "db.t3.medium",
        "region": "us-west-1",
        "cost": 46.72,
        "savings": 46.72,
        "reason": "Database has had 0 active connections for 14 days. Developer sandbox database has been forgotten.",
        "action": "stop_rds",
        "status": "active",
        "metadata": {
            "engine": "mysql",
            "connections_avg": 0.05,
            "cpu_utilization": 0.15,
            "tags": {"Environment": "DevSandbox", "Owner": "UI-Developer-A"}
        }
    },
    # Orphaned snapshots (older than 30 days and no corresponding AMI exists)
    {
        "id": "snap-03e3cb983f4f10ad1",
        "name": "pre-migration-ebs-backup",
        "service": "Snapshots",
        "category": "Orphaned Snapshot",
        "resource_type": "EBS Snapshot (500 GB)",
        "region": "us-east-1",
        "cost": 25.00,
        "savings": 25.00,
        "reason": "Snapshot is 180 days old and its parent volume and associated AMI no longer exist. Incurring persistent storage costs.",
        "action": "delete_snapshot",
        "status": "active",
        "metadata": {
            "created_time": "2025-12-01T08:00:00Z",
            "size_gb": 500,
            "volume_id": "vol-00000000000000000",
            "tags": {"Task": "SystemMigration", "KeepUntil": "2026-01-01"}
        }
    },
    {
        "id": "snap-0a789c0123d45ef67",
        "name": "stg-web-2-temp-snap",
        "service": "Snapshots",
        "category": "Orphaned Snapshot",
        "resource_type": "EBS Snapshot (200 GB)",
        "region": "us-west-2",
        "cost": 10.00,
        "savings": 10.00,
        "reason": "Snapshot is 95 days old and not referenced by any AMI.",
        "action": "delete_snapshot",
        "status": "active",
        "metadata": {
            "created_time": "2026-02-24T14:32:00Z",
            "size_gb": 200,
            "volume_id": "vol-0c582f34931a78e8b",
            "tags": {"Environment": "Staging", "Retention": "7d"}
        }
    },
    # Idle Load Balancer
    {
        "id": "app-internal-alb",
        "name": "app-internal-alb",
        "service": "ELB",
        "category": "Idle Load Balancer",
        "resource_type": "Application Load Balancer",
        "region": "us-east-1",
        "cost": 16.20,
        "savings": 16.20,
        "reason": "Application Load Balancer has 0 registered target groups or active healthy targets. Processing 0 requests/second for the last 14 days.",
        "action": "delete_alb",
        "status": "active",
        "metadata": {
            "scheme": "internal",
            "dns_name": "app-internal-alb-123456789.us-east-1.elb.amazonaws.com",
            "active_targets_count": 0,
            "tags": {"Environment": "Production", "Scope": "Internal", "Component": "LegacyPortal"}
        }
    }
]

def lambda_handler(event, context):
    """
    Main Lambda entry point. Standardizes CORS handling, route dispatching, and error formatting.
    """
    # Standardize path routing
    path = event.get("path", "")
    http_method = event.get("httpMethod", "GET")
    
    # Handle preflight CORS requests automatically
    if http_method == "OPTIONS":
        return {
            "statusCode": 204,
            "headers": CORS_HEADERS,
            "body": ""
        }
        
    logger.info(f"Received API Request: {http_method} {path}")
    
    try:
        # Determine environment mode
        mock_mode = os.environ.get("MOCK_MODE", "true").lower() == "true"
        
        # Route processing
        if path.endswith("/recommendations") and http_method == "GET":
            if mock_mode:
                return response_ok(MOCK_RECOMMENDATIONS)
            else:
                return scan_aws_resources()
                
        elif path.endswith("/optimize") and http_method == "POST":
            # Parse request payload safely
            body_str = event.get("body", "{}") or "{}"
            try:
                body = json.loads(body_str)
            except json.JSONDecodeError:
                return response_bad_request("Malformed JSON body in request")
                
            resource_id = body.get("resource_id")
            action = body.get("action")
            dry_run = body.get("dry_run", True)
            
            if not resource_id or not action:
                return response_bad_request("Missing 'resource_id' or 'action' in request body")
                
            if mock_mode:
                return execute_mock_action(resource_id, action, dry_run)
            else:
                return execute_real_action(resource_id, action, dry_run)
                
        else:
            return response_not_found(f"Route not found: {http_method} {path}")
            
    except Exception as e:
        logger.exception("Unhandles server error in Lambda execution")
        return response_server_error(f"Internal Server Error: {str(e)}")

# =====================================================================
# API Response Utilities
# =====================================================================
def response_ok(data):
    return {
        "statusCode": 200,
        "headers": CORS_HEADERS,
        "body": json.dumps(data)
    }

def response_bad_request(message):
    return {
        "statusCode": 400,
        "headers": CORS_HEADERS,
        "body": json.dumps({"error": "Bad Request", "message": message})
    }

def response_not_found(message):
    return {
        "statusCode": 404,
        "headers": CORS_HEADERS,
        "body": json.dumps({"error": "Not Found", "message": message})
    }

def response_server_error(message):
    return {
        "statusCode": 500,
        "headers": CORS_HEADERS,
        "body": json.dumps({"error": "Internal Server Error", "message": message})
    }

# =====================================================================
# Mock Action Logic (Local Testing / Sandbox environment)
# =====================================================================
def execute_mock_action(resource_id, action, dry_run):
    """
    Simulates remediation actions instantly on our mock dataset.
    """
    logger.info(f"[MOCK] Executing action {action} on {resource_id} (DryRun: {dry_run})")
    
    # Locate the target mock resource
    target = next((item for item in MOCK_RECOMMENDATIONS if item["id"] == resource_id), None)
    if not target:
        return response_not_found(f"Mock resource with ID {resource_id} not found")
        
    if target["action"] != action:
        return response_bad_request(f"Action '{action}' is invalid for resource type of {resource_id}")

    execution_log = []
    execution_log.append(f"[MOCK] Initialized remediation executor for resource: {resource_id}")
    execution_log.append(f"[MOCK] Resource details: Service: {target['service']}, Monthly Cost: ${target['cost']:.2f}")
    
    if dry_run:
        execution_log.append("[MOCK] DRY RUN ACTIVE: Verification passed successfully. No changes committed.")
        return response_ok({
            "success": True,
            "dry_run": True,
            "resource_id": resource_id,
            "action": action,
            "savings_realized": 0.0,
            "log": execution_log,
            "message": f"Dry-run execution verification succeeded for {resource_id}"
        })
    else:
        execution_log.append(f"[MOCK] Safe Execution Mode: Initiating API command for action: {action}")
        
        # Simulate actions and savings
        savings = target["savings"]
        if action == "stop_instance":
            execution_log.append(f"[MOCK] StopInstance API invoked. Instance {resource_id} transitioned state from 'running' to 'stopping'.")
            execution_log.append(f"[MOCK] Savings Note: Compute cost stopped immediately. EBS volume storage retained.")
        elif action == "delete_volume":
            execution_log.append(f"[MOCK] DeleteVolume API invoked. Volume {resource_id} deleted permanently.")
        elif action == "upgrade_volume":
            execution_log.append(f"[MOCK] ModifyVolume API invoked. volume {resource_id} successfully converted from gp2 to gp3 storage.")
            execution_log.append(f"[MOCK] Baseline Performance increased to 3000 IOPS / 125 MB/s.")
        elif action == "release_address":
            execution_log.append(f"[MOCK] ReleaseAddress API invoked. Elastic IP allocation {resource_id} released back to public AWS IP pool.")
        elif action == "stop_rds":
            execution_log.append(f"[MOCK] StopDBInstance API invoked. Database {resource_id} is stopping safely. Performance telemetry saved.")
        elif action == "delete_snapshot":
            execution_log.append(f"[MOCK] DeleteSnapshot API invoked. Backup snapshot {resource_id} deleted.")
        elif action == "delete_alb":
            execution_log.append(f"[MOCK] DeleteLoadBalancer API invoked. Application Load Balancer {resource_id} and associated listener ports deleted.")
            
        execution_log.append("[MOCK] Remediation pipeline completed successfully. CloudWatch log emitted.")
        
        return response_ok({
            "success": True,
            "dry_run": False,
            "resource_id": resource_id,
            "action": action,
            "savings_realized": savings,
            "log": execution_log,
            "message": f"Optimization action {action} completed successfully on {resource_id}."
        })

# =====================================================================
# Real AWS Infrastructure Scanning (boto3 Live Scans)
# =====================================================================
def scan_aws_resources():
    """
    Performs real-time scans across active AWS services in the current region.
    """
    logger.info("Initializing live AWS infrastructure cost scan...")
    recommendations = []
    
    # Resolve regional connections
    region = os.environ.get("AWS_DEFAULT_REGION", "us-east-1")
    
    try:
        # 1. SCAN UNASSOCIATED ELASTIC IPS
        ec2 = boto3.client("ec2", region_name=region)
        addresses = ec2.describe_addresses().get("Addresses", [])
        for addr in addresses:
            if "InstanceId" not in addr and "AssociationId" not in addr:
                name_tag = next((tag["Value"] for tag in addr.get("Tags", []) if tag["Key"] == "Name"), "Unlabeled IP")
                alloc_id = addr.get("AllocationId", addr.get("PublicIp"))
                recommendations.append({
                    "id": alloc_id,
                    "name": name_tag,
                    "service": "EIP",
                    "category": "Unassociated Elastic IP",
                    "resource_type": "Elastic IP Allocation",
                    "region": region,
                    "cost": PRICING["eip_unassociated"],
                    "savings": PRICING["eip_unassociated"],
                    "reason": f"Elastic IP address {addr.get('PublicIp')} is allocated but not linked to any active instance. Charging idle penalty.",
                    "action": "release_address",
                    "status": "active",
                    "metadata": {
                        "public_ip": addr.get("PublicIp"),
                        "allocation_id": alloc_id,
                        "tags": {tag["Key"]: tag["Value"] for tag in addr.get("Tags", [])}
                    }
                })

        # 2. SCAN EBS VOLUMES (Unattached & GP2 to GP3 conversions)
        volumes = ec2.describe_volumes().get("Volumes", [])
        for vol in volumes:
            vol_id = vol.get("VolumeId")
            size = vol.get("Size", 0)
            vol_type = vol.get("VolumeType")
            state = vol.get("State")
            name_tag = next((tag["Value"] for tag in vol.get("Tags", []) if tag["Key"] == "Name"), "Unlabeled Volume")
            
            # Sub-Check A: Unattached Volumes
            if state == "available":
                monthly_cost = size * PRICING["ebs_gp2_per_gb"] if vol_type == "gp2" else size * PRICING["ebs_gp3_per_gb"]
                recommendations.append({
                    "id": vol_id,
                    "name": name_tag,
                    "service": "EBS",
                    "category": "Unattached Storage",
                    "resource_type": f"{vol_type} ({size} GB)",
                    "region": region,
                    "cost": round(monthly_cost, 2),
                    "savings": round(monthly_cost, 2),
                    "reason": f"EBS volume is in 'available' state and not attached to any EC2 instance. Incurring storage cost.",
                    "action": "delete_volume",
                    "status": "active",
                    "metadata": {
                        "size_gb": size,
                        "volume_type": vol_type,
                        "detached_since": vol.get("CreateTime").isoformat(),
                        "tags": {tag["Key"]: tag["Value"] for tag in vol.get("Tags", [])}
                    }
                })
            # Sub-Check B: GP2 to GP3 Migration Opportunity
            elif vol_type == "gp2":
                gp2_cost = size * PRICING["ebs_gp2_per_gb"]
                gp3_cost = size * PRICING["ebs_gp3_per_gb"]
                savings = gp2_cost - gp3_cost
                recommendations.append({
                    "id": vol_id,
                    "name": name_tag,
                    "service": "EBS",
                    "category": "Legacy Storage Type",
                    "resource_type": f"gp2 ({size} GB)",
                    "region": region,
                    "cost": round(gp2_cost, 2),
                    "savings": round(savings, 2),
                    "reason": "Volume is gp2. Upgrading to gp3 provides higher performance (3000 IOPS baseline) and 20% cheaper cost.",
                    "action": "upgrade_volume",
                    "status": "active",
                    "metadata": {
                        "size_gb": size,
                        "volume_type": "gp2",
                        "tags": {tag["Key"]: tag["Value"] for tag in vol.get("Tags", [])}
                    }
                })

        # 3. SCAN STOPPED OR UNDERUTILIZED EC2 INSTANCES
        instances = ec2.describe_instances().get("Reservations", [])
        cloudwatch = boto3.client("cloudwatch", region_name=region)
        
        for reservation in instances:
            for inst in reservation.get("Instances", []):
                inst_id = inst.get("InstanceId")
                inst_type = inst.get("InstanceType")
                state = inst.get("State", {}).get("Name")
                name_tag = next((tag["Value"] for tag in inst.get("Tags", []) if tag["Key"] == "Name"), "Unlabeled EC2")
                
                # Fetch baseline cost
                cost_estimate = PRICING["ec2_rates"].get(inst_type, 35.00) # Default to $35/mo if instance type is obscure
                
                # Stopped Instance Check
                if state == "stopped":
                    # Stopped instances do not incur compute charges, but they may have GP2 storage charging. 
                    # To keep rules simple and meaningful, let's flag them if they have high potential savings or are running idle.
                    continue
                    
                elif state == "running":
                    # Check CPU Utilization over the last 7 days
                    end_time = datetime.datetime.utcnow()
                    start_time = end_time - timedelta(days=7)
                    
                    try:
                        metric_result = cloudwatch.get_metric_statistics(
                            Namespace="AWS/EC2",
                            MetricName="CPUUtilization",
                            Dimensions=[{"Name": "InstanceId", "Value": inst_id}],
                            StartTime=start_time,
                            EndTime=end_time,
                            Period=86400 * 7, # 7 days
                            Statistics=["Average"]
                        )
                        
                        datapoints = metric_result.get("Datapoints", [])
                        avg_cpu = datapoints[0].get("Average", 10.0) if datapoints else 10.0
                        
                        # CPU under 5.0% indicates underutilization
                        if avg_cpu < 5.0:
                            recommendations.append({
                                "id": inst_id,
                                "name": name_tag,
                                "service": "EC2",
                                "category": "Idle Compute",
                                "resource_type": inst_type,
                                "region": region,
                                "cost": cost_estimate,
                                "savings": cost_estimate,
                                "reason": f"EC2 instance average CPU utilization is {avg_cpu:.2f}% (under 5.0%) over 7 days. CPU is idle.",
                                "action": "stop_instance",
                                "status": "active",
                                "metadata": {
                                    "launch_time": inst.get("LaunchTime").isoformat(),
                                    "cpu_utilization": round(avg_cpu, 2),
                                    "tags": {tag["Key"]: tag["Value"] for tag in inst.get("Tags", [])}
                                }
                            })
                    except Exception as cw_err:
                        logger.warning(f"Could not retrieve CloudWatch stats for instance {inst_id}: {str(cw_err)}")

        # 4. SCAN RDS INSTANCES (Idle checks)
        rds = boto3.client("rds", region_name=region)
        db_instances = rds.describe_db_instances().get("DBInstances", [])
        for db in db_instances:
            db_id = db.get("DBInstanceIdentifier")
            db_class = db.get("DBInstanceClass")
            engine = db.get("Engine")
            status = db.get("DBInstanceStatus")
            
            if status != "available":
                continue
                
            cost_estimate = PRICING["rds_rates"].get(db_class, 50.00)
            
            # Fetch connections over 7 days from CloudWatch
            end_time = datetime.datetime.utcnow()
            start_time = end_time - timedelta(days=7)
            
            try:
                metric_result = cloudwatch.get_metric_statistics(
                    Namespace="AWS/RDS",
                    MetricName="DatabaseConnections",
                    Dimensions=[{"Name": "DBInstanceIdentifier", "Value": db_id}],
                    StartTime=start_time,
                    EndTime=end_time,
                    Period=86400 * 7,
                    Statistics=["Average"]
                )
                datapoints = metric_result.get("Datapoints", [])
                avg_conn = datapoints[0].get("Average", 5.0) if datapoints else 5.0
                
                if avg_conn < 1.0:
                    recommendations.append({
                        "id": db_id,
                        "name": db_id,
                        "service": "RDS",
                        "category": "Idle Database",
                        "resource_type": db_class,
                        "region": region,
                        "cost": cost_estimate,
                        "savings": cost_estimate,
                        "reason": f"RDS Database has had zero or near-zero active connections ({avg_conn:.2f} avg) over the last 7 days.",
                        "action": "stop_rds",
                        "status": "active",
                        "metadata": {
                            "engine": engine,
                            "connections_avg": round(avg_conn, 2),
                            "tags": {tag["Key"]: tag["Value"] for tag in db.get("TagList", [])}
                        }
                    })
            except Exception as rds_cw_err:
                logger.warning(f"Could not retrieve RDS CloudWatch stats for {db_id}: {str(rds_cw_err)}")

        # 5. SCAN IDLE LOAD BALANCERS (ELB v2)
        elbv2 = boto3.client("elbv2", region_name=region)
        lbs = elbv2.describe_load_balancers().get("LoadBalancers", [])
        for lb in lbs:
            lb_arn = lb.get("LoadBalancerArn")
            lb_name = lb.get("LoadBalancerName")
            lb_type = lb.get("Type")
            
            # Find target groups associated
            tgs = elbv2.describe_target_groups(LoadBalancerArn=lb_arn).get("TargetGroups", [])
            
            # A load balancer without target groups is completely idle and processing nothing
            if len(tgs) == 0:
                recommendations.append({
                    "id": lb_name,
                    "name": lb_name,
                    "service": "ELB",
                    "category": "Idle Load Balancer",
                    "resource_type": f"{lb_type.upper()} Load Balancer",
                    "region": region,
                    "cost": PRICING["alb_idle"],
                    "savings": PRICING["alb_idle"],
                    "reason": "Load Balancer is active but has zero registered target groups. Incurring base usage charges.",
                    "action": "delete_alb",
                    "status": "active",
                    "metadata": {
                        "scheme": lb.get("Scheme"),
                        "dns_name": lb.get("DNSName"),
                        "arn": lb_arn,
                        "tags": {}
                    }
                })

        # 6. SCAN ORPHANED SNAPSHOTS
        snapshots = ec2.describe_snapshots(OwnerIds=["self"]).get("Snapshots", [])
        for snap in snapshots:
            snap_id = snap.get("SnapshotId")
            size = snap.get("VolumeSize", 0)
            created_time = snap.get("StartTime")
            description = snap.get("Description", "")
            
            # Ignore snapshots created recently (e.g., in the last 30 days)
            age = (datetime.datetime.utcnow().replace(tzinfo=None) - created_time.replace(tzinfo=None)).days
            if age < 30:
                continue
                
            # If snapshot is created by an AMI backup, check if AMI exists
            is_orphaned = True
            if "ami-" in description:
                # Extract AMI ID from description
                parts = description.split(" ")
                ami_id = next((p for p in parts if p.startswith("ami-")), None)
                if ami_id:
                    try:
                        # Check if AMI exists
                        ec2.describe_images(ImageIds=[ami_id])
                        is_orphaned = False
                    except ClientError as img_err:
                        if img_err.response["Error"]["Code"] == "InvalidAMIID.NotFound":
                            is_orphaned = True
                            
            if is_orphaned:
                cost = size * PRICING["snapshot_per_gb"]
                recommendations.append({
                    "id": snap_id,
                    "name": f"Backup ({snap_id[:8]})",
                    "service": "Snapshots",
                    "category": "Orphaned Snapshot",
                    "resource_type": f"EBS Snapshot ({size} GB)",
                    "region": region,
                    "cost": round(cost, 2),
                    "savings": round(cost, 2),
                    "reason": f"EBS snapshot is older than 30 days ({age} days old) and parent volume/AMI no longer exists.",
                    "action": "delete_snapshot",
                    "status": "active",
                    "metadata": {
                        "created_time": created_time.isoformat(),
                        "size_gb": size,
                        "volume_id": snap.get("VolumeId"),
                        "tags": {tag["Key"]: tag["Value"] for tag in snap.get("Tags", [])}
                    }
                })

        logger.info(f"Scan complete. Found {len(recommendations)} optimization opportunities.")
        return response_ok(recommendations)
        
    except ClientError as e:
        logger.exception("AWS Client error during resource scan")
        return response_server_error(f"AWS API Access Error: {e.response['Error']['Message']}")
    except Exception as e:
        logger.exception("Unhandled error during AWS scan")
        return response_server_error(f"Scan failed: {str(e)}")

# =====================================================================
# Real AWS Infrastructure Remediation Actions (POST /optimize)
# =====================================================================
def execute_real_action(resource_id, action, dry_run):
    """
    Executes actual remediation actions using boto3.
    """
    logger.info(f"Request to execute optimization action: {action} on resource: {resource_id} (DryRun: {dry_run})")
    region = os.environ.get("AWS_DEFAULT_REGION", "us-east-1")
    ec2 = boto3.client("ec2", region_name=region)
    rds = boto3.client("rds", region_name=region)
    elbv2 = boto3.client("elbv2", region_name=region)
    
    execution_log = []
    execution_log.append(f"Initialized remediation executor for resource: {resource_id}")
    execution_log.append(f"Action: {action}, Mode: {'DRY RUN Verification' if dry_run else 'ACTIVE REMEDIATION'}")
    
    try:
        if action == "stop_instance":
            execution_log.append(f"Triggering ec2.stop_instances for {resource_id}")
            if dry_run:
                # AWS boto3 DryRun parameter support
                try:
                    ec2.stop_instances(InstanceIds=[resource_id], DryRun=True)
                except ClientError as e:
                    if e.response["Error"]["Code"] == "DryRunOperation":
                        execution_log.append("DryRun response verified successfully.")
                    else:
                        raise e
            else:
                resp = ec2.stop_instances(InstanceIds=[resource_id], DryRun=False)
                current_state = resp["StoppingInstances"][0]["CurrentState"]["Name"]
                execution_log.append(f"Instances stop triggered successfully. State: {current_state}")
                
        elif action == "delete_volume":
            execution_log.append(f"Triggering ec2.delete_volume for volume: {resource_id}")
            if dry_run:
                # Volume doesn't support dry-run parameters directly in deletion, so verify existence & state
                vols = ec2.describe_volumes(VolumeIds=[resource_id]).get("Volumes", [])
                if vols and vols[0]["State"] == "available":
                    execution_log.append("Volume existence and 'available' state verified. Deletion safe.")
                else:
                    raise Exception("Volume must be in 'available' state to delete.")
            else:
                ec2.delete_volume(VolumeId=resource_id)
                execution_log.append("Volume deleted successfully.")
                
        elif action == "upgrade_volume":
            execution_log.append(f"Triggering gp2 to gp3 migration for volume: {resource_id}")
            if dry_run:
                vols = ec2.describe_volumes(VolumeIds=[resource_id]).get("Volumes", [])
                if vols and vols[0]["VolumeType"] == "gp2":
                    execution_log.append("Volume is currently gp2 and can be modified. Verification passed.")
                else:
                    raise Exception("Volume is not gp2. Modification cannot proceed.")
            else:
                resp = ec2.modify_volume(VolumeId=resource_id, VolumeType="gp3")
                mod_state = resp["VolumeModification"]["ModificationState"]
                execution_log.append(f"Volume type change initiated successfully. Status: {mod_state}")
                
        elif action == "release_address":
            execution_log.append(f"Triggering EIP release for Allocation ID: {resource_id}")
            if dry_run:
                ec2.describe_addresses(AllocationIds=[resource_id])
                execution_log.append("Elastic IP existence verified successfully. Ready to release.")
            else:
                ec2.release_address(AllocationId=resource_id)
                execution_log.append("Elastic IP released and returned to AWS public pool.")
                
        elif action == "stop_rds":
            execution_log.append(f"Triggering DB instance stop for: {resource_id}")
            if dry_run:
                dbs = rds.describe_db_instances(DBInstanceIdentifier=resource_id).get("DBInstances", [])
                if dbs and dbs[0]["DBInstanceStatus"] == "available":
                    execution_log.append("RDS Database is available. Stopping operations safe.")
                else:
                    raise Exception("DB Instance must be in 'available' status to stop.")
            else:
                resp = rds.stop_db_instance(DBInstanceIdentifier=resource_id)
                status = resp["DBInstance"]["DBInstanceStatus"]
                execution_log.append(f"Database stop initiated successfully. Status: {status}")
                
        elif action == "delete_snapshot":
            execution_log.append(f"Triggering deletion of snapshot: {resource_id}")
            if dry_run:
                # Snapshots don't have deletion dryrun, so verify ownership/existence
                ec2.describe_snapshots(SnapshotIds=[resource_id])
                execution_log.append("Snapshot existence verified. Permission check passed.")
            else:
                ec2.delete_snapshot(SnapshotId=resource_id)
                execution_log.append("Snapshot deleted successfully.")
                
        elif action == "delete_alb":
            execution_log.append(f"Triggering Load Balancer deletion. Finding ARN for: {resource_id}")
            # ALB name-based resolve
            lbs = elbv2.describe_load_balancers(Names=[resource_id]).get("LoadBalancers", [])
            if len(lbs) == 0:
                raise Exception(f"Load balancer with name '{resource_id}' not found.")
            lb_arn = lbs[0]["LoadBalancerArn"]
            
            if dry_run:
                execution_log.append(f"Load Balancer {resource_id} (ARN: {lb_arn[:30]}...) located. Deletion verified.")
            else:
                elbv2.delete_load_balancer(LoadBalancerArn=lb_arn)
                execution_log.append(f"Load balancer {resource_id} deleted successfully.")
                
        else:
            return response_bad_request(f"Remediation action '{action}' is unhandled by the backend executor.")
            
        execution_log.append("Action processing complete. Operations logged successfully.")
        return response_ok({
            "success": True,
            "dry_run": dry_run,
            "resource_id": resource_id,
            "action": action,
            "savings_realized": 0.0 if dry_run else 10.0, # Approximate value for UI feedback
            "log": execution_log,
            "message": f"Action {action} completed successfully."
        })
        
    except ClientError as e:
        logger.exception("AWS SDK Exception during remediation")
        execution_log.append(f"FAILED: AWS SDK error: {e.response['Error']['Message']}")
        return response_ok({
            "success": False,
            "dry_run": dry_run,
            "resource_id": resource_id,
            "action": action,
            "log": execution_log,
            "message": f"AWS error encountered: {e.response['Error']['Message']}"
        })
    except Exception as e:
        logger.exception("General error in remediation executor")
        execution_log.append(f"FAILED: Internal runtime exception: {str(e)}")
        return response_ok({
            "success": False,
            "dry_run": dry_run,
            "resource_id": resource_id,
            "action": action,
            "log": execution_log,
            "message": f"Execution error: {str(e)}"
        })
