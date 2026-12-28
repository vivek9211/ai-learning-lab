import re
from typing import Any, Dict, List

MOCK_DOCS: List[Dict[str, str]] = [
    {
        "id": "doc_1",
        "title": "Password Reset",
        "content": "Users can reset passwords from Settings > Security > Reset Password. A verification link is sent to the registered email address.",
        "category": "account",
    },
    {
        "id": "doc_2",
        "title": "SSO Setup",
        "content": "SSO can be configured from Admin Console > Authentication > Single Sign-On using SAML 2.0 or OIDC.",
        "category": "authentication",
    },
    {
        "id": "doc_3",
        "title": "Multi-Factor Authentication (MFA)",
        "content": "Enable MFA or 2FA from Settings > Security > Two-Factor Authentication using an authenticator app or hardware security key.",
        "category": "authentication",
    },
    {
        "id": "doc_4",
        "title": "Billing and Invoices",
        "content": "Download monthly invoices and update payment methods in Billing > Invoices & Payment History. Only Workspace Admins can modify billing details.",
        "category": "billing",
    },
    {
        "id": "doc_5",
        "title": "API Rate Limits",
        "content": "Standard plans allow 100 API requests per minute per token. Enterprise plans support up to 1,000 requests per minute with burst protection.",
        "category": "api",
    },
    {
        "id": "doc_6",
        "title": "Account Lockout Recovery",
        "content": "Accounts are temporarily locked for 15 minutes after 5 failed login attempts. Admins can unlock accounts immediately in Admin Console > Users.",
        "category": "account",
    },
    {
        "id": "doc_7",
        "title": "Data Export and Backups",
        "content": "Workspace Admins can export organization data in JSON or CSV format from Admin Console > Data Management > Export.",
        "category": "data",
    },
]

_STOPWORDS = {
    "a", "an", "the", "is", "are", "was", "were", "be", "been", "being",
    "do", "does", "did", "can", "could", "should", "would", "will", "may",
    "i", "my", "me", "we", "our", "you", "your", "it", "its", "they", "them",
    "to", "of", "in", "on", "for", "with", "at", "by", "from", "about", "as",
    "how", "what", "where", "when", "why", "who", "which", "please", "help",
    "need", "want", "get", "make", "use", "and", "or", "but", "if", "not",
}


def _normalize_token(token: str) -> str:
    """Light normalization so simple plurals/suffixes match reliably."""
    token = token.lower().strip()
    if len(token) > 4 and token.endswith("ies"):
        return token[:-3] + "y"
    if len(token) > 4 and token.endswith("ing"):
        return token[:-3]
    if len(token) > 3 and token.endswith("s") and not token.endswith("ss"):
        return token[:-1]
    return token


def _tokenize(text: str) -> List[str]:
    raw_tokens = re.findall(r"[a-zA-Z0-9]+", text.lower())
    return [_normalize_token(t) for t in raw_tokens if t not in _STOPWORDS and len(t) > 1]


def search_kb(query: str, top_k: int = 3, docs: List[Dict[str, str]] = None) -> Dict[str, Any]:
    """
    Search the mock knowledge base for documents relevant to `query`.

    Returns a structured dictionary:
        {
            "status": "ok" | "no_results" | "error",
            "query": str,
            "count": int,
            "results": [{"id", "title", "content", "score", ...}],
            "error": str | None,
        }
    """
    if not isinstance(query, str):
        return {
            "status": "error",
            "query": str(query),
            "count": 0,
            "results": [],
            "error": "Query must be a non-empty string.",
        }

    cleaned_query = query.strip()
    if not cleaned_query:
        return {
            "status": "error",
            "query": cleaned_query,
            "count": 0,
            "results": [],
            "error": "Query cannot be empty.",
        }

    if not isinstance(top_k, int) or top_k <= 0:
        return {
            "status": "error",
            "query": cleaned_query,
            "count": 0,
            "results": [],
            "error": "top_k must be a positive integer.",
        }

    corpus = docs if docs is not None else MOCK_DOCS
    query_tokens = _tokenize(cleaned_query)
    if not query_tokens:
        return {
            "status": "no_results",
            "query": cleaned_query,
            "count": 0,
            "results": [],
            "error": None,
        }

    query_token_set = set(query_tokens)
    lowered_query = cleaned_query.lower()
    scored_results: List[Dict[str, Any]] = []

    for doc in corpus:
        title = doc.get("title", "")
        content = doc.get("content", "")
        category = doc.get("category", "")

        title_tokens = set(_tokenize(title))
        content_tokens = set(_tokenize(content))
        category_tokens = set(_tokenize(category))

        title_matches = query_token_set & title_tokens
        content_matches = query_token_set & content_tokens
        category_matches = query_token_set & category_tokens

        if not (title_matches or content_matches or category_matches):
            continue

        # Weighted relevance score normalized to [0.0, 1.0]
        raw_score = (
            len(title_matches) * 2.0
            + len(content_matches) * 1.0
            + len(category_matches) * 0.5
        )
        if title.lower() in lowered_query:
            raw_score += 1.5

        max_possible = len(query_token_set) * 3.0
        score = round(min(1.0, raw_score / max(max_possible, 1.0)), 4)

        scored_results.append(
            {
                "id": doc["id"],
                "title": title,
                "content": content,
                "score": score,
            }
        )

    scored_results.sort(key=lambda item: item["score"], reverse=True)
    top_results = scored_results[:top_k]

    return {
        "status": "ok" if top_results else "no_results",
        "query": cleaned_query,
        "count": len(top_results),
        "results": top_results,
        "error": None,
    }

