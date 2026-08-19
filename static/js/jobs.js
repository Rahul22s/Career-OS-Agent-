/* ============================================================
   CareerOS — Jobs Page Logic (jobs.js)
   ============================================================ */

'use strict';

let allJobs = [];
let currentDetailJobId = null;

/* ---------- Initialize ---------- */

document.addEventListener('DOMContentLoaded', () => {
  // Determine which page we're on
  const isJobsPage = document.getElementById('jobsGrid') !== null;
  const isResumePage = document.getElementById('jobSelector') !== null;

  if (isJobsPage) {
    initJobsPage();
  }

  if (isResumePage) {
    initResumePage();
  }
});

/* ============================================================
   JOBS PAGE
   ============================================================ */

function initJobsPage() {
  loadJobs();
  initAddJobModal();
  initFilters();
}

/* ---------- Load & Display Jobs ---------- */

async function loadJobs() {
  const loadingEl = document.getElementById('jobsLoading');
  const emptyEl = document.getElementById('jobsEmpty');
  const gridEl = document.getElementById('jobsGrid');
  const countLabel = document.getElementById('jobCountLabel');

  try {
    const data = await api('GET', '/api/jobs');
    allJobs = (data && data.jobs) || (Array.isArray(data) ? data : []);

    toggleVisible(loadingEl, false);

    if (allJobs.length === 0) {
      toggleVisible(emptyEl, true);
      toggleVisible(gridEl, false);
      if (countLabel) countLabel.textContent = '0 jobs';
      return;
    }

    toggleVisible(emptyEl, false);
    gridEl.style.display = '';
    if (countLabel) countLabel.textContent = `${allJobs.length} job${allJobs.length !== 1 ? 's' : ''}`;

    renderJobs(allJobs);

  } catch (err) {
    console.warn('Failed to load jobs:', err.message);
    toggleVisible(loadingEl, false);
    toggleVisible(emptyEl, true);
    if (gridEl) gridEl.style.display = 'none';
  }
}

/* ---------- Render Job Cards ---------- */

function renderJobs(jobs) {
  const grid = document.getElementById('jobsGrid');
  if (!grid) return;

  grid.innerHTML = jobs.map((job) => renderJobCard(job)).join('');

  // Attach event listeners
  grid.querySelectorAll('.job-card-detail-btn').forEach((btn) => {
    btn.addEventListener('click', () => showJobDetail(btn.dataset.jobId));
  });

  grid.querySelectorAll('.job-card-optimize-btn').forEach((btn) => {
    btn.addEventListener('click', () => optimizeForJob(btn.dataset.jobId));
  });

  grid.querySelectorAll('.job-status-select').forEach((sel) => {
    sel.addEventListener('change', (e) => updateJobStatus(e.target.dataset.jobId, e.target.value));
  });

  // Render circular score indicators
  grid.querySelectorAll('.score-circle').forEach((circle) => {
    const score = parseInt(circle.dataset.score, 10) || 0;
    circle.style.setProperty('--score-percent', `${score * 3.6}deg`);
  });
}

