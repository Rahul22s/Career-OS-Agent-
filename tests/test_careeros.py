"""
CareerOS – Integration Test Suite

Exercises every Phase-1 flow end-to-end through Flask's test client:
    • Page rendering (dashboard, profile, jobs, resume)
    • Profile APIs (get, update)
    • Job APIs (add + match, list, detail match, update, status, optimize)
    • Optimised resume APIs
    • Utility APIs (stats, agent status)
    • Resume upload / parsing
    • Error / edge cases (404, bad upload, missing description)

LLM & embedding model notes:
    • If Ollama is unavailable the app degrades gracefully (rule-based parser,
      empty keyword lists); the tests assert on responses, not LLM quality.
    • The embedding model downloads ~90MB on first run if not already cached.

Run with:
    venv\\Scripts\\python.exe -m unittest discover -s tests -v
"""

from __future__ import annotations

import io
import json
import os
import tempfile
import unittest
import warnings
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent

import sys

sys.path.insert(0, str(BASE_DIR))

import config
from app import create_app

warnings.filterwarnings("ignore", category=ResourceWarning)


class CareerOSIntegrationTests(unittest.TestCase):
    """End-to-end integration tests against a fresh, isolated database."""

    @classmethod
    def setUpClass(cls) -> None:
        # Point the app at an isolated temp DB so we never touch real data.
        cls._tmp = tempfile.mkdtemp(prefix="careeros_test_")
        config.DATABASE_PATH = os.path.join(cls._tmp, "careeros_test.db")
        config.UPLOAD_FOLDER = os.path.join(cls._tmp, "uploads")
        config.RESUME_FOLDER = os.path.join(cls._tmp, "resumes")
        config.FAISS_INDEX_PATH = os.path.join(cls._tmp, "faiss_index")
        for d in (config.DATABASE_PATH, config.UPLOAD_FOLDER, config.RESUME_FOLDER):
            Path(d).parent.mkdir(parents=True, exist_ok=True)

        cls.app = create_app()
        cls.client = cls.app.test_client()
        cls.JD = (
            "Senior Machine Learning Engineer at TechCorp. We are seeking an "
            "experienced ML Engineer proficient in Python, TensorFlow, PyTorch. "
            "The ideal candidate has 3-5 years of experience in NLP, Deep "
            "Learning, Computer Vision, and building RAG based LLM applications. "
            "Strong skills in LangChain, Hugging Face, Pandas, NumPy required."
        )

    # ------------------------------------------------------------------
    # Page rendering
    # ------------------------------------------------------------------

    def test_01_dashboard_page_renders(self):
        resp = self.client.get("/")
        self.assertEqual(resp.status_code, 200)
        self.assertIn(b"Dashboard", resp.data)

    def test_02_profile_page_renders(self):
        resp = self.client.get("/profile")
        self.assertEqual(resp.status_code, 200)
        self.assertIn(b"Profile", resp.data)

    def test_03_jobs_page_renders(self):
        resp = self.client.get("/jobs")
        self.assertEqual(resp.status_code, 200)
        self.assertIn(b"Job", resp.data)

    def test_04_resume_page_renders(self):
        resp = self.client.get("/resume")
        self.assertEqual(resp.status_code, 200)
        self.assertIn(b"Resume", resp.data)

    def test_05_unknown_page_404_json(self):
        resp = self.client.get("/does-not-exist")
        self.assertEqual(resp.status_code, 404)
        self.assertEqual(resp.get_json()["error"], "Not found")

    # ------------------------------------------------------------------
    # Profile APIs
    # ------------------------------------------------------------------

    def test_10_get_profile_seeded(self):
        resp = self.client.get("/api/profile")
        self.assertEqual(resp.status_code, 200)
        data = resp.get_json()
        self.assertIn("name", data)
        self.assertIn("skills", data)
        self.assertIsInstance(data["skills"], list)

    def test_11_update_profile(self):
        payload = {"name": "Test Candidate", "skills": ["Python", "FastAPI", "Spark"]}
        resp = self.client.put("/api/profile", json=payload)
        self.assertEqual(resp.status_code, 200)
        data = resp.get_json()
        self.assertEqual(data["profile"]["name"], "Test Candidate")
        self.assertIn("Spark", data["profile"]["skills"])

    def test_12_update_profile_empty_body(self):
        resp = self.client.put("/api/profile", json={})
        self.assertEqual(resp.status_code, 400)

    # ------------------------------------------------------------------
    # Job APIs
    # ------------------------------------------------------------------

    def test_20_add_job_computes_match(self):
        resp = self.client.post("/api/jobs", json={
            "title": "ML Engineer",
            "company": "TechCorp",
            "location": "Remote",
            "description": self.JD,
        })
        self.assertEqual(resp.status_code, 201)
        data = resp.get_json()
        job = data["job"]
        self.assertIn("id", job)
        self.assertIsInstance(job.get("match_score"), (int, float))
        # Snapshot id for dependent tests
        self.__class__.JOB_ID = job["id"]

    def test_21_add_job_missing_description(self):
        resp = self.client.post("/api/jobs", json={"title": "No JD"})
        self.assertEqual(resp.status_code, 400)

    def test_22_list_jobs(self):
        resp = self.client.get("/api/jobs")
        self.assertEqual(resp.status_code, 200)
        data = resp.get_json()
        self.assertIsInstance(data["jobs"], list)

    def test_22a_import_discovered_jobs_normalizes_and_deduplicates_urls(self):
        payload = {
            "source": "job-agent",
            "jobs": [
                {
                    "title": "AI Engineer",
                    "company": "Example Labs",
                    "location": "Remote",
                    "url": "https://example.com/jobs/ai-engineer",
                    "description": "Python, NLP, and LLM engineering role.",
                    "platform": "Wellfound",
                },
                {
                    "title": "AI Engineer duplicate",
                    "company": "Example Labs",
                    "url": "https://example.com/jobs/ai-engineer",
                    "description": "Duplicate discovery record.",
                },
            ],
        }
        resp = self.client.post("/api/jobs/import", json=payload)
        self.assertEqual(resp.status_code, 201)
        data = resp.get_json()
        self.assertEqual(data["source"], "job-agent")
        self.assertEqual(data["imported"], 1)
        self.assertEqual(data["duplicates"], 1)
        self.assertEqual(data["jobs"][0]["status"], "new")
        self.assertEqual(data["jobs"][0]["job_type"], "Wellfound")

    def test_22b_import_discovered_jobs_rejects_empty_payload(self):
        resp = self.client.post("/api/jobs/import", json={"source": "job-agent", "jobs": []})
        self.assertEqual(resp.status_code, 400)

    def test_23_job_match_detail(self):
        if not getattr(self, "JOB_ID", None):
            self.skipTest("No job created yet")
        resp = self.client.get(f"/api/jobs/{self.JOB_ID}/match")
        self.assertEqual(resp.status_code, 200)
        data = resp.get_json()
        self.assertIn("match", data)
        for key in ("semantic_similarity", "skill_overlap",
                    "experience_match", "keyword_overlap", "composite_score"):
            self.assertIn(key, data["match"]["details"])

    def test_24_job_match_not_found(self):
        resp = self.client.get("/api/jobs/999999/match")
        self.assertEqual(resp.status_code, 404)

    def test_25_update_job_status(self):
        if not getattr(self, "JOB_ID", None):
            self.skipTest("No job created yet")
        resp = self.client.put(f"/api/jobs/{self.JOB_ID}/status", json={"status": "interview"})
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.get_json()["status"], "interview")

    def test_26_update_job_status_missing(self):
        resp = self.client.put("/api/jobs/999999/status", json={"status": "applied"})
        self.assertEqual(resp.status_code, 404)

    def test_27_update_job_fields(self):
        if not getattr(self, "JOB_ID", None):
            self.skipTest("No job created yet")
        resp = self.client.put(f"/api/jobs/{self.JOB_ID}", json={"location": "Bengaluru"})
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.get_json()["job"]["location"], "Bengaluru")

    # ------------------------------------------------------------------
    # Optimised resume APIs
    # ------------------------------------------------------------------

    def test_30_optimize_resume(self):
        if not getattr(self, "JOB_ID", None):
            self.skipTest("No job created yet")
        resp = self.client.post(f"/api/jobs/{self.JOB_ID}/optimize")
        self.assertEqual(resp.status_code, 200)
        data = resp.get_json()
        self.assertIn("optimized_summary", data)
        self.assertIn("ats_score_before", data)
        self.assertIn("ats_score_after", data)
        self.assertIn("full_optimized_text", data)

    def test_31_get_optimized_resume(self):
        if not getattr(self, "JOB_ID", None):
            self.skipTest("No job created yet")
        resp = self.client.get(f"/api/jobs/{self.JOB_ID}/optimized-resume")
        self.assertEqual(resp.status_code, 200)
        self.assertIn("full_optimized_text", resp.get_json())

    def test_32_optimize_nonexistent_job(self):
        resp = self.client.post("/api/jobs/999999/optimize")
        self.assertEqual(resp.status_code, 404)

    # ------------------------------------------------------------------
    # Utility APIs
    # ------------------------------------------------------------------

    def test_40_stats(self):
        resp = self.client.get("/api/stats")
        self.assertEqual(resp.status_code, 200)
        data = resp.get_json()
        for key in ("profile_exists", "total_jobs", "average_match_score",
                    "high_matches", "optimised_resumes"):
            self.assertIn(key, data)

    def test_41_agents_status(self):
        resp = self.client.get("/api/agents/status")
        self.assertEqual(resp.status_code, 200)
        data = resp.get_json()
        self.assertIn("ollama", data)
        self.assertIn("agents", data)

    # ------------------------------------------------------------------
    # Resume upload
    # ------------------------------------------------------------------

    def test_50_upload_non_pdf_rejected(self):
        resp = self.client.post(
            "/api/profile/upload",
            data={"resume": (io.BytesIO(b"not a pdf"), "resume.txt")},
            content_type="multipart/form-data",
        )
        self.assertEqual(resp.status_code, 400)

    def test_51_upload_missing_file(self):
        resp = self.client.post(
            "/api/profile/upload",
            data={},
            content_type="multipart/form-data",
        )
        self.assertEqual(resp.status_code, 400)


class LLMProviderFactoryTests(unittest.TestCase):
    """Provider selection must not make a network call during configuration."""

    def test_gemini_provider_can_be_selected_with_an_api_key(self):
        from services.llm_service import GeminiService, create_llm_service

        service = create_llm_service(provider="gemini", model="gemini-test", api_key="test-key")

        self.assertIsInstance(service, GeminiService)
        self.assertEqual(service.model, "gemini-test")

    def test_cloud_provider_requires_an_api_key(self):
        from services.llm_service import create_llm_service

        with self.assertRaisesRegex(ValueError, "API key"):
            create_llm_service(provider="claude", model="claude-test", api_key="")


if __name__ == "__main__":
    unittest.main(verbosity=2)
