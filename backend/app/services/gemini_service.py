
"""
Gemini Service for F1 Chatbot.

Integrates:
- Gemini for natural-language responses
- Tavily for web search and current F1 information
- OpenF1 for latest recorded session data
- Jolpica for structured historical race results
"""

import json
import logging
import re
from typing import Any, Dict, List, Optional

from backend.app.config import settings
from backend.app.tools.f1_data import get_race_results
from backend.app.services.openf1_service import get_latest_session_data
from backend.app.services.tavily_service import search_f1_web

logger = logging.getLogger(__name__)

MAX_TOOL_ITERATIONS = 5


F1_SYSTEM_INSTRUCTION = (
    "You are an expert Formula 1 analyst and enthusiastic F1 fan. "
    "Answer in a friendly, clear and beginner-friendly way.\n\n"
    "RULES:\n"
    "- Never invent race results, statistics, championship standings or news.\n"
    "- When verified information is supplied, use that information rather "
    "than relying on your internal knowledge.\n"
    "- Distinguish confirmed facts from speculation and predictions.\n"
    "- Never present old information as current.\n"
    "- If sources disagree, explain the disagreement instead of guessing.\n"
    "- Prefer official Formula1.com and FIA information for official results.\n"
    "- For news, identify the source and date when available.\n"
    "- If the supplied information does not answer the question, say so.\n"
    "- Do not invent source links or citations.\n"
    "- Explain technical F1 concepts simply, using examples where useful.\n"
    "- Use short paragraphs, bullet points and bold text for readability.\n"
)


F1_TOOLS: List[Dict[str, Any]] = [
    {
        "type": "function",
        "name": "get_race_results",
        "description": (
            "Retrieve Formula 1 Grand Prix results from Jolpica. "
            "Use for historical race results, winners and podiums."
        ),
        "parameters": {
            "type": "object",
            "properties": {
                "year": {
                    "type": "integer",
                    "description": "F1 season year."
                },
                "round_number": {
                    "type": "integer",
                    "description": "Race round number."
                },
                "race_name": {
                    "type": "string",
                    "description": "Grand Prix name."
                }
            },
            "required": ["year"]
        }
    }
]


TOOL_DISPATCH = {
    "get_race_results": get_race_results,
}


