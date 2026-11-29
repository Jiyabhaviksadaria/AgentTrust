import json
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session
from typing import Optional, Dict, Any
from datetime import datetime

from backend.app.db.session import get_db
from backend.app.models.github_connection import GitHubConnection, RepositoryAnalysis, Repository, AgentExecutionEnvironment
from backend.app.models.trust_score import TrustScoreSummary
from backend.app.services.github_auth_service import GitHubOAuth
from backend.app.services.github_analysis_service import analyze_repository, _parse_github_url
from backend.app.schemas.agent import AgentCreate

router = APIRouter(prefix="/github", tags=["GitHub Agent Scanner"])


@router.post("/connect", response_model=Dict[str, Any])
def github_connect(
    repo_url: str = Query(..., description="Full GitHub repository URL"),
    db: Session = Depends(get_db),
):
    """Initiate GitHub connection for a repository.

    Supports public repositories without authentication.
    Private repositories require OAuth authorization.
    """
    # Parse the GitHub URL
    repo_info = _parse_github_url(repo_url)
    if not repo_info:
        raise HTTPException(status_code=400, detail="Invalid GitHub repository URL")

    # Check if already connected
    existing = db.query(GitHubConnection).filter(
        GitHubConnection.repository_url == repo_url
    ).first()

    if existing:
        # Update last accessed
        existing.last_accessed = datetime.utcnow()
        existing.connection_status = "active"
        db.commit()
        return {
            "status": "already_connected",
            "connection_id": existing.id,
            "is_private": existing.is_private,
        }

    # Determine if repository is private
    # For public repos, we can analyze without OAuth
    # For private repos, we need to initiate OAuth flow
    # Check if the repo appears to be private based on URL or other signals
    # For now, we'll attempt analysis and handle private repo errors

    # Create a new GitHub connection record
    connection = GitHubConnection(
        user_id="current_user",  # In production, use authenticated user ID
        repository_url=repo_url,
        repository_name=repo_info["name"],
        repository_owner=repo_info["owner"],
        is_private=False,  # Will be updated after analysis
        connection_status="pending",
    )

    db.add(connection)
    db.commit()
    db.refresh(connection)

    # Try initial analysis (will fail gracefully for private repos without token)
    # In a full implementation, this would trigger the OAuth flow
    return {
        "status": "analysis_initiated",
        "connection_id": connection.id,
        "requires_auth": True,  # Will be determined by analysis
        "message": "Repository analysis initiated. Private repos require GitHub OAuth.",
    }


@router.post("/analyze/{connection_id}", response_model=Dict[str, Any])
def github_analyze_repository(
    connection_id: str,
    branch: str = Query("main", description="Repository branch"),
    db: Session = Depends(get_db),
):
    """Analyze a GitHub repository after authentication.

    Performs full repository analysis to detect AI agents,
    frameworks, entry points, and execution requirements.
    """
    # Retrieve the connection
    connection = db.query(GitHubConnection).filter(
        GitHubConnection.id == connection_id
    ).first()

    if not connection:
        raise HTTPException(status_code=404, detail="GitHub connection not found")

    # Check if we have an access token for private repo access
    # In a full implementation, the token would be decrypted here
    # For now, we'll attempt analysis and handle limitations

    import asyncio

    try:
        result = asyncio.run(
            analyze_repository(
                connection.repository_url,
                branch=branch,
                # access_token would be passed from frontend after OAuth
                access_token=None,  # Placeholder - would be provided after auth
            )
        )

        # Update the connection with analysis results
        connection.analysis_status = "complete" if not result.get("error") else "failed"
        connection.framework_detected = result.get("framework")
        connection.entry_point = result.get("entry_point")
        connection.language = result.get("language")
        connection.agent_name = result.get("agent_name")
        connection.agent_description = result.get("agent_description")
        connection.dependencies = json.dumps(result.get("dependencies", {}))
        connection.execution_command = result.get("execution_command")
        connection.environment_variables = json.dumps(
            result.get("environment_variables", {})
        )
        connection.is_runnable = result.get("is_runnable", False)
        connection.confidence_score = result.get("confidence", 0)
        connection.analyzed_at = datetime.utcnow()
        connection.completed_at = datetime.utcnow()

        # Also create a Repository record
        repo = Repository(
            github_connection_id=connection.id,
            repository_url=connection.repository_url,
            branch=branch,
            framework=result.get("framework"),
            entry_point=result.get("entry_point"),
            status="analyzed",
        )
        db.add(repo)

        db.commit()

        return {
            "status": "success",
            "analysis": result,
            "is_private": connection.is_private,
            "connection_id": connection.id,
        }

    except Exception as e:
        # Log the error
        connection.analysis_status = "failed"
        connection.analysis_error = str(e)
        connection.completed_at = datetime.utcnow()
        db.commit()

        return {
            "status": "error",
            "error": str(e),
            "connection_id": connection.id,
        }


