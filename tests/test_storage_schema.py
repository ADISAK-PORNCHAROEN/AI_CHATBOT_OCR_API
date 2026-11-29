import importlib.util
import os
import sys
import types
import unittest
from pathlib import Path
from unittest.mock import patch


PROJECT_ROOT = Path(__file__).resolve().parents[1]


class RecordingCursor:
    def __init__(self):
        self.statements = []
        self.rows = []
        self.closed = False

    def execute(self, statement, parameters=None):
        self.statements.append((statement, parameters))

    def fetchall(self):
        return self.rows

    def close(self):
        self.closed = True


class RecordingConnection:
    def __init__(self, cursor):
        self._cursor = cursor
        self.commits = 0
        self.closed = False

    def cursor(self):
        return self._cursor

    def commit(self):
        self.commits += 1

    def close(self):
        self.closed = True


def load_module_from_path(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class StorageSchemaTests(unittest.TestCase):
    def test_database_bootstrap_creates_chat_documents_without_installing_extension(self):
        cursor = RecordingCursor()
        connection = RecordingConnection(cursor)
        psycopg2 = types.ModuleType("psycopg2")
        psycopg2.connect = lambda **kwargs: connection
        dotenv = types.ModuleType("dotenv")
        dotenv.load_dotenv = lambda: None

        with patch.dict(
            os.environ,
            {
                "DB_HOST": "db.example.invalid",
                "DB_NAME": "test_db",
                "DB_USER": "test_user",
                "DB_PASSWORD": "test_password",
                "DB_PORT": "5432",
            },
        ), patch.dict(sys.modules, {"psycopg2": psycopg2, "dotenv": dotenv}):
            load_module_from_path("_db_storage_schema_test", PROJECT_ROOT / "db.py")

        statements = [" ".join(statement.split()).lower() for statement, _ in cursor.statements]
        self.assertIn("create schema if not exists chat", statements[0])
        self.assertIn("create table if not exists chat.documents", statements[1])
        self.assertIn("embedding public.vector(1024)", statements[1])
        self.assertFalse(any("create extension" in statement for statement in statements))
        self.assertEqual(connection.commits, 1)
        self.assertTrue(cursor.closed)
        self.assertTrue(connection.closed)

    def test_embedding_insert_and_both_retrieval_branches_use_qualified_schema(self):
        cursor = RecordingCursor()
        connection = RecordingConnection(cursor)
        fake_db = types.ModuleType("db")
        fake_db.getConnection = lambda: connection

        fake_sentence_transformers = types.ModuleType("sentence_transformers")
        fake_sentence_transformers.SentenceTransformer = lambda *args, **kwargs: types.SimpleNamespace(
            encode=lambda _value: types.SimpleNamespace(tolist=lambda: [0.1] * 1024)
        )
        fake_dotenv = types.ModuleType("dotenv")
        fake_dotenv.load_dotenv = lambda: None
        fake_gemini_chat = types.ModuleType("helpers.gemini_chat")
        fake_gemini_chat.generate_response = lambda prompt: "synthetic answer"
        fake_helpers = types.ModuleType("helpers")
        fake_helpers.__path__ = [str(PROJECT_ROOT / "helpers")]
        fake_helpers.gemini_chat = fake_gemini_chat

        with patch.dict(
            sys.modules,
            {
                "db": fake_db,
                "sentence_transformers": fake_sentence_transformers,
                "dotenv": fake_dotenv,
                "helpers": fake_helpers,
                "helpers.gemini_chat": fake_gemini_chat,
            },
        ):
            embedding = load_module_from_path(
                "_embedding_storage_schema_test", PROJECT_ROOT / "helpers" / "embedding.py"
            )

        embedding.add_documents("synthetic document")
        insert_sql = " ".join(cursor.statements[-1][0].split()).lower()
        self.assertIn("insert into chat.documents", insert_sql)
        self.assertEqual(len(cursor.statements[-1][1][1]), 1024)
        self.assertEqual(connection.commits, 1)

        cursor.rows = [("synthetic document", 0.02, 42), ("synthetic document", 999, 42)]
        results = embedding.query_documents("synthetic question", k=3)
        query_sql = " ".join(cursor.statements[-1][0].split()).lower()
        self.assertEqual(query_sql.count("from chat.documents"), 2)
        self.assertIn("operator(public.<=>)", query_sql)
        self.assertIn("%s::public.vector", query_sql)
        self.assertEqual(results, cursor.rows)


if __name__ == "__main__":
    unittest.main()