function renderJobCard(job) {
  const matchScore = job.match_score || 0;
  const atsScore = job.ats_score || 0;
  const status = job.status || 'new';
  const missingSkills = job.missing_skills || [];
  const jobId = job.id || job._id || '';

  return `
    <div class="job-card fade-in-up">
      <div class="job-card-header">
        <div class="job-card-info">
          <h4>${escapeHtml(job.title || 'Untitled Position')}</h4>
          <div class="job-card-company">${escapeHtml(job.company || '—')}</div>
          <div class="job-card-location">📍 ${escapeHtml(job.location || 'Not specified')}</div>
        </div>
        <div class="score-circle ${scoreClass(matchScore)}" data-score="${matchScore}">
          <div class="score-circle-inner">${matchScore}%</div>
        </div>
      </div>

      <div class="job-card-scores">
        <div class="job-card-score">
          <span class="job-card-score-label">Match</span>
          <span class="job-card-score-value ${scoreClass(matchScore)}">${matchScore}%</span>
        </div>
        <div class="job-card-score">
          <span class="job-card-score-label">ATS</span>
          <span class="job-card-score-value ${scoreClass(atsScore)}">${atsScore}%</span>
        </div>
      </div>

      ${missingSkills.length > 0 ? `
        <div class="job-card-skills">
          <div class="job-card-skills-label">Missing Skills</div>
          <div class="skill-tags">
            ${missingSkills.slice(0, 5).map((s) => `<span class="skill-tag missing">${escapeHtml(s)}</span>`).join('')}
            ${missingSkills.length > 5 ? `<span class="skill-tag missing">+${missingSkills.length - 5} more</span>` : ''}
          </div>
        </div>
      ` : `
        <div class="job-card-skills">
          <div class="job-card-skills-label">Missing Skills</div>
          <div class="skill-tags">
            <span class="badge badge-success">All skills matched! 🎉</span>
          </div>
        </div>
      `}

      <div class="job-card-footer">
        <select class="form-select job-status-select" data-job-id="${jobId}" style="width:auto; min-width:120px; padding:var(--space-2) var(--space-3); font-size:var(--font-xs);">
          <option value="new" ${status === 'new' ? 'selected' : ''}>New</option>
          <option value="saved" ${status === 'saved' ? 'selected' : ''}>Saved</option>
          <option value="applied" ${status === 'applied' ? 'selected' : ''}>Applied</option>
          <option value="interview" ${status === 'interview' ? 'selected' : ''}>Interview</option>
          <option value="rejected" ${status === 'rejected' ? 'selected' : ''}>Rejected</option>
        </select>
        <div class="flex gap-2">
          <button class="btn btn-ghost btn-sm job-card-detail-btn" data-job-id="${jobId}">Details</button>
          <button class="btn btn-primary btn-sm job-card-optimize-btn" data-job-id="${jobId}">✨ Optimize</button>
        </div>
      </div>
    </div>
  `;
}

/* ---------- Add Job Modal ---------- */

function initAddJobModal() {
  const btnAdd = document.getElementById('btnAddJob');
  const btnSubmit = document.getElementById('btnSubmitJob');

  if (btnAdd) {
    btnAdd.addEventListener('click', () => {
      // Reset form
      const form = document.getElementById('addJobForm');
      if (form) form.reset();
      openModal('addJobModal');
    });
  }

  if (btnSubmit) {
    btnSubmit.addEventListener('click', submitNewJob);
  }
}

async function submitNewJob() {
  const btn = document.getElementById('btnSubmitJob');
  const title = document.getElementById('jobTitle').value.trim();
  const company = document.getElementById('jobCompany').value.trim();
  const location = document.getElementById('jobLocation').value.trim();
  const description = document.getElementById('jobDescription').value.trim();

  // Validation
  if (!title) {
    showToast('Please enter a job title.', 'warning');
    document.getElementById('jobTitle').focus();
    return;
  }
  if (!company) {
    showToast('Please enter a company name.', 'warning');
    document.getElementById('jobCompany').focus();
    return;
  }
  if (!description) {
    showToast('Please paste the job description.', 'warning');
    document.getElementById('jobDescription').focus();
    return;
  }

  setBtnLoading(btn, true, '🚀 Analyzing…');

  try {
    const result = await api('POST', '/api/jobs', {
      title,
      company,
      location,
      description,
    });

    showToast(`Job added: ${title} at ${company}`, 'success');
    closeModal('addJobModal');

    // Reload jobs
    await loadJobs();

  } catch (err) {
    showToast(`Failed to add job: ${err.message}`, 'error');
  } finally {
    setBtnLoading(btn, false);
  }
}

/* ---------- Job Detail Modal ---------- */

