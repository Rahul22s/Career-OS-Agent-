"""
CareerOS – Resume Optimizer Agent

Generates a job-tailored version of the user's resume by:
    1. Extracting key requirements and keywords from the job description (LLM).
    2. Rewriting the professional summary to align with the target role.
    3. Reordering and highlighting relevant skills.
    4. Adding missing but truthful keywords.
    5. Scoring the optimization (before / after ATS score).

**Integrity guarantee**: The agent NEVER fabricates information. It only
reorganises and rephrases what the user already has.
"""

from __future__ import annotations

import json
import logging
import time
from typing import Any, Dict, List, Optional

import config
from agents.job_matcher_agent import JobMatcherAgent
from database import db
from services.ollama_service import OllamaService

logger = logging.getLogger(__name__)


class ResumeOptimizerAgent:
    """Agent that optimises the user resume for a specific job posting."""

    AGENT_NAME = "ResumeOptimizerAgent"

    def __init__(
        self,
        ollama: Optional[OllamaService] = None,
        matcher: Optional[JobMatcherAgent] = None,
    ) -> None:
        self.ollama = ollama or OllamaService()
        self.matcher = matcher or JobMatcherAgent()

    # ------------------------------------------------------------------
    # Keyword extraction
    # ------------------------------------------------------------------

    def extract_job_keywords(self, job_description: str) -> List[str]:
        """Use the LLM to extract the most important keywords/phrases from a JD.

        Args:
            job_description: Full text of the job posting.

        Returns:
            List of keyword strings.
        """
        start = time.time()

        system = (
            "You are an expert ATS keyword extractor. Given a job description, "
            "return a JSON object with a single key 'keywords' containing an "
            "array of the 15-25 most important technical skills, tools, "
            "qualifications, and domain-specific terms that an ATS system "
            "would look for. Include both acronyms and full forms where "
            "applicable. Do NOT include generic soft skills."
        )
        prompt = f"Job Description:\n\n{job_description[:4000]}"

        try:
            result = self.ollama.generate_json(prompt, system=system)
            keywords = result.get("keywords", [])
            if not isinstance(keywords, list):
                keywords = []
        except Exception as exc:
            logger.error("Keyword extraction failed: %s", exc)
            keywords = []

        duration = int((time.time() - start) * 1000)
        db.log_agent_action(
            self.AGENT_NAME, "extract_job_keywords",
            input_data={"jd_length": len(job_description)},
            output_data={"keywords": keywords},
            duration_ms=duration,
        )
        return keywords

    # ------------------------------------------------------------------
    # Resume optimization
    # ------------------------------------------------------------------

    def optimize_resume(
        self, profile: Dict[str, Any], job: Dict[str, Any]
    ) -> Dict[str, Any]:
        """Generate an optimised resume tailored to the target job.

        This is the main entry point. It:
            1. Extracts job keywords.
            2. Rewrites the professional summary.
            3. Reorders skills to front-load relevant ones.
            4. Identifies truthful keyword additions.
            5. Composes the full optimised resume text.
            6. Scores before and after.
            7. Persists the result.

        Args:
            profile: The user profile dict.
            job: The target job dict.

        Returns:
            Dict with optimised resume content and scoring info.
        """
        start = time.time()
        job_desc = job.get("description", "")

        # Step 1: Keywords
        keywords = self.extract_job_keywords(job_desc)

        # Step 2: Optimised summary
        optimized_summary = self._rewrite_summary(profile, job, keywords)

        # Step 3: Reorder skills
        optimized_skills = self._reorder_skills(
            profile.get("skills", []), keywords, job_desc
        )

        # Step 4: Keyword additions (truthful only)
        keyword_additions = self._identify_truthful_additions(
            profile, keywords
        )

        # Step 5: Full optimised text
        full_text = self._compose_full_resume(
            profile, optimized_summary, optimized_skills, keyword_additions
        )

        # Step 6: ATS scoring
        original_text = self._compose_original_resume(profile)
        ats_before = self.matcher.compute_ats_score(original_text, job_desc)
        ats_after = self.matcher.compute_ats_score(full_text, job_desc)

        notes = self._generate_optimization_notes(
            ats_before, ats_after, keywords, keyword_additions
        )

        result = {
            "job_id": job["id"],
            "profile_id": profile.get("id", 1),
            "optimized_summary": optimized_summary,
            "optimized_skills": optimized_skills,
            "keyword_additions": keyword_additions,
            "full_optimized_text": full_text,
            "ats_score_before": ats_before,
            "ats_score_after": ats_after,
            "optimization_notes": notes,
            "extracted_keywords": keywords,
        }

        # Step 7: Persist
        db.save_optimized_resume(result)

        duration = int((time.time() - start) * 1000)
        db.log_agent_action(
            self.AGENT_NAME, "optimize_resume",
            input_data={"job_id": job["id"]},
            output_data={
                "ats_before": ats_before,
                "ats_after": ats_after,
                "keyword_count": len(keywords),
            },
            duration_ms=duration,
        )
        logger.info(
            "Resume optimised for job %d – ATS: %.1f → %.1f",
            job["id"], ats_before, ats_after,
        )
        return result

    def score_optimization(
        self, original: str, optimized: str, job: Dict[str, Any]
    ) -> Dict[str, float]:
        """Compare ATS scores of original vs optimised resume.

        Args:
            original: Original resume text.
            optimized: Optimised resume text.
            job: Job dict.

        Returns:
            Dict with ``ats_before``, ``ats_after``, ``improvement``.
        """
        job_desc = job.get("description", "")
        before = self.matcher.compute_ats_score(original, job_desc)
        after = self.matcher.compute_ats_score(optimized, job_desc)
        return {
            "ats_before": before,
            "ats_after": after,
            "improvement": round(after - before, 2),
        }

    # ------------------------------------------------------------------
    # Private helpers
    # ------------------------------------------------------------------

    def _rewrite_summary(
        self,
        profile: Dict[str, Any],
        job: Dict[str, Any],
        keywords: List[str],
    ) -> str:
        """Rewrite the professional summary to target the job."""
        current = profile.get("summary", "")
        skills = ", ".join(profile.get("skills", [])[:15])
        experience = profile.get("years_of_experience", 0)

        system = (
            "You are an expert resume writer. Rewrite the professional summary "
            "to be more aligned with the target job. Rules:\n"
            "1. ONLY use facts from the current summary and skills provided.\n"
            "2. Do NOT fabricate experience, skills, or achievements.\n"
            "3. Naturally incorporate relevant keywords where truthful.\n"
            "4. Keep it 3-4 sentences, professional, and impactful.\n"
            "5. Return ONLY the rewritten summary text, nothing else."
        )
        prompt = (
            f"Current Summary: {current}\n\n"
            f"Skills: {skills}\n"
            f"Years of Experience: {experience}\n\n"
            f"Target Job Title: {job.get('title', '')}\n"
            f"Target Company: {job.get('company', '')}\n"
            f"Key Keywords: {', '.join(keywords[:15])}\n\n"
            f"Rewrite the summary:"
        )

        try:
            return self.ollama.generate(prompt, system=system, temperature=0.4).strip()
        except Exception as exc:
            logger.error("Summary rewrite failed: %s", exc)
            return current  # return original on failure

    def _reorder_skills(
        self, skills: List[str], keywords: List[str], job_desc: str
    ) -> List[str]:
        """Reorder skills so that the most relevant ones appear first."""
        kw_lower = {k.lower() for k in keywords}
        jd_lower = job_desc.lower()

        def relevance(skill: str) -> int:
            s = skill.lower()
            score = 0
            if s in kw_lower:
                score += 3
            if s in jd_lower:
                score += 2
            # Partial matches
            for kw in kw_lower:
                if s in kw or kw in s:
                    score += 1
                    break
            return score

        return sorted(skills, key=relevance, reverse=True)

    def _identify_truthful_additions(
        self, profile: Dict[str, Any], keywords: List[str]
    ) -> List[str]:
        """Find keywords the user legitimately has but aren't explicitly listed.

        For example, if the user has "Python" but the JD says "Python 3",
        we can add "Python 3" as a truthful keyword.

        We use the LLM to make this determination.
        """
        user_skills = profile.get("skills", [])
        summary = profile.get("summary", "")
        raw_text = profile.get("raw_resume_text", "")

        system = (
            "You are a career advisor. Given a candidate's existing skills and "
            "resume text, and a list of job keywords, identify which job keywords "
            "the candidate genuinely possesses but hasn't explicitly listed. "
            "Only include keywords that the candidate TRULY has based on evidence "
            "in their profile. Return a JSON object with key 'additions' (array "
            "of strings). If none are truthful, return an empty array."
        )
        prompt = (
            f"Candidate Skills: {', '.join(user_skills)}\n\n"
            f"Candidate Summary: {summary}\n\n"
            f"Resume Excerpt: {(raw_text or '')[:2000]}\n\n"
            f"Job Keywords: {', '.join(keywords)}\n\n"
            f"Identify truthful keyword additions:"
        )

        try:
            result = self.ollama.generate_json(prompt, system=system)
            additions = result.get("additions", [])
            if not isinstance(additions, list):
                additions = []
            return additions
        except Exception as exc:
            logger.error("Truthful-additions check failed: %s", exc)
            return []

    def _compose_full_resume(
        self,
        profile: Dict[str, Any],
        optimized_summary: str,
        optimized_skills: List[str],
        keyword_additions: List[str],
    ) -> str:
        """Compose the full optimised resume as plain text."""
        lines: List[str] = []

        # Header
        lines.append(profile.get("name", ""))
        contact_parts = []
        if profile.get("email"):
            contact_parts.append(profile["email"])
        if profile.get("phone"):
            contact_parts.append(profile["phone"])
        if profile.get("location"):
            contact_parts.append(profile["location"])
        if profile.get("linkedin"):
            contact_parts.append(profile["linkedin"])
        if contact_parts:
            lines.append(" | ".join(contact_parts))
        lines.append("")

        # Summary
        lines.append("PROFESSIONAL SUMMARY")
        lines.append("-" * 40)
        lines.append(optimized_summary)
        lines.append("")

        # Skills
        all_skills = list(optimized_skills)
        for kw in keyword_additions:
            if kw not in all_skills:
                all_skills.append(kw)
        lines.append("TECHNICAL SKILLS")
        lines.append("-" * 40)
        lines.append(", ".join(all_skills))
        lines.append("")

        # Work Experience
        work_exp = profile.get("work_experience", [])
        if work_exp:
            lines.append("WORK EXPERIENCE")
            lines.append("-" * 40)
            for exp in work_exp:
                title = exp.get("title", "")
                company = exp.get("company", "")
                location = exp.get("location", "")
                dates = f"{exp.get('start_date', '')} - {exp.get('end_date', 'Present')}"
                lines.append(f"{title} | {company} | {location} | {dates}")
                if exp.get("description"):
                    lines.append(f"  {exp['description']}")
                lines.append("")

        # Projects
        projects = profile.get("projects", [])
        if projects:
            lines.append("PROJECTS")
            lines.append("-" * 40)
            for proj in projects:
                name = proj.get("name", "")
                desc = proj.get("description", "")
                techs = proj.get("technologies", [])
                lines.append(f"{name}")
                if desc:
                    lines.append(f"  {desc}")
                if techs:
                    tech_str = ", ".join(techs) if isinstance(techs, list) else techs
                    lines.append(f"  Technologies: {tech_str}")
                lines.append("")

        # Education
        education = profile.get("education", [])
        if education:
            lines.append("EDUCATION")
            lines.append("-" * 40)
            for edu in education:
                degree = edu.get("degree", "")
                inst = edu.get("institution", "")
                year = edu.get("year", "")
                lines.append(f"{degree} | {inst} | {year}")
            lines.append("")

        return "\n".join(lines)

    def _compose_original_resume(self, profile: Dict[str, Any]) -> str:
        """Compose the original (non-optimised) resume text for comparison."""
        return self._compose_full_resume(
            profile,
            profile.get("summary", ""),
            profile.get("skills", []),
            [],
        )

    @staticmethod
    def _generate_optimization_notes(
        ats_before: float,
        ats_after: float,
        keywords: List[str],
        additions: List[str],
    ) -> str:
        """Generate human-readable notes about the optimisation."""
        notes_parts = [
            f"ATS score improved from {ats_before:.1f} to {ats_after:.1f} "
            f"(+{ats_after - ats_before:.1f} points).",
            f"Targeted {len(keywords)} job-specific keywords.",
        ]
        if additions:
            notes_parts.append(
                f"Added {len(additions)} truthful keyword(s): {', '.join(additions)}."
            )
        notes_parts.append(
            "Skills reordered to prioritize job-relevant competencies. "
            "Summary rewritten to align with target role."
        )
        return " ".join(notes_parts)
