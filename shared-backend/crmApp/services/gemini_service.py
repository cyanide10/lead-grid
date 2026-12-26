"""
Gemini AI Service

Lets users ask about CRM data, or change it, in plain language. This module holds
the conversation with Google Gemini. What Gemini is told, and what it can do in
the CRM, is in crmApp.services.gemini.
"""

import logging
import os
from contextlib import aclosing
from typing import Any, AsyncIterator, Iterator, Optional

from asgiref.sync import sync_to_async
from django.conf import settings
from google import genai
from google.genai import types

from crmApp.middleware import acting_as
from crmApp.services.gemini.system_prompt import build_system_prompt
from crmApp.services.gemini.tools import create_tools
from crmApp.services.gemini.user_context import build_user_context

logger = logging.getLogger(__name__)


class GeminiService:
    """Chats with a user through Gemini, which can call the CRM tools."""

    model_name = "gemini-2.5-flash"

    def __init__(self):
        api_key = getattr(settings, 'GEMINI_API_KEY', None) or os.getenv('GEMINI_API_KEY') or ''
        self.api_key = api_key if api_key.strip() else None
        if not self.api_key:
            logger.warning("GEMINI_API_KEY not configured. Gemini features will not be available.")

    async def chat_stream(
        self,
        message: str,
        user,
        conversation_history: Optional[list] = None,
        telegram_user=None,
    ) -> AsyncIterator[str]:
        """
        Answer a message, piece by piece. Errors are part of the answer, not raised.

        Args:
            message: User's message
            user: Django user object
            conversation_history: Earlier messages, as {'role': 'user' or 'assistant', 'content': ...}
            telegram_user: Optional TelegramUser, whose selected profile is used
        """
        if not self.api_key:
            logger.error("Gemini chat attempted without API key configured")
            yield "❌ Error: Gemini API key not configured. Please set GEMINI_API_KEY in your environment variables or .env file."
            return

        try:
            user_context = await sync_to_async(build_user_context, thread_sensitive=False)(user, telegram_user)
            tools, handlers = create_tools(user_context)
            system_prompt = build_system_prompt(user_context)
            contents = _conversation(conversation_history, message)
            client = genai.Client(api_key=self.api_key)
            logger.info(
                f"Gemini chat: user={user_context['user_id']}, org={user_context['organization_id']}, "
                f"role={user_context['role']}, history={len(contents) - 1} messages"
            )

            async def ask(contents, **config):
                return await client.aio.models.generate_content_stream(
                    model=self.model_name,
                    contents=contents,
                    config=types.GenerateContentConfig(
                        temperature=0.7,
                        top_p=0.95,
                        max_output_tokens=2048,
                        system_instruction=system_prompt,
                        tools=tools,
                        **config,
                    ),
                )

            try:
                response = await ask(contents, tool_config={"function_calling_config": {"mode": "AUTO"}})
            except Exception as e:
                logger.error(f"Failed to initiate Gemini stream: {e}", exc_info=True)
                yield self._connection_error(e)
                return

            # Gemini answers with text, or by asking to call one of the tools
            call = None
            async with aclosing(response):
                async for chunk in response:
                    content = _content(chunk)
                    for part in content.parts if content else ():
                        if part.function_call:
                            call = part.function_call
                            contents.append(content)
                            break
                        if part.text:
                            yield part.text
            if not call:
                return

            handler = handlers.get(call.name)
            if not handler:
                yield f"\n\n❌ Unknown function: {call.name}"
                return

            try:
                logger.info(f"Gemini called {call.name} with {call.args}")
                with acting_as(user):  # For the audit log: the request may be over already
                    result = await handler(**(call.args or {}))
                contents.append(_tool_result(call.name, result))

                answered = False
                response = await ask(contents)
                async with aclosing(response):
                    async for chunk in response:
                        content = _content(chunk)
                        for part in content.parts if content else ():
                            if part.text:
                                answered = True
                                yield part.text

                if not answered:
                    logger.warning(f"Gemini said nothing about the result of {call.name}")
                    for text in _describe(result):
                        yield text
            except Exception as e:
                logger.error(f"Error executing tool {call.name}: {e}")
                yield f"\n\n❌ Error executing {call.name}: {e}"

        except Exception as e:
            logger.error(f"Error in Gemini chat: {e}", exc_info=True)
            yield _chat_error(e)

    async def chat(self, message: str, user, conversation_history: Optional[list] = None) -> str:
        """Answer a message in one piece (see chat_stream)."""
        return ''.join([text async for text in self.chat_stream(message, user, conversation_history)])

    def _connection_error(self, error: Exception) -> str:
        details = str(error)
        if "429" in details or "RESOURCE_EXHAUSTED" in details:
            return "❌ Rate limit exceeded. Please wait a moment and try again. Free tier has limited requests per minute."
        if "401" in details or "UNAUTHENTICATED" in details:
            return "❌ Authentication failed. Please check your GEMINI_API_KEY configuration."
        if "404" in details or "NOT_FOUND" in details:
            return f"❌ Model '{self.model_name}' not found. Please check the model name."
        return f"❌ Failed to connect to Gemini API ({type(error).__name__}): {details[:200]}"


