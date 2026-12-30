from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from typing import Annotated

from fastapi import Depends, FastAPI, HTTPException, Request
from pydantic import BaseModel, Field

from app.config import settings
from scam.analyzer import Analyzer, load_analyzer
from scam.schema import AnalysisResult, Channel, Language
from scam.text import split_turns


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    app.state.analyzer = load_analyzer(settings.run_dir)
    yield


app = FastAPI(
    title="Scam Detection API",
    lifespan=lifespan,
    docs_url="/api/docs",
    openapi_url="/api/openapi.json",
)


class TextRequest(BaseModel):
    text: str = Field(min_length=1, max_length=settings.max_text_chars)
    lang: Language = Language.VI
    channel: Channel = Channel.MESSAGE


class Health(BaseModel):
    status: str
    model_ready: bool


def get_analyzer(request: Request) -> Analyzer:
    analyzer = request.app.state.analyzer
    if analyzer is None:
        raise HTTPException(503, "Mô hình chưa sẵn sàng")
    return analyzer


@app.get("/api/health")
def health(request: Request) -> Health:
    return Health(status="ok", model_ready=request.app.state.analyzer is not None)


# Hàm sync để FastAPI chạy suy luận trong threadpool, không khoá event loop.
@app.post("/api/analyze/text")
def analyze_text(
    body: TextRequest, analyzer: Annotated[Analyzer, Depends(get_analyzer)]
) -> AnalysisResult:
    turns = split_turns(body.text, body.channel)
    if not turns:
        raise HTTPException(422, "Nội dung trống")
    if len(turns) > settings.max_turns:
        raise HTTPException(422, f"Tối đa {settings.max_turns} lượt nói mỗi lần kiểm tra")
    return analyzer.analyze(turns)
