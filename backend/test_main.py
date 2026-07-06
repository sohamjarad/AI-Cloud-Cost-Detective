import pytest
from fastapi.testclient import TestClient
from unittest.mock import patch, MagicMock
import subprocess
import os

# Set dummy DATABASE_URL and JWT_SECRET for test importing/running
os.environ["DATABASE_URL"] = "postgresql://dummy:dummy@localhost:5432/dummy"
os.environ["JWT_SECRET"] = "test-secret-key"

from main import app
import aws_scanner
import ai_analyzer
import db
import auth_utils

# Disable actual database initialization in tests
@pytest.fixture(autouse=True)
def mock_db_init():
    with patch("db.init_db") as mock_init, patch("db.close_db") as mock_close:
        yield

client = TestClient(app)

# Helper to generate headers
def get_auth_headers(user_id=1):
    token = auth_utils.create_access_token(user_id)
    return {"Authorization": f"Bearer {token}"}

# Tests for resource groups
def test_get_resource_groups_no_auth():
    response = client.get("/api/resource-groups")
    assert response.status_code == 401
    assert "Missing Authorization header" in response.json()["detail"]

@patch("shutil.which")
def test_get_resource_groups_cli_not_installed(mock_which):
    mock_which.return_value = None
    headers = get_auth_headers(user_id=1)
    response = client.get("/api/resource-groups", headers=headers)
    assert response.status_code == 503
    assert "AWS CLI ('aws') is not installed" in response.json()["detail"]

@patch("shutil.which")
@patch("subprocess.run")
def test_get_resource_groups_not_logged_in(mock_run, mock_which):
    mock_which.return_value = "/usr/bin/aws"
    mock_run.side_effect = subprocess.CalledProcessError(
        returncode=1,
        cmd=["aws", "sts", "get-caller-identity", "--output", "json"],
        stderr="Please configure AWS CLI credentials"
    )
    headers = get_auth_headers(user_id=1)
    response = client.get("/api/resource-groups", headers=headers)
    assert response.status_code == 401
    assert "Not authenticated to AWS" in response.json()["detail"]

@patch("shutil.which")
@patch("subprocess.run")
def test_get_resource_groups_success(mock_run, mock_which):
    mock_which.return_value = "/usr/bin/aws"
    mock_account_show = MagicMock()
    mock_account_show.stdout = '{"UserId": "AIDAMOCK"}'
    
    mock_group_list = MagicMock()
    mock_group_list.stdout = '["rg-dev", "rg-prod"]'
    mock_run.side_effect = [mock_account_show, mock_group_list]
    headers = get_auth_headers(user_id=1)
    response = client.get("/api/resource-groups", headers=headers)
    assert response.status_code == 200
    assert response.json() == {
        "resource_groups": ["rg-dev", "rg-prod"]
    }

# Auth tests
@patch("db.get_user_by_email")
@patch("db.create_user")
def test_signup_success(mock_create, mock_get):
    mock_get.return_value = None
    mock_create.return_value = 1
    
    response = client.post("/api/auth/signup", json={"email": "new@example.com", "password": "password123"})
    assert response.status_code == 200
    assert "access_token" in response.json()
    assert response.json()["token_type"] == "bearer"

@patch("db.get_user_by_email")
def test_signup_duplicate_email(mock_get):
    mock_get.return_value = {"id": 1, "email": "exists@example.com", "password_hash": "somehash"}
    
    response = client.post("/api/auth/signup", json={"email": "exists@example.com", "password": "password123"})
    assert response.status_code == 400
    assert "Email already registered" in response.json()["detail"]

@patch("db.get_user_by_email")
def test_login_success(mock_get):
    password = "password123"
    hashed = auth_utils.hash_password(password)
    mock_get.return_value = {"id": 1, "email": "test@example.com", "password_hash": hashed}
    
    response = client.post("/api/auth/login", json={"email": "test@example.com", "password": password})
    assert response.status_code == 200
    assert "access_token" in response.json()

@patch("db.get_user_by_email")
def test_login_invalid_password(mock_get):
    password = "password123"
    hashed = auth_utils.hash_password(password)
    mock_get.return_value = {"id": 1, "email": "test@example.com", "password_hash": hashed}
    
    response = client.post("/api/auth/login", json={"email": "test@example.com", "password": "wrongpassword"})
    assert response.status_code == 401
    assert "Invalid email or password" in response.json()["detail"]

# Analyze endpoint tests
def test_start_analysis_no_auth():
    response = client.post("/api/analyze", json={"resource_group": "rg-dev"})
    assert response.status_code == 401

@patch("db.create_analysis")
def test_start_analysis_success(mock_create):
    mock_create.return_value = 42
    
    headers = get_auth_headers(user_id=1)
    response = client.post("/api/analyze", json={"resource_group": "rg-dev"}, headers=headers)
    assert response.status_code == 200
    assert response.json() == {
        "analysis_id": 42,
        "status": "Pending",
        "resource_group": "rg-dev"
    }

