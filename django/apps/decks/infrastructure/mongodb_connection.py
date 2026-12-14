"""
MongoDB connection manager

Manages the synchronous MongoDB connection using pymongo.
Implements the Singleton pattern so a single connection instance is shared
across the whole application.

Characteristics:
- Synchronous connection with pymongo
- Singleton pattern
- Tuned connection pool
- Automatic reconnection
- Health check
"""

import threading
from typing import Optional, Dict, Any
from pymongo import MongoClient
from pymongo.database import Database
from pymongo.errors import ConnectionFailure, ServerSelectionTimeoutError

from apps.decks.infrastructure.exceptions import (
    MongoConfigError,
    MongoNotConnectedError,
)
from apps.decks.infrastructure.mongodb_config import get_mongodb_config, MongoDBConfig
from apps.decks.infrastructure.schemas import IndexDefinitions


class MongoDBConnectionManager:
    """
    MongoDB connection manager using pymongo (synchronous).

    Implements the Singleton pattern so a single connection instance is
    shared across the whole application.
    """

    _instance: Optional["MongoDBConnectionManager"] = None
    _client: Optional[MongoClient] = None
    _database: Optional[Database] = None
    _config: Optional[MongoDBConfig] = None
    _connect_lock: threading.Lock = threading.Lock()

    def __new__(cls) -> "MongoDBConnectionManager":
        """
        Implements the Singleton pattern.
        """
        if cls._instance is None:
            cls._instance = super().__new__(cls)
        return cls._instance

    def __init__(self):
        """
        Initialize the connection manager.
        """
        if not hasattr(self, "_initialized"):
            self._initialized = True
            self._config = get_mongodb_config()

    def connect(self, config: Optional[MongoDBConfig] = None) -> None:
        """
        Connect to MongoDB.

        Args:
            config: Custom configuration (optional)

        Raises:
            ConnectionFailure: If the connection cannot be established
            ServerSelectionTimeoutError: On server selection timeout
        """
        if config:
            self._config = config

        if self._config is None:
            raise MongoConfigError("MongoDB configuration is required")

        try:
            if self._client is not None:
                self._client.close()

            # Create the MongoDB client with tuned settings
            connection_params = self._config.get_connection_params()
            self._client = MongoClient(
                host=connection_params.pop("host"),
                port=connection_params.pop("port"),
                **connection_params,
            )

            # Get the database handle
            self._database = self._client[self._config.database]

            # Test the connection
            self._test_connection()

            print(
                f"✅ MongoDB conectado: {self._config.host}:{self._config.port}/{self._config.database}"
            )

        except (ConnectionFailure, ServerSelectionTimeoutError) as e:
            print(f"❌ Failed to connect to MongoDB: {e}")
            raise

    def disconnect(self) -> None:
        """
        Close the MongoDB connection.
        """
        if self._client:
            self._client.close()
            self._client = None
            self._database = None
            print("🔌 MongoDB desconectado")

    def _test_connection(self) -> None:
        """
        Test the MongoDB connection.

        Raises:
            ConnectionFailure: If the connection fails
        """
        try:
            # Ping the server to test the connection
            self._client.admin.command("ping")
        except Exception as e:
            raise ConnectionFailure(f"Failed to ping MongoDB server: {e}")

    def health_check(self) -> Dict[str, Any]:
        """
        Check the MongoDB connection health.

        Returns:
            Dictionary with health information
        """
        if not self.is_connected():
            return {"status": "disconnected", "error": "Not connected to MongoDB"}

        try:
            # Ping no servidor
            ping_result = self._client.admin.command("ping")

            # Server information
            server_info = self._client.server_info()

            # Database statistics
            db_stats = self._database.command("dbStats")

            return {
                "status": "connected",
                "ping": ping_result,
                "server_version": server_info.get("version"),
                "database_name": self._config.database,
                "collections_count": db_stats.get("collections", 0),
                "data_size": db_stats.get("dataSize", 0),
                "storage_size": db_stats.get("storageSize", 0),
            }

        except Exception as e:
            return {"status": "error", "error": str(e)}

    def is_connected(self) -> bool:
        """
        Check whether the MongoDB connection is up.
        """
        return self._client is not None and self._database is not None

    @property
    def client(self) -> MongoClient:
        """
        Return the MongoDB client.

        Returns:
            Cliente MongoClient

        Raises:
            MongoNotConnectedError: If not connected
        """
        if not self.is_connected():
            raise MongoNotConnectedError("MongoDB not connected. Call connect() first.")
        return self._client

    @property
    def database(self) -> Database:
        """
        Return the MongoDB database.

        Returns:
            Banco Database

        Raises:
            MongoNotConnectedError: If not connected
        """
        if not self.is_connected():
            raise MongoNotConnectedError("MongoDB not connected. Call connect() first.")
        return self._database

    @property
    def config(self) -> MongoDBConfig:
        """
        Return the MongoDB configuration.

        Returns:
            MongoDB configuration
        """
        return self._config

    def get_collection(self, collection_name: str):
        """
        Return a MongoDB collection.

        Args:
            collection_name: Collection name

        Returns:
            Collection MongoDB
        """
        return self.database[collection_name]

    def create_indexes(self) -> None:
        """
        Create the system's indexes from the single source of truth in
        `IndexDefinitions` (schemas.py), so there are never two diverging
        index lists.
        """
        if not self.is_connected():
            raise MongoNotConnectedError("MongoDB not connected. Call connect() first.")

        for collection_name, index_defs in IndexDefinitions.get_all_indexes().items():
            collection = self.get_collection(collection_name)
            for index_def in index_defs:
                if isinstance(index_def, tuple) and isinstance(index_def[0], str):
                    field_name, direction = index_def
                    collection.create_index([(field_name, direction)])
                else:
                    keys, options = index_def
                    collection.create_index(keys, **options)

        print("✅ MongoDB indexes created successfully")

    def drop_collection(self, collection_name: str) -> None:
        """
        Drop a collection (development/tests only).

        Args:
            collection_name: Collection name
        """
        if not self.is_connected():
            raise MongoNotConnectedError("MongoDB not connected. Call connect() first.")

        self.database.drop_collection(collection_name)
        print(f"🗑️ Collection '{collection_name}' removida")

    def get_database_info(self) -> Dict[str, Any]:
        """
        Return information about the database.

        Returns:
            Dictionary with database information
        """
        if not self.is_connected():
            raise MongoNotConnectedError("MongoDB not connected. Call connect() first.")

        db_stats = self._database.command("dbStats")

        # Lista collections
        collections = self._database.list_collection_names()

        return {
            "database_name": self._config.database,
            "collections": collections,
            "collections_count": db_stats.get("collections", 0),
            "data_size_bytes": db_stats.get("dataSize", 0),
            "storage_size_bytes": db_stats.get("storageSize", 0),
            "indexes_count": db_stats.get("indexes", 0),
            "objects_count": db_stats.get("objects", 0),
        }


# Global manager instance
mongodb_manager = MongoDBConnectionManager()


def get_mongodb_manager() -> MongoDBConnectionManager:
    """
    Return the global MongoDB manager instance.

    Returns:
        Gerenciador MongoDB
    """
    return mongodb_manager


def ensure_mongodb_connection() -> MongoDBConnectionManager:
    """
    Ensure the MongoDB connection is established.

    Guarded by a plain `threading.Lock` so concurrent requests arriving
    before any connection exists do not trigger multiple simultaneous
    `connect()` calls — only the first one connects, the rest reuse the
    client it created.

    Returns:
        Gerenciador MongoDB conectado

    Raises:
        ConnectionFailure: If the connection cannot be established
    """
    manager = get_mongodb_manager()

    with manager._connect_lock:
        if not manager.is_connected():
            manager.connect()

    return manager
