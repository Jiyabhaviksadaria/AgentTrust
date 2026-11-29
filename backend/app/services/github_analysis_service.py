"""
GitHub Repository Analysis Service.

Inspects GitHub repositories to identify AI agents, their frameworks,
entry points, dependencies, and execution requirements.
"""

import json
import re
import base64
from typing import Any, Dict, List, Optional, Tuple
from urllib.parse import urlparse

import aiohttp  # Will be used async


# ---------------------------------------------------------------------------
# Framework detection constants
# ---------------------------------------------------------------------------

LANGCHAIN_KEYWORDS = {"langchain", "langgraph", "langchain.agent", "langgraph.graph"}
CREWAI_KEYWORDS = {"crewai", "crew"}
AUTOGEN_KEYWORDS = {"autogen", "ogen", "openai-agent", "swarm"}
OPENAI_AGENTS_SDK_KEYWORDS = {"openai-agents", "agents sdk", "agentsdk"}
GOOGLE_ADK_KEYWORDS = {"google-adk", "adk", "agent development kit"}
FASTAPI_KEYWORDS = {"fastapi", "fastapi.app"}
FLASK_KEYWORDS = {"flask", "flask.app"}
DJANGO_KEYWORDS = {"django", "manage.py"}


# ---------------------------------------------------------------------------
# Helper: fetch repository content from GitHub
# ---------------------------------------------------------------------------

async def fetch_github_file(
    session: aiohttp.ClientSession,
    repo_info: Dict[str, str],
    file_path: str,
    branch: str = "main",
) -> Optional[Dict[str, Any]]:
    """Fetch a file from a GitHub repository.

    Returns dict with 'content' (base64 decoded) and 'encoding' fields,
    or None if the file cannot be fetched.
    """
    owner = repo_info["owner"]
    name = repo_info["name"]
    url = f"https://api.github.com/repos/{owner}/{name}/contents/{file_path}?ref={branch}"

    headers = {
        "Accept": "application/vnd.github.v3+json",
        "User-Agent": "AgentTrust-GitHubScanner/1.0",
    }

    try:
        async with session.get(url, headers=headers) as resp:
            if resp.status == 200:
                data = await resp.json()
                content = ""
                if data.get("content"):
                    content = base64.b64decode(data["content"]).decode("utf-8", errors="replace")
                return {
                    "path": data.get("path"),
                    "type": data.get("type"),
                    "size": data.get("size"),
                    "content": content,
                    "sha": data.get("sha"),
                    "encoding": data.get("encoding", "base64"),
                }
            elif resp.status == 304:
                # Not modified; try a best-effort cache read
                return None
            else:
                return None
    except Exception as e:
        # Log but don't fail analysis for a single missing file
        return None


# ---------------------------------------------------------------------------
# Core analysis functions
# ---------------------------------------------------------------------------


def detect_framework_from_readme(
    readme_content: str,
    repo_info: Dict[str, str],
) -> Optional[str]:
    """Attempt to detect the AI agent framework from README content."""
    if not readme_content:
        return None

    text = readme_content.lower()

    # Check for framework keywords
    for keyword in LANGCHAIN_KEYWORDS:
        if keyword in text:
            return "langgraph" if "langgraph" in text else "langchain"

    for keyword in CREWAI_KEYWORDS:
        if keyword in text:
            return "crewai"

    for keyword in AUTOGEN_KEYWORDS:
        if keyword in text:
            return "autogen"

    for keyword in OPENAI_AGENTS_SDK_KEYWORDS:
        if keyword in text:
            return "openai-agents"

    for keyword in GOOGLE_ADK_KEYWORDS:
        if keyword in text:
            return "google-adk"

    # Check for configuration files
    if _has_pyproject_toml_with_framework(repo_info):
        return _detect_framework_from_pyproject(repo_info)

    if _has_package_json_with_framework(repo_info):
        return _detect_framework_from_package_json(repo_info)

    return None