# History tests
def test_get_history_no_auth():
    response = client.get("/api/history")
    assert response.status_code == 401

@patch("db.get_analyses_by_user")
def test_get_history_success(mock_get):
    mock_get.return_value = [
        {
            "id": 42,
            "user_id": 1,
            "resource_group": "rg-dev",
            "resources_scanned": 5,
            "issues_found": 2,
            "estimated_savings": "$120.00",
            "analysis_result": {"summary": "Optimization recommended"},
            "status": "Completed",
            "created_at": "2026-07-06T12:00:00"
        }
    ]
    
    headers = get_auth_headers(user_id=1)
    response = client.get("/api/history", headers=headers)
    assert response.status_code == 200
    assert len(response.json()["analyses"]) == 1
    assert response.json()["analyses"][0]["resource_group"] == "rg-dev"

# WebSocket progress tests
@patch("ai_analyzer.analyze_resources")
@patch("aws_scanner.scan_resource_group")
@patch("db.update_analysis")
@patch("db.update_analysis_status")
@patch("db.get_analysis")
def test_websocket_progress_success(mock_get_analysis, mock_update_status, mock_update_analysis, mock_scan, mock_analyze):
    mock_get_analysis.return_value = {
        "id": 42,
        "user_id": 1,
        "resource_group": "rg-dev",
        "resources_scanned": 0,
        "issues_found": 0,
        "estimated_savings": "$0.00",
        "analysis_result": {},
        "status": "Pending",
        "created_at": "2026-07-06T12:00:00"
    }
    mock_scan.return_value = [{"name": "vm1", "type": "Microsoft.Compute/virtualMachines"}]
    mock_analyze.return_value = {
        "summary": "Looks clean",
        "estimated_monthly_savings": "$10.00",
        "issues": [{"resource_name": "vm1", "severity": "low", "description": "some issue", "estimated_savings": "$10.00", "fix_command": "az vm stop"}]
    }
    
    with client.websocket_connect("/ws/progress/42") as websocket:
        msg1 = websocket.receive_json()
        assert "Fetching resource groups" in msg1["message"]
        
        msg2 = websocket.receive_json()
        assert "Scanning resources in rg-dev" in msg2["message"]
        
        msg3 = websocket.receive_json()
        assert "Analyzing costs with AI" in msg3["message"]
        
        msg4 = websocket.receive_json()
        assert "Storing results" in msg4["message"]
        
        msg5 = websocket.receive_json()
        assert msg5["status"] == "complete"
        assert msg5["message"] == "Analysis complete"
        assert msg5["analysis"]["resources_scanned"] == 1
        assert msg5["analysis"]["estimated_savings"] == "$10.00"

    mock_get_analysis.assert_called_once_with(42)
    mock_scan.assert_called_once_with("rg-dev")
    mock_analyze.assert_called_once_with([{"name": "vm1", "type": "Microsoft.Compute/virtualMachines"}], "rg-dev")
    mock_update_analysis.assert_called_once()

# Direct tests for ai_analyzer.py

@patch("ai_analyzer.OpenAI")
@patch("os.getenv")
def test_ai_analyzer_success(mock_getenv, mock_openai):
    mock_getenv.return_value = "fake-openai-key"
    mock_client = MagicMock()
    mock_openai.return_value = mock_client
    
    mock_response = MagicMock()
    mock_message = MagicMock()
    mock_message.content = '{"summary": "Cost savings look good.", "estimated_monthly_savings": "$120.00", "issues": []}'
    mock_response.choices = [MagicMock(message=mock_message)]
    mock_client.chat.completions.create.return_value = mock_response
    
    result = ai_analyzer.analyze_resources([{"name": "vm1"}], "rg-dev")
    assert result["summary"] == "Cost savings look good."
    assert result["estimated_monthly_savings"] == "$120.00"
    assert result["issues"] == []

@patch("os.getenv")
def test_ai_analyzer_key_missing(mock_getenv):
    mock_getenv.return_value = None
    result = ai_analyzer.analyze_resources([], "rg-dev")
    assert "Demo Mode Cost Analysis" in result["summary"]

@patch("ai_analyzer.OpenAI")
@patch("os.getenv")
def test_ai_analyzer_api_error(mock_getenv, mock_openai):
    mock_getenv.return_value = "fake-openai-key"
    mock_client = MagicMock()
    mock_openai.return_value = mock_client
    mock_client.chat.completions.create.side_effect = Exception("Connection error")
    
    result = ai_analyzer.analyze_resources([{"name": "server1"}], "rg-dev")
    assert "Demo Mode Cost Analysis" in result["summary"]
