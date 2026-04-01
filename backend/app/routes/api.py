import structlog
from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse

from ..models import AddUserRequest, ArmRequest, DisarmRequest, ErrorResponse, RemoveUserRequest
from ..state import UserAlreadyExistsError, UserNotFoundError, system_state

router = APIRouter()
log = structlog.get_logger()


def _cid(request: Request) -> str:
    return getattr(request.state, "correlation_id", "unknown")


@router.post("/arm-system")
async def arm_system(req: ArmRequest, request: Request):
    cid = _cid(request)
    log.info("arm_system_requested", mode=req.mode, correlation_id=cid)
    result = system_state.arm(req.mode)
    log.info("arm_system_success", correlation_id=cid)
    return {**result, "correlation_id": cid}


@router.post("/disarm-system")
async def disarm_system(request: Request):
    cid = _cid(request)
    log.info("disarm_system_requested", correlation_id=cid)
    result = system_state.disarm()
    log.info("disarm_system_success", correlation_id=cid)
    return {**result, "correlation_id": cid}


@router.post("/add-user")
async def add_user(req: AddUserRequest, request: Request):
    cid = _cid(request)
    log.info("add_user_requested", name=req.name, pin_masked=req.pin[:1] + "***", correlation_id=cid)
    try:
        user = system_state.add_user(req)
    except UserAlreadyExistsError as exc:
        log.warning("add_user_conflict", name=req.name, correlation_id=cid)
        return JSONResponse(
            status_code=409,
            content=ErrorResponse(error=str(exc), correlation_id=cid).model_dump(),
        )
    log.info("add_user_success", name=req.name, correlation_id=cid)
    return {**user.model_dump(), "correlation_id": cid}


@router.post("/remove-user")
async def remove_user(req: RemoveUserRequest, request: Request):
    cid = _cid(request)
    log.info("remove_user_requested", name=req.name, correlation_id=cid)
    try:
        result = system_state.remove_user(req)
    except UserNotFoundError as exc:
        log.warning("remove_user_not_found", correlation_id=cid)
        return JSONResponse(
            status_code=404,
            content=ErrorResponse(error=str(exc), correlation_id=cid).model_dump(),
        )
    log.info("remove_user_success", correlation_id=cid)
    return {**result, "correlation_id": cid}


@router.get("/list-users")
async def list_users(request: Request):
    cid = _cid(request)
    users = system_state.list_users()
    log.info("list_users_requested", count=len(users), correlation_id=cid)
    return {"users": [u.model_dump() for u in users], "correlation_id": cid}
