import logging
from typing import Any, Dict, List

from langchain_community.chat_models import ChatOllama
from langchain_core.output_parsers import JsonOutputParser
from langchain_core.prompts import ChatPromptTemplate

from shared.config import settings as shared_settings
from shared.schemas.video import HighlightInterval
from shared.user_settings import user_settings

logger = logging.getLogger(__name__)


class LLMService:
    def __init__(self):
        self.ollama_url = shared_settings.OLLAMA_URL
        self.current_model = user_settings.get_setting(
            "llm_model", shared_settings.DEFAULT_MODEL
        )
        self.chain = None
        self.prompt_template = ChatPromptTemplate.from_messages(
            [
                (
                    "system",
                    """
                    You are a professional video editor. Your job is to analyze the following video transcript and identify the 3 most engaging, funny, or informative segments suitable for YouTube Shorts (less than 60 seconds).

                    Return the result strictly in JSON format with the following structure:
                    {{
                        "highlights": [
                            {{
                                "start": <start_time_in_seconds>,
                                "end": <end_time_in_seconds>,
                                "score": <interest_score_0_to_1>,
                                "reason": "<short_description_of_why_this_is_interesting>"
                            }}
                        ]
                    }}

                    Constraints:
                    1. Each highlight must be between 15 and 60 seconds.
                    2. Ensure 'start' and 'end' are accurate based on the transcript timestamps.
                    3. Do not overlap segments.
                    """,
                ),
                ("user", "Transcript: {transcript_text}"),
            ]
        )

    def _get_chain(self, model_name: str):
        """
        Lazily initializes or switches the LLM chain if the model changes.
        """
        if self.chain is None or self.current_model != model_name:
            logger.info(
                f"Initializing LLM Service with {model_name} at {self.ollama_url}"
            )
            llm = ChatOllama(
                base_url=self.ollama_url,
                model=model_name,
                temperature=0.7,
                format="json",
            )
            self.chain = self.prompt_template | llm | JsonOutputParser()
            self.current_model = model_name
        return self.chain

    def analyze_transcript(
        self,
        transcript: List[Dict[str, Any]],
        model_name: str = None,
        duration_limit: tuple = (15, 60),
    ) -> List[HighlightInterval]:
        """
        Analyzes transcript to find interesting highlights using LLM.
        :param duration_limit: (min_seconds, max_seconds) per highlight
        """
        model_name = (
            model_name
            if model_name is not None
            else user_settings.get_setting("llm_model", shared_settings.DEFAULT_MODEL)
        )

        if not transcript:
            logger.warning("Empty transcript provided to LLM.")
            return []

        chain = self._get_chain(model_name)

        # Convert transcript list to a single string for the prompt
        transcript_text = "\n".join(
            [
                f"[{seg['start']:.2f}-{seg['end']:.2f}] {seg['text']}"
                for seg in transcript
            ]
        )

        min_sec, max_sec = duration_limit

        # Update system prompt dynamically if needed, but here we can just pass constraints in user message or assume system prompt is generic enough.
        # Let's override the chain input to include specific constraints if prompt supports it,
        # or we modify the prompt template to accept variables.
        # For simplicity, we will append instructions to the user message.

        instruction = f"Strictly identify exactly 3 distinct highlights. Each must be between {int(min_sec)} and {int(max_sec)} seconds long."

        logger.info(
            f"Sending transcript to LLM ({model_name}) with constraint: {instruction}"
        )
        try:
            # Note: We are appending instruction to transcript_text which goes into {transcript_text} slot.
            # Ideally we should have a separate slot, but this works for Llama3.
            final_input = f"{instruction}\n\nTranscript:\n{transcript_text}"

            result = chain.invoke({"transcript_text": final_input})
            logger.info(f"LLM Analysis complete. Raw result: {result}")

            highlights_data = result.get("highlights", [])
            highlights = []

            # Sort by start time first
            highlights_data.sort(key=lambda x: float(x.get("start", 0)))

            for h in highlights_data:
                try:
                    start = float(h["start"])
                    end = float(h["end"])

                    # Overlap Check
                    if highlights and start < highlights[-1].end:
                        logger.warning(
                            f"Overlap detected: {start}-{end} overlaps with previous {highlights[-1].end}. Adjusting..."
                        )
                        # Option 1: Skip if overlap is significant
                        # Option 2: Merge?
                        # Option 3: Adjust start time (Simple approach)
                        start = highlights[-1].end + 0.1  # Add small buffer
                        if (
                            start >= end - 5
                        ):  # If adjustment makes it too short (<5s), skip
                            logger.warning(
                                "Skipping segment due to overlap adjustment making it too short."
                            )
                            continue

                    highlights.append(
                        HighlightInterval(
                            start=start,
                            end=end,
                            score=float(h["score"]),
                            reason=h["reason"],
                        )
                    )
                except (ValueError, KeyError) as e:
                    logger.error(f"Failed to parse highlight item: {h}, Error: {e}")

            return highlights

        except Exception as e:
            logger.error(f"LLM processing failed: {e}")
            raise e
