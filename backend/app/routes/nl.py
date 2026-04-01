from typing import Any

import structlog
from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse

from ..config import settings
from ..models import AddUserRequest, ArmRequest, NLRequest, NLResponse, RemoveUserRequest, ErrorResponse
from ..nlp.parser import parse_command
from ..state import UserAlreadyExistsError, UserNotFoundError, system_state

router = APIRouter()
log = structlog.get_logger()


def _cid(request: Request) -> str:
    return getattr(request.state, "correlation_id", "unknown")


def _entities_public_view(entities: dict[str, Any]) -> dict[str, Any]:
    """Entities as returned on the wire: same keys as the parser, PIN redacted (matches `User.masked_pin` style)."""
    if not entities:
        return {}
    out = dict(entities)
    if "pin" in out:
        p = out.get("pin")
        if p is not None and str(p).strip():
            s = str(p)
            out["pin"] = s[:1] + "***"
        else:
            out["pin"] = "****"
    return out


def _dispatch(parsed, cid: str) -> tuple[str | None, dict]:
    """Map ParseResult → (api_call_description, api_response_dict)."""
    intent = parsed.intent
    ents = parsed.entities

    if intent == "ARM_SYSTEM":
        mode = ents.get("mode", settings.DEFAULT_ARM_MODE)
        result = system_state.arm(mode)
        return f"POST /api/arm-system {{mode: {mode}}}", result

    if intent == "DISARM_SYSTEM":
        result = system_state.disarm()
        return "POST /api/disarm-system", result

    if intent == "ADD_USER":
        if parsed.error:
            return "POST /api/add-user", {
                "error": parsed.error,
                "parsed_entities": _entities_public_view(ents),
            }
        try:
            req = AddUserRequest(
                name=ents["name"],
                pin=ents["pin"],
                permissions=ents.get("permissions", ["arm", "disarm"]),
                start_time=ents.get("start_time"),
                end_time=ents.get("end_time"),
            )
            user = system_state.add_user(req)
            return "POST /api/add-user", user.model_dump()
        except UserAlreadyExistsError as exc:
            return "POST /api/add-user", {"error": str(exc)}
        except Exception as exc:
            return "POST /api/add-user", {"error": f"Validation error: {exc}"}

    if intent == "REMOVE_USER":
        if parsed.error:
            return "POST /api/remove-user", {
                "error": parsed.error,
                "parsed_entities": _entities_public_view(ents),
            }
        try:
            req = RemoveUserRequest(name=ents.get("name"), pin=ents.get("pin"))
            result = system_state.remove_user(req)
            return "POST /api/remove-user", result
        except UserNotFoundError as exc:
            return "POST /api/remove-user", {"error": str(exc)}

    if intent == "LIST_USERS":
        users = system_state.list_users()
        return "GET /api/list-users", {"users": [u.model_dump() for u in users]}

    return None, {"error": "Could not determine intent. Try: 'arm the system', 'add user John pin 1234'"}


@router.post("/execute", response_model=NLResponse)
async def nl_execute(req: NLRequest, request: Request):
    cid = _cid(request)
    log.info("nl_execute", text_length=len(req.text), correlation_id=cid)

    parsed = parse_command(req.text)
    log.info("nl_parsed", intent=parsed.intent, has_error=bool(parsed.error), correlation_id=cid)

    api_call, api_response = _dispatch(parsed, cid)

    return NLResponse(
        original_text=req.text,
        intent=parsed.intent,
        entities=_entities_public_view(parsed.entities),
        api_call=api_call,
        api_response=api_response,
        correlation_id=cid,
    )