def _has_pyproject_toml_with_framework(repo_info: Dict[str, str]) -> bool:
    """Check if pyproject.toml indicates a framework."""
    # This would be checked during full analysis
    pass


def _has_package_json_with_framework(repo_info: Dict[str, str]) -> bool:
    """Check if package.json indicates a framework."""
    # This would be checked during full analysis
    pass


def _detect_framework_from_pyproject(
    repo_info: Dict[str, str],
    session: Optional[aiohttp.ClientSession] = None,
    branch: str = "main",
) -> Optional[str]:
    """Detect framework from pyproject.toml contents."""
    # Try to fetch pyproject.toml
    ...


def _detect_framework_from_package_json(
    repo_info: Dict[str, str],
    session: Optional[aiohttp.ClientSession] = None,
    branch: str = "main",
) -> Optional[str]:
    """Detect framework from package.json contents."""
    ...


# ---------------------------------------------------------------------------
# Entry point: analyze a repository
# -------------------------------------------------------------------------


async def analyze_repository(
    github_url: str,
    branch: str = "main",
    access_token: Optional[str] = None,
) -> Dict[str, Any]:
    """Analyze a GitHub repository and return a structured RepositoryAnalysis result.

    Returns a dict with the following keys:
        - framework: detected framework or None
        - entry_point: identified entry point or None
        - language: detected language
        - agent_name: inferred agent name
        - agent_description: inferred description
        - dependencies: dict of parsed dependencies
        - execution_command: how to run the agent
        - environment_variables: required env vars
        - is_runnable: whether the agent can be executed
        - confidence: confidence score 0-100
        - error: error message if analysis failed
    """
    # Parse GitHub URL
    repo_info = _parse_github_url(github_url)
    if not repo_info:
        return {
            "framework": None,
            "entry_point": None,
            "language": None,
            "agent_name": None,
            "agent_description": None,
            "dependencies": {},
            "execution_command": None,
            "environment_variables": {},
            "is_runnable": False,
            "confidence": 0,
            "error": "Invalid GitHub repository URL",
        }

    # Set up session for API calls
    async with aiohttp.ClientSession() as session:
        # Fetch key files
        readme = await fetch_github_file(session, repo_info, "README.md", branch)
        pyproject = await fetch_github_file(session, repo_info, "pyproject.toml", branch)
        package_json = await fetch_github_file(session, repo_info, "package.json", branch)
        requirements = await fetch_github_file(
            session, repo_info, "requirements.txt", branch
        )
        dockerfile = await fetch_github_file(session, repo_info, "Dockerfile", branch)
        docker_compose = await fetch_github_file(
            session, repo_info, "docker-compose.yml", branch
        )

        # Detect framework
        framework = None
        if readme:
            framework = detect_framework_from_readme(readme.content, repo_info)
        if not framework and pyproject:
            framework = _detect_framework_from_pyproject_contents(pyproject.get("content", ""))
        if not framework and package_json:
            framework = _detect_framework_from_package_json_contents(
                package_json.get("content", "")
            )

        # Extract agent info
        agent_name = None
        agent_description = None
        if readme:
            agent_name, agent_description = _extract_agent_info_from_readme(readme.content)

        # Determine language
        language = _detect_language(readme, pyproject, package_json, requirements)

        # Extract dependencies
        dependencies = _extract_dependencies(
            requirements, pyproject, package_json
        )

        # Determine entry point and execution command
        entry_point = _extract_entry_point(
            framework, readme, pyproject, package_json
        )
        execution_command = _extract_execution_command(
            framework, requirements, package_json, dockerfile, docker_compose
        )

        # Determine environment variables
        environment_variables = _extract_environment_variables(
            readme, pyproject, package_json, requirements
        )

        # Determine if runnable
        is_runnable = _is_agent_runnable(
            framework, entry_point, dependencies, language
        )

        # Compute confidence
        confidence = _compute_confidence(
            framework is not None,
            entry_point is not None,
            readme is not None,
            package_json is not None,
            pyproject is not None,
        )

        return {
            "framework": framework,
            "entry_point": entry_point,
            "language": language,
            "agent_name": agent_name,
            "agent_description": agent_description,
            "dependencies": dependencies,
            "execution_command": execution_command,
            "environment_variables": environment_variables,
            "is_runnable": is_runnable,
            "confidence": confidence,
            "error": None,
        }


