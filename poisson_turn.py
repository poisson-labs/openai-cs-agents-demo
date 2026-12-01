"""One customer turn of the airline demo, for a caller that plays a whole conversation.

`reply(history, message)` runs the agents on the customer's next message and returns what they
answer. A conversation begins when `history` is empty: the trip's context starts blank and the
triage agent takes the message. Each later turn goes to the agent the conversation was last
with, on the items of the turns before it, the way `AirlineServer.respond` in
python-backend/server.py carries a chat thread from one message to the next.

The agents use the Agents SDK's default client, so the model's address and key come from the
environment (`OPENAI_BASE_URL`, `OPENAI_API_KEY`) or from whatever client the caller has set as
the SDK's default. Run it with python-backend on the import path.
"""

from __future__ import annotations

from datetime import datetime

from agents import Agent, InputGuardrailTripwireTriggered, Runner, TResponseInputItem
from chatkit.types import ThreadMetadata

from airline.agents import triage_agent
from airline.context import AirlineAgentChatContext, create_initial_context
from memory_store import MemoryStore

# What the server answers when a guardrail stops a message; the turn answers the same words.
REFUSAL = "Sorry, I can only answer questions related to airline travel."


class Conversation:
    """What one conversation carries between turns: the agent it is with, the items so far,
    and the trip's context the tools read and write."""

    def __init__(self) -> None:
        self.agent: Agent[AirlineAgentChatContext] = triage_agent
        self.items: list[TResponseInputItem] = []
        self.context = AirlineAgentChatContext(
            thread=ThreadMetadata(id="thread_turns", created_at=datetime.now()),
            store=MemoryStore(),
            request_context={},
            state=create_initial_context(),
        )


_conversation = Conversation()


def reply(history: list[dict[str, str]], message: str) -> str:
    """The agents' answer to `message`. `history` is the conversation before it, as
    `{"role", "content"}` messages; an empty one starts a new conversation."""
    global _conversation
    if not history:
        _conversation = Conversation()
    conversation = _conversation
    conversation.items.append({"role": "user", "content": message})
    try:
        result = Runner.run_sync(conversation.agent, conversation.items, context=conversation.context)
    except InputGuardrailTripwireTriggered:
        conversation.items.append({"role": "assistant", "content": REFUSAL})
        return REFUSAL
    conversation.items = result.to_input_list()
    conversation.agent = result.last_agent
    return str(result.final_output)
