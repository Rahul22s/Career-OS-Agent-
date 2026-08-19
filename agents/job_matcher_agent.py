"""
CareerOS – Job Matcher Agent

Computes a composite match score between the user profile and job listings
using four weighted signals:

    • Semantic similarity (40 %) — cosine similarity between profile and job
      embeddings (via sentence-transformers + FAISS).
    • Skill overlap (30 %) — Jaccard-like overlap of user skills vs. required
      job skills.
    • Experience match (15 %) — how well the user's years of experience fit
      the job requirement.
    • Keyword overlap (15 %) — TF-based overlap of important keywords between
      the profile text and job description.
"""

from __future__ import annotations

import logging
import re
import time
from typing import Any, Dict, List, Optional, Set, Tuple

import numpy as np

import config
from database import db
from services.embedding_service import EmbeddingService
from services.ollama_service import OllamaService

logger = logging.getLogger(__name__)

# Common English stop-words (small set to keep things lightweight)
_STOP_WORDS: Set[str] = {
    "a", "an", "the", "and", "or", "but", "in", "on", "at", "to", "for",
    "of", "with", "by", "is", "are", "was", "were", "be", "been", "being",
    "have", "has", "had", "do", "does", "did", "will", "would", "could",
    "should", "may", "might", "shall", "can", "need", "dare", "ought",
    "not", "no", "nor", "so", "if", "then", "than", "too", "very",
    "just", "about", "above", "after", "again", "all", "also", "am",
    "any", "as", "back", "because", "before", "between", "both", "each",
    "from", "get", "got", "he", "her", "here", "him", "his", "how",
    "i", "into", "it", "its", "let", "me", "more", "most", "my",
    "new", "now", "of", "off", "old", "only", "other", "our", "out",
    "own", "said", "same", "she", "some", "still", "such", "take",
    "that", "them", "these", "they", "this", "those", "through",
    "under", "up", "us", "use", "used", "using", "we", "what",
    "when", "where", "which", "while", "who", "why", "you", "your",
}


