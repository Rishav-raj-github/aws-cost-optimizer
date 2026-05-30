# AWS Cloud Cost Optimizer & Analytics Dashboard

An enterprise-grade, fully functional, and visually stunning cost-optimization system. It scans multiple core AWS services (EC2, EBS, RDS, Elastic IPs, EC2 Snapshots, ELB) to locate optimization opportunities (idle compute, unattached storage, outdated volume formats, unassociated IPs, orphaned snapshots, idle load balancers). 

The platform supports both **manual review** and **automated remediation actions** (e.g. stopping instances, upgrading GP2 storage to GP3, purging unattached volumes, releasing idle IPs) using a secure, granular, safety-first IAM permission schema and support for dry-runs.

---

## System Architecture

```mermaid
graph TD
    subgraph Local Sandbox Environment
        User([User Browser]) <-->|HTTP / Port 8000| DevServer[local-dev-server.py]
        DevServer <-->|Local Mock API| DB[(In-Memory Database)]
    end

    subgraph Deployed AWS Environment
        Browser([User Browser]) <-->|HTTPS API Calls| APIGW[AWS API Gateway]
        APIGW <-->|JSON Integration / CORS| Lambda[Cost Optimizer Lambda]
        
        subgraph AWS Services Scanned
            Lambda <-->|boto3 API Scans| EC2[EC2 Compute Instances]
            Lambda <-->|boto3 API Scans| EBS[EBS Volumes & Snapshots]
            Lambda <-->|boto3 API Scans| RDS[RDS Database Clusters]
            Lambda <-->|boto3 API Scans| ELB[Elastic Load Balancers]
            Lambda <-->|boto3 API Scans| EIP[Elastic IP Addresses]
            Lambda <-->|boto3 CloudWatch Stats| CW[CloudWatch Metric Telemetry]
        end
    end
    
    style User fill:#6366f1,stroke:#fff,stroke-width:2px,color:#fff
    style Browser fill:#6366f1,stroke:#fff,stroke-width:2px,color:#fff
    style DevServer fill:#06b6d4,stroke:#fff,stroke-width:2px,color:#fff
    style APIGW fill:#f59e0b,stroke:#fff,stroke-width:2px,color:#fff
    style Lambda fill:#10b981,stroke:#fff,stroke-width:2px,color:#fff
```

---

## Directory Structure

```text
aws-cost-optimizer/
├── README.md                      # Detailed setup, deployment, and usage documentation
├── local-dev-server.py            # Custom Python web server + API mock router
├── lambda/                        # Python Lambda backend source files
│   ├── cost_optimizer.py          # Primary scanner engine and remediation script
│   └── requirements.txt           # Python dependency file (boto3)
├── terraform/                     # Infrastructure as Code resources
│   ├── main.tf                    # Provider configuration & Terraform versions
│   ├── variables.tf               # Input parameter definitions
│   ├── iam.tf                     # Highly secure granular IAM policies for execution
│   ├── lambda.tf                  # Lambda function archive build and deployment configurations
│   ├── apigateway.tf              # API Gateway routing, CORS handling, and deployment stages
│   ├── outputs.tf                 # Generated API endpoints & curl test scripts
│   └── terraform.tfvars.example   # Variable value overrides template
└── frontend/                      # Premium glassmorphic Single Page Application
    ├── index.html                 # Semantic HTML structure layout
    ├── style.css                  # Modern neon dark-theme styles & responsive grids
    ├── app.js                     # Core application logic & API controller
    ├── chart-config.js            # ChartJS bindings for interactive analytics
    └── mock-data.js               # Multi-region simulated cost-waste dataset
```

---

## Getting Started: Local Sandbox Testing

You do not need active AWS credentials or a deployed cloud infrastructure to test the dashboard. A lightweight **Local Dev Server** is included in the project root. It serves the premium frontend static files and hosts local API routes that perfectly replicate the AWS Lambda's behavior.

### 1. Launch the Local Dev Server
Ensure you have **Python 3** installed, open a terminal window, navigate to the project directory, and run:
```bash
python local-dev-server.py
```

You should see output similar to this:
```text
============================================================
   AWS CLOUD COST OPTIMIZER LOCAL RUNTIME SERVER   
============================================================
 -> Local Dashboard:   http://localhost:8000
 -> GET Endpoint:      http://localhost:8000/api/recommendations
 -> POST Endpoint:     http://localhost:8000/api/optimize
============================================================
Press Ctrl+C to terminate the local server session.
```

### 2. Experience the Dashboard
1. Open your browser and navigate to **`http://localhost:8000`**.
2. Explore the beautiful glassmorphic layout, summary KPI metrics, and service filters.
3. Observe how the **Doughnut and Line charts** update dynamically.
4. Try clicking **Optimize** on a volume or an EC2 instance:
   - By default, **Dry-Run mode** is enabled (configured in the Settings panel). It will slide open the remediation terminal drawer and output a realistic permission and dependency check simulation without altering resource states.
   - Click the **Gear icon** in the top navigation, untoggle **Remediation Dry-Run Mode**, save, and click **Optimize** again. The server will perform a live mock remediation, permanently updating the dashboard's KPI cards, charts, and table lists with clean transitions!

