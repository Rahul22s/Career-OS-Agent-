/* ============================================================
   CareerOS — Dashboard Page Logic (dashboard.js)
   ============================================================ */

'use strict';

const DASHBOARD_REFRESH_INTERVAL = 60000; // 60 seconds

let dashboardRefreshTimer = null;

/* ---------- Initialize Dashboard ---------- */

document.addEventListener('DOMContentLoaded', () => {
  loadDashboardData();
  startAutoRefresh();
});

/* ---------- Load All Dashboard Data ---------- */

async function loadDashboardData() {
  await Promise.all([
    loadStats(),
    loadRecentJobs(),
  ]);
}

/* ---------- Load & Display Stats ---------- */

async function loadStats() {
  try {
    const data = await api('GET', '/api/stats');

    if (data) {
      // Animate stat counters
      const totalJobs = data.total_jobs || 0;
      const avgMatch = data.average_match_score || data.avg_match_score || 0;
      const optimizedResumes = data.optimised_resumes || data.optimized_resumes || 0;
      const activeAgents = data.active_agents || 4;

      animateCounter(document.getElementById('statTotalJobs'), totalJobs, 1200);
      animateCounter(document.getElementById('statAvgMatch'), Math.round(avgMatch), 1200, '%');
      animateCounter(document.getElementById('statResumes'), optimizedResumes, 1200);
      animateCounter(document.getElementById('statAgents'), activeAgents, 800);

      // Update change indicators
      const jobsChange = document.getElementById('statJobsChange');
      if (jobsChange && totalJobs > 0) {
        jobsChange.textContent = `${totalJobs} tracked`;
      }

      const matchChange = document.getElementById('statMatchChange');
      if (matchChange && avgMatch > 0) {
        matchChange.textContent = avgMatch >= 70 ? 'Strong matches' : 'Room to improve';
        matchChange.className = `stat-change ${avgMatch >= 70 ? 'positive' : ''}`;
      }

      const resumesChange = document.getElementById('statResumesChange');
      if (resumesChange) {
        resumesChange.textContent = optimizedResumes > 0 ? `${optimizedResumes} generated` : 'None yet';
      }

      // Update nav badge with job count
      const navBadge = document.getElementById('navJobCount');
      if (navBadge && totalJobs > 0) {
        navBadge.textContent = totalJobs;
        navBadge.style.display = '';
      }
    }
  } catch (err) {
    console.warn('Failed to load stats:', err.message);
    // Show defaults (zeros) — already in HTML
  }
}

/* ---------- Load & Display Recent Jobs ---------- */

async function loadRecentJobs() {
  const loadingEl = document.getElementById('recentJobsLoading');
  const emptyEl = document.getElementById('recentJobsEmpty');
  const tableEl = document.getElementById('recentJobsTable');
  const tbodyEl = document.getElementById('recentJobsBody');

  try {
    const data = await api('GET', '/api/jobs');
    const jobs = (data && data.jobs) || (Array.isArray(data) ? data : []);

    toggleVisible(loadingEl, false);

    if (jobs.length === 0) {
      toggleVisible(emptyEl, true);
      toggleVisible(tableEl, false);
      return;
    }

    toggleVisible(emptyEl, false);
    toggleVisible(tableEl, true);

    // Take up to 5 most recent jobs
    const recentJobs = jobs.slice(0, 5);
    tbodyEl.innerHTML = recentJobs.map((job) => renderJobRow(job)).join('');

    // Update activity feed with real data
    updateActivityFeed(jobs);

  } catch (err) {
    console.warn('Failed to load jobs:', err.message);
    toggleVisible(loadingEl, false);
    toggleVisible(emptyEl, true);
    toggleVisible(tableEl, false);
  }
}

/* ---------- Render a Job Table Row ---------- */

function renderJobRow(job) {
  const matchScore = job.match_score || 0;
  const atsScore = job.ats_score || 0;
  const status = job.status || 'new';

  return `
    <tr class="highlight-new">
      <td class="col-primary">${escapeHtml(job.title || 'Untitled')}</td>
      <td>${escapeHtml(job.company || '—')}</td>
      <td>
        <span class="score-inline ${scoreClass(matchScore)}">${matchScore}%</span>
      </td>
      <td>
        <span class="score-inline ${scoreClass(atsScore)}">${atsScore}%</span>
      </td>
      <td>
        <span class="status-badge ${statusClass(status)}">${capitalize(status)}</span>
      </td>
    </tr>
  `;
}

/* ---------- Update Activity Feed ---------- */

function updateActivityFeed(jobs) {
  const feed = document.getElementById('activityFeed');
  if (!feed || jobs.length === 0) return;

  const activities = [];

  // Add activity items based on job data
  jobs.slice(0, 3).forEach((job) => {
    if (job.match_score) {
      activities.push({
        dot: job.match_score >= 80 ? 'dot-success' : '',
        text: `<strong>Job Matcher</strong> — Analyzed "${escapeHtml(job.title)}" at ${escapeHtml(job.company)}. Match: <strong>${job.match_score}%</strong>`,
        time: timeAgo(job.created_at) || 'Recently',
      });
    }
  });

  // Always show system init
  activities.push({
    dot: 'dot-success',
    text: '<strong>System initialized</strong> — All agents online and ready.',
    time: 'Session start',
  });

  feed.innerHTML = activities.map((a) => `
    <div class="timeline-item">
      <div class="timeline-dot ${a.dot}"></div>
      <div class="timeline-content">${a.text}</div>
      <div class="timeline-time">${a.time}</div>
    </div>
  `).join('');
}

/* ---------- Auto-Refresh ---------- */

function startAutoRefresh() {
  dashboardRefreshTimer = setInterval(() => {
    loadDashboardData();
  }, DASHBOARD_REFRESH_INTERVAL);
}

// Cleanup on page unload
window.addEventListener('beforeunload', () => {
  if (dashboardRefreshTimer) {
    clearInterval(dashboardRefreshTimer);
  }
});

/* ---------- Utility ---------- */

function capitalize(str) {
  if (!str) return '';
  return str.charAt(0).toUpperCase() + str.slice(1).toLowerCase();
}
