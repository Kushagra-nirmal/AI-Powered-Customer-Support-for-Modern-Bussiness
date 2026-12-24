"""This file contains the database service for the application."""

import asyncio
from typing import (
    List,
    Optional,
)

from fastapi import HTTPException
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.engine import URL
from sqlalchemy import text
from sqlalchemy.pool import QueuePool
from sqlmodel import (
    Session,
    SQLModel,
    create_engine,
    select,
)

from src.config.settings import (
    Environment,
    settings,
)
from src.system.logs import logger
from src.data.models.session import Session as ChatSession
from src.data.models.user import User
from src.data.models.thread import Thread
from src.data.models.order import OrderRecord
from src.data.models.ticket import Ticket
from src.data.models.knowledge import KnowledgeDocument


class DatabaseService:
    """Service class for database operations.

    This class handles all database operations for Users, Sessions, Messages,
    and Knowledge Base documents. It uses SQLModel for ORM operations, maintains
    a high-concurrency QueuePool connection pool, and runs synchronous database I/O
    in worker threads via asyncio.to_thread to prevent event loop starvation.
    """

    def __init__(self):
        """Initialize database service with connection pool."""
        try:
            # Configure environment-specific database connection pool settings
            pool_size = settings.POSTGRES_POOL_SIZE
            max_overflow = settings.POSTGRES_MAX_OVERFLOW

            # Create engine with appropriate pool configuration
            connection_url = URL.create(
                "postgresql",
                username=settings.POSTGRES_USER,
                password=settings.POSTGRES_PASSWORD,
                host=settings.POSTGRES_HOST,
                port=settings.POSTGRES_PORT,
                database=settings.POSTGRES_DB,
            )

            self.engine = create_engine(
                connection_url,
                pool_pre_ping=True,
                poolclass=QueuePool,
                pool_size=pool_size,
                max_overflow=max_overflow,
                pool_timeout=60,  # Connection timeout (seconds) for high concurrency
                pool_recycle=1800,  # Recycle connections after 30 minutes
            )

            # Create tables with startup recovery retry
            import time
            for attempt in range(10):
                try:
                    SQLModel.metadata.create_all(self.engine)
                    break
                except Exception as ex:
                    if attempt < 9 and ("recovery" in str(ex).lower() or "connection" in str(ex).lower()):
                        time.sleep(1)
                    else:
                        raise

            # Add user ownership to existing order tables without disturbing existing records.
            if self.engine.dialect.name == "postgresql":
                with self.engine.begin() as connection:
                    connection.execute(text("ALTER TABLE order_records ADD COLUMN IF NOT EXISTS user_id INTEGER"))
                    connection.execute(text("CREATE INDEX IF NOT EXISTS ix_order_records_user_id ON order_records (user_id)"))

            # Ensure initial knowledge base documents exist
            self._seed_initial_knowledge_base()

            logger.info(
                "database_initialized",
                environment=settings.ENVIRONMENT.value,
                pool_size=pool_size,
                max_overflow=max_overflow,
            )
        except SQLAlchemyError as e:
            logger.error("database_initialization_error", error=str(e), environment=settings.ENVIRONMENT.value)
            # In production, don't raise - allow app to start even with DB issues
            if settings.ENVIRONMENT != Environment.PRODUCTION:
                raise

    def _seed_initial_knowledge_base(self):
        """Seed default enterprise knowledge documents if table is empty."""
        try:
            with Session(self.engine) as session:
                existing = session.exec(select(KnowledgeDocument)).first()
                if not existing:
                    docs = [
                        KnowledgeDocument(
                            doc_id="DOC-REFUND-001",
                            title="Standard Refund & Return Policy",
                            category="Policy",
                            content="Orders can be returned or refunded within 30 days of delivery. Perishable and food items must be reported within 2 hours of delivery. For damaged or missing goods, immediate credit or replacement is provided without restocking fees. Refunds exceeding 5,000 INR require secondary supervisor authorization.",
                            source="Enterprise Policy Document 2026.1",
                        ),
                        KnowledgeDocument(
                            doc_id="DOC-SLA-002",
                            title="Delivery Timelines & Express Shipping SLAs",
                            category="Policy",
                            content="Hyperlocal food and grocery deliveries have a strict 30-45 minute SLA. E-commerce electronics ship within 24 hours with 2-day expedited transit. If a courier experiences weather or mechanical delay exceeding 15 minutes, automated customer notifications and courtesy discount vouchers are dispatched.",
                            source="Logistics & Fleet SLA Operations",
                        ),
                        KnowledgeDocument(
                            doc_id="DOC-TECH-003",
                            title="Smart Hardware & IoT Diagnostic Guide",
                            category="Technical Support",
                            content="For hardware diagnostics, perform power cycling: disconnect power adapter for 30 seconds, hold reset button for 10 seconds, and reconnect. For Bluetooth pairing issues, clear existing bond cache and re-initiate discovery mode.",
                            source="Hardware Engineering Diagnostic SOP",
                        ),
                        KnowledgeDocument(
                            doc_id="DOC-ESCALATION-004",
                            title="Human Escalation & VIP Protocol",
                            category="Escalation",
                            content="Critical severity customer escalations (repeated billing failures, harassment, severe food safety incidents) must be immediately routed to a Senior Support Specialist with full conversation history and priority status 'Critical'.",
                            source="Executive Escalation Handbook",
                        ),
                    ]
                    session.add_all(docs)
                    session.commit()
                    logger.info("seeded_initial_knowledge_base_documents", count=len(docs))
        except Exception as e:
            logger.warning("initial_knowledge_base_seed_skipped", error=str(e))

    async def create_user(self, email: str, password: str) -> User:
        """Create a new user.

        Args:
            email: User's email address
            password: Hashed password

        Returns:
            User: The created user
        """
        def _sync_create():
            with Session(self.engine) as session:
                user = User(email=email, hashed_password=password)
                session.add(user)
                session.commit()
                session.refresh(user)
                return user

        user = await asyncio.to_thread(_sync_create)
        logger.info("user_created", email=email)
        return user

    async def get_user(self, user_id: int) -> Optional[User]:
        """Get a user by ID.

        Args:
            user_id: The ID of the user to retrieve

        Returns:
            Optional[User]: The user if found, None otherwise
        """
        def _sync_get():
            with Session(self.engine) as session:
                return session.get(User, user_id)

        return await asyncio.to_thread(_sync_get)

    async def get_user_by_email(self, email: str) -> Optional[User]:
        """Get a user by email.

        Args:
            email: The email of the user to retrieve

        Returns:
            Optional[User]: The user if found, None otherwise
        """
        def _sync_get_by_email():
            with Session(self.engine) as session:
                statement = select(User).where(User.email == email)
                return session.exec(statement).first()

        return await asyncio.to_thread(_sync_get_by_email)

    async def delete_user_by_email(self, email: str) -> bool:
        """Delete a user by email.

        Args:
            email: The email of the user to delete

        Returns:
            bool: True if deletion was successful, False if user not found
        """
        def _sync_delete():
            with Session(self.engine) as session:
                user = session.exec(select(User).where(User.email == email)).first()
                if not user:
                    return False
                session.delete(user)
                session.commit()
                return True

        success = await asyncio.to_thread(_sync_delete)
        if success:
            logger.info("user_deleted", email=email)
        return success

    async def create_session(self, session_id: str, user_id: int, name: str = "") -> ChatSession:
        """Create a new chat session.

        Args:
            session_id: The ID for the new session
            user_id: The ID of the user who owns the session
            name: Optional name for the session (defaults to empty string)

        Returns:
            ChatSession: The created session
        """
        def _sync_create_session():
            with Session(self.engine) as session:
                chat_session = ChatSession(id=session_id, user_id=user_id, name=name)
                session.add(chat_session)
                session.commit()
                session.refresh(chat_session)
                return chat_session

        chat_session = await asyncio.to_thread(_sync_create_session)
        logger.info("session_created", session_id=session_id, user_id=user_id, name=name)
        return chat_session

    async def delete_session(self, session_id: str) -> bool:
        """Delete a session by ID.

        Args:
            session_id: The ID of the session to delete

        Returns:
            bool: True if deletion was successful, False if session not found
        """
        def _sync_delete_session():
            with Session(self.engine) as session:
                chat_session = session.get(ChatSession, session_id)
                if not chat_session:
                    return False
                session.delete(chat_session)
                session.commit()
                return True

        success = await asyncio.to_thread(_sync_delete_session)
        if success:
            logger.info("session_deleted", session_id=session_id)
        return success

    async def get_session(self, session_id: str) -> Optional[ChatSession]:
        """Get a session by ID.

        Args:
            session_id: The ID of the session to retrieve

        Returns:
            Optional[ChatSession]: The session if found, None otherwise
        """
        def _sync_get_session():
            with Session(self.engine) as session:
                return session.get(ChatSession, session_id)

        return await asyncio.to_thread(_sync_get_session)

    async def get_user_sessions(self, user_id: int) -> List[ChatSession]:
        """Get all sessions for a user.

        Args:
            user_id: The ID of the user

        Returns:
            List[ChatSession]: List of user's sessions
        """
        def _sync_get_user_sessions():
            with Session(self.engine) as session:
                statement = select(ChatSession).where(ChatSession.user_id == user_id).order_by(ChatSession.created_at)
                return list(session.exec(statement).all())

        return await asyncio.to_thread(_sync_get_user_sessions)

    async def update_session_name(self, session_id: str, name: str) -> ChatSession:
        """Update a session's name.

        Args:
            session_id: The ID of the session to update
            name: The new name for the session

        Returns:
            ChatSession: The updated session

        Raises:
            HTTPException: If session is not found
        """
        def _sync_update_name():
            with Session(self.engine) as session:
                chat_session = session.get(ChatSession, session_id)
                if not chat_session:
                    return None
                chat_session.name = name
                session.add(chat_session)
                session.commit()
                session.refresh(chat_session)
                return chat_session

        chat_session = await asyncio.to_thread(_sync_update_name)
        if not chat_session:
            raise HTTPException(status_code=404, detail="Session not found")
        logger.info("session_name_updated", session_id=session_id, name=name)
        return chat_session

    def get_session_maker(self):
        """Get a session maker for creating database sessions.

        Returns:
            Session: A SQLModel session maker
        """
        return Session(self.engine)

    async def health_check(self) -> bool:
        """Check database connection health.

        Returns:
            bool: True if database is healthy, False otherwise
        """
        def _sync_health():
            try:
                with Session(self.engine) as session:
                    session.exec(select(1)).first()
                    return True
            except Exception as e:
                logger.error("database_health_check_failed", error=str(e))
                return False

        return await asyncio.to_thread(_sync_health)


# Create a singleton instance
db_manager = DatabaseService()