def _parse_github_url(github_url: str) -> Optional[Dict[str, str]]:
    """Parse a GitHub URL to extract owner and repo name."""
    # Handle various GitHub URL formats
    # Normalize the URL by stripping protocol and trailing slash
    normalized = github_url
    if normalized.startswith(("http://", "https://")):
        # Remove protocol and path prefix
        normalized = normalized.split("://", 1)[1]
        # Remove leading slash if any
        normalized = normalized.lstrip("/")
    
    patterns = [
        r"github\.com[:/]([^/]+)/([^/]+)",
        r"github\.com/([^/]+)/([^/]+)",
        r"git[:/]([^/]+)/([^/]+)",
    ]

    for pattern in patterns:
        match = re.match(pattern, normalized)
        if match:
            groups = match.groups()
            if len(groups) >= 2:
                owner, name = groups[0], groups[1]
                # Strip .git suffix
                if name.endswith(".git"):
                    name = name[:-4]
                return {"owner": owner, "name": name}

    return None


def _detect_language(
    readme: Optional[Dict],
    pyproject: Optional[Dict],
    package_json: Optional[Dict],
    requirements: Optional[Dict],
) -> Optional[str]:
    """Detect the primary programming language."""
    # Check package.json first (JavaScript/TypeScript)
    if package_json and package_json.get("content"):
        try:
            pkg = json.loads(package_json["content"])
            lang = pkg.get("languages") or pkg.get("language")
            if lang:
                return lang
        except (json.JSONDecodeError, AttributeError):
            pass

    # Check pyproject.toml for Python
    if pyproject and pyproject.get("content"):
        return "python"

    # Check requirements.txt
    if requirements and requirements.get("content"):
        return "python"

    # Check README for language hints
    if readme and readme.get("content"):
        text = readme["content"].lower()
        if "python" in text or "py" in text:
            return "python"
        if "javascript" in text or "node" in text or "npm" in text:
            return "javascript"
        if "typescript" in text or "ts" in text:
            return "typescript"

    return None


def _extract_dependencies(
    requirements: Optional[Dict],
    pyproject: Optional[Dict],
    package_json: Optional[Dict],
) -> Dict[str, Any]:
    """Extract project dependencies from various config files."""
    deps = {}

    # Parse requirements.txt
    if requirements and requirements.get("content"):
        text = requirements["content"]
        for line in text.split("\n"):
            line = line.strip()
            # Skip comments and empty lines
            if not line or line.startswith("#"):
                continue
            # Parse package==version or package>=version
            match = re.match(r"^([a-zA-Z0-9_\-\.]+)(==|>=|<=|!=)?(.*)?$", line)
            if match:
                package = match.group(1).lower()
                version = match.group(3).strip() if match.group(3) else None
                if package:
                    deps[package] = version

    # Parse pyproject.toml
    if pyproject and pyproject.get("content"):
        try:
            toml_data = json.loads(
                pyproject["content"].replace("pyproject.toml", "")
            )  # Fallback - real TOML parsing would be more complex
        except json.JSONDecodeError:
            pass

    # Parse package.json dependencies
    if package_json and package_json.get("content"):
        try:
            pkg = json.loads(package_json["content"])
            deps.update(pkg.get("dependencies", {}))
            deps.update(pkg.get("devDependencies", {}))
        except json.JSONDecodeError:
            pass

    return deps


