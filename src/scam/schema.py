"""Kiểu dữ liệu chung. Bộ nhãn theo docs/Huong_dan_gan_nhan.docx."""

from enum import IntEnum, StrEnum

from pydantic import BaseModel, ConfigDict, Field


class Language(StrEnum):
    VI = "vi"
    EN = "en"


class Channel(StrEnum):
    CALL = "call"
    MESSAGE = "message"


class Speaker(StrEnum):
    CALLER = "caller"
    RECEIVER = "receiver"
    UNKNOWN = "unknown"


class Tactic(StrEnum):
    IMPERSONATION = "gia_danh"
    THREAT = "de_doa"
    URGENCY = "khan_cap"
    LURE = "du_loi"
    INFO_REQUEST = "yeu_cau_thong_tin"
    MONEY_REQUEST = "yeu_cau_tien"
    APP_INSTALL = "cai_ung_dung"
    ISOLATION = "co_lap"


class Risk(IntEnum):
    SAFE = 0
    SUSPICIOUS = 1
    HIGH = 2
    CRITICAL = 3


class Turn(BaseModel):
    speaker: Speaker = Speaker.UNKNOWN
    text: str = Field(min_length=1)


class TacticScore(BaseModel):
    id: Tactic
    score: float = Field(ge=0, le=1)


class TurnResult(BaseModel):
    index: int = Field(ge=0)
    text: str
    risk: Risk
    tactics: list[TacticScore] = []
    forecast: bool = False  # chưa có yêu cầu nguy hiểm nhưng mô hình đoán là sắp có


class AnalysisResult(BaseModel):
    model_config = ConfigDict(protected_namespaces=())

    model_version: str
    overall_risk: Risk
    first_alert_turn: int | None
    turns: list[TurnResult]
