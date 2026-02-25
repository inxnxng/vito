import os
from http import HTTPStatus

import requests
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

router = APIRouter()

OLLAMA_URL = os.getenv("OLLAMA_URL", "http://host.docker.internal:11434")


class ModelListResponse(BaseModel):
    models: list[str]


class ModelPullRequest(BaseModel):
    model_name: str


@router.get("", response_model=ModelListResponse)
def list_models():
    """
    List available models from the connected Ollama instance.
    Returns default 'llama3' if Ollama is unreachable.
    """

    try:
        # Check Ollama tags
        res = requests.get(f"{OLLAMA_URL}/api/tags", timeout=2)  # Short timeout
        if res.status_code == HTTPStatus.OK:
            data = res.json()
            models = [model["name"] for model in data.get("models", [])]
            return ModelListResponse(models=models)

    except Exception:
        pass

    # Fallback if unreachable
    return ModelListResponse(models=["llama3"])


@router.post("/pull")
def pull_model(request: ModelPullRequest):
    """
    Trigger a model pull in Ollama. (Note: This might timeout for large models)
    """
    try:
        res = requests.post(
            f"{OLLAMA_URL}/api/pull", json={"name": request.model_name, "stream": False}
        )
        if res.status_code == HTTPStatus.OK:
            return {
                "status": "success",
                "message": f"Model {request.model_name} pulled successfully.",
            }
        else:
            raise HTTPException(
                status_code=res.status_code,
                detail=f"Failed to pull model: {res.text}",
            )
    except Exception as e:
        raise HTTPException(
            status_code=HTTPStatus.INTERNAL_SERVER_ERROR,
            detail=f"Error pulling model: {str(e)}",
        )
