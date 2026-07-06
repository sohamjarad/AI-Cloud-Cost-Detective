from fastapi import FastAPI, HTTPException, status, Header, Depends, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from typing import List, Dict, Any
from dotenv import load_dotenv
from contextlib import asynccontextmanager
from starlette.concurrency import run_in_threadpool

# Load environment variables
load_dotenv()

import aws_scanner
import ai_analyzer
import db
import auth_utils

@asynccontextmanager
async def lifespan(app: FastAPI):
    # Initialize connection pool and tables
    db.init_db()
    yield
    # Clean up connection pool on shutdown
    db.close_db()

app = FastAPI(title="AI Cloud Cost Detective API", lifespan=lifespan)

# Enable CORS for http://localhost:5173
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

class AnalyzeRequest(BaseModel):
    resource_group: str

class AuthRequest(BaseModel):
    email: str
    password: str

# JWT Dependency to protect endpoints
def get_current_user_id(authorization: str = Header(None)) -> int:
    if not authorization:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Missing Authorization header."
        )
    if not authorization.startswith("Bearer "):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid authorization scheme. Must be Bearer."
        )
    token = authorization.split(" ")[1]
    user_id = auth_utils.decode_access_token(token)
    if user_id is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid token or expired."
        )
    return user_id

# Auth routes

@app.post("/api/auth/signup")
def signup(req: AuthRequest):
    try:
        existing = db.get_user_by_email(req.email)
        if existing:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Email already registered."
            )
        hashed = auth_utils.hash_password(req.password)
        user_id = db.create_user(req.email, hashed)
        token = auth_utils.create_access_token(user_id)
        return {"access_token": token, "token_type": "bearer"}
    except Exception as e:
        if isinstance(e, HTTPException):
            raise e
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Database error during signup: {str(e)}"
        )

@app.post("/api/auth/login")
def login(req: AuthRequest):
    try:
        user = db.get_user_by_email(req.email)
        if not user or not auth_utils.verify_password(req.password, user["password_hash"]):
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid email or password."
            )
        token = auth_utils.create_access_token(user["id"])
        return {"access_token": token, "token_type": "bearer"}
    except Exception as e:
        if isinstance(e, HTTPException):
            raise e
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Database error during login: {str(e)}"
        )

# Scanner routes

@app.get("/api/resource-groups")
def get_resource_groups(user_id: int = Depends(get_current_user_id)):
    try:
        groups = aws_scanner.list_resource_groups()
        return {"resource_groups": groups}
    except aws_scanner.AWSCLINotInstalledError as e:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=str(e)
        )
    except aws_scanner.AWSCLINotLoggedInError as e:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=str(e)
        )
    except aws_scanner.AWSCLIError as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=str(e)
        )

@app.post("/api/analyze")
def start_analysis(req: AnalyzeRequest, user_id: int = Depends(get_current_user_id)):
    try:
        # Create pending analysis in DB
        analysis_id = db.create_analysis(user_id, req.resource_group)
        return {
            "analysis_id": analysis_id,
            "status": "Pending",
            "resource_group": req.resource_group
        }
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to initialize analysis: {str(e)}"
        )

@app.get("/api/history")
def get_history(user_id: int = Depends(get_current_user_id)):
    try:
        analyses = db.get_analyses_by_user(user_id)
        return {"analyses": analyses}
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to fetch analysis history: {str(e)}"
        )

# Live updates Websocket

@app.websocket("/ws/progress/{analysis_id}")
async def websocket_progress(websocket: WebSocket, analysis_id: int):
    await websocket.accept()
    try:
        # 1. Fetch analysis details from DB safely
        analysis = await run_in_threadpool(db.get_analysis, analysis_id)
        if not analysis:
            await websocket.send_json({"status": "error", "message": "Analysis record not found."})
            await websocket.close()
            return
            
        rg_name = analysis["resource_group"]
        
        # 2. Fetching resource groups status update
        await websocket.send_json({"status": "progress", "message": "Fetching resource groups..."})
        
        # 3. Scanning resources in <rg>
        await websocket.send_json({"status": "progress", "message": f"Scanning resources in {rg_name}..."})
        await run_in_threadpool(db.update_analysis_status, analysis_id, "Scanning")
        
        try:
            resources = await run_in_threadpool(aws_scanner.scan_resource_group, rg_name)
        except Exception as e:
            await run_in_threadpool(db.update_analysis_status, analysis_id, "Failed")
            await websocket.send_json({"status": "error", "message": f"Scan failed: {str(e)}"})
            await websocket.close()
            return
            
        # 4. Analyzing costs with AI
        await websocket.send_json({"status": "progress", "message": "Analyzing costs with AI..."})
        await run_in_threadpool(db.update_analysis_status, analysis_id, "Analyzing")
        
        try:
            analysis_result = await run_in_threadpool(ai_analyzer.analyze_resources, resources, rg_name)
        except Exception as e:
            await run_in_threadpool(db.update_analysis_status, analysis_id, "Failed")
            await websocket.send_json({"status": "error", "message": f"AI analysis failed: {str(e)}"})
            await websocket.close()
            return
            
        # 5. Storing results
        await websocket.send_json({"status": "progress", "message": "Storing results..."})
        
        estimated_savings = analysis_result.get("estimated_monthly_savings", "$0.00")
        issues_found = len(analysis_result.get("issues", []))
        
        await run_in_threadpool(
            db.update_analysis,
            analysis_id,
            len(resources),
            issues_found,
            estimated_savings,
            analysis_result,
            "Completed"
        )
        
        # 6. Analysis complete
        await websocket.send_json({
            "status": "complete",
            "message": "Analysis complete",
            "analysis": {
                "id": analysis_id,
                "resource_group": rg_name,
                "resources_scanned": len(resources),
                "issues_found": issues_found,
                "estimated_savings": estimated_savings,
                "analysis_result": analysis_result,
                "status": "Completed"
            }
        })
        
    except WebSocketDisconnect:
        print(f"WebSocket disconnected for analysis {analysis_id}")
    except Exception as e:
        try:
            await websocket.send_json({"status": "error", "message": f"Internal error: {str(e)}"})
        except Exception:
            pass
    finally:
        try:
            await websocket.close()
        except Exception:
            pass
