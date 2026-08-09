from typing import Generator
from backend.app.db.session import get_db

# Re-export get_db for clean API dependencies injection
__all__ = ["get_db"]
