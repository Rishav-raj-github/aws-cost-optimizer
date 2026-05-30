// Comprehensive simulated AWS optimization recommendations
const MOCK_RECOMMENDATIONS = [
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
      "tags": { "Environment": "Production", "Owner": "Reporting-Team", "CostCenter": "1004" }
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
      "tags": { "Environment": "Development", "Project": "CI-CD", "Schedule": "Always-On" }
    }
  },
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
      "tags": { "Backup": "None", "Department": "DataOps" }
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
      "tags": { "CreatedBy": "SystemAdmin", "Temporary": "True" }
    }
  },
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
      "tags": { "Database": "CorePostgres", "Tier": "DB", "SLA": "Tier-1" }
    }
  },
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
      "tags": { "Project": "Old-Website", "Decommissioned": "2026-03-10" }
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
      "tags": { "Environment": "Staging", "Owner": "DevOps" }
    }
  },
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
      "tags": { "Tier": "Data", "Application": "Replica-Sync", "Criticality": "Low" }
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
      "tags": { "Environment": "DevSandbox", "Owner": "UI-Developer-A" }
    }
  },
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
      "tags": { "Task": "SystemMigration", "KeepUntil": "2026-01-01" }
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
      "tags": { "Environment": "Staging", "Retention": "7d" }
    }
  },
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
      "tags": { "Environment": "Production", "Scope": "Internal", "Component": "LegacyPortal" }
    }
  }
];

// Provide to window or node environment
if (typeof window !== 'undefined') {
  window.MOCK_RECOMMENDATIONS = MOCK_RECOMMENDATIONS;
} else if (typeof module !== 'undefined') {
  module.exports = MOCK_RECOMMENDATIONS;
}