function showJobDetail(jobId) {
  const job = allJobs.find((j) => (j.id || j._id) === jobId);
  if (!job) {
    showToast('Job not found.', 'error');
    return;
  }

  currentDetailJobId = jobId;

  // Populate detail modal
  setText('detailJobTitle', `${job.title || 'Untitled'} — ${job.company || ''}`);
  setText('detailCompany', job.company);
  setText('detailLocation', job.location || 'Not specified');

  // Match score
  const matchEl = document.getElementById('detailMatchScore');
  if (matchEl) {
    matchEl.textContent = `${job.match_score || 0}%`;
    matchEl.className = `stat-value ${scoreClass(job.match_score)}`;
  }

  // ATS score
  const atsEl = document.getElementById('detailATSScore');
  if (atsEl) {
    atsEl.textContent = `${job.ats_score || 0}%`;
    atsEl.className = `stat-value ${scoreClass(job.ats_score)}`;
  }

  // Status
  const statusEl = document.getElementById('detailStatus');
  if (statusEl) {
    statusEl.innerHTML = `<span class="status-badge ${statusClass(job.status)}">${capitalize(job.status || 'new')}</span>`;
  }

  // Missing skills
  const skillsEl = document.getElementById('detailMissingSkills');
  if (skillsEl) {
    const missingSkills = job.missing_skills || [];
    if (missingSkills.length > 0) {
      skillsEl.innerHTML = missingSkills.map((s) =>
        `<span class="skill-tag missing">${escapeHtml(s)}</span>`
      ).join('');
    } else {
      skillsEl.innerHTML = '<span class="badge badge-success">All skills matched! 🎉</span>';
    }
  }

  // Description
  const descEl = document.getElementById('detailDescription');
  if (descEl) {
    descEl.textContent = job.description || 'No description available.';
  }

  // Optimize button
  const optimizeBtn = document.getElementById('detailOptimizeBtn');
  if (optimizeBtn) {
    optimizeBtn.onclick = () => {
      closeModal('jobDetailModal');
      optimizeForJob(jobId);
    };
  }

  openModal('jobDetailModal');
}

/* ---------- Update Job Status ---------- */

async function updateJobStatus(jobId, newStatus) {
  try {
    await api('PUT', `/api/jobs/${jobId}`, { status: newStatus });
    showToast(`Status updated to ${capitalize(newStatus)}`, 'success');

    // Update local cache
    const job = allJobs.find((j) => (j.id || j._id) === jobId);
    if (job) job.status = newStatus;

  } catch (err) {
    showToast(`Failed to update status: ${err.message}`, 'error');
  }
}

/* ---------- Optimize Resume for Job ---------- */

async function optimizeForJob(jobId) {
  try {
    // Navigate to resume page with job preselected
    window.location.href = `/resume?job=${jobId}`;
  } catch (err) {
    showToast(`Optimization failed: ${err.message}`, 'error');
  }
}

/* ---------- Filter & Sort ---------- */

function initFilters() {
  const sortSelect = document.getElementById('filterSort');
  const statusSelect = document.getElementById('filterStatus');
  const searchInput = document.getElementById('filterSearch');

  if (sortSelect) {
    sortSelect.addEventListener('change', applyFilters);
  }

  if (statusSelect) {
    statusSelect.addEventListener('change', applyFilters);
  }

  if (searchInput) {
    searchInput.addEventListener('input', debounce(applyFilters, 250));
  }
}

function applyFilters() {
  const sortVal = document.getElementById('filterSort')?.value || 'match_desc';
  const statusVal = document.getElementById('filterStatus')?.value || 'all';
  const searchVal = (document.getElementById('filterSearch')?.value || '').toLowerCase().trim();

  let filtered = [...allJobs];

  // Filter by status
  if (statusVal !== 'all') {
    filtered = filtered.filter((j) => (j.status || 'new').toLowerCase() === statusVal);
  }

  // Filter by search
  if (searchVal) {
    filtered = filtered.filter((j) => {
      const searchable = [j.title, j.company, j.location, j.description]
        .filter(Boolean)
        .join(' ')
        .toLowerCase();
      return searchable.includes(searchVal);
    });
  }

  // Sort
  switch (sortVal) {
    case 'match_desc':
      filtered.sort((a, b) => (b.match_score || 0) - (a.match_score || 0));
      break;
    case 'match_asc':
      filtered.sort((a, b) => (a.match_score || 0) - (b.match_score || 0));
      break;
    case 'date_desc':
      filtered.sort((a, b) => new Date(b.created_at || 0) - new Date(a.created_at || 0));
      break;
    case 'date_asc':
      filtered.sort((a, b) => new Date(a.created_at || 0) - new Date(b.created_at || 0));
      break;
    case 'ats_desc':
      filtered.sort((a, b) => (b.ats_score || 0) - (a.ats_score || 0));
      break;
  }

  // Update count
  const countLabel = document.getElementById('jobCountLabel');
  if (countLabel) {
    countLabel.textContent = `${filtered.length} job${filtered.length !== 1 ? 's' : ''}`;
  }

  // Re-render
  const gridEl = document.getElementById('jobsGrid');
  const emptyEl = document.getElementById('jobsEmpty');

  if (filtered.length === 0 && allJobs.length > 0) {
    // Show "no results" rather than full empty state
    if (gridEl) {
      gridEl.innerHTML = `
        <div style="grid-column: 1/-1;">
          <div class="empty-state">
            <span class="empty-state-icon">🔍</span>
            <div class="empty-state-title">No matching jobs</div>
            <p class="empty-state-text">Try adjusting your filters or search term.</p>
          </div>
        </div>
      `;
      gridEl.style.display = '';
    }
    toggleVisible(emptyEl, false);
  } else if (filtered.length === 0) {
    toggleVisible(emptyEl, true);
    if (gridEl) gridEl.style.display = 'none';
  } else {
    toggleVisible(emptyEl, false);
    if (gridEl) gridEl.style.display = '';
    renderJobs(filtered);
  }
}


