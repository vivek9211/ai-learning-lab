import pytest

from tools.knowledge_base import MOCK_DOCS, search_kb
from tools.ticket_lookup import MOCK_TICKETS, lookup_ticket


class TestKnowledgeBaseTool:
    def test_search_kb_password_reset(self):
        result = search_kb("How do I reset my password?")
        assert result["status"] == "ok"
        assert result["error"] is None
        assert result["count"] >= 1
        assert result["results"][0]["id"] == "doc_1"
        assert "Settings" in result["results"][0]["content"]
        assert 0.0 < result["results"][0]["score"] <= 1.0

    def test_search_kb_sso_setup(self):
        result = search_kb("Configure SSO authentication")
        assert result["status"] == "ok"
        assert result["results"][0]["id"] == "doc_2"
        assert "Admin Console" in result["results"][0]["content"]

    def test_search_kb_top_k_limit(self):
        result = search_kb("security settings admin console", top_k=2)
        assert result["status"] == "ok"
        assert len(result["results"]) <= 2

    def test_search_kb_no_results(self):
        result = search_kb("quantum teleportation discount code")
        assert result["status"] == "no_results"
        assert result["count"] == 0
        assert result["results"] == []
        assert result["error"] is None

    @pytest.mark.parametrize("bad_query", ["", "   ", None, 12345])
    def test_search_kb_invalid_input_error_handling(self, bad_query):
        result = search_kb(bad_query)
        assert result["status"] == "error"
        assert result["count"] == 0
        assert result["results"] == []
        assert result["error"] is not None

    def test_search_kb_invalid_top_k(self):
        result = search_kb("password reset", top_k=0)
        assert result["status"] == "error"
        assert "top_k" in result["error"]

    def test_mock_docs_preserved(self):
        ids = {doc["id"] for doc in MOCK_DOCS}
        assert {"doc_1", "doc_2"}.issubset(ids)


class TestTicketLookupTool:
    @pytest.mark.parametrize("raw_id", ["123", 123, "#123", "ticket 123", "TKT-123"])
    def test_lookup_ticket_valid_formats(self, raw_id):
        result = lookup_ticket(raw_id)
        assert result["status"] == "ok"
        assert result["ticket_id"] == "123"
        assert result["error"] is None
        assert result["ticket"]["status"] == "open"
        assert result["ticket"]["priority"] == "high"
        assert "dashboard" in result["ticket"]["summary"].lower()

    def test_lookup_ticket_not_found(self):
        result = lookup_ticket("999")
        assert result["status"] == "not_found"
        assert result["ticket_id"] == "999"
        assert result["ticket"] is None
        assert "999" in result["error"]

    @pytest.mark.parametrize("bad_id", ["", "   ", None, True, -1])
    def test_lookup_ticket_invalid_input(self, bad_id):
        result = lookup_ticket(bad_id)
        assert result["status"] == "error"
        assert result["ticket"] is None
        assert result["error"] is not None

    def test_lookup_ticket_returns_copy(self):
        result = lookup_ticket("123")
        result["ticket"]["status"] = "mutated"
        assert MOCK_TICKETS["123"]["status"] == "open"