---

## Dedeploying to AWS (Production Setup)

When you are ready to scan actual AWS resources and deploy the cost engine to your cloud, utilize the included **Terraform** plans.

### Prerequisites
- Install **Terraform CLI** (v1.2.0 or newer).
- Install **AWS CLI** and configure your access credentials (`aws configure`).
- Ensure your active IAM user has permissions to create IAM Roles, Lambda functions, and API Gateways.

### 1. Configure Input Variables
1. Navigate to the `terraform/` directory.
2. Duplicate `terraform.tfvars.example` and rename it to `terraform.tfvars`:
   ```bash
   cp terraform.tfvars.example terraform.tfvars
   ```
3. Set your parameters:
   - `aws_region`: Target region to analyze (e.g., `us-east-1`).
   - `mock_mode`: **CRITICAL**: Set to `false` to enable real scans using active AWS resources instead of high-fidelity simulations.
   ```hcl
   aws_region  = "us-east-1"
   mock_mode   = false # Set to false to scan real resources!
   environment = "prod"
   ```

### 2. Deploy Infrastructure
Execute the following commands sequentially:
```bash
# Initialize Terraform and download provider plug-ins
terraform init

# Review execution plan to verify resources to be created
terraform plan

# Apply changes and provision resources (Type 'yes' when prompted)
terraform apply
```

### 3. Connect Deployed Endpoint to Frontend
Once provisioning completes, Terraform will output your API Gateway endpoints:
```text
Outputs:
api_gateway_url = "https://a1b2c3d4e5.execute-api.us-east-1.amazonaws.com/prod"
recommendations_endpoint = "https://a1b2c3d4e5.execute-api.us-east-1.amazonaws.com/prod/recommendations"
optimize_endpoint = "https://a1b2c3d4e5.execute-api.us-east-1.amazonaws.com/prod/optimize"
```

1. Copy the `api_gateway_url` output.
2. In the browser dashboard (`http://localhost:8000`), click the **Gear Icon** (Settings).
3. **Disable** "Enable Mock Simulator Mode".
4. Paste your copied URL into the **REST API invoke URL** input box.
5. Click **Save Config**.
6. The dashboard will now fetch live optimization recommendations directly from your active AWS region!

---

## Security & Access Control

To maintain a secure cloud environment, the Lambda function execution role uses a strict **least-privilege IAM Policy** (detailed in `terraform/iam.tf`):

### Scanner Permissions (Read-Only)
Allows the Lambda function to scan configuration lists and gather utilization trends:
- `ec2:DescribeInstances`, `ec2:DescribeVolumes`, `ec2:DescribeSnapshots`, `ec2:DescribeAddresses`, `ec2:DescribeImages`
- `rds:DescribeDBInstances`
- `elasticloadbalancing:DescribeLoadBalancers`, `elasticloadbalancing:DescribeTargetGroups`
- `cloudwatch:GetMetricStatistics`

### Remediation Permissions (Write Actions)
Restricted exclusively to targeted, non-destructive optimization actions:
- `ec2:StopInstances` (safely stops underutilized compute instances; does not *terminate* them to protect active storage data).
- `ec2:DeleteVolume` (removes unattached available EBS volumes).
- `ec2:ModifyVolume` (upgrades legacy gp2 storage to performant, 20% cheaper gp3).
- `ec2:ReleaseAddress` (discards idle unassociated static IPs).
- `ec2:DeleteSnapshot` (deletes orphaned backups older than 30 days).
- `rds:StopDBInstance` (safely stops idle databases).
- `elasticloadbalancing:DeleteLoadBalancer` (removes unused load balancers).

---

## REST API Specification

If you wish to integrate this engine into external automation platforms or Slack notifications, you can invoke the endpoints directly.

### 1. Retrieve Recommendations
Retrieves list of all active cost optimization opportunities.
- **Protocol**: `GET`
- **Path**: `/recommendations`
- **Response Format**: `application/json`
- **Curl Example**:
  ```bash
  curl -X GET https://<api-id>.execute-api.<region>.amazonaws.com/prod/recommendations
  ```

### 2. Execute Remediation Action
Triggers a selected optimization action on an active resource.
- **Protocol**: `POST`
- **Path**: `/optimize`
- **Content-Type**: `application/json`
- **Request Parameters**:
  - `resource_id` (String, Required): ID of the target resource.
  - `action` (String, Required): Action key (e.g., `stop_instance`, `delete_volume`, `upgrade_volume`, `release_address`, `stop_rds`, `delete_snapshot`, `delete_alb`).
  - `dry_run` (Boolean, Optional): If `true`, checks authorization and state constraints without executing the mutation command. Defaults to `true`.
- **Curl Example (Dry Run)**:
  ```bash
  curl -X POST https://<api-id>.execute-api.<region>.amazonaws.com/prod/optimize \
    -H "Content-Type: application/json" \
    -d '{"resource_id": "vol-0fb92cde8421390bf", "action": "delete_volume", "dry_run": true}'
  ```
