"""
Phase 8 tests: Settings, Quotas, Usage Meters, BYOK encryption, Data Export & Deletion
"""
from __future__ import annotations

import json
import os
import sys

import pytest

# Ensure project root is on PYTHONPATH
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", ".."))

os.environ.setdefault("DEMO_MODE", "true")
os.environ.setdefault("FERNET_KEY", "IxJc9WMVcClN5OtEX0IB-EPM-8hBRwOO6pWbauWlqew=")
os.environ.setdefault("APP_SECRET_KEY", "deadbeef" * 8)


class TestQuotas:
    def test_quota_manager_initial_usage(self):
        from agentdesk.core.quotas import QuotaManager

        qm = QuotaManager(user_id="test-user-p8-init")
        usage = qm.get_usage()
        assert usage.user_id == "test-user-p8-init"
        assert usage.storage_bytes == 0
        assert usage.llm_calls_month == 0
        assert usage.pages_ingested_month == 0
        assert usage.storage_pct == 0.0
        assert usage.llm_pct == 0.0

    def test_quota_manager_records_llm_calls(self):
        from agentdesk.core.quotas import QuotaManager

        qm = QuotaManager(user_id="test-user-p8-llm")
        qm.record_llm_call(5)
        usage = qm.get_usage()
        assert usage.llm_calls_month == 5
        assert usage.llm_pct == (5 / usage.llm_calls_limit) * 100

    def test_quota_manager_records_pages(self):
        from agentdesk.core.quotas import QuotaManager

        qm = QuotaManager(user_id="test-user-p8-pages")
        qm.record_pages(50)
        usage = qm.get_usage()
        assert usage.pages_ingested_month == 50
        assert usage.pages_pct == (50 / usage.pages_limit) * 100

    def test_quota_manager_records_storage(self):
        from agentdesk.core.quotas import QuotaManager

        qm = QuotaManager(user_id="test-user-p8-storage")
        delta = 10 * 1024 * 1024  # 10 MB
        qm.record_storage(delta)
        usage = qm.get_usage()
        assert usage.storage_bytes == delta
        assert usage.storage_pct > 0.0

    def test_quota_exceeded_error_llm(self):
        from agentdesk.core.quotas import QuotaExceededError, QuotaManager

        qm = QuotaManager(user_id="test-user-p8-over-llm")
        with pytest.raises(QuotaExceededError):
            qm.record_llm_call(1000)  # limit is 500

    def test_quota_exceeded_error_storage(self):
        from agentdesk.core.quotas import QuotaExceededError, QuotaManager

        qm = QuotaManager(user_id="test-user-p8-over-storage")
        with pytest.raises(QuotaExceededError):
            qm.record_storage(600 * 1024 * 1024)  # limit is 500 MB

    def test_quota_reset_all(self):
        from agentdesk.core.quotas import QuotaManager

        qm = QuotaManager(user_id="test-user-p8-reset")
        qm.record_llm_call(10)
        qm.record_pages(20)
        qm.record_storage(5 * 1024 * 1024)

        qm.reset_all()
        usage_after = qm.get_usage()
        assert usage_after.llm_calls_month == 0
        assert usage_after.pages_ingested_month == 0
        assert usage_after.storage_bytes == 0


class TestDataDeletionAndExport:
    def test_delete_all_for_user_library(self):
        from agentdesk.data.library_repo import LibraryRepository

        repo = LibraryRepository()
        user_id = "test-user-del-lib"
        repo.create_library_item(
            user_id=user_id,
            title="Temp Note",
            source_type="document",
        )
        assert len(repo.get_user_items(user_id)) == 1

        repo.delete_all_for_user(user_id)
        assert len(repo.get_user_items(user_id)) == 0

    def test_delete_all_for_user_deadlines(self):
        from agentdesk.calendar_sync.extractor import DeadlineItem
        from agentdesk.data.deadlines_repo import DeadlinesRepository

        repo = DeadlinesRepository()
        user_id = "test-user-del-dl"
        item = DeadlineItem(
            title="Temp Exam",
            due_datetime="2026-12-01T10:00:00",
            source_mail_id="mail-del-1",
            source_snippet="Exam on December 1st",
        )
        repo.save_deadline(user_id, item)
        assert len(repo.get_user_deadlines(user_id)) == 1

        repo.delete_all_for_user(user_id)
        assert len(repo.get_user_deadlines(user_id)) == 0

    def test_delete_all_for_user_accounts(self):
        from agentdesk.data.accounts_repo import AccountsRepository

        repo = AccountsRepository()
        user_id = "test-user-del-acc"
        repo.save_account(
            user_id=user_id,
            provider="gmail",
            email="temp@example.com",
            refresh_token="test-refresh-tok",
        )
        assert len(repo.get_user_accounts(user_id)) == 1

        repo.delete_all_for_user(user_id)
        assert len(repo.get_user_accounts(user_id)) == 0

    def test_byok_token_encryption_roundtrip(self):
        from agentdesk.core.security import decrypt, encrypt

        secret_token = "hf_CustomSecretToken123456789"
        encrypted = encrypt(secret_token)
        assert encrypted != secret_token
        decrypted = decrypt(encrypted)
        assert decrypted == secret_token

    def test_export_payload_structure(self):
        from agentdesk.data.library_repo import LibraryRepository
        from agentdesk.data.deadlines_repo import DeadlinesRepository

        user_id = "test-user-export"
        lib_repo = LibraryRepository()
        dl_repo = DeadlinesRepository()

        lib_repo.create_library_item(user_id=user_id, title="Doc 1", source_type="document")

        library_items = lib_repo.get_user_items(user_id=user_id)
        deadlines = dl_repo.get_user_deadlines(user_id=user_id)

        export_payload = {
            "user_id": user_id,
            "library": [{"title": i.get("title"), "source_type": i.get("source_type")} for i in library_items],
            "deadlines": [{"title": d.get("title")} for d in deadlines],
        }

        serialized = json.dumps(export_payload)
        parsed = json.loads(serialized)
        assert parsed["user_id"] == user_id
        assert len(parsed["library"]) == 1
        assert parsed["library"][0]["title"] == "Doc 1"
