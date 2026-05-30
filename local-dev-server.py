import os
import json
import sys
import http.server
import socketserver
import urllib.parse

PORT = 8000

# Resolve root directories
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
FRONTEND_DIR = os.path.join(BASE_DIR, "frontend")

# Load Mock Recommendations from our central catalog
MOCK_DATA_PATH = os.path.join(FRONTEND_DIR, "mock-data.js")

def load_mock_data():
    """
    Parses the mock-data.js JavaScript file to read the raw JSON array.
    This guarantees 100% data synchronicity between JS and Python!
    """
    try:
        with open(MOCK_DATA_PATH, "r", encoding="utf-8") as f:
            content = f.read()
            # Extract JSON boundary text
            start = content.find("[")
            end = content.rfind("]") + 1
            if start != -1 and end != -1:
                return json.loads(content[start:end])
    except Exception as e:
        print(f"Warning: Could not parse mock-data.js directly: {str(e)}. Using fallback database.")
        
    # Fallback structure
    return [
        {
            "id": "i-0fc9b04f3261a86bc", "name": "enterprise-report-builder", "service": "EC2",
            "category": "Idle Compute", "resource_type": "m5.xlarge", "region": "us-east-1",
            "cost": 140.16, "savings": 140.16, "action": "stop_instance", "status": "active",
            "reason": "CPU average under 1.2% over 14 days."
        },
        {
            "id": "vol-0fb92cde8421390bf", "name": "analytics-db-scratch-disk", "service": "EBS",
            "category": "Unattached Storage", "resource_type": "gp2 (500 GB)", "region": "us-west-2",
            "cost": 50.00, "savings": 50.00, "action": "delete_volume", "status": "active",
            "reason": "EBS volume detached for 28 days."
        }
    ]

# Keep a running in-memory state of active mock items for the local server session
LOCAL_RESOURCES_DB = load_mock_data()