def _chat_error(error: Exception) -> str:
    details = str(error)
    if "validation errors" in details.lower():
        return "Sorry, there was an issue with the message format. Please try again with a simple question."
    if "429" in details or "RESOURCE_EXHAUSTED" in details:
        return "⏸️ Rate limit exceeded. Please wait a moment and try again."
    if "401" in details or "UNAUTHORIZED" in details:
        return "⚠️ API authentication failed. Please check your Gemini API key configuration."
    if "404" in details or "NOT_FOUND" in details:
        return "⚠️ The AI model is not available. Please contact support."
    return f"Sorry, I encountered an error: {details[:200]}"


def _conversation(history: Optional[list], message: str) -> list:
    """The conversation so far and the new message, in Gemini's format."""
    messages = [m for m in history or [] if m.get('role') and m.get('content')]
    messages.append({'role': 'user', 'content': message})
    return [
        types.Content(
            role='user' if m['role'] == 'user' else 'model',
            parts=[types.Part(text=m['content'])],
        )
        for m in messages
    ]


def _content(chunk) -> Optional[types.Content]:
    """The content of a streamed chunk, or None if it has none, like the last chunk."""
    content = chunk.candidates[0].content if chunk.candidates else None
    return content if content and content.parts else None


def _tool_result(tool_name: str, result: Any) -> types.Content:
    """
    A tool's result, as the message that goes back to Gemini.

    Gemini only accepts a dictionary, so a list becomes for example {"customers": [...], "count": 2}.
    """
    if isinstance(result, list):
        name = tool_name.replace('list_', '').replace('_', '') if 'list_' in tool_name else 'items'
        result = {name: result, "count": len(result)}
    elif not isinstance(result, dict):
        result = {"result": result}

    response = types.FunctionResponse(name=tool_name, response=result)
    return types.Content(role="function", parts=[types.Part(function_response=response)])


def _describe(result: Any) -> Iterator[str]:
    """Put a tool's result into words, for when Gemini doesn't."""
    items = result
    if isinstance(result, dict):
        lists = ('activities', 'customers', 'leads', 'deals', 'issues', 'employees', 'roles', 'permissions', 'items')
        items = next((result[name] for name in lists if isinstance(result.get(name), list)), None)
        if items is None:
            if 'error' in result:
                yield f"\n\n{result['error']}\n"
            else:
                yield f"\n\nOperation completed: {result.get('message', 'Success')}\n"
            return

    if not isinstance(items, list) or not items:
        yield f"\n\nResult: {str(result)[:200]}\n"
        return

    yield f"\n\nFound {len(items)} result(s). Here are the details:\n\n"
    for index, item in enumerate(items, 1):
        yield f"{index}. {_summary(item)}\n"
    yield "\n"


def _summary(item: Any) -> str:
    if not isinstance(item, dict):
        return str(item)[:150]

    summary = ""
    if 'title' in item or 'name' in item:
        summary += f"**{item.get('title', item.get('name'))}**"
    if 'activity_type' in item:
        summary += f" (Type: {item['activity_type']})"
    if 'status' in item:
        summary += f" - Status: {item['status']}"
    if item.get('customer_name'):
        summary += f" - Customer: {item['customer_name']}"
    if 'created_at' in item:
        summary += f" - {item['created_at']}"
    return summary
