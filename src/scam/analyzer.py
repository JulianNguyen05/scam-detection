"""Điểm vào duy nhất của mô hình: văn bản, ghi âm và micro đều gọi Analyzer.analyze."""

from typing import Protocol

from scam.schema import AnalysisResult, Risk, Turn, TurnResult

ALERT_LEVEL = Risk.HIGH


class Analyzer(Protocol):
    def analyze(self, turns: list[Turn]) -> AnalysisResult: ...


def summarize(results: list[TurnResult], model_version: str) -> AnalysisResult:
    """Tổng hợp kết quả từng lượt thành kết quả cả hội thoại."""
    if not results:
        raise ValueError("Cần ít nhất một lượt nói")
    return AnalysisResult(
        model_version=model_version,
        overall_risk=max(r.risk for r in results),
        first_alert_turn=next((r.index for r in results if r.risk >= ALERT_LEVEL), None),
        turns=results,
    )


def load_analyzer() -> Analyzer | None:
    """Nạp mô hình đã huấn luyện. Hiện chưa có mô hình nào nên trả về None."""
    return None
