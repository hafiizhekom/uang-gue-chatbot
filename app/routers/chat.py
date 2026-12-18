from datetime import date

from fastapi import APIRouter, Header, HTTPException, Request, status

from app.schemas.transaction import ChatExtractRequest, ChatExtractResponse

router = APIRouter(prefix="/api/chat", tags=["chat"])


@router.post("/extract", response_model=ChatExtractResponse)
async def extract_chat_transaction(
    payload: ChatExtractRequest,
    request: Request,
    x_internal_secret: str | None = Header(default=None),
) -> ChatExtractResponse:
    settings = request.app.state.settings
    if x_internal_secret != settings.UANGGUE_INTERNAL_TOKEN:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Invalid internal secret",
        )

    gemini = request.app.state.gemini_service
    extracted = gemini.extract_chat_transaction(
        payload=payload,
        today_iso=date.today().isoformat(),
    )
    missing = extracted.missing_fields()
    return ChatExtractResponse(
        transaction=extracted,
        is_complete=len(missing) == 0,
        missing_fields=missing,
    )
