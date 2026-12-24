"""This file contains the LangGraph Agent/workflow and interactions with the LLM."""

import asyncio
import sys
from typing import (
    AsyncGenerator,
    Optional,
)
from urllib.parse import quote_plus

from asgiref.sync import sync_to_async
from langchain_core.messages import (
    BaseMessage,
    ToolMessage,
    convert_to_openai_messages,
)
from langfuse.langchain import CallbackHandler
from langgraph.checkpoint.memory import MemorySaver
from langgraph.checkpoint.postgres.aio import AsyncPostgresSaver
from langgraph.graph import (
    END,
    StateGraph,
)
from langgraph.graph.state import (
    Command,
    CompiledStateGraph,
)
from langgraph.types import (
    RunnableConfig,
    StateSnapshot,
)
from psycopg_pool import AsyncConnectionPool

from src.config.settings import (
    Environment,
    settings,
)

from src.agent.tools import tools
from src.system.logs import logger
from src.system.telemetry import llm_inference_duration_seconds
from src.agent.prompts import load_system_prompt
from src.data.schemas import (
    GraphState,
    Message,
)
from src.services.llm_provider import llm_service
from src.utils import (
    dump_messages,
    prepare_messages,
    process_llm_response,
)

if settings.ENABLE_LONG_TERM_MEMORY:
    from mem0 import AsyncMemory
else:
    AsyncMemory = None


