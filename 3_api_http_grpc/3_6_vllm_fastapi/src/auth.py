from core.config import settings
from src.logger_config import logger

from fastapi import Depends, HTTPException, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer


security = HTTPBearer(auto_error=False)


def verify_token(
    request: Request,
    credentials: HTTPAuthorizationCredentials | None = Depends(security),
):
    client_ip = request.client.host if request.client else "unknown"

    if credentials is None:
        logger.warning("missing auth token", extra={"ip": client_ip})
        raise HTTPException(status_code=401, detail="Missing token")

    token = credentials.credentials

    if token != settings.AUTH_TOKEN:
        logger.warning("invalid auth token", extra={"ip": client_ip})
        raise HTTPException(status_code=401, detail="Invalid token")

    logger.info("succ auth", extra={"ip": client_ip})
    return token
