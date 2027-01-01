from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from importlib.util import find_spec
from typing import Annotated

from fastapi import Depends, FastAPI, File, Form, HTTPException, Request, UploadFile
from pydantic import BaseModel, Field

from app.config import settings
from scam.analyzer import Analyzer, load_analyzer
from scam.asr import AudioError, load_audio, load_transcriber
from scam.schema import AnalysisResult, Channel, Language, Turn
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
    audio_ready: bool


def get_analyzer(request: Request) -> Analyzer:
    analyzer = request.app.state.analyzer
    if analyzer is None:
        raise HTTPException(503, "Mô hình chưa sẵn sàng")
    return analyzer


@app.get("/api/health")
def health(request: Request) -> Health:
    return Health(
        status="ok",
        model_ready=request.app.state.analyzer is not None,
        audio_ready=find_spec("faster_whisper") is not None,
    )


# Hàm sync để FastAPI chạy suy luận trong threadpool, không khoá event loop.
@app.post("/api/analyze/text")
def analyze_text(
    body: TextRequest, analyzer: Annotated[Analyzer, Depends(get_analyzer)]
) -> AnalysisResult:
    turns = split_turns(body.text, body.channel)
    if not turns:
        raise HTTPException(422, "Nội dung trống")
    return run(analyzer, turns)


def run(analyzer: Analyzer, turns: list[Turn]) -> AnalysisResult:
    if len(turns) > settings.max_turns:
        raise HTTPException(422, f"Tối đa {settings.max_turns} lượt nói mỗi lần kiểm tra")
    return analyzer.analyze(turns)


# Tệp chỉ nằm trong bộ nhớ hoặc tệp tạm của máy chủ và mất khi yêu cầu kết thúc.
@app.post("/api/analyze/audio")
def analyze_audio(
    analyzer: Annotated[Analyzer, Depends(get_analyzer)],
    file: Annotated[UploadFile, File()],
    lang: Annotated[Language, Form()] = Language.VI,
) -> AnalysisResult:
    if find_spec("faster_whisper") is None:
        raise HTTPException(503, "Máy chủ chưa cài phần nhận dạng giọng nói")
    if (file.size or 0) > settings.max_audio_mb * 1024 * 1024:
        raise HTTPException(413, f"Tệp ghi âm lớn quá {settings.max_audio_mb} MB")
    try:
        audio = load_audio(file.file, settings.max_audio_minutes * 60)
    except AudioError as e:
        raise HTTPException(422, str(e)) from e
    model = settings.asr_vi if lang is Language.VI else settings.asr_en
    turns = load_transcriber(model).transcribe(audio, lang)
    if not turns:
        raise HTTPException(422, "Không nghe thấy tiếng nói trong tệp")
    return run(analyzer, turns)
