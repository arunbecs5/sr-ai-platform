"""Context builder — assembles relevant context for LLM calls within a token budget."""
from dataclasses import dataclass, field
from typing import Any

from ai_platform_core.interfaces.llm_provider import LLMMessage, LLMRole


@dataclass
class ContextSource:
    source_type: str  # "history", "attachment", "knowledge", "system", "workflow"
    content: str
    metadata: dict[str, Any] = field(default_factory=dict)
    token_estimate: int = 0
    priority: int = 0  # higher = more important


@dataclass
class AssembledContext:
    messages: list[LLMMessage]
    sources_used: list[str]
    total_token_estimate: int
    truncated: bool = False


def _estimate_tokens(text: str) -> int:
    """Rough token estimate: ~4 chars per token for English."""
    return max(1, len(text) // 4)


class ContextBuilder:
    """Builds the LLM message list from multiple context sources within a token budget.

    Priority order:
    1. System prompt (always included)
    2. Knowledge/attachment context (highest priority retrieval results)
    3. Conversation history (most recent first, truncated if needed)
    4. Current user message (always included)
    """

    def __init__(self, max_context_tokens: int = 16384):
        self._max_tokens = max_context_tokens

    def build(
        self,
        system_prompt: str,
        user_message: str,
        history: list[dict[str, Any]] | None = None,
        knowledge_context: list[ContextSource] | None = None,
        attachment_context: list[ContextSource] | None = None,
        extra_context: list[ContextSource] | None = None,
    ) -> AssembledContext:
        """Assemble the final message list for the LLM."""
        messages: list[LLMMessage] = []
        sources_used: list[str] = []
        budget = self._max_tokens
        truncated = False

        # 1. System prompt — always first
        sys_tokens = _estimate_tokens(system_prompt)
        messages.append(LLMMessage(role=LLMRole.SYSTEM, content=system_prompt))
        budget -= sys_tokens
        sources_used.append("system_prompt")

        # 2. Reserve space for user message
        user_tokens = _estimate_tokens(user_message)
        budget -= user_tokens

        # 3. Inject knowledge context (high priority)
        if knowledge_context:
            sorted_kb = sorted(knowledge_context, key=lambda s: s.priority, reverse=True)
            kb_text_parts = []
            for src in sorted_kb:
                src_tokens = src.token_estimate or _estimate_tokens(src.content)
                if src_tokens <= budget:
                    kb_text_parts.append(src.content)
                    budget -= src_tokens
                    sources_used.append(f"knowledge:{src.metadata.get('document_id', 'unknown')}")
                else:
                    truncated = True
                    break

            if kb_text_parts:
                kb_block = (
                    "--- Retrieved Knowledge ---\n"
                    + "\n\n".join(kb_text_parts)
                    + "\n--- End Knowledge ---"
                )
                messages.append(LLMMessage(role=LLMRole.SYSTEM, content=kb_block))

        # 4. Inject attachment context
        if attachment_context:
            sorted_att = sorted(attachment_context, key=lambda s: s.priority, reverse=True)
            att_text_parts = []
            for src in sorted_att:
                src_tokens = src.token_estimate or _estimate_tokens(src.content)
                if src_tokens <= budget:
                    att_text_parts.append(src.content)
                    budget -= src_tokens
                    sources_used.append(f"attachment:{src.metadata.get('document_id', 'unknown')}")
                else:
                    truncated = True
                    break

            if att_text_parts:
                att_block = (
                    "--- Attached Document Content ---\n"
                    + "\n\n".join(att_text_parts)
                    + "\n--- End Attachment ---"
                )
                messages.append(LLMMessage(role=LLMRole.SYSTEM, content=att_block))

        # 5. Extra context (workflow state, tool results, etc.)
        if extra_context:
            for src in sorted(extra_context, key=lambda s: s.priority, reverse=True):
                src_tokens = src.token_estimate or _estimate_tokens(src.content)
                if src_tokens <= budget:
                    messages.append(LLMMessage(role=LLMRole.SYSTEM, content=src.content))
                    budget -= src_tokens
                    sources_used.append(f"extra:{src.source_type}")

        # 6. Conversation history — most recent first, within remaining budget
        if history:
            history_messages = []
            for msg in reversed(history):
                role_str = msg.get("role", "user")
                content = msg.get("content", "")
                msg_tokens = _estimate_tokens(content)
                if msg_tokens <= budget:
                    role = LLMRole(role_str) if role_str in ("user", "assistant") else LLMRole.USER
                    history_messages.insert(0, LLMMessage(role=role, content=content))
                    budget -= msg_tokens
                    sources_used.append("history")
                else:
                    truncated = True
                    break

            messages.extend(history_messages)

        # 7. Current user message — always last
        messages.append(LLMMessage(role=LLMRole.USER, content=user_message))

        total_estimate = self._max_tokens - budget
        return AssembledContext(
            messages=messages,
            sources_used=list(dict.fromkeys(sources_used)),  # deduplicate preserving order
            total_token_estimate=total_estimate,
            truncated=truncated,
        )
