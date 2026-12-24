import base64
import mimetypes
from pathlib import Path
from typing import Any

import httpx

from app.config import get_settings


class OCRResponse(dict):
    @property
    def text(self) -> str:
        return str(self.get("text", ""))


class PaddleOCRService:
    def __init__(self) -> None:
        self._engine = None
        self._error: str | None = None

    def _load_engine(self):
        if self._engine is not None or self._error:
            return self._engine
        try:
            from paddleocr import PaddleOCR

            self._engine = PaddleOCR(use_angle_cls=True, lang="ch", show_log=False)
        except Exception as exc:  # PaddleOCR is intentionally optional for first local boot.
            self._error = str(exc)
        return self._engine

    def recognize(self, image_path: str | Path) -> OCRResponse:
        engine = self._load_engine()
        if engine is None:
            return OCRResponse(
                engine="paddleocr",
                status="skipped",
                text="",
                blocks=[],
                error=f"PaddleOCR is not available locally: {self._error}",
            )

        try:
            result = engine.ocr(str(image_path), cls=True)
            lines: list[str] = []
            blocks: list[dict[str, Any]] = []

            for page in result or []:
                for item in page or []:
                    box, rec = item
                    text, confidence = rec
                    lines.append(text)
                    blocks.append({"box": box, "text": text, "confidence": confidence})

            return OCRResponse(engine="paddleocr", status="completed", text="\n".join(lines), blocks=blocks, error=None)
        except Exception as exc:
            return OCRResponse(engine="paddleocr", status="failed", text="", blocks=[], error=f"PaddleOCR failed: {exc}")


class AIOCRService:
    def recognize(self, image_path: str | Path) -> OCRResponse:
        settings = get_settings()
        if not settings.allow_external_ocr:
            return OCRResponse(engine="ai", status="skipped", text="", blocks=[], error="External OCR is disabled by ALLOW_EXTERNAL_OCR=false.")
        if not settings.ocr_api_endpoint or not settings.ocr_api_key:
            return OCRResponse(
                engine="ai",
                status="skipped",
                text="",
                blocks=[],
                error="OCR_PROVIDER=ai requires OCR_API_ENDPOINT and OCR_API_KEY.",
            )

        path = Path(image_path)
        mime_type = mimetypes.guess_type(path.name)[0] or "image/jpeg"
        image_base64 = base64.b64encode(path.read_bytes()).decode("ascii")
        data_url = f"data:{mime_type};base64,{image_base64}"

        prompt = (
            "请对这张中文医疗资料图片进行OCR识别，只输出图片中的原始文字。"
            "尽量保持换行和阅读顺序，不要解释，不要总结，不要结构化。"
        )

        try:
            response = httpx.post(
                settings.ocr_api_endpoint,
                headers={"Authorization": f"Bearer {settings.ocr_api_key}"},
                json={
                    "model": settings.ocr_model,
                    "messages": [
                        {
                            "role": "user",
                            "content": [
                                {"type": "text", "text": prompt},
                                {"type": "image_url", "image_url": {"url": data_url}},
                            ],
                        }
                    ],
                    "temperature": 0,
                },
                timeout=120,
            )
            response.raise_for_status()
            body = response.json()
            text = body.get("choices", [{}])[0].get("message", {}).get("content", "")
            return OCRResponse(
                engine="ai",
                status="completed",
                text=text.strip(),
                blocks={"provider": "ai", "model": settings.ocr_model, "raw_response": body},
                error=None,
            )
        except Exception as exc:
            return OCRResponse(engine="ai", status="failed", text="", blocks=[], error=f"AI OCR failed: {exc}")


class QwenOCRService:
    def recognize(self, image_path: str | Path) -> OCRResponse:
        settings = get_settings()
        if not settings.allow_external_ocr:
            return OCRResponse(engine="qwen", status="skipped", text="", blocks=[], error="External OCR is disabled by ALLOW_EXTERNAL_OCR=false.")
        endpoint = settings.ocr_api_endpoint or "https://dashscope.aliyuncs.com/api/v1/services/aigc/multimodal-generation/generation"
        api_key = settings.ocr_api_key
        if not api_key:
            return OCRResponse(
                engine="qwen",
                status="skipped",
                text="",
                blocks=[],
                error="OCR_PROVIDER=qwen requires OCR_API_KEY.",
            )

        path = Path(image_path)
        mime_type = mimetypes.guess_type(path.name)[0] or "image/jpeg"
        image_base64 = base64.b64encode(path.read_bytes()).decode("ascii")
        data_url = f"data:{mime_type};base64,{image_base64}"

        try:
            response = httpx.post(
                endpoint,
                headers={
                    "Authorization": f"Bearer {api_key}",
                    "Content-Type": "application/json",
                },
                json={
                    "model": settings.ocr_model,
                    "input": {
                        "messages": [
                            {
                                "role": "user",
                                "content": [
                                    {
                                        "image": data_url,
                                        "min_pixels": 3072,
                                        "max_pixels": 8388608,
                                        "enable_rotate": True,
                                    }
                                ],
                            }
                        ]
                    },
                    "parameters": {
                        "ocr_options": {
                            "task": settings.ocr_task,
                        }
                    },
                },
                timeout=180,
            )
            response.raise_for_status()
            body = response.json()
            text = _extract_qwen_text(body)
            return OCRResponse(
                engine="qwen",
                status="completed" if text else "failed",
                text=text,
                blocks={"provider": "qwen", "model": settings.ocr_model, "task": settings.ocr_task, "raw_response": body},
                error=None if text else "Qwen OCR returned no text.",
            )
        except Exception as exc:
            return OCRResponse(engine="qwen", status="failed", text="", blocks=[], error=f"Qwen OCR failed: {exc}")


def create_ocr_service():
    settings = get_settings()
    if settings.ocr_provider.lower() in {"qwen", "qwen_ocr", "dashscope"}:
        return QwenOCRService()
    if settings.ocr_provider.lower() == "ai":
        return AIOCRService()
    return PaddleOCRService()


def _extract_qwen_text(body: dict[str, Any]) -> str:
    choices = body.get("choices") or body.get("output", {}).get("choices") or []
    if not choices:
        return ""

    message = choices[0].get("message") or {}
    content = message.get("content")
    if isinstance(content, str):
        return content.strip()
    if isinstance(content, list):
        texts = []
        for item in content:
            if isinstance(item, str):
                texts.append(item)
            elif isinstance(item, dict):
                if isinstance(item.get("text"), str):
                    texts.append(item["text"])
                elif isinstance(item.get("ocr_result"), dict):
                    texts.append(_text_from_ocr_result(item["ocr_result"]))
        return "\n".join(text for text in texts if text).strip()
    if isinstance(content, dict):
        if isinstance(content.get("text"), str):
            return content["text"].strip()
        if isinstance(content.get("ocr_result"), dict):
            return _text_from_ocr_result(content["ocr_result"])
    if isinstance(message.get("ocr_result"), dict):
        return _text_from_ocr_result(message["ocr_result"])
    return ""


def _text_from_ocr_result(ocr_result: dict[str, Any]) -> str:
    if isinstance(ocr_result.get("text"), str):
        return ocr_result["text"].strip()
    words_info = ocr_result.get("words_info")
    if isinstance(words_info, list):
        lines = []
        for item in words_info:
            if isinstance(item, dict):
                text = item.get("text") or item.get("word") or item.get("content")
                if text:
                    lines.append(str(text))
        return "\n".join(lines).strip()
    return ""