/* ============================================================
   RESUME OPTIMIZER PAGE
   ============================================================ */

function initResumePage() {
  loadJobsForSelector();
  initGenerateButton();
  loadOriginalResume();

  // Check URL for pre-selected job
  const params = new URLSearchParams(window.location.search);
  const preselectedJobId = params.get('job');
  if (preselectedJobId) {
    // Will be set after jobs load
    window._preselectedJobId = preselectedJobId;
  }
}

/* ---------- Load Jobs for Selector ---------- */

async function loadJobsForSelector() {
  const selector = document.getElementById('jobSelector');
  if (!selector) return;

  try {
    const data = await api('GET', '/api/jobs');
    const jobs = (data && data.jobs) || (Array.isArray(data) ? data : []);
    allJobs = jobs;

    if (jobs.length === 0) {
      selector.innerHTML = '<option value="">No jobs available — add one first</option>';
      return;
    }

    selector.innerHTML = '<option value="">— Choose a job —</option>' +
      jobs.map((job) => `
        <option value="${job.id || job._id}">
          ${escapeHtml(job.title || 'Untitled')} — ${escapeHtml(job.company || '?')} (Match: ${job.match_score || 0}%)
        </option>
      `).join('');

    // Pre-select if specified
    if (window._preselectedJobId) {
      selector.value = window._preselectedJobId;
      delete window._preselectedJobId;
    }

  } catch (err) {
    console.warn('Failed to load jobs for selector:', err.message);
    selector.innerHTML = '<option value="">Failed to load jobs</option>';
  }
}

/* ---------- Load Original Resume ---------- */

async function loadOriginalResume() {
  const panel = document.getElementById('originalResumeContent');
  if (!panel) return;

  try {
    const data = await api('GET', '/api/profile');
    if (data && data.resume_text) {
      panel.textContent = data.resume_text;
    }
  } catch {
    // Leave default empty state
  }
}

/* ---------- Generate Optimized Resume ---------- */

function initGenerateButton() {
  const btnGenerate = document.getElementById('btnGenerate');
  if (!btnGenerate) return;

  btnGenerate.addEventListener('click', generateOptimizedResume);
}