def _extract_agent_info_from_readme(
    readme_content: str,
) -> Tuple[Optional[str], Optional[str]]:
    """Extract agent name and description from README."""
    if not readme_content:
        return None, None

    lines = readme_content.split("\n")
    name = None
    description = None

    for line in lines:
        line = line.strip()
        # Look for title/header patterns
        if not name and (line.startswith("#") or line.startswith("##")):
            # Remove markdown headers
            clean = line.lstrip("#").strip()
            if clean and len(clean) > 2:
                name = clean
        # Look for description (first paragraph after title)
        if name and not description:
            if line and not line.startswith("#") and len(line) > 5:
                if description is None:
                    description = line

    # Fallback: use first substantial line if no header found
    if not name and not description:
        for line in lines:
            line = line.strip()
            if len(line) > 10 and not line.startswith("#"):
                name = line.split("[")[0]  # Remove bracketed parts
                description = line
                break

    return name, description


def _extract_entry_point(
    framework: Optional[str],
    readme: Optional[Dict],
    pyproject: Optional[Dict],
    package_json: Optional[Dict],
) -> Optional[str]:
    """Extract the agent entry point based on framework."""
    if framework == "langgraph" or framework == "langchain":
        # Look for Python module entry points
        if readme and readme.get("content"):
            text = readme["content"]
            # Look for patterns like "python -m myagent" or "python run.py"
            match = re.search(r"`([^`]+)`", text)
            if match:
                return match.group(1)
        return None

    elif framework == "crewai":
        # CrewAI agents typically have a main.py or similar
        if pyproject:
            return "main.py"
        return None

    elif framework == "autogen":
        # AutoGen typically uses agent chat scripts
        if package_json:
            return "chat.py"
        return None

    elif framework == "openai-agents":
        # OpenAI Agents SDK typically uses main.py
        return "main.py"

    elif framework:
        # Generic: check for Python or JS entry points
        if readme and readme.get("content"):
            text = readme["content"]
            # Look for common entry point patterns
            for pattern in [r"main\.py", r"run\.py", r"start\.py", r"index\.py"]:
                if pattern in text.lower():
                    return pattern
        return None

    return None


def _extract_execution_command(
    framework: Optional[str],
    requirements: Optional[Dict],
    package_json: Optional[Dict],
    dockerfile: Optional[Dict],
    docker_compose: Optional[Dict],
) -> Optional[str]:
    """Determine how to execute the agent."""
    # Check for Docker first
    if dockerfile and dockerfile.get("content"):
        text = dockerfile["content"].lower()
        if "python" in text or "pip install" in text:
            return "docker build && docker run"

    if docker_compose and docker_compose.get("content"):
        text = docker_compose["content"].lower()
        if "agent" in text or "service" in text:
            return "docker-compose up"

    # Framework-specific commands
    if framework == "langgraph" or framework == "langchain":
        return "python -m langgraph_agent"  # Generic fallback

    if framework == "crewai":
        return "crewai run"

    if framework == "autogen":
        return "python -m autogen_agent"

    if framework == "openai-agents":
        return "python -m openai_agents"

    # Check package.json for npm scripts
    if package_json and package_json.get("content"):
        try:
            pkg = json.loads(package_json["content"])
            scripts = pkg.get("scripts", {})
            if scripts:
                # Look for start, dev, or agent-related scripts
                for key in ["start", "dev", "agent", "run"]:
                    if key in scripts:
                        return f"npm run {key}"
        except json.JSONDecodeError:
            pass

    # Check requirements.txt for execution hints
    if requirements and requirements.get("content"):
        text = requirements["content"].lower()
        if "flask" in text:
            return "python -m flask run"
        if "fastapi" in text:
            return "python -m uvicorn main:app"

    return None