@router.post("/analyze/public/{repo_name}", response_model=Dict[str, Any])
def github_analyze_public(
    repo_name: str,
    branch: str = Query("main", description="Repository branch"),
    db: Session = Depends(get_db),
):
    """Analyze a public GitHub repository without authentication.

    This endpoint is for public repositories only.
    Private repositories must use the /connect /analyze flow.
    """
    # Construct the GitHub URL
    github_url = f"https://github.com/{repo_name}"

    # Check if already analyzed
    existing = db.query(RepositoryAnalysis).filter(
        RepositoryAnalysis.repository_url == github_url
    ).first()

    if existing and existing.analysis_status == "complete":
        return {
            "status": "already_analyzed",
            "analysis_id": existing.id,
            "framework": existing.framework_detected,
            "entry_point": existing.entry_point,
            "language": existing.language,
            "agent_name": existing.agent_name,
        }

    import asyncio

    try:
        result = asyncio.run(
            analyze_repository(github_url, branch=branch, access_token=None)
        )

        # Create analysis record
        analysis = RepositoryAnalysis(
            github_connection_id="public_analyzer",
            repository_url=github_url,
            branch=branch,
            commit_sha=None,
            framework_detected=result.get("framework"),
            entry_point=result.get("entry_point"),
            language=result.get("language"),
            agent_name=result.get("agent_name"),
            agent_description=result.get("agent_description"),
            dependencies=json.dumps(result.get("dependencies", {})),
            execution_command=result.get("execution_command"),
            environment_variables=json.dumps(result.get("environment_variables", {})),
            is_runnable=result.get("is_runnable", False),
            confidence_score=result.get("confidence", 0),
            analysis_status="complete",
            analyzed_at=datetime.utcnow(),
            completed_at=datetime.utcnow(),
        )

        db.add(analysis)
        db.commit()

        return {
            "status": "success",
            "analysis": result,
        }

    except Exception as e:
        return {
            "status": "error",
            "error": str(e),
        }


@router.get("/status/{connection_id}", response_model=Dict[str, Any])
def github_connection_status(
    connection_id: str,
    db: Session = Depends(get_db),
):
    """Get the status of a GitHub connection and its analysis."""
    connection = db.query(GitHubConnection).filter(
        GitHubConnection.id == connection_id
    ).first()

    if not connection:
        raise HTTPException(status_code=404, detail="GitHub connection not found")

    # Get the latest analysis if available
    analysis = (
        db.query(RepositoryAnalysis)
        .filter(RepositoryAnalysis.github_connection_id == connection_id)
        .order_by(RepositoryAnalysis.analyzed_at.desc())
        .first()
    )

    # Get the repository
    repo = (
        db.query(Repository)
        .filter(Repository.github_connection_id == connection_id)
        .order_by(Repository.created_at.desc())
        .first()
    )

    return {
        "connection_id": connection.id,
        "repository_url": connection.repository_url,
        "is_private": connection.is_private,
        "connection_status": connection.connection_status,
        "analysis_status": analysis.analysis_status if analysis else "pending",
        "framework_detected": analysis.framework_detected if analysis else None,
        "entry_point": analysis.entry_point if analysis else None,
        "language": analysis.language if analysis else None,
        "agent_name": analysis.agent_name if analysis else None,
        "is_runnable": analysis.is_runnable if analysis else False,
        "confidence_score": analysis.confidence_score if analysis else 0,
        "last_analyzed": analysis.analyzed_at if analysis else None,
        "repository": {
            "id": repo.id if repo else None,
            "framework": repo.framework if repo else None,
            "status": repo.status if repo else None,
        } if repo else None,
    }