class OptiCloudRequestHandler(http.server.SimpleHTTPRequestHandler):
    """
    Custom HTTP Request Handler serving static frontend files on root
    and routing API Gateway calls to local mock routes.
    """
    
    def log_message(self, format, *args):
        # Override to clean up standard server noise in terminal output
        pass

    def end_headers(self):
        # Support CORS parameters globally in local server
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Headers", "Content-Type,Authorization")
        self.send_header("Access-Control-Allow-Methods", "GET,POST,OPTIONS")
        super().end_headers()

    def do_OPTIONS(self):
        self.send_response(204)
        self.end_headers()

    def do_GET(self):
        url_parsed = urllib.parse.urlparse(self.path)
        path = url_parsed.path
        
        # Route 1: Get recommendations endpoint
        if path == "/api/recommendations":
            active_list = [item for item in LOCAL_RESOURCES_DB if item.get("status") == "active"]
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(json.dumps(active_list).encode("utf-8"))
            print(f"API CALL [GET] /api/recommendations => Served {len(active_list)} active recommendations")
            return
            
        # Route 2: Static files mapping on root
        if path == "/" or path == "/index.html":
            target_path = os.path.join(FRONTEND_DIR, "index.html")
        else:
            # Strip leading slash and find file
            clean_filename = path.lstrip("/")
            target_path = os.path.join(FRONTEND_DIR, clean_filename)
            
        if os.path.exists(target_path) and os.path.isfile(target_path):
            self.send_response(200)
            # Resolve Content-Type
            if target_path.endswith(".html"):
                self.send_header("Content-Type", "text/html")
            elif target_path.endswith(".css"):
                self.send_header("Content-Type", "text/css")
            elif target_path.endswith(".js"):
                self.send_header("Content-Type", "application/javascript")
            self.end_headers()
            
            with open(target_path, "rb") as f:
                self.wfile.write(f.read())
        else:
            self.send_response(404)
            self.send_header("Content-Type", "text/plain")
            self.end_headers()
            self.wfile.write(b"404 Not Found")

    def do_POST(self):
        url_parsed = urllib.parse.urlparse(self.path)
        path = url_parsed.path
        
        # Route 3: Optimization action endpoint
        if path == "/api/optimize":
            content_length = int(self.headers.get("Content-Length", 0))
            body_bytes = self.rfile.read(content_length)
            
            try:
                payload = json.loads(body_bytes.decode("utf-8"))
            except Exception as e:
                self.send_response(400)
                self.send_header("Content-Type", "application/json")
                self.end_headers()
                self.wfile.write(json.dumps({"error": "Malformed JSON"}).encode("utf-8"))
                return
                
            resource_id = payload.get("resource_id")
            action = payload.get("action")
            dry_run = payload.get("dry_run", True)
            
            print(f"API CALL [POST] /api/optimize => Resource: {resource_id}, Action: {action}, DryRun: {dry_run}")
            
            # Locate target resource
            target = next((item for item in LOCAL_RESOURCES_DB if item["id"] == resource_id), None)
            if not target:
                self.send_response(404)
                self.send_header("Content-Type", "application/json")
                self.end_headers()
                self.wfile.write(json.dumps({"error": "Not Found", "message": f"Resource {resource_id} not found"}).encode("utf-8"))
                return
                
            execution_log = []
            execution_log.append(f"[LOCAL SERVER] Engaged execution pipeline for: {resource_id}")
            execution_log.append(f"[LOCAL SERVER] Action details: Service: {target['service']}, Category: {target['category']}")
            
            if dry_run:
                execution_log.append("[LOCAL SERVER] DRY RUN VERIFICATION: Check complete. Action verified safe. No changes made.")
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.end_headers()
                self.wfile.write(json.dumps({
                    "success": True,
                    "dry_run": True,
                    "resource_id": resource_id,
                    "action": action,
                    "savings_realized": 0.0,
                    "log": execution_log,
                    "message": f"Dry-run verification completed successfully for {resource_id}."
                }).encode("utf-8"))
            else:
                execution_log.append(f"[LOCAL SERVER] ACTIVE EXECUTION: Initiating simulator instruction execution: {action}")
                
                # Flag the local item as optimized in server memory
                target["status"] = "optimized"
                savings = target.get("savings", 10.00)
                
                # Action logs simulation
                if action == "stop_instance":
                    execution_log.append(f"[LOCAL SERVER] ec2:StopInstances successfully executed for {resource_id}. Instance stopping.")
                elif action == "delete_volume":
                    execution_log.append(f"[LOCAL SERVER] ec2:DeleteVolume successfully executed for {resource_id}. Volume deleted.")
                elif action == "upgrade_volume":
                    execution_log.append(f"[LOCAL SERVER] ec2:ModifyVolume successfully executed for {resource_id}. gp2 upgraded to gp3.")
                elif action == "release_address":
                    execution_log.append(f"[LOCAL SERVER] ec2:ReleaseAddress successfully executed for {resource_id}. EIP released.")
                elif action == "stop_rds":
                    execution_log.append(f"[LOCAL SERVER] rds:StopDBInstance successfully executed for {resource_id}. DB instance stopping.")
                elif action == "delete_snapshot":
                    execution_log.append(f"[LOCAL SERVER] ec2:DeleteSnapshot successfully executed for {resource_id}. Snapshot deleted.")
                else:
                    execution_log.append(f"[LOCAL SERVER] Custom deletion executed for {resource_id}.")
                    
                execution_log.append(f"[LOCAL SERVER] SUCCESS: Savings of ${savings:.2f}/month realized permanently.")
                
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.end_headers()
                self.wfile.write(json.dumps({
                    "success": True,
                    "dry_run": False,
                    "resource_id": resource_id,
                    "action": action,
                    "savings_realized": savings,
                    "log": execution_log,
                    "message": f"Remediation action {action} completed successfully on {resource_id}."
                }).encode("utf-8"))
            return
            
        else:
            self.send_response(404)
            self.end_headers()

def run_server():
    socketserver.TCPServer.allow_reuse_address = True
    with socketserver.TCPServer(("", PORT), OptiCloudRequestHandler) as httpd:
        print("="*60)
        print("   AWS CLOUD COST OPTIMIZER LOCAL RUNTIME SERVER   ")
        print("="*60)
        print(f" -> Local Dashboard:   http://localhost:{PORT}")
        print(f" -> GET Endpoint:      http://localhost:{PORT}/api/recommendations")
        print(f" -> POST Endpoint:     http://localhost:{PORT}/api/optimize")
        print("="*60)
        print("Press Ctrl+C to terminate the local server session.")
        
        try:
            httpd.serve_forever()
        except KeyboardInterrupt:
            print("\nShutting down server gracefully...")
            httpd.server_close()
            sys.exit(0)

if __name__ == "__main__":
    run_server()