def _extract_environment_variables(
    readme: Optional[Dict],
    pyproject: Optional[Dict],
    package_json: Optional[Dict],
    requirements: Optional[Dict],
) -> Dict[str, str]:
    """Extract required environment variables."""
    env_vars = {}

    # Check README for env var mentions
    if readme and readme.get("content"):
        text = readme["content"]
        # Look for common env var patterns
        env_patterns = [
            r"OPENAI_API_KEY",
            r"ANTHROPIC_API_KEY",
            r"API_KEY",
            r"API_BASE",
            r"PORT",
        ]
        for pattern in env_patterns:
            matches = re.findall(pattern, text, re.IGNORECASE)
            for match in matches:
                env_key = match.group(0).upper()
                if env_key not in env_vars:
                    env_vars[env_key] = "required (from README reference)"

    # Check pyproject.toml for python settings
    if pyproject and pyproject.get("content"):
        # Python packages might specify env vars
        pass

    # Check package.json
    if package_json and package_json.get("content"):
        try:
            pkg = json.loads(package_json["content"])
            # Some packages specify env in configs
            env_script = pkg.get("scripts", {}).get("env", "")
            if env_script:
                env_vars["GENERATE_ENV"] = env_script
        except json.JSONDecodeError:
            pass

    return env_vars


def _is_agent_runnable(
    framework: Optional[str],
    entry_point: Optional[str],
    dependencies: Dict[str, Any],
    language: Optional[str],
) -> bool:
    """Determine if the repository contains a runnable AI agent."""
    # Must have a framework detected and an entry point
    if not framework or not entry_point:
        return False

    # Must have minimal dependencies or a way to install them
    # A runnable agent should have at least some dependencies
    has_deps = len(dependencies) > 0 or language is not None

    # LangChain/LangGraph agents need specific deps
    if framework in ("langgraph", "langchain"):
        return has_deps

    # CrewAI needs crewai package
    if framework == "crewai":
        return "crewai" in dependencies or has_deps

    # AutoGen needs specific deps
    if framework == "autogen":
        return "autogen" in dependencies or has_deps

    return has_deps


def _compute_confidence(
    has_framework: bool,
    has_entry_point: bool,
    has_readme: bool,
    has_package_json: bool,
    has_pyproject: bool,
) -> int:
    """Compute confidence score (0-100) in the analysis results."""
    score = 0

    if has_framework:
        score += 30
    if has_entry_point:
        score += 30
    if has_readme:
        score += 20
    if has_package_json or has_pyproject:
        score += 20

    return min(score, 100)


def _detect_framework_from_pyproject_contents(content: str) -> Optional[str]:
    """Detect framework from pyproject.toml TOML content."""
    if not content:
        return None

    text = content.lower()

    # Check for LangChain/LangGraph in pyproject
    if "langchain" in text or "langgraph" in text:
        return "langgraph" if "langgraph" in text else "langchain"

    # Check for CrewAI
    if "crewai" in text:
        return "crewai"

    # Check for AutoGen
    if "autogen" in text:
        return "autogen"

    # Check for OpenAI Agents SDK
    if "openai-agents" in text or "agents-sdk" in text:
        return "openai-agents"

    return None


def _detect_framework_from_package_json_contents(content: str) -> Optional[str]:
    """Detect framework from package.json content."""
    if not content:
        return None

    try:
        pkg = json.loads(content)
    except json.JSONDecodeError:
        return None

    text = json.dumps(pkg).lower()

    # Check for framework-related dependencies
    deps = {**pkg.get("dependencies", {}), **pkg.get("devDependencies", {})}

    if "langchain" in deps or "langgraph" in deps:
        return "langgraph" if "langgraph" in deps else "langchain"

    if "crewai" in deps:
        return "crewai"

    if "autogen" in deps:
        return "autogen"

    if "openai-agents" in deps:
        return "openai-agents"

    # Check scripts
    scripts = pkg.get("scripts", {})
    if "agent" in str(scripts).lower():
        return "custom"

    return None