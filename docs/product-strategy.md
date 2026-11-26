# CareerOS Product Direction

## Decision

CareerOS will be a career-search operating system for active job seekers: it
will find opportunities, explain match evidence, prepare truthful materials,
and manage the application lifecycle. It will not submit an application unless
the candidate explicitly approves the final draft.

## Research summary — founder viewpoint

The category has established bundles. Teal sells job tracking, keyword
matching, resume analysis, and AI writing at $29 per 30 days. Jobscan includes
job tracking, matching, AI optimization, and paid auto-apply credits. Simplify
combines matching, application autofill, tracking, and paid AI workflows.

This means “AI resume writer” and “job tracker” are table stakes. CareerOS must
win by making its automation reviewable: show why a job matched, preserve every
version of a resume or outreach draft, measure outcomes by source and variant,
and put an approval checkpoint before external action.

## Customer and business model hypothesis

Start with Indian and global technical job seekers who apply repeatedly and
already tailor resumes manually. Offer a free personal tracker and limited
tailoring. Price a Pro subscription for unlimited tailored drafts, source
connectors, interview preparation, analytics, and scheduled discovery. Offer a
later B2B tier for career coaches and placement cells with consented candidate
workspaces and outcome reporting.

## Product boundaries

- CareerOS owns profiles, preferences, jobs, applications, drafts, approvals,
  and outcome analytics.
- Job-Agent becomes a discovery connector that emits normalized job records.
- Job_Radar becomes a connector only after repository access is restored.
- Providers (Ollama, Gemini, Claude) are interchangeable behind one LLM
  interface; keys remain server-side environment secrets.
- Automation may collect, score, draft, and notify. Submission remains an
  explicit user action with an audit record.

## First differentiator to build

Build the approval-based application queue: a user can review a job’s match
evidence, chosen resume version, generated cover note, source provenance, and
then approve a single action. This directly addresses the trust problem created
by broad auto-apply tools and creates the event data needed for outcome
analytics.

## Evidence

- Teal pricing and feature bundle: https://www.tealhq.com/pricing
- Jobscan plans, matching, and auto-apply credits: https://app.jobscan.co/plan
- Simplify’s tracker, autofill, tailoring, and networking features:
  https://help.simplify.jobs/en/articles/5623502-whats-included-in-simplify-features-and-pricing
- Simplify’s supported job-search workflows: https://simplify.jobs/faq

Collected 26 November 2026. Job_Radar could not be evaluated because GitHub
returns “Repository not found” for the supplied URL.
