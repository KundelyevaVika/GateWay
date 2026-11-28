"""AI assistant: LLM client, tools over the services, and the chat loop."""
from gateway.agent.chat import ChatAgent
from gateway.agent.llm import AgentError, LLMClient, OllamaClient
from gateway.agent.session import ConversationMemory
from gateway.agent.tools import PassengerContext, ToolRegistry

__all__ = ["ChatAgent", "AgentError", "ConversationMemory", "LLMClient", "OllamaClient",
           "PassengerContext", "ToolRegistry"]