@router.post("/disconnect/{connection_id}", response_model=Dict[str, Any])
def github_disconnect(
    connection_id: str,
    db: Session = Depends(get_db),
):
    """Disconnect a GitHub connection and revoke access."""
    connection = db.query(GitHubConnection).filter(
        GitHubConnection.id == connection_id
    ).first()

    if not connection:
        raise HTTPException(status_code=404, detail="GitHub connection not found")

    # Revoke the token if we have one
    # In production, would call GitHub's revocation endpoint
    connection.connection_status = "revoked"
    connection.is_private = False
    db.commit()

    return {
        "status": "success",
        "message": "GitHub connection disconnected successfully",
        "connection_id": connection.id,
    }


@router.post("/execute/{connection_id}", response_model=Dict[str, Any])
def github_execute_agent(
    connection_id: str,
    env_variables: Optional[str] = Query(None, description="JSON string of environment variables"),
    timeout_override: Optional[int] = Query(None, description="Timeout in seconds"),
    db: Session = Depends(get_db),
):
    """Execute the analyzed agent in an isolated Docker container.

    Requires successful repository analysis first.
    Returns execution results and agent health status.
    """
    from backend.app.services.docker_execution_service import IsolatedExecutionEnvironment

    # Retrieve the connection
    connection = db.query(GitHubConnection).filter(
        GitHubConnection.id == connection_id
    ).first()

    if not connection:
        raise HTTPException(status_code=404, detail="GitHub connection not found")

    # Check if analysis has been completed
    analysis = (
        db.query(RepositoryAnalysis)
        .filter(RepositoryAnalysis.github_connection_id == connection_id)
        .order_by(RepositoryAnalysis.analyzed_at.desc())
        .first()
    )

    if not analysis or not analysis.is_runnable:
        raise HTTPException(
            status_code=400,
            detail="Repository analysis not complete or agent not runnable",
        )

    # Parse environment variables if provided
    env_var_dict = {}
    if env_variables:
        try:
            env_var_dict = json.loads(env_variables)
        except json.JSONDecodeError:
            raise HTTPException(status_code=400, detail="Invalid JSON in environment variables")

    # Initialize execution environment
    exec_env = IsolatedExecutionEnvironment(
        db_access=False,  # Never direct DB access from sandbox
        network_allowlist=[  # Only allow model provider networks
            "api.openai.com",
            "api.anthropic.com",
            "generativelanguage.googleapis.com",
        ],
    )

    # Execute the agent in isolated environment
    result = exec_env.execute_agent(
        repository_url=connection.repository_url,
        branch=analysis.branch or "main",
        env_variables=env_var_dict,
        timeout_override=timeout_override,
    )

    # Validate health check
    health_check = exec_env.validate_container_health(result.container_id)

    # Clean up container
    exec_env.cleanup_container(result.container_id)

    # Return execution results
    return {
        "status": "success" if result.success else "execution_error",
        "execution_result": result.to_dict(),
        "container_id": result.container_id,
        "health_check": health_check,
        "execution_time": result.execution_time,
        "agent_name": analysis.agent_name,
        "framework": analysis.framework_detected,
        "entry_point": analysis.entry_point,
        "is_runnable": analysis.is_runnable,
        "confidence_score": analysis.confidence_score,
    }