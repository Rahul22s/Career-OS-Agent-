"""
CareerOS – Profile Agent

Responsible for:
    • Parsing resumes (PDF → raw text) via pdfplumber
    • Extracting structured profile data via Ollama LLM
    • Generating profile embeddings
    • Persisting / retrieving profiles from the database
"""

from __future__ import annotations

import json
import logging
import os
import time
from typing import Any, Dict, Optional

import pdfplumber

import config
from database import db
from services.embedding_service import EmbeddingService
from services.ollama_service import OllamaService

logger = logging.getLogger(__name__)


class ProfileAgent:
    """Agent that owns the user-profile lifecycle."""

    AGENT_NAME = "ProfileAgent"

    def __init__(
        self,
        ollama: Optional[OllamaService] = None,
        embedder: Optional[EmbeddingService] = None,
    ) -> None:
        self.ollama = ollama or OllamaService()
        self.embedder = embedder or EmbeddingService()

    # ------------------------------------------------------------------
    # Resume parsing
    # ------------------------------------------------------------------

    def parse_resume(self, pdf_path: str) -> str:
        """Extract raw text from a PDF resume using pdfplumber.

        Args:
            pdf_path: Absolute or relative path to the PDF file.

        Returns:
            The concatenated text from all pages.

        Raises:
            FileNotFoundError: If the PDF does not exist.
            RuntimeError: On extraction failure.
        """
        start = time.time()
        if not os.path.exists(pdf_path):
            raise FileNotFoundError(f"Resume PDF not found: {pdf_path}")

        pages_text: list[str] = []
        try:
            with pdfplumber.open(pdf_path) as pdf:
                for page in pdf.pages:
                    text = page.extract_text()
                    if text:
                        pages_text.append(text.strip())
        except Exception as exc:
            db.log_agent_action(
                self.AGENT_NAME, "parse_resume",
                input_data={"pdf_path": pdf_path},
                status="error", error_message=str(exc),
                duration_ms=int((time.time() - start) * 1000),
            )
            raise RuntimeError(f"Failed to parse resume PDF: {exc}") from exc

        raw_text = "\n\n".join(pages_text)
        duration = int((time.time() - start) * 1000)
        db.log_agent_action(
            self.AGENT_NAME, "parse_resume",
            input_data={"pdf_path": pdf_path},
            output_data={"char_count": len(raw_text), "page_count": len(pages_text)},
            duration_ms=duration,
        )
        logger.info(
            "Parsed resume: %d pages, %d chars in %dms",
            len(pages_text), len(raw_text), duration,
        )
        return raw_text

    # ------------------------------------------------------------------
    # Structured extraction via LLM
    # ------------------------------------------------------------------

    def extract_structured_profile(self, raw_text: str) -> Dict[str, Any]:
        """Use Ollama to extract a structured JSON profile from raw resume text.

        Falls back to a rule-based parser when the LLM is unavailable.

        Args:
            raw_text: Raw text extracted from the resume PDF.

        Returns:
            A dict with structured profile fields.
        """
        start = time.time()

        system_prompt = (
            "You are an expert resume parser. Extract structured data from the "
            "resume text below. Return ONLY a valid JSON object with these keys: "
            "name, email, phone, location, linkedin, skills (array of strings), "
            "years_of_experience (number), summary (a 2-3 sentence professional "
            "summary), education (array of objects with degree, institution, year), "
            "work_experience (array of objects with company, title, location, "
            "start_date, end_date, description, skills_used), "
            "projects (array of objects with name, description, technologies). "
            "Treat 'Professional Experience' the same as 'Work Experience'. "
            "Only extract information that is ACTUALLY present in the resume. "
            "Do NOT fabricate or infer missing data—use null for missing fields."
        )

        prompt = f"Resume text:\n\n{raw_text[:6000]}"

        try:
            # Quick check: skip LLM if Ollama is not reachable
            if not self.ollama.is_available():
                logger.warning("Ollama not available — using rule-based parser.")
                raise RuntimeError("Ollama not available")
            result = self.ollama.generate_json(prompt, system=system_prompt)
        except Exception as exc:
            logger.error("LLM extraction failed: %s — falling back to rule-based parser", exc)
            db.log_agent_action(
                self.AGENT_NAME, "extract_structured_profile",
                status="fallback", error_message=str(exc),
                duration_ms=int((time.time() - start) * 1000),
            )
            # Fallback: rule-based extraction from raw text
            result = self._rule_based_extract(raw_text)

        # Ensure required keys exist with sensible defaults
        defaults = config.DEFAULT_USER_PROFILE
        for key in ("name", "email", "phone", "location", "linkedin"):
            if not result.get(key):
                result[key] = defaults.get(key)
        if not result.get("skills"):
            result["skills"] = defaults.get("skills", [])
        if not result.get("years_of_experience"):
            result["years_of_experience"] = defaults.get("years_of_experience", 0)
        if not result.get("education"):
            result["education"] = defaults.get("education", [])
        if not result.get("summary"):
            result["summary"] = defaults.get("summary", "")

        result["raw_resume_text"] = raw_text

        duration = int((time.time() - start) * 1000)
        db.log_agent_action(
            self.AGENT_NAME, "extract_structured_profile",
            input_data={"text_length": len(raw_text)},
            output_data={"keys": list(result.keys())},
            duration_ms=duration,
        )
        return result

    # ------------------------------------------------------------------
    # Rule-based fallback parser (no LLM needed)
    # ------------------------------------------------------------------

    def _rule_based_extract(self, raw_text: str) -> Dict[str, Any]:
        """Extract structured profile data using regex and text patterns.

        This is the fallback when Ollama is unavailable. It handles common
        resume headings including 'Professional Experience', 'Work Experience',
        'Experience', 'Projects', 'Education', 'Skills', etc.
        """
        import re

        result: Dict[str, Any] = {}
        lines = raw_text.split("\n")

        # --- Contact Info ---
        # Email
        email_match = re.search(r'[\w.+-]+@[\w-]+\.[\w.]+', raw_text)
        if email_match:
            result["email"] = email_match.group(0)

        # Phone
        phone_match = re.search(r'[\+]?[\d][\d\s\-\(\)]{7,15}\d', raw_text)
        if phone_match:
            result["phone"] = phone_match.group(0).strip()

        # LinkedIn
        linkedin_match = re.search(r'linkedin\.com/in/[\w\-]+', raw_text, re.IGNORECASE)
        if linkedin_match:
            result["linkedin"] = linkedin_match.group(0)

        # Name (usually the first non-empty line)
        for line in lines:
            line = line.strip()
            if line and not re.search(r'[@\.\d]', line) and len(line) < 60:
                result["name"] = line
                break

        # Location (look for city names near contact info)
        loc_match = re.search(
            r'(?:📍|🏠|Location[:\s]*|[,\s]+)'
            r'(Indore|Delhi|Noida|Gurgaon|Gurugram|Pune|Bangalore|Bengaluru|'
            r'Hyderabad|Chennai|Mumbai|Kolkata|Ahmedabad|Jaipur|Lucknow|'
            r'Chhatarpur|Bhopal|Surat|Remote)',
            raw_text, re.IGNORECASE
        )
        if loc_match:
            result["location"] = loc_match.group(1).strip()
        elif "Indore" in raw_text:
            result["location"] = "Indore"

        # --- Section Splitting ---
        # Identify major sections by uppercase headings
        section_headers = [
            "EDUCATION", "PROFESSIONAL EXPERIENCE", "WORK EXPERIENCE",
            "EXPERIENCE", "PROJECTS", "SKILLS", "TECHNICAL SKILLS",
            "CERTIFICATIONS", "ACHIEVEMENTS", "SUMMARY", "OBJECTIVE",
            "PROFESSIONAL SUMMARY", "KEY SKILLS", "CORE COMPETENCIES",
        ]

        sections: Dict[str, str] = {}
        current_section = "HEADER"
        section_text: list[str] = []

        for line in lines:
            stripped = line.strip()
            upper = stripped.upper()
            # Check if this line is a section header
            is_header = False
            for hdr in section_headers:
                if upper == hdr or upper.startswith(hdr + " ") or upper.endswith(hdr):
                    sections[current_section] = "\n".join(section_text)
                    current_section = hdr
                    section_text = []
                    is_header = True
                    break
            if not is_header:
                section_text.append(line)

        sections[current_section] = "\n".join(section_text)

        # --- Education ---
        edu_text = sections.get("EDUCATION", "")
        if edu_text:
            result["education"] = self._parse_education(edu_text)

        # --- Experience ---
        exp_text = (
            sections.get("PROFESSIONAL EXPERIENCE", "") or
            sections.get("WORK EXPERIENCE", "") or
            sections.get("EXPERIENCE", "")
        )
        if exp_text:
            result["work_experience"] = self._parse_experience(exp_text)

        # --- Projects ---
        proj_text = sections.get("PROJECTS", "")
        if proj_text:
            result["projects"] = self._parse_projects(proj_text)

        # --- Skills ---
        skills_text = (
            sections.get("SKILLS", "") or
            sections.get("TECHNICAL SKILLS", "") or
            sections.get("KEY SKILLS", "") or
            sections.get("CORE COMPETENCIES", "")
        )
        if skills_text:
            result["skills"] = self._parse_skills(skills_text)

        # --- Years of experience ---
        if result.get("work_experience"):
            # Estimate from date ranges
            earliest_year = 9999
            for exp in result["work_experience"]:
                dates = exp.get("dates", "")
                year_matches = re.findall(r'20\d{2}', dates)
                for y in year_matches:
                    earliest_year = min(earliest_year, int(y))
            if earliest_year < 9999:
                result["years_of_experience"] = max(1, 2026 - earliest_year)

        # --- Summary ---
        if result.get("work_experience"):
            titles = [e.get("title", "") for e in result["work_experience"] if e.get("title")]
            skills_list = result.get("skills", config.DEFAULT_USER_PROFILE.get("skills", []))
            top_skills = ", ".join(skills_list[:6])
            yoe = result.get("years_of_experience", 3)
            result["summary"] = (
                f"{result.get('name', 'Professional')} with ~{yoe} years of experience. "
                f"Roles include {', '.join(titles[:3])}. "
                f"Key skills: {top_skills}."
            )

        logger.info(
            "Rule-based extraction: %d education, %d experience, %d projects, %d skills",
            len(result.get("education", [])),
            len(result.get("work_experience", [])),
            len(result.get("projects", [])),
            len(result.get("skills", [])),
        )
        return result

    def _parse_education(self, text: str) -> list:
        """Parse education entries from section text."""
        import re
        entries = []
        lines = [l.strip() for l in text.strip().split("\n") if l.strip()]
        # Unicode-aware date pattern (same as experience parser)
        edu_date_pattern = re.compile(
            r'(\d{2}/\d{4})\s*[-–—\u2013\u2014\ufffd]\s*(\d{2}/\d{4}|[Pp]resent)'
        )
        i = 0
        while i < len(lines):
            line = lines[i]
            # Look for degree patterns
            if re.search(r'(?:B\.?Sc|M\.?Sc|B\.?Tech|M\.?Tech|B\.?E|M\.?E|MBA|Ph\.?D|Bachelor|Master|Diploma)', line, re.IGNORECASE):
                # The degree and dates may be on the same line
                # e.g. "M.Sc. in Data Science & Analytics 08/2022 – 08/2024"
                date_match = edu_date_pattern.search(line)
                if date_match:
                    degree_name = line[:date_match.start()].strip()
                    entry = {"degree": degree_name}
                    entry["dates"] = f"{date_match.group(1)} – {date_match.group(2)}"
                    end_year = re.search(r'(\d{4})', date_match.group(2))
                    if end_year:
                        entry["year"] = int(end_year.group(1))
                else:
                    entry = {"degree": line}
                # Next line is usually institution
                if i + 1 < len(lines) and not re.search(r'^\d{2}/\d{4}', lines[i + 1]):
                    next_line = lines[i + 1]
                    # Remove location from institution line for cleaner display
                    entry["institution"] = next_line
                    i += 1
                # Look for year if not found from dates
                if "year" not in entry:
                    year_match = re.search(r'(20\d{2})', line + " " + (entry.get("institution", "")))
                    if year_match:
                        entry["year"] = int(year_match.group(1))
                # Look for location
                search_lines = [line, entry.get("institution", "")]
                for sl in search_lines:
                    loc_m = re.search(
                        r'(Indore|Delhi|Chhatarpur|Pune|Bangalore|Mumbai|Hyderabad|Chennai|Noida)',
                        sl, re.IGNORECASE
                    )
                    if loc_m:
                        entry["location"] = loc_m.group(1)
                        break
                entries.append(entry)
            i += 1
        return entries

    def _parse_experience(self, text: str) -> list:
        """Parse work experience entries from section text."""
        import re
        entries = []
        lines = [l for l in text.split("\n")]

        # The PDF extracts dashes as various unicode chars: –, —, -, or even �
        # Match ALL possible dash/separator characters between dates
        date_pattern = re.compile(
            r'(\d{2}/\d{4})\s*[-–—\u2013\u2014\ufffd]\s*(\d{2}/\d{4}|[Pp]resent)'
        )

        found_entries: list[tuple] = []

        # Find all lines with date ranges
        for idx, line in enumerate(lines):
            date_match = date_pattern.search(line)
            if date_match:
                found_entries.append((idx, date_match.group(0), date_match))

        for entry_idx, (line_idx, date_str, date_match_obj) in enumerate(found_entries):
            entry: Dict[str, Any] = {"dates": date_str}

            # Extract title from the SAME line by removing the date part
            current_line = lines[line_idx].strip()
            title_part = current_line[:date_match_obj.start()].strip().rstrip(",").strip()
            if title_part:
                entry["title"] = title_part

            # Company is usually on the NEXT line after the date
            if line_idx + 1 < len(lines):
                next_line = lines[line_idx + 1].strip()
                # Company line: not a bullet, not a date, not empty
                if (next_line and
                    not next_line.startswith(("-", "–", "•", "·", "▪")) and
                    not date_pattern.search(next_line)):
                    entry["company"] = next_line

            # Location from the date line or company line
            search_text = current_line + " " + (entry.get("company", ""))
            loc_match = re.search(
                r'(Indore|Delhi|Pune|Bangalore|Mumbai|Remote|Chhatarpur|'
                r'Hyderabad|Chennai|Noida|Gurgaon|Gurugram)',
                search_text, re.IGNORECASE
            )
            if loc_match:
                entry["location"] = loc_match.group(1)
                # Remove location from company name if present
                if entry.get("company"):
                    entry["company"] = entry["company"].replace(loc_match.group(1), "").strip()

            # Collect bullet points and sub-content until next entry
            next_line_idx = (found_entries[entry_idx + 1][0]
                           if entry_idx + 1 < len(found_entries)
                           else len(lines))
            bullets = []
            # Start from line_idx + 2 (skip company line)
            start_bi = line_idx + 2 if entry.get("company") else line_idx + 1
            for bi in range(start_bi, next_line_idx):
                if bi >= len(lines):
                    break
                bl = lines[bi].strip()
                if not bl or bl == "–" or bl == "�" or bl == "-":
                    continue
                if bl.startswith(("-", "–", "•", "·", "▪", "�")):
                    cleaned = bl.lstrip("-–•·▪� ").strip()
                    if cleaned:
                        bullets.append(cleaned)
                elif bl and not date_pattern.search(bl):
                    # Sub-project titles or continuation text
                    if len(bl) < 120:
                        bullets.append(bl)

            entry["description"] = " ".join(bullets[:3]) if bullets else ""
            entry["highlights"] = bullets[:8]

            # Extract skills used from bullets
            all_bullet_text = " ".join(bullets)
            tech_keywords = re.findall(
                r'(?:Python|Flask|FastAPI|TensorFlow|PyTorch|OpenCV|ML|DL|NLP|'
                r'LLM|RAG|CNN|ResNet|Computer Vision|Deep Learning|'
                r'REST\s*API|WhatsApp|Docker|AWS|GCP|SQL|NoSQL|MongoDB|'
                r'Pandas|NumPy|Scikit|BERT|GPT|Hugging\s*Face|LangChain|'
                r'R\s+Programming|Machine\s+Learning|Data\s+Science|'
                r'Transfer\s+Learning|Embeddings|Vector|Power\s*BI)',
                all_bullet_text, re.IGNORECASE
            )
            entry["skills_used"] = list(set(tech_keywords))

            entries.append(entry)

        return entries

    def _parse_projects(self, text: str) -> list:
        """Parse project entries from section text."""
        import re
        entries = []
        lines = [l.strip() for l in text.strip().split("\n") if l.strip()]

        current_project: Dict[str, Any] = {}
        for line in lines:
            # Project names are usually bold/standalone non-bullet lines
            if not line.startswith(("-", "–", "•", "·")) and len(line) < 100:
                if current_project.get("name"):
                    entries.append(current_project)
                current_project = {"name": line, "description": "", "technologies": []}
            elif line.startswith(("-", "–", "•", "·")):
                bullet = line.lstrip("-–•·▪ ").strip()
                if current_project.get("name"):
                    current_project["description"] += bullet + " "

        if current_project.get("name"):
            entries.append(current_project)

        # Extract technologies from descriptions
        for proj in entries:
            tech_matches = re.findall(
                r'(?:Python|Flask|FastAPI|TensorFlow|PyTorch|OpenCV|CNN|ResNet|'
                r'NLP|LLM|RAG|Docker|AWS|MongoDB|SQL|REST\s*API|WhatsApp|'
                r'Deep\s+Learning|Machine\s+Learning|Hugging\s*Face|LangChain|'
                r'Embeddings|Transfer\s+Learning|BERT|GPT)',
                proj.get("description", ""), re.IGNORECASE
            )
            proj["technologies"] = list(set(tech_matches))

        return entries

    def _parse_skills(self, text: str) -> list:
        """Parse skills from a skills section."""
        import re
        # Common delimiters: comma, pipe, bullet, newline
        raw = re.split(r'[,|•·▪\n]', text)
        skills = []
        for s in raw:
            s = s.strip().strip("-–").strip()
            # Remove category labels like "Languages:" or "Frameworks:"
            if ":" in s:
                s = s.split(":", 1)[1].strip()
            if s and len(s) < 50 and not s.upper() == s:
                skills.append(s)
        return [s for s in skills if s]

    # ------------------------------------------------------------------
    # Embedding generation
    # ------------------------------------------------------------------

    def generate_embedding(self, profile_text: str) -> bytes:
        """Generate a dense embedding for the profile text.

        Args:
            profile_text: Concatenated profile string (summary + skills + experience).

        Returns:
            The embedding as bytes (numpy tobytes).
        """
        vec = self.embedder.embed_text(profile_text)
        return vec.tobytes()

    # ------------------------------------------------------------------
    # Persistence
    # ------------------------------------------------------------------

    def save_profile(self, data: Dict[str, Any]) -> int:
        """Persist profile data to the database (upsert).

        Also generates and stores the profile embedding.

        Args:
            data: Dict with profile fields.

        Returns:
            The profile row id.
        """
        # Build a text blob for embedding
        parts = [
            data.get("summary", ""),
            "Skills: " + ", ".join(data.get("skills", [])),
            f"Experience: {data.get('years_of_experience', 0)} years",
        ]
        if data.get("target_roles"):
            parts.append("Target roles: " + ", ".join(data.get("target_roles", [])))
        if data.get("work_experience"):
            for exp in data["work_experience"]:
                parts.append(f"{exp.get('title', '')} at {exp.get('company', '')}: {exp.get('description', '')}")
        profile_text = " | ".join(p for p in parts if p)

        data["embedding"] = self.generate_embedding(profile_text)

        # Merge with defaults for missing fields
        merged = dict(config.DEFAULT_USER_PROFILE)
        merged.update({k: v for k, v in data.items() if v is not None})

        profile_id = db.upsert_profile(merged)

        # Sync work experience & projects (clear old + insert new)
        if data.get("work_experience"):
            db.sync_work_experience(profile_id, data["work_experience"])
        if data.get("projects"):
            db.sync_projects(profile_id, data["projects"])

        logger.info("Profile saved/updated (id=%d).", profile_id)
        return profile_id

    def get_profile(self) -> Optional[Dict[str, Any]]:
        """Retrieve the current user profile from the database.

        If no profile exists yet, seeds it from ``DEFAULT_USER_PROFILE`` and
        returns that.
        """
        profile = db.get_profile()
        if profile is not None:
            return profile

        # First-time: seed from defaults
        logger.info("No profile found – seeding from defaults.")
        defaults = dict(config.DEFAULT_USER_PROFILE)
        self.save_profile(defaults)
        return db.get_profile()

    # ------------------------------------------------------------------
    # High-level pipeline
    # ------------------------------------------------------------------

    def process_resume(self, pdf_path: str) -> Dict[str, Any]:
        """End-to-end pipeline: parse → extract → embed → save.

        Args:
            pdf_path: Path to the uploaded PDF resume.

        Returns:
            The saved profile dict.
        """
        raw_text = self.parse_resume(pdf_path)
        structured = self.extract_structured_profile(raw_text)
        structured["resume_path"] = pdf_path
        self.save_profile(structured)
        return db.get_profile()