async function generateOptimizedResume() {
  const selector = document.getElementById('jobSelector');
  const jobId = selector ? selector.value : '';

  if (!jobId) {
    showToast('Please select a target job first.', 'warning');
    if (selector) selector.focus();
    return;
  }

  // Show generating overlay
  openModal('generatingOverlay');

  const progressBar = document.getElementById('generateProgressBar');
  const statusText = document.getElementById('generateStatus');

  // Simulate progress stages
  const stages = [
    { pct: 20, text: 'Analyzing job requirements…', delay: 800 },
    { pct: 45, text: 'Identifying keyword gaps…', delay: 1200 },
    { pct: 65, text: 'Tailoring resume content…', delay: 1000 },
    { pct: 85, text: 'Optimizing for ATS…', delay: 1500 },
    { pct: 95, text: 'Finalizing…', delay: 500 },
  ];

  let stagePromise = Promise.resolve();
  stages.forEach((stage) => {
    stagePromise = stagePromise.then(() => new Promise((resolve) => {
      setTimeout(() => {
        if (progressBar) progressBar.style.width = `${stage.pct}%`;
        if (statusText) statusText.textContent = stage.text;
        resolve();
      }, stage.delay);
    }));
  });

  try {
    const result = await api('POST', `/api/jobs/${jobId}/optimize`);

    // Wait for progress animation to catch up
    await stagePromise;

    // Complete progress
    if (progressBar) progressBar.style.width = '100%';
    if (statusText) statusText.textContent = 'Complete!';

    setTimeout(() => {
      closeModal('generatingOverlay');
      displayOptimizationResult(result);
      showToast('Resume optimized successfully!', 'success');
    }, 600);

  } catch (err) {
    closeModal('generatingOverlay');
    showToast(`Optimization failed: ${err.message}`, 'error');

    // Reset progress
    if (progressBar) progressBar.style.width = '0%';
    if (statusText) statusText.textContent = 'Initializing agents…';
  }
}

/* ---------- Display Optimization Results ---------- */

function displayOptimizationResult(result) {
  if (!result) return;

  // Show ATS comparison
  const comparisonEl = document.getElementById('atsComparison');
  toggleVisible(comparisonEl, true);

  const beforeScore = result.original_ats_score || result.ats_before || 0;
  const afterScore = result.optimized_ats_score || result.ats_after || 0;
  const improvement = afterScore - beforeScore;

  const beforeEl = document.getElementById('atsBefore');
  const afterEl = document.getElementById('atsAfter');
  const beforeBar = document.getElementById('atsBeforeBar');
  const afterBar = document.getElementById('atsAfterBar');
  const improvementEl = document.getElementById('atsImprovement');

  if (beforeEl) {
    beforeEl.textContent = `${beforeScore}%`;
    beforeEl.style.color = `var(--accent-${beforeScore >= 70 ? 'warning' : 'danger'})`;
  }
  if (afterEl) {
    afterEl.textContent = `${afterScore}%`;
    afterEl.style.color = `var(--accent-emerald)`;
  }

  // Animate bars
  setTimeout(() => {
    if (beforeBar) {
      beforeBar.style.width = `${beforeScore}%`;
      beforeBar.className = `progress-bar-fill ${scoreClass(beforeScore)}`;
    }
    if (afterBar) {
      afterBar.style.width = `${afterScore}%`;
      afterBar.className = `progress-bar-fill ${scoreClass(afterScore)}`;
    }
  }, 100);

  if (improvementEl) {
    improvementEl.textContent = `+${improvement}% improvement`;
  }

  // Show keywords section
  const keywords = result.keywords_added || result.added_keywords || [];
  const keywordsSection = document.getElementById('keywordsSection');
  const keywordsList = document.getElementById('keywordsList');
  const keywordsCount = document.getElementById('keywordsCount');

  if (keywords.length > 0) {
    toggleVisible(keywordsSection, true);
    if (keywordsCount) keywordsCount.textContent = `${keywords.length} keywords`;
    if (keywordsList) {
      keywordsList.innerHTML = keywords.map((kw) =>
        `<span class="skill-tag added">+ ${escapeHtml(kw)}</span>`
      ).join('');
    }
  }

  // Show optimized resume content
  const optimizedContent = document.getElementById('optimizedResumeContent');
  const optimizedBadge = document.getElementById('optimizedBadge');

  if (optimizedContent) {
    optimizedContent.textContent = result.optimized_resume || result.optimized_text || 'Optimized resume content will appear here.';
  }

  if (optimizedBadge) {
    optimizedBadge.style.display = '';
  }

  // Show download button
  const downloadBtn = document.getElementById('btnDownload');
  if (downloadBtn) {
    toggleVisible(downloadBtn, true);
    downloadBtn.onclick = () => {
      showToast('Download feature coming in Phase 2!', 'info');
    };
  }
}

/* ---------- Utility Helpers ---------- */

function setText(id, value) {
  const el = document.getElementById(id);
  if (el) el.textContent = value || '—';
}

function capitalize(str) {
  if (!str) return '';
  return str.charAt(0).toUpperCase() + str.slice(1).toLowerCase();
}
