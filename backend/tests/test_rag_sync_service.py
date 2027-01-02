import unittest
from unittest.mock import MagicMock, patch

from app.services.rag_sync_service import reconcile_rag_documents


class RagSyncServiceTests(unittest.TestCase):
    @patch("app.services.rag_sync_service.get_document_collection")
    @patch("app.services.rag_sync_service.documents_collection")
    def test_deletes_only_chunks_with_missing_mongo_parent(
        self, documents_collection, get_document_collection
    ):
        documents_collection.distinct.return_value = ["mongo-id-1", "mongo-id-2"]
        collection = MagicMock()
        collection.get.return_value = {
            "ids": ["keep-1", "orphan-1", "unknown-owner"],
            "metadatas": [
                {"document_id": "mongo-id-1"},
                {"document_id": "deleted-mongo-id"},
                {},
            ],
        }
        get_document_collection.return_value = collection

        result = reconcile_rag_documents(batch_size=10)

        collection.delete.assert_called_once_with(ids=["orphan-1"])
        self.assertEqual(result["mongo_documents"], 2)
        self.assertEqual(result["scanned_chunks"], 3)
        self.assertEqual(result["orphaned_chunks_found"], 1)
        self.assertEqual(result["orphaned_chunks_deleted"], 1)

    @patch("app.services.rag_sync_service.get_document_collection")
    @patch("app.services.rag_sync_service.documents_collection")
    def test_empty_mongodb_removes_chunks_with_known_document_ids(
        self, documents_collection, get_document_collection
    ):
        documents_collection.distinct.return_value = []
        collection = MagicMock()
        collection.get.return_value = {
            "ids": ["orphan-1"],
            "metadatas": [{"document_id": "deleted-document"}],
        }
        get_document_collection.return_value = collection

        result = reconcile_rag_documents(batch_size=10)

        collection.delete.assert_called_once_with(ids=["orphan-1"])
        self.assertEqual(result["orphaned_chunks_deleted"], 1)

    def test_rejects_invalid_batch_size(self):
        with self.assertRaises(ValueError):
            reconcile_rag_documents(batch_size=0)


if __name__ == "__main__":
    unittest.main()
