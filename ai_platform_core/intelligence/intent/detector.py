"""Intent detection engine — classifies user messages into actionable intents."""
from dataclasses import dataclass, field
from enum import Enum
from typing import Any

from ai_platform_core.interfaces.llm_provider import LLMProvider, LLMMessage, LLMConfig, LLMRole


class IntentType(str, Enum):
    GENERAL_CHAT = "general_chat"
    DOCUMENT_SUMMARY = "document_summary"
    ATTACHMENT_QA = "attachment_qa"
    KNOWLEDGE_SEARCH = "knowledge_search"
    COMBINED_QA = "combined_qa"
    TOOL_ACTION = "tool_action"
    WORKFLOW_EXECUTION = "workflow_execution"
    FOLLOW_UP = "follow_up"
    CLARIFICATION_REQUIRED = "clarification_required"


@dataclass
class DetectedIntent:
    intent: IntentType
    confidence: float
    entities: dict[str, Any] = field(default_factory=dict)
    required_capabilities: list[str] = field(default_factory=list)
    reasoning: str = ""


# Keywords for fast deterministic routing before hitting the LLM
_KEYWORD_RULES: list[tuple[list[str], IntentType, list[str]]] = [
    (
        ["summarize", "summary", "summarise", "tldr", "overview of document",
         "what does this document say", "what is this file about"],
        IntentType.DOCUMENT_SUMMARY,
        ["document_processing"],
    ),
    (
        ["search knowledge", "find in knowledge", "look up in kb",
         "search documents", "what do we know about"],
        IntentType.KNOWLEDGE_SEARCH,
        ["knowledge_retrieval"],
    ),
    (
        ["run workflow", "execute workflow", "start workflow",
         "trigger workflow", "automate"],
        IntentType.WORKFLOW_EXECUTION,
        ["workflow_execution"],
    ),
]

_INTENT_PROMPT = """You are an intent classifier for an AI platform. Classify the user message into exactly one intent.

Available intents:
- general_chat: Casual conversation, greetings, general questions, opinions, explanations
- document_summary: User wants a summary of an uploaded/attached document
- attachment_qa: User is asking questions about uploaded file attachments in this conversation
- knowledge_search: User wants to search the persistent knowledge base for information
- combined_qa: User is asking about both attachments and knowledge base content
- tool_action: User wants to execute a tool or external action
- workflow_execution: User wants to trigger a multi-step workflow
- follow_up: User is continuing a previous topic or asking for more detail
- clarification_required: The message is too vague to classify confidently

Context:
- Has attachments in conversation: {has_attachments}
- Has knowledge base access: {has_knowledge_base}
- Previous messages exist: {has_history}

User message: {message}

Respond with ONLY a JSON object (no markdown):
{{"intent": "<intent_name>", "confidence": <0.0-1.0>, "reasoning": "<brief explanation>"}}"""