class LangGraphAgent:
    """Manages the LangGraph Agent/workflow and interactions with the LLM.

    This class handles the creation and management of the LangGraph workflow,
    including LLM interactions, database connections, and response processing.
    """

    def __init__(self):
        """Initialize the LangGraph Agent with necessary components."""
        # Use the LLM service with tools bound
        self.llm_service = llm_service
        self.llm_service.bind_tools(tools)
        self.tools_by_name = {tool.name: tool for tool in tools}
        self._connection_pool: Optional[AsyncConnectionPool] = None
        self._graph: Optional[CompiledStateGraph] = None
        self.memory: Optional[AsyncMemory] = None
        logger.info(
            "langgraph_agent_initialized",
            model=settings.DEFAULT_LLM_MODEL,
            environment=settings.ENVIRONMENT.value,
        )

    async def _long_term_memory(self) -> AsyncMemory:
        """Initialize the long term memory."""
        if self.memory is None:
            self.memory = await AsyncMemory.from_config(
                config_dict={
                    "vector_store": {
                        "provider": "pgvector",
                        "config": {
                            "collection_name": settings.LONG_TERM_MEMORY_COLLECTION_NAME,
                            "dbname": settings.POSTGRES_DB,
                            "user": settings.POSTGRES_USER,
                            "password": settings.POSTGRES_PASSWORD,
                            "host": settings.POSTGRES_HOST,
                            "port": settings.POSTGRES_PORT,
                        },
                    },
                    "llm": {
                        "provider": "openai",
                        "config": {"model": settings.LONG_TERM_MEMORY_MODEL},
                    },
                    "embedder": {"provider": "openai", "config": {"model": settings.LONG_TERM_MEMORY_EMBEDDER_MODEL}},
                    # "custom_fact_extraction_prompt": load_custom_fact_extraction_prompt(),
                }
            )
        return self.memory

    async def _get_connection_pool(self) -> Optional[AsyncConnectionPool]:
        """Get a PostgreSQL connection pool using environment-specific settings.

        Returns:
            Optional[AsyncConnectionPool]: A connection pool for PostgreSQL database, or None if unavailable.
        """
        if self._connection_pool is None:
            # On Windows, psycopg async requires a Selector event loop (ProactorEventLoop will fail)
            if sys.platform == "win32":
                try:
                    current_loop = asyncio.get_running_loop()
                    if "Proactor" in type(current_loop).__name__:
                        logger.warning(
                            "incompatible_event_loop_for_async_postgres",
                            loop_type=type(current_loop).__name__,
                            hint="Psycopg async connection pool requires SelectorEventLoop on Windows. Falling back to in-memory checkpointer.",
                        )
                        return None
                except Exception:
                    pass

            try:
                # Configure pool size safely under PostgreSQL server max_connections
                max_size = min(settings.POSTGRES_POOL_SIZE, 20)

                connection_url = (
                    "postgresql://"
                    f"{quote_plus(settings.POSTGRES_USER)}:{quote_plus(settings.POSTGRES_PASSWORD)}"
                    f"@{settings.POSTGRES_HOST}:{settings.POSTGRES_PORT}/{settings.POSTGRES_DB}"
                )

                self._connection_pool = AsyncConnectionPool(
                    connection_url,
                    open=False,
                    min_size=1,
                    max_size=max_size,
                    timeout=5.0,  # Fail fast after 5s instead of blocking for 30s
                    kwargs={
                        "autocommit": True,
                        "connect_timeout": 3,
                        "prepare_threshold": None,
                    },
                )
                await asyncio.wait_for(self._connection_pool.open(), timeout=5.0)

                # Actively verify the connection is alive and ready
                async with self._connection_pool.connection(timeout=2.0) as test_conn:
                    await test_conn.execute("SELECT 1")

                logger.info("connection_pool_created", max_size=max_size, environment=settings.ENVIRONMENT.value)
            except Exception as e:
                logger.warning(
                    "connection_pool_creation_failed",
                    error=str(e),
                    hint="Falling back to in-memory checkpointer for uninterrupted operation.",
                    environment=settings.ENVIRONMENT.value,
                )
                if self._connection_pool:
                    try:
                        await self._connection_pool.close()
                    except Exception:
                        pass
                self._connection_pool = None
                return None
        return self._connection_pool

    async def _get_relevant_memory(self, user_id: str, query: str) -> str:
        """Get the relevant memory for the user and query.

        Args:
            user_id (str): The user ID.
            query (str): The query to search for.

        Returns:
            str: The relevant memory.
        """
        try:
            memory = await self._long_term_memory()
            results = await memory.search(user_id=str(user_id), query=query)
            print(results)
            return "\n".join([f"* {result['memory']}" for result in results["results"]])
        except Exception as e:
            logger.error("failed_to_get_relevant_memory", error=str(e), user_id=user_id, query=query)
            return ""

    async def _update_long_term_memory(self, user_id: str, messages: list[dict], metadata: dict = None) -> None:
        """Update the long term memory.

        Args:
            user_id (str): The user ID.
            messages (list[dict]): The messages to update the long term memory with.
            metadata (dict): Optional metadata to include.
        """
        try:
            memory = await self._long_term_memory()
            await memory.add(messages, user_id=str(user_id), metadata=metadata)
            logger.info("long_term_memory_updated_successfully", user_id=user_id)
        except Exception as e:
            logger.exception(
                "failed_to_update_long_term_memory",
                user_id=user_id,
                error=str(e),
            )

    async def _chat(self, state: GraphState, config: RunnableConfig) -> Command:
        """Process the chat state and generate a response.

        Args:
            state (GraphState): The current state of the conversation.

        Returns:
            Command: Command object with updated state and next node to execute.
        """
        # Get the current LLM instance for metrics
        current_llm = self.llm_service.get_llm()
        model_name = (
            current_llm.model_name
            if current_llm and hasattr(current_llm, "model_name")
            else settings.DEFAULT_LLM_MODEL
        )

        SYSTEM_PROMPT = load_system_prompt(long_term_memory=state.long_term_memory)

        # Prepare messages with system prompt
        messages = prepare_messages(state.messages, current_llm, SYSTEM_PROMPT)

        try:
            # Use LLM service with automatic retries and circular fallback
            with llm_inference_duration_seconds.labels(model=model_name).time():
                response_message = await self.llm_service.call(dump_messages(messages))

            # Process response to handle structured content blocks
            response_message = process_llm_response(response_message)

            logger.info(
                "llm_response_generated",
                session_id=config["configurable"]["thread_id"],
                model=model_name,
                environment=settings.ENVIRONMENT.value,
            )

            # Determine next node based on whether there are tool calls
            if response_message.tool_calls:
                goto = "tool_call"
            else:
                goto = END

            return Command(update={"messages": [response_message]}, goto=goto)
        except Exception as e:
            logger.error(
                "llm_call_failed_all_models",
                session_id=config["configurable"]["thread_id"],
                error=str(e),
                environment=settings.ENVIRONMENT.value,
            )
            raise Exception(f"failed to get llm response after trying all models: {str(e)}")

    # Define our tool node
    async def _tool_call(self, state: GraphState) -> Command:
        """Process tool calls from the last message.

        Args:
            state: The current agent state containing messages and tool calls.

        Returns:
            Command: Command object with updated messages and routing back to chat.
        """
        outputs = []
        for tool_call in state.messages[-1].tool_calls:
            tool_result = await self.tools_by_name[tool_call["name"]].ainvoke(tool_call["args"])
            outputs.append(
                ToolMessage(
                    content=tool_result,
                    name=tool_call["name"],
                    tool_call_id=tool_call["id"],
                )
            )
        return Command(update={"messages": outputs}, goto="chat")

    async def create_graph(self, force_memory: bool = False) -> CompiledStateGraph:
        """Create and configure the LangGraph workflow.

        Uses PostgreSQL checkpointing when available; falls back gracefully
        to in-memory checkpointing (MemorySaver) so user requests never hang or fail.

        Args:
            force_memory (bool): If True, forces use of in-memory checkpointer.

        Returns:
            CompiledStateGraph: The configured LangGraph instance.
        """
        if self._graph is not None and not force_memory:
            return self._graph

        try:
            graph_builder = StateGraph(GraphState)
            graph_builder.add_node("chat", self._chat, ends=["tool_call", END])
            graph_builder.add_node("tool_call", self._tool_call, ends=["chat"])
            graph_builder.set_entry_point("chat")
            graph_builder.set_finish_point("chat")

            checkpointer = None
            if not force_memory:
                try:
                    connection_pool = await self._get_connection_pool()
                    if connection_pool:
                        pg_checkpointer = AsyncPostgresSaver(connection_pool)
                        await asyncio.wait_for(pg_checkpointer.setup(), timeout=3.0)
                        checkpointer = pg_checkpointer
                        logger.info("postgres_checkpointer_initialized", environment=settings.ENVIRONMENT.value)
                except Exception as cp_err:
                    logger.warning(
                        "postgres_checkpointer_setup_failed",
                        error=str(cp_err),
                        hint="Falling back to MemorySaver checkpointer for zero-downtime chat processing.",
                    )
                    checkpointer = None

            if checkpointer is None:
                checkpointer = MemorySaver()
                logger.info("using_memory_saver_checkpointer", environment=settings.ENVIRONMENT.value)

            self._graph = graph_builder.compile(
                checkpointer=checkpointer, name=f"{settings.PROJECT_NAME} Agent ({settings.ENVIRONMENT.value})"
            )

            logger.info(
                "graph_created",
                graph_name=f"{settings.PROJECT_NAME} Agent",
                environment=settings.ENVIRONMENT.value,
                checkpointer_type=type(checkpointer).__name__,
            )
            return self._graph
        except Exception as e:
            logger.error("graph_creation_failed", error=str(e), environment=settings.ENVIRONMENT.value)
            # Guarantee a working graph with MemorySaver even on total failure
            graph_builder = StateGraph(GraphState)
            graph_builder.add_node("chat", self._chat, ends=["tool_call", END])
            graph_builder.add_node("tool_call", self._tool_call, ends=["chat"])
            graph_builder.set_entry_point("chat")
            graph_builder.set_finish_point("chat")
            self._graph = graph_builder.compile(
                checkpointer=MemorySaver(), name=f"{settings.PROJECT_NAME} Agent Fallback"
            )
            return self._graph

    async def get_response(
        self,
        messages: list[Message],
        session_id: str,
        user_id: Optional[str] = None,
    ) -> list[dict]:
        """Get a response from the LLM.

        Args:
            messages (list[Message]): The messages to send to the LLM.
            session_id (str): The session ID for Langfuse tracking.
            user_id (Optional[str]): The user ID for Langfuse tracking.

        Returns:
            list[dict]: The response from the LLM.
        """
        if self._graph is None:
            self._graph = await self.create_graph()
        callbacks = []
        if (
            settings.LANGFUSE_PUBLIC_KEY
            and not settings.LANGFUSE_PUBLIC_KEY.startswith("dummy")
            and settings.LANGFUSE_SECRET_KEY
            and not settings.LANGFUSE_SECRET_KEY.startswith("dummy")
        ):
            callbacks.append(CallbackHandler())

        config = {
            "configurable": {"thread_id": session_id},
            "callbacks": callbacks,
            "metadata": {
                "user_id": user_id,
                "session_id": session_id,
                "environment": settings.ENVIRONMENT.value,
                "debug": settings.DEBUG,
            },
        }
        relevant_memory = "No relevant memory found."
        if settings.ENABLE_LONG_TERM_MEMORY:
            relevant_memory = (
                await self._get_relevant_memory(user_id, messages[-1].content)
            ) or relevant_memory
        try:
            response = await self._graph.ainvoke(
                input={"messages": dump_messages(messages), "long_term_memory": relevant_memory},
                config=config,
            )
        except Exception as inv_err:
            err_str = str(inv_err).lower()
            if any(term in err_str for term in ["connection", "pool", "timeout", "recovery", "checkpointer"]):
                logger.warning(
                    "chat_connection_failed_recovering_with_memory",
                    error=str(inv_err),
                    session_id=session_id,
                )
                self._graph = await self.create_graph(force_memory=True)
                response = await self._graph.ainvoke(
                    input={"messages": dump_messages(messages), "long_term_memory": relevant_memory},
                    config=config,
                )
            else:
                logger.error(f"Error getting response: {str(inv_err)}", exc_info=True)
                raise inv_err

        # Run memory update in background without blocking the response
        if settings.ENABLE_LONG_TERM_MEMORY:
            asyncio.create_task(
                self._update_long_term_memory(
                    user_id, convert_to_openai_messages(response["messages"]), config["metadata"]
                )
            )
        return self.__process_messages(response["messages"])

    async def get_stream_response(
        self, messages: list[Message], session_id: str, user_id: Optional[str] = None
    ) -> AsyncGenerator[str, None]:
        """Get a stream response from the LLM.

        Args:
            messages (list[Message]): The messages to send to the LLM.
            session_id (str): The session ID for the conversation.
            user_id (Optional[str]): The user ID for the conversation.

        Yields:
            str: Tokens of the LLM response.
        """
        callbacks = []
        if (
            settings.LANGFUSE_PUBLIC_KEY
            and not settings.LANGFUSE_PUBLIC_KEY.startswith("dummy")
            and settings.LANGFUSE_SECRET_KEY
            and not settings.LANGFUSE_SECRET_KEY.startswith("dummy")
        ):
            callbacks.append(
                CallbackHandler(
                    environment=settings.ENVIRONMENT.value, debug=False, user_id=user_id, session_id=session_id
                )
            )

        config = {
            "configurable": {"thread_id": session_id},
            "callbacks": callbacks,
            "metadata": {
                "user_id": user_id,
                "session_id": session_id,
                "environment": settings.ENVIRONMENT.value,
                "debug": settings.DEBUG,
            },
        }
        if self._graph is None:
            self._graph = await self.create_graph()

        relevant_memory = "No relevant memory found."
        if settings.ENABLE_LONG_TERM_MEMORY:
            relevant_memory = (
                await self._get_relevant_memory(user_id, messages[-1].content)
            ) or relevant_memory

        active_graph = self._graph
        try:
            async for token, _ in active_graph.astream(
                {"messages": dump_messages(messages), "long_term_memory": relevant_memory},
                config,
                stream_mode="messages",
            ):
                try:
                    yield token.content
                except Exception as token_error:
                    logger.error("Error processing token", error=str(token_error), session_id=session_id)
                    continue

            # After streaming completes, get final state and update memory in background
            state: StateSnapshot = await sync_to_async(active_graph.get_state)(config=config)
            if state.values and "messages" in state.values:
                asyncio.create_task(
                    self._update_long_term_memory(
                        user_id, convert_to_openai_messages(state.values["messages"]), config["metadata"]
                    )
                )
        except Exception as stream_error:
            err_str = str(stream_error).lower()
            if any(term in err_str for term in ["connection", "pool", "timeout", "recovery", "checkpointer"]):
                logger.warning(
                    "stream_connection_failed_recovering_with_memory",
                    error=str(stream_error),
                    session_id=session_id,
                )
                self._graph = await self.create_graph(force_memory=True)
                active_graph = self._graph
                async for token, _ in active_graph.astream(
                    {"messages": dump_messages(messages), "long_term_memory": relevant_memory},
                    config,
                    stream_mode="messages",
                ):
                    try:
                        yield token.content
                    except Exception:
                        continue
            else:
                logger.error("Error in stream processing", error=str(stream_error), session_id=session_id)
                raise stream_error

    async def get_chat_history(self, session_id: str) -> list[Message]:
        """Get the chat history for a given thread ID.

        Args:
            session_id (str): The session ID for the conversation.

        Returns:
            list[Message]: The chat history.
        """
        if self._graph is None:
            self._graph = await self.create_graph()

        try:
            state: StateSnapshot = await sync_to_async(self._graph.get_state)(
                config={"configurable": {"thread_id": session_id}}
            )
            return self.__process_messages(state.values["messages"]) if state.values else []
        except Exception as e:
            logger.warning("get_chat_history_state_failed", error=str(e), session_id=session_id)
            return []

    def __process_messages(self, messages: list[BaseMessage]) -> list[Message]:
        openai_style_messages = convert_to_openai_messages(messages)
        processed: list[Message] = []
        pending_tool_outputs: list[str] = []

        for message in openai_style_messages:
            role = message.get("role")
            content = str(message.get("content") or "").strip()

            if role == "tool":
                if content:
                    pending_tool_outputs.append(content)
            elif role == "assistant":
                if pending_tool_outputs:
                    tool_text = "\n\n".join(pending_tool_outputs)
                    if "![" in tool_text and "![" not in content:
                        content = f"{tool_text}\n\n{content}".strip()
                    elif any(tag in tool_text for tag in ["### 🎨", "### 🎬", "### 📦", "### 🛒"]) and "###" not in content:
                        content = f"{tool_text}\n\n{content}".strip()
                    pending_tool_outputs = []

                if content:
                    processed.append(Message(role="assistant", content=content))
            elif role == "user":
                pending_tool_outputs = []
                if content:
                    processed.append(Message(role="user", content=content))

        if pending_tool_outputs:
            processed.append(Message(role="assistant", content="\n\n".join(pending_tool_outputs)))

        return processed

    async def clear_chat_history(self, session_id: str) -> None:
        """Clear all chat history for a given thread ID.

        Args:
            session_id: The ID of the session to clear history for.

        Raises:
            Exception: If there's an error clearing the chat history.
        """
        try:
            # Make sure the pool is initialized in the current event loop
            conn_pool = await self._get_connection_pool()

            # Use a new connection for this specific operation
            async with conn_pool.connection() as conn:
                for table in settings.CHECKPOINT_TABLES:
                    try:
                        await conn.execute(f"DELETE FROM {table} WHERE thread_id = %s", (session_id,))
                        logger.info(f"Cleared {table} for session {session_id}")
                    except Exception as e:
                        logger.error(f"Error clearing {table}", error=str(e))
                        raise

        except Exception as e:
            logger.error("Failed to clear chat history", error=str(e))
            raise
