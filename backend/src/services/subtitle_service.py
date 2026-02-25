import json
import re
from http import HTTPStatus
from typing import Any

import requests
from fastapi import HTTPException


def _format_srt_timestamp(seconds: float) -> str:
    millis = int((seconds - int(seconds)) * 1000)
    hours = int(seconds // 3600)
    minutes = int((seconds % 3600) // 60)
    secs = int(seconds % 60)
    return f"{hours:02}:{minutes:02}:{secs:02},{millis:03}"


def segments_to_srt(segments: list[dict[str, Any]]) -> str:
    out: list[str] = []
    for i, seg in enumerate(segments, start=1):
        start = _format_srt_timestamp(float(seg["start"]))
        end = _format_srt_timestamp(float(seg["end"]))
        text = str(seg.get("text") or "").strip()
        out.append(f"{i}\n{start} --> {end}\n{text}\n")
    return "\n".join(out) + ("\n" if out else "")


def _build_correction_prompt(
    transcript_segments: list[dict[str, Any]],
    language_hint: str | None = None,
) -> str:
    lines = []
    for idx, seg in enumerate(transcript_segments):
        text = str(seg.get("text") or "").replace("\n", " ").strip()
        lines.append(f"{idx}: {text}")

    lang_line = f"Language hint: {language_hint}\n" if language_hint else ""
    return (
        "You are a professional subtitle proofreader.\n"
        f"{lang_line}"
        "Task: Fix typos, spacing, and unnatural word choices so each line reads naturally in context.\n"
        "Rules:\n"
        "- Do NOT change meaning.\n"
        "- Do NOT add or remove lines.\n"
        "- Only edit the text content of each line.\n"
        "- Return JSON only, exactly in this shape:\n"
        '  {"texts": ["corrected line 0", "corrected line 1", ...]}\n'
        f"- The texts array MUST have length {len(transcript_segments)}.\n\n"
        "Transcript lines:\n" + "\n".join(lines)
    )


def _extract_json_from_text(raw: str) -> Any:
    """
    Best-effort JSON extraction for LLM outputs.
    Accepts:
      - a JSON object
      - a JSON array (treated as texts[])
      - JSON inside markdown code fences
    """
    s = (raw or "").strip()
    if not s:
        raise ValueError("empty response")

    # 1) Direct JSON
    if s.startswith("{") or s.startswith("["):
        return json.loads(s)

    # 2) Markdown code fence ```json ... ``` or ``` ... ```
    fence = re.search(r"```(?:json)?\s*([\s\S]*?)\s*```", s, flags=re.IGNORECASE)
    if fence:
        inner = fence.group(1).strip()
        if inner:
            return json.loads(inner)

    # 3) Salvage a JSON object from surrounding text
    obj_start = s.find("{")
    obj_end = s.rfind("}")
    if obj_start != -1 and obj_end != -1 and obj_end > obj_start:
        return json.loads(s[obj_start : obj_end + 1])

    # 4) Salvage a JSON array from surrounding text
    arr_start = s.find("[")
    arr_end = s.rfind("]")
    if arr_start != -1 and arr_end != -1 and arr_end > arr_start:
        return json.loads(s[arr_start : arr_end + 1])

    raise ValueError("no json found")


def correct_transcript_with_ollama(
    transcript_segments: list[dict[str, Any]],
    *,
    ollama_url: str,
    model_name: str,
    language_hint: str | None = None,
    timeout_s: int = 90,
) -> list[dict[str, Any]]:
    if not transcript_segments:
        return []

    prompt = _build_correction_prompt(transcript_segments, language_hint=language_hint)
    request_body = {
        "model": model_name,
        "prompt": prompt,
        "stream": False,
        # Ask Ollama to constrain output shape if supported.
        "format": "json",
        "options": {"temperature": 0},
    }
    try:
        res = requests.post(
            f"{ollama_url}/api/generate",
            json=request_body,
            timeout=timeout_s,
        )
    except Exception as e:
        raise HTTPException(
            status_code=HTTPStatus.SERVICE_UNAVAILABLE,
            detail=f"Ollama 요청 실패: {e}",
        )

    if res.status_code != HTTPStatus.OK:
        raise HTTPException(
            status_code=HTTPStatus.BAD_GATEWAY,
            detail=f"Ollama 응답 오류: {res.status_code} {res.text}",
        )

    payload = res.json()
    raw = payload.get("response", "")
    try:
        data = _extract_json_from_text(raw)
    except Exception:
        # Retry once with an even stricter prompt (some models ignore initial instructions)
        retry_prompt = (
            prompt + "\n\nReturn ONLY valid JSON. No markdown, no commentary."
        )
        try:
            res2 = requests.post(
                f"{ollama_url}/api/generate",
                json={
                    **request_body,
                    "prompt": retry_prompt,
                    "options": {"temperature": 0},
                },
                timeout=timeout_s,
            )
            if res2.status_code != HTTPStatus.OK:
                raise HTTPException(
                    status_code=HTTPStatus.BAD_GATEWAY,
                    detail=f"Ollama 응답 오류: {res2.status_code} {res2.text}",
                )
            payload2 = res2.json()
            raw2 = payload2.get("response", "")
            data = _extract_json_from_text(raw2)
        except HTTPException:
            raise
        except Exception:
            raise HTTPException(
                status_code=HTTPStatus.BAD_GATEWAY,
                detail="Ollama가 JSON을 반환하지 않았습니다.",
            )

    if isinstance(data, list):
        texts = data
    else:
        texts = (data or {}).get("texts")
    if not isinstance(texts, list) or len(texts) != len(transcript_segments):
        raise HTTPException(
            status_code=HTTPStatus.BAD_GATEWAY,
            detail="Ollama 결과 형식이 올바르지 않습니다(texts 길이 불일치).",
        )

    corrected: list[dict[str, Any]] = []
    for seg, new_text in zip(transcript_segments, texts, strict=False):
        corrected.append(
            {
                "start": float(seg["start"]),
                "end": float(seg["end"]),
                "text": str(new_text).strip(),
            }
        )
    return corrected
