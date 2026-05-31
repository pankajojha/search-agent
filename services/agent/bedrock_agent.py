"""Bedrock AgentCore conversation handler with managed memory.

AgentCore handles:
- Multi-turn conversation with tool use
- Session memory (within a booking session)
- Cross-session long-term memory per guest (via memory store)
"""

import json
import uuid
import structlog
from shared.aws_clients import get_bedrock_agent_runtime, get_bedrock_runtime
from shared.config import get_settings
from services.agent.prompts import SYSTEM_PROMPT
from services.agent.tools.search_tool import TOOL_SPECS, tool_search_cruises, tool_search_global
from services.agent.tools.recommend_tool import TOOL_SPEC as RECOMMEND_SPEC, tool_get_recommendations

log = structlog.get_logger(__name__)
settings = get_settings()

_ALL_TOOL_SPECS = [*TOOL_SPECS, RECOMMEND_SPEC]

_TOOL_HANDLERS = {
    "search_cruises": tool_search_cruises,
    "search_global": tool_search_global,
    "get_recommendations": tool_get_recommendations,
}


class CruiseAgent:
    """Conversational cruise agent using Bedrock AgentCore with memory."""

    def __init__(self) -> None:
        # Use AgentCore if configured, else fallback to direct Converse API
        self._use_agentcore = bool(settings.bedrock_agent_id)

    def chat(
        self,
        message: str,
        session_id: str,
        guest_id: str,
        funnel_stage: str = "discovery",
        page_context: str | None = None,
    ) -> dict:
        """Send a message and get a response. Handles tool calls internally."""
        if self._use_agentcore:
            return self._agentcore_invoke(message, session_id, guest_id, funnel_stage, page_context)
        return self._converse_invoke(message, session_id, guest_id, funnel_stage, page_context)

    def _agentcore_invoke(
        self,
        message: str,
        session_id: str,
        guest_id: str,
        funnel_stage: str,
        page_context: str | None,
    ) -> dict:
        """Use Bedrock AgentCore for managed memory + agent orchestration."""
        client = get_bedrock_agent_runtime()
        try:
            resp = client.invoke_agent(
                agentId=settings.bedrock_agent_id,
                agentAliasId=settings.bedrock_agent_alias_id,
                sessionId=session_id,
                inputText=message,
                sessionState={
                    "sessionAttributes": {
                        "guest_id": guest_id,
                        "funnel_stage": funnel_stage,
                        "page_context": page_context or "",
                    }
                },
            )
            # Stream the response
            output_text = ""
            for event in resp.get("completion", []):
                if "chunk" in event:
                    output_text += event["chunk"].get("bytes", b"").decode("utf-8")

            return {"response": output_text, "session_id": session_id, "source": "agentcore"}
        except Exception as exc:
            log.error("agentcore_error", error=str(exc))
            # Graceful fallback to direct Converse
            return self._converse_invoke(message, session_id, guest_id, funnel_stage, page_context)

    def _converse_invoke(
        self,
        message: str,
        session_id: str,
        guest_id: str,
        funnel_stage: str,
        page_context: str | None,
        conversation_history: list[dict] | None = None,
    ) -> dict:
        """Direct Bedrock Converse API with agentic tool loop — used when AgentCore not configured."""
        client = get_bedrock_runtime()
        system_prompt = SYSTEM_PROMPT.format(
            funnel_stage=funnel_stage,
            page_context=page_context or "browse",
        )

        messages = list(conversation_history or [])
        messages.append({"role": "user", "content": [{"text": message}]})

        # Agentic tool-use loop
        max_turns = 5
        for _ in range(max_turns):
            resp = client.converse(
                modelId=settings.bedrock_model_id,
                system=[{"text": system_prompt}],
                messages=messages,
                toolConfig={"tools": _ALL_TOOL_SPECS},
                inferenceConfig={"maxTokens": 1024, "temperature": 0.3},
            )

            stop_reason = resp["stopReason"]
            output_msg = resp["output"]["message"]
            messages.append(output_msg)

            if stop_reason == "end_turn":
                text = _extract_text(output_msg)
                return {
                    "response": text,
                    "session_id": session_id,
                    "source": "converse",
                    "conversation_history": messages,
                }

            if stop_reason == "tool_use":
                tool_results = _handle_tool_calls(output_msg, guest_id)
                messages.append({"role": "user", "content": tool_results})
                continue

            break

        return {"response": "I'm having trouble right now — please try again.", "session_id": session_id}


def _handle_tool_calls(message: dict, guest_id: str) -> list[dict]:
    tool_results: list[dict] = []
    for block in message.get("content", []):
        if block.get("type") != "toolUse":
            continue
        tool_name = block["name"]
        tool_input = block.get("input", {})
        tool_use_id = block["toolUseId"]

        handler = _TOOL_HANDLERS.get(tool_name)
        if not handler:
            result = {"error": f"Unknown tool: {tool_name}"}
        else:
            # Inject guest_id for recommendation tool
            if tool_name == "get_recommendations":
                tool_input.setdefault("guest_id", guest_id)
            try:
                result = handler(**tool_input)
            except Exception as exc:
                log.error("tool_error", tool=tool_name, error=str(exc))
                result = {"error": str(exc)}

        tool_results.append({
            "type": "toolResult",
            "toolUseId": tool_use_id,
            "content": [{"text": json.dumps(result)}],
        })

    return tool_results


def _extract_text(message: dict) -> str:
    for block in message.get("content", []):
        if isinstance(block, dict) and "text" in block:
            return block["text"]
    return ""