class JobMatcherAgent:
    """Agent responsible for matching the user profile against job descriptions."""

    AGENT_NAME = "JobMatcherAgent"

    def __init__(
        self,
        ollama: Optional[OllamaService] = None,
        embedder: Optional[EmbeddingService] = None,
    ) -> None:
        self.ollama = ollama or OllamaService()
        self.embedder = embedder or EmbeddingService()
        self.weights = config.MATCH_WEIGHTS

    # ------------------------------------------------------------------
    # Core matching
    # ------------------------------------------------------------------

    def compute_match(
        self, profile: Dict[str, Any], job: Dict[str, Any]
    ) -> Dict[str, Any]:
        """Compute a weighted composite match score.

        Args:
            profile: User profile dict (from DB).
            job: Job listing dict (from DB).

        Returns:
            Dict with ``score`` (0-100), ``details`` (per-signal breakdown),
            and ``missing_skills``.
        """
        start = time.time()

        # --- 1. Semantic similarity (40 %) ---
        sem_score = self._semantic_similarity(profile, job)

        # --- 2. Skill overlap (30 %) ---
        user_skills = self._normalise_skills(profile.get("skills", []))
        job_skills = self._normalise_skills(job.get("required_skills", []))
        skill_score = self._skill_overlap(user_skills, job_skills)

        # --- 3. Experience match (15 %) ---
        exp_score = self._experience_match(
            profile.get("years_of_experience", 0),
            job.get("experience_required", ""),
        )

        # --- 4. Keyword overlap (15 %) ---
        profile_text = self._profile_to_text(profile)
        job_text = job.get("description", "")
        kw_score = self._keyword_overlap(profile_text, job_text)

        # --- Composite ---
        composite = (
            self.weights["semantic_similarity"] * sem_score
            + self.weights["skill_overlap"] * skill_score
            + self.weights["experience_match"] * exp_score
            + self.weights["keyword_overlap"] * kw_score
        )
        composite = round(min(max(composite, 0), 100), 2)

        missing = self.identify_missing_skills(user_skills, job_skills)

        details = {
            "semantic_similarity": round(sem_score, 2),
            "skill_overlap": round(skill_score, 2),
            "experience_match": round(exp_score, 2),
            "keyword_overlap": round(kw_score, 2),
            "composite_score": composite,
            "missing_skills": missing,
        }

        duration = int((time.time() - start) * 1000)
        db.log_agent_action(
            self.AGENT_NAME, "compute_match",
            input_data={"job_id": job.get("id")},
            output_data=details,
            duration_ms=duration,
        )
        return {"score": composite, "details": details, "missing_skills": missing}

    def rank_jobs(
        self, profile: Dict[str, Any], jobs: List[Dict[str, Any]]
    ) -> List[Dict[str, Any]]:
        """Rank a list of jobs by match score (descending).

        Side-effect: updates each job's ``match_score`` and ``match_details``
        in the database.

        Args:
            profile: User profile dict.
            jobs: List of job dicts.

        Returns:
            The same list sorted by composite score (highest first), with
            ``match_result`` attached to each dict.
        """
        for job in jobs:
            result = self.compute_match(profile, job)
            job["match_result"] = result
            # Persist back
            db.update_job(job["id"], {
                "match_score": result["score"],
                "match_details": result["details"],
            })
        jobs.sort(key=lambda j: j["match_result"]["score"], reverse=True)
        return jobs

    def compute_ats_score(self, resume_text: str, job_description: str) -> float:
        """Estimate an ATS (Applicant Tracking System) compatibility score.

        Uses keyword overlap between resume text and job description as a proxy.

        Args:
            resume_text: The resume text (original or optimized).
            job_description: The job posting description.

        Returns:
            A score between 0 and 100.
        """
        resume_kw = self._extract_keywords(resume_text)
        jd_kw = self._extract_keywords(job_description)
        if not jd_kw:
            return 0.0
        overlap = resume_kw & jd_kw
        score = (len(overlap) / len(jd_kw)) * 100
        return round(min(score, 100), 2)

    def identify_missing_skills(
        self, user_skills: Set[str], job_skills: Set[str]
    ) -> List[str]:
        """Return skills required by the job but missing from the user's profile.

        Args:
            user_skills: Normalised set of user skills.
            job_skills: Normalised set of job-required skills.

        Returns:
            Sorted list of missing skill strings.
        """
        missing = job_skills - user_skills
        return sorted(missing)

    # ------------------------------------------------------------------
    # Private helpers
    # ------------------------------------------------------------------

    def _semantic_similarity(
        self, profile: Dict[str, Any], job: Dict[str, Any]
    ) -> float:
        """Compute cosine similarity between profile and job embeddings."""
        profile_text = self._profile_to_text(profile)
        job_text = (
            f"{job.get('title', '')} at {job.get('company', '')}. "
            f"{job.get('description', '')}"
        )
        try:
            p_vec = self.embedder.embed_text(profile_text)
            j_vec = self.embedder.embed_text(job_text)
            sim = self.embedder.cosine_similarity(p_vec, j_vec)
            # Scale from [-1, 1] to [0, 100]
            return max(0.0, sim * 100)
        except Exception as exc:
            logger.warning("Embedding similarity failed: %s", exc)
            return 50.0  # neutral fallback

    def _skill_overlap(self, user: Set[str], job: Set[str]) -> float:
        """Jaccard-inspired skill overlap → score 0-100."""
        if not job:
            return 75.0  # no job skills specified → generous default
        matched = user & job
        # Weighted more toward recall (how many job skills the user has)
        recall = len(matched) / len(job) if job else 0
        precision = len(matched) / len(user) if user else 0
        f1 = (2 * precision * recall / (precision + recall)) if (precision + recall) else 0
        return f1 * 100

    @staticmethod
    def _experience_match(user_years: float, job_req: str) -> float:
        """Score how well user experience fits the job requirement (0-100)."""
        if not job_req:
            return 75.0  # not specified → generous

        # Try to extract numbers from requirement string
        numbers = re.findall(r"(\d+\.?\d*)", str(job_req))
        if not numbers:
            return 75.0

        nums = [float(n) for n in numbers]
        req_min = min(nums)
        req_max = max(nums) if len(nums) > 1 else req_min + 2

        if req_min <= user_years <= req_max:
            return 100.0
        elif user_years > req_max:
            # Over-qualified penalty (mild)
            diff = user_years - req_max
            return max(60.0, 100 - diff * 5)
        else:
            # Under-qualified
            diff = req_min - user_years
            return max(20.0, 100 - diff * 15)

    def _keyword_overlap(self, text_a: str, text_b: str) -> float:
        """Keyword overlap between two text blobs (0-100)."""
        kw_a = self._extract_keywords(text_a)
        kw_b = self._extract_keywords(text_b)
        if not kw_b:
            return 50.0
        overlap = kw_a & kw_b
        return min((len(overlap) / len(kw_b)) * 100, 100)

    @staticmethod
    def _extract_keywords(text: str) -> Set[str]:
        """Extract a set of meaningful lowercase keywords from text."""
        tokens = re.findall(r"[a-zA-Z][a-zA-Z0-9#+.-]{1,}", text.lower())
        return {t for t in tokens if t not in _STOP_WORDS and len(t) > 1}

    @staticmethod
    def _normalise_skills(skills) -> Set[str]:
        """Normalise a list (or comma-string) of skills into a lowercase set."""
        if isinstance(skills, str):
            skills = [s.strip() for s in skills.split(",")]
        return {s.lower().strip() for s in skills if s.strip()}

    @staticmethod
    def _profile_to_text(profile: Dict[str, Any]) -> str:
        """Flatten profile into a single searchable text blob."""
        parts = [
            profile.get("summary", ""),
            "Skills: " + ", ".join(profile.get("skills", [])),
            f"Experience: {profile.get('years_of_experience', 0)} years",
            "Location: " + (profile.get("location") or ""),
        ]
        if profile.get("target_roles"):
            parts.append("Target roles: " + ", ".join(profile["target_roles"]))
        return " | ".join(p for p in parts if p)