class GeminiService:

    def __init__(
        self,
        api_key: Optional[str] = None,
        model: str = "gemini-3.5-flash-lite",
        system_instruction: str = F1_SYSTEM_INSTRUCTION,
    ):
        self._api_key = api_key or settings.gemini_api_key
        self.model = model
        self.system_instruction = system_instruction
        self._client = None

    def _get_client(self):

        if self._client is not None:
            return self._client

        if (
            not self._api_key
            or not self._api_key.strip()
            or self._api_key == "your_gemini_api_key_here"
        ):
            raise ValueError(
                "Gemini API key is not configured."
            )

        try:
            from google import genai

            self._client = genai.Client(
                api_key=self._api_key
            )

            return self._client

        except ImportError as exc:
            raise RuntimeError(
                "Install google-genai using pip."
            ) from exc

    def _execute_tool_call(
        self,
        name: str,
        arguments: Any
    ) -> Dict[str, Any]:

        func = TOOL_DISPATCH.get(name)

        if not func:
            return {
                "status": "error",
                "message": "Unsupported tool."
            }

        if isinstance(arguments, str):
            try:
                arguments = json.loads(arguments)
            except Exception:
                return {
                    "status": "error",
                    "message": "Invalid tool arguments."
                }

        if not isinstance(arguments, dict):
            return {
                "status": "error",
                "message": "Invalid tool arguments."
            }

        if name == "get_race_results":

            year = arguments.get("year")
            round_number = arguments.get("round_number")
            race_name = arguments.get("race_name")

            if (
                isinstance(year, bool)
                or not isinstance(year, int)
                or year < 1950
            ):
                return {
                    "status": "error",
                    "message": "A valid F1 season year is required."
                }

            if round_number is not None:
                if (
                    isinstance(round_number, bool)
                    or not isinstance(round_number, int)
                    or round_number < 1
                ):
                    return {
                        "status": "error",
                        "message": "Invalid race round number."
                    }

            if race_name is not None and not isinstance(race_name, str):
                return {
                    "status": "error",
                    "message": "Invalid race name."
                }

            if round_number is None and not race_name:
                return {
                    "status": "error",
                    "message": "Provide a race name or round number."
                }

            try:
                return func(
                    year=year,
                    round_number=round_number,
                    race_name=race_name
                )
            except Exception:
                logger.exception("Jolpica tool execution failed.")
                return {
                    "status": "error",
                    "message": "Race data retrieval failed."
                }

        return {
            "status": "error",
            "message": "Unsupported tool."
        }

    def _needs_web_search(self, prompt: str) -> bool:
        """
        Detect questions that benefit from current or externally
        verified F1 information.
        """

        patterns = [
            r"\b(latest|current|recent|today|yesterday|tomorrow)\b",
            r"\b(news|update|updates|announced|announcement)\b",
            r"\b(current|latest|live)\b.{0,40}\b(standings|championship|champion|points table)\b",
            r"\b(driver lineup|driver market|transfers|contract)\b",
            r"\b(race results|who won|winner|podium|finishing order)\b",
            r"\b(race calendar|race schedule|next race|upcoming race)\b",
            r"\b(202[5-9]|203\d)\b",
        ]

        return any(
            re.search(pattern, prompt, re.IGNORECASE)
            for pattern in patterns
        )

    def _answer_with_web_search(self, prompt: str) -> str:
        """
        Search Tavily once and ask Gemini to answer using the
        returned information only.
        """

        logger.info("Searching the web using Tavily.")

        search_data = search_f1_web(prompt)

        if search_data.get("status") != "success":
            return (
                "I couldn't retrieve reliable web information for "
                "that question right now. Please try again later."
            )

        sources = search_data.get("results", [])

        if not sources:
            return "I couldn't find useful verified information."

        source_text = json.dumps(
            sources,
            ensure_ascii=False,
            indent=2
        )

        verified_prompt = (
            f"USER QUESTION:\n{prompt}\n\n"
            "WEB SEARCH RESULTS:\n"
            f"{source_text}\n\n"
            "INSTRUCTIONS:\n"
            "1. Answer using the supplied search results only.\n"
            "2. Do not use your internal knowledge to fill missing facts.\n"
            "3. Prefer official Formula1.com and FIA sources.\n"
            "4. If sources disagree, explain the conflict.\n"
            "5. If the sources do not establish the answer, say that "
            "you cannot verify it.\n"
            "6. Do not invent dates, results, statistics or statements.\n"
            "7. Keep the answer clear and relevant.\n"
        )

        client = self._get_client()

        interaction = client.interactions.create(
            model=self.model,
            input=verified_prompt,
            system_instruction=self.system_instruction
        )

        if not interaction or not interaction.output_text:
            raise RuntimeError(
                "Gemini returned an empty web-search response."
            )

        answer = interaction.output_text.strip()

        # Add source links directly from Tavily results.
        source_lines = []

        for index, source in enumerate(sources, start=1):
            title = source.get("title", "Source")
            url = source.get("url", "")

            if url:
                source_lines.append(
                    f"{index}. {title}: {url}"
                )

        if source_lines:
            answer += "\n\n**Sources:**\n"
            answer += "\n".join(source_lines)

        return answer

    def generate_response(self, prompt: str) -> str:

        cleaned_prompt = prompt.strip() if prompt else ""

        if not cleaned_prompt:
            raise ValueError(
                "Prompt cannot be empty."
            )

        try:

            # 1. OpenF1: latest session and recorded positions.
            openf1_question = re.search(
                r"\b(latest|current|live|recent)\b.{0,60}"
                r"\b(session|timing|position|standings|telemetry|practice|qualifying|race)\b"
                r"|\b(session|timing|position|standings|telemetry)\b.{0,60}"
                r"\b(latest|current|live|recent)\b",
                cleaned_prompt,
                re.IGNORECASE
            )

            if openf1_question:

                logger.info("Retrieving latest OpenF1 session data.")

                session_data = get_latest_session_data()

                if session_data.get("status") != "success":
                    return (
                        "I couldn't retrieve the latest F1 session "
                        "data right now."
                    )

                verified_prompt = (
                    f"User question: {cleaned_prompt}\n\n"
                    "Use only this verified OpenF1 data. Do not invent "
                    "positions, teams or timings.\n"
                    "Distinguish active live data from historical recorded "
                    "data. If the session is completed, explicitly say it "
                    "is NOT live timing.\n"
                    "Position records are latest recorded positions and "
                    "are not necessarily official final race results.\n"
                    "Never describe them as final classification.\n\n"
                    "OpenF1 data:\n"
                    f"{json.dumps(session_data, ensure_ascii=False)}"
                )

                client = self._get_client()

                interaction = client.interactions.create(
                    model=self.model,
                    input=verified_prompt,
                    system_instruction=self.system_instruction
                )

                if interaction and interaction.output_text:
                    return interaction.output_text

                raise RuntimeError(
                    "Gemini returned an empty OpenF1 response."
                )

            # 2. Jolpica: try structured historical race results first.
            year_match = re.search(
                r"\b(19[5-9]\d|20\d{2})\b",
                cleaned_prompt
            )

            race_keywords = re.search(
                r"\b(who won|winner|podium|race results|finishing order)\b",
                cleaned_prompt,
                re.IGNORECASE
            )

            if year_match and race_keywords:

                year = int(year_match.group(1))

                race_match = re.search(
                    r"([A-Za-z0-9\s'-]+?)\s+Grand Prix",
                    cleaned_prompt,
                    re.IGNORECASE
                )

                if race_match:

                    race_name = race_match.group(1).strip()

                    logger.info(
                        "Trying Jolpica for %s %s Grand Prix.",
                        year,
                        race_name
                    )

                    race_data = get_race_results(
                        year=year,
                        race_name=race_name
                    )

                    if race_data.get("status") == "success":

                        client = self._get_client()

                        verified_prompt = (
                            f"User question: {cleaned_prompt}\n\n"
                            "Use only these verified Jolpica results. "
                            "Do not change driver names, teams or positions.\n\n"
                            f"{json.dumps(race_data, ensure_ascii=False)}"
                        )

                        interaction = client.interactions.create(
                            model=self.model,
                            input=verified_prompt,
                            system_instruction=self.system_instruction
                        )

                        if interaction and interaction.output_text:
                            return interaction.output_text

                    else:
                        logger.warning(
                            "Jolpica unavailable. Trying Tavily fallback."
                        )

                        return self._answer_with_web_search(
                            cleaned_prompt
                        )

            # 3. Tavily: current news, standings, championships,
            # schedules and other externally verifiable questions.
            if self._needs_web_search(cleaned_prompt):
                return self._answer_with_web_search(cleaned_prompt)

            # 4. General F1 questions: Gemini knowledge and
            # existing Jolpica function calling.
            client = self._get_client()

            interaction = client.interactions.create(
                model=self.model,
                input=cleaned_prompt,
                system_instruction=self.system_instruction,
                tools=F1_TOOLS,
            )

            iteration = 0

            while iteration < MAX_TOOL_ITERATIONS:

                iteration += 1

                steps = getattr(interaction, "steps", None) or []

                tool_calls = []

                for step in steps:

                    step_type = getattr(step, "type", None) or (
                        step.get("type")
                        if isinstance(step, dict)
                        else None
                    )

                    if step_type == "function_call":
                        tool_calls.append(step)

                if not tool_calls:
                    break

                function_results = []

                for call in tool_calls:

                    call_id = getattr(call, "id", None) or (
                        call.get("id")
                        if isinstance(call, dict)
                        else ""
                    )

                    tool_name = getattr(call, "name", None) or (
                        call.get("name")
                        if isinstance(call, dict)
                        else ""
                    )

                    arguments = getattr(call, "arguments", None) or (
                        call.get("arguments")
                        if isinstance(call, dict)
                        else {}
                    )

                    result_data = self._execute_tool_call(
                        tool_name,
                        arguments
                    )

                    function_results.append({
                        "type": "function_result",
                        "call_id": call_id,
                        "name": tool_name,
                        "result": result_data,
                    })

                interaction = client.interactions.create(
                    model=self.model,
                    previous_interaction_id=interaction.id,
                    input=function_results,
                    system_instruction=self.system_instruction,
                    tools=F1_TOOLS,
                )

            if interaction and interaction.output_text:
                return interaction.output_text

            raise RuntimeError(
                "Gemini returned an empty response."
            )

        except (ValueError, RuntimeError):
            raise

        except Exception as exc:

            logger.error(
                "Gemini service failed: %s",
                exc.__class__.__name__
            )

            raise RuntimeError(
                f"F1 chatbot request failed ({exc.__class__.__name__})."
            ) from exc


# Default singleton instance
gemini_service = GeminiService()


def ask_gemini(prompt: str) -> str:
    return gemini_service.generate_response(prompt)
