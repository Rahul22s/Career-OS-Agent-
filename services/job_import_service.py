"""Normalize external job-discovery records before CareerOS stores them.

This is the boundary between provider-specific collectors (for example the
Job-Agent scraper) and CareerOS's canonical jobs table.  It intentionally
imports discoveries only: a separate, user-approved workflow must handle any
application submission.
"""

from __future__ import annotations

from typing import Any, Dict


class JobImportService:
    """Convert a discovery-provider record into the CareerOS job shape."""

    @staticmethod
    def normalize(record: Dict[str, Any], source: str) -> Dict[str, Any]:
        title = str(record.get("title") or "").strip()
        if not title:
            raise ValueError("Each imported job requires a title")

        platform = str(record.get("platform") or source).strip()
        details = record.get("details") if isinstance(record.get("details"), dict) else {}
        description = str(record.get("description") or details.get("description") or "").strip()
        if not description:
            query = str(record.get("query") or record.get("keyword") or "").strip()
            description = f"Discovered on {platform}" + (f" for {query}." if query else ".")

        return {
            "title": title,
            "company": str(record.get("company") or "Unknown").strip(),
            "location": str(record.get("location") or "Unspecified").strip(),
            "description": description,
            "url": str(record.get("url") or "").strip() or None,
            "salary_info": str(record.get("salary") or details.get("salary") or details.get("budget") or "").strip() or None,
            # Preserve the discovery platform without adding a new schema field.
            "job_type": platform,
            "status": "new",
        }
