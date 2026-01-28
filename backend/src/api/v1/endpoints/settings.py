from fastapi import APIRouter
from pydantic import BaseModel
from src.core.user_settings import user_settings

router = APIRouter()


class LLMModelSetting(BaseModel):
    model_name: str


@router.post("/llm_model")
async def set_llm_model(setting: LLMModelSetting):
    user_settings.set_setting("llm_model", setting.model_name)
    return {"message": f"LLM model set to {setting.model_name}"}


@router.get("/llm_model")
async def get_llm_model():
    model_name = user_settings.get_setting("llm_model", "llama3")  # Default to llama3
    return {"model_name": model_name}