class IntentDetector:
    """Detects user intent using a combination of keyword rules and LLM classification."""

    def __init__(self, llm_provider: LLMProvider | None = None):
        self._llm = llm_provider

    async def detect(
        self,
        message: str,
        has_attachments: bool = False,
        has_knowledge_base: bool = False,
        has_history: bool = False,
    ) -> DetectedIntent:
        """Detect intent from a user message.

        Uses fast keyword matching first, falls back to LLM for ambiguous cases.
        """
        # Stage 1: Deterministic keyword matching
        keyword_result = self._keyword_match(message.lower())
        if keyword_result and keyword_result.confidence >= 0.85:
            return keyword_result

        # Stage 2: Context-based heuristics
        heuristic_result = self._heuristic_match(
            message, has_attachments, has_knowledge_base, has_history
        )
        if heuristic_result and heuristic_result.confidence >= 0.80:
            return heuristic_result

        # Stage 3: LLM classification (if provider available)
        if self._llm:
            return await self._llm_classify(
                message, has_attachments, has_knowledge_base, has_history
            )

        # Stage 4: Safe fallback
        return heuristic_result or DetectedIntent(
            intent=IntentType.GENERAL_CHAT,
            confidence=0.5,
            reasoning="Fallback: no keyword match and no LLM available",
        )

    def _keyword_match(self, message_lower: str) -> DetectedIntent | None:
        for keywords, intent, capabilities in _KEYWORD_RULES:
            for kw in keywords:
                if kw in message_lower:
                    return DetectedIntent(
                        intent=intent,
                        confidence=0.90,
                        required_capabilities=capabilities,
                        reasoning=f"Keyword match: '{kw}'",
                    )
        return None

    def _heuristic_match(
        self,
        message: str,
        has_attachments: bool,
        has_knowledge_base: bool,
        has_history: bool,
    ) -> DetectedIntent | None:
        msg_lower = message.lower()

        # Attachment-related questions — explicit references
        if has_attachments and any(
            w in msg_lower
            for w in ["this file", "this document", "the attachment", "uploaded",
                       "the pdf", "the doc", "this spreadsheet", "page",
                       "this report", "the report", "from the file",
                       "in the document", "from this"]
        ):
            if has_knowledge_base:
                return DetectedIntent(
                    intent=IntentType.COMBINED_QA,
                    confidence=0.85,
                    required_capabilities=["attachment_qa", "knowledge_retrieval"],
                    reasoning="References attachments with knowledge base available",
                )
            return DetectedIntent(
                intent=IntentType.ATTACHMENT_QA,
                confidence=0.90,
                required_capabilities=["attachment_qa"],
                reasoning="References attachments in conversation",
            )

        # When attachments exist and user asks a question (not just greetings),
        # default to attachment Q&A — the user likely wants answers from the file
        if has_attachments and any(
            w in msg_lower
            for w in ["what", "how", "why", "when", "where", "which", "who",
                       "tell me", "explain", "describe", "list", "show",
                       "find", "extract", "?"]
        ):
            return DetectedIntent(
                intent=IntentType.ATTACHMENT_QA,
                confidence=0.75,
                required_capabilities=["attachment_qa"],
                reasoning="Question detected with attachments present in conversation",
            )

        # Knowledge base queries
        if has_knowledge_base and any(
            w in msg_lower
            for w in ["according to", "find", "search", "what does our",
                       "in our docs", "in the knowledge base", "look up"]
        ):
            return DetectedIntent(
                intent=IntentType.KNOWLEDGE_SEARCH,
                confidence=0.80,
                required_capabilities=["knowledge_retrieval"],
                reasoning="Query pattern with knowledge base available",
            )

        # Short follow-ups
        if has_history and len(message.split()) <= 5 and any(
            w in msg_lower for w in ["more", "continue", "go on", "explain",
                                      "why", "how", "elaborate", "details"]
        ):
            return DetectedIntent(
                intent=IntentType.FOLLOW_UP,
                confidence=0.75,
                reasoning="Short follow-up to previous message",
            )

        # Default: general chat
        return DetectedIntent(
            intent=IntentType.GENERAL_CHAT,
            confidence=0.60,
            reasoning="No specific pattern matched — defaulting to general chat",
        )

    async def _llm_classify(
        self,
        message: str,
        has_attachments: bool,
        has_knowledge_base: bool,
        has_history: bool,
    ) -> DetectedIntent:
        """Use the LLM for intent classification on ambiguous messages."""
        import json as _json

        prompt = _INTENT_PROMPT.format(
            message=message,
            has_attachments=has_attachments,
            has_knowledge_base=has_knowledge_base,
            has_history=has_history,
        )

        config = LLMConfig(model="", temperature=0.1, max_tokens=200, timeout=10)

        try:
            response = await self._llm.generate(
                [LLMMessage(role=LLMRole.USER, content=prompt)],
                config,
            )
            data = _json.loads(response.content.strip())
            intent_str = data.get("intent", "general_chat")
            try:
                intent = IntentType(intent_str)
            except ValueError:
                intent = IntentType.GENERAL_CHAT

            return DetectedIntent(
                intent=intent,
                confidence=float(data.get("confidence", 0.7)),
                reasoning=data.get("reasoning", "LLM classification"),
            )
        except Exception:
            return DetectedIntent(
                intent=IntentType.GENERAL_CHAT,
                confidence=0.5,
                reasoning="LLM classification failed — fallback to general chat",
            )
