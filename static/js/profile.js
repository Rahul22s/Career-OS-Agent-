/* ============================================================
   CareerOS — Profile Page Logic (profile.js)
   ============================================================ */

'use strict';

let currentProfile = null;

/* ---------- Initialize Profile Page ---------- */

document.addEventListener('DOMContentLoaded', () => {
  initDropzone();
  initEditModal();
  loadProfile();
});

/* ---------- Drag & Drop File Upload ---------- */

function initDropzone() {
  const dropzone = document.getElementById('resumeDropzone');
  const fileInput = document.getElementById('resumeFileInput');

  if (!dropzone || !fileInput) return;

  // Prevent default drag behaviors on document
  ['dragenter', 'dragover', 'dragleave', 'drop'].forEach((event) => {
    document.addEventListener(event, (e) => {
      e.preventDefault();
      e.stopPropagation();
    });
  });

  // Highlight dropzone on drag
  ['dragenter', 'dragover'].forEach((event) => {
    dropzone.addEventListener(event, () => {
      dropzone.classList.add('dragover');
    });
  });

  ['dragleave', 'drop'].forEach((event) => {
    dropzone.addEventListener(event, () => {
      dropzone.classList.remove('dragover');
    });
  });

  // Handle file drop
  dropzone.addEventListener('drop', (e) => {
    const files = e.dataTransfer.files;
    if (files.length > 0) {
      handleFileUpload(files[0]);
    }
  });

  // Handle file input change (click to browse)
  fileInput.addEventListener('change', () => {
    if (fileInput.files.length > 0) {
      handleFileUpload(fileInput.files[0]);
    }
  });
}

/* ---------- File Upload Handler ---------- */

async function handleFileUpload(file) {
  // Validate file type
  const allowedTypes = [
    'application/pdf',
    'application/msword',
    'application/vnd.openxmlformats-officedocument.wordprocessingml.document',
    'text/plain',
  ];
  const allowedExtensions = ['.pdf', '.doc', '.docx', '.txt'];
  const ext = '.' + file.name.split('.').pop().toLowerCase();

  if (!allowedTypes.includes(file.type) && !allowedExtensions.includes(ext)) {
    showToast('Please upload a PDF, DOC, DOCX, or TXT file.', 'error');
    return;
  }

  // Validate file size (10MB max)
  if (file.size > 10 * 1024 * 1024) {
    showToast('File size must be under 10MB.', 'error');
    return;
  }

  const dropzone = document.getElementById('resumeDropzone');
  const progressEl = document.getElementById('uploadProgress');
  const successEl = document.getElementById('uploadSuccess');
  const fileNameEl = document.getElementById('uploadFileName');
  const percentEl = document.getElementById('uploadPercent');
  const progressBar = document.getElementById('uploadProgressBar');

  // Show progress
  dropzone.classList.add('uploading');
  toggleVisible(progressEl, true);
  toggleVisible(successEl, false);
  fileNameEl.textContent = file.name;

  // Simulate progress animation
  let progress = 0;
  const progressInterval = setInterval(() => {
    progress = Math.min(progress + Math.random() * 15, 90);
    progressBar.style.width = `${progress}%`;
    percentEl.textContent = `${Math.round(progress)}%`;
  }, 200);

  try {
    const formData = new FormData();
    formData.append('resume', file);

    const result = await api('POST', '/api/profile/upload', formData);

    // Complete progress
    clearInterval(progressInterval);
    progressBar.style.width = '100%';
    percentEl.textContent = '100%';

    // Show success
    setTimeout(() => {
      toggleVisible(progressEl, false);
      toggleVisible(successEl, true);
      dropzone.classList.remove('uploading');
      dropzone.classList.add('success');

      const fileInfoEl = document.getElementById('uploadedFileInfo');
      if (fileInfoEl) {
        fileInfoEl.textContent = `${file.name} • ${formatFileSize(file.size)}`;
      }

      showToast('Resume uploaded and parsed successfully!', 'success');

      // Reload profile data
      loadProfile();
    }, 500);

  } catch (err) {
    clearInterval(progressInterval);
    toggleVisible(progressEl, false);
    dropzone.classList.remove('uploading');
    showToast(`Upload failed: ${err.message}`, 'error');
  }
}

/* ---------- Load Profile Data ---------- */

async function loadProfile() {
  const loadingEl = document.getElementById('profileLoading');
  const emptyEl = document.getElementById('profileEmpty');
  const contentEl = document.getElementById('profileContent');
  const btnReparse = document.getElementById('btnReparse');
  const btnEdit = document.getElementById('btnEditToggle');

  try {
    const data = await api('GET', '/api/profile');

    toggleVisible(loadingEl, false);

    if (!data || (!data.name && !data.email && (!data.skills || data.skills.length === 0))) {
      toggleVisible(emptyEl, true);
      toggleVisible(contentEl, false);
      return;
    }

    currentProfile = data;

    toggleVisible(emptyEl, false);
    toggleVisible(contentEl, true);
    if (btnReparse) btnReparse.style.display = '';
    if (btnEdit) btnEdit.style.display = '';

    // Populate contact info
    setText('profileName', data.name);
    setText('profileEmail', data.email);
    setText('profilePhone', data.phone);
    setText('profileLocation', data.location);
    setText('profileLinkedin', data.linkedin);

    // Populate skills
    renderSkills(data.skills || []);

    // Populate experience
    renderExperience(data.work_experience || data.experience || []);

    // Populate education
    renderEducation(data.education || []);

    // Populate projects
    renderProjects(data.projects || []);

    // Show resume file info card
    showResumeInfo(data);

  } catch (err) {
    console.warn('Failed to load profile:', err.message);
    toggleVisible(loadingEl, false);
    toggleVisible(emptyEl, true);
    toggleVisible(contentEl, false);
  }
}

/* ---------- Render Skills as Tags ---------- */

function renderSkills(skills) {
  const container = document.getElementById('profileSkills');
  if (!container) return;

  if (skills.length === 0) {
    container.innerHTML = '<span class="text-muted text-sm">No skills extracted yet</span>';
    return;
  }

  container.innerHTML = skills.map((skill) => `
    <span class="skill-tag">${escapeHtml(skill)}</span>
  `).join('');
}

/* ---------- Render Experience Timeline ---------- */

function renderExperience(experiences) {
  const container = document.getElementById('profileExperience');
  if (!container) return;

  if (experiences.length === 0) {
    container.innerHTML = '<span class="text-muted text-sm">No experience data extracted yet</span>';
    return;
  }

  container.innerHTML = experiences.map((exp) => `
    <div class="experience-item">
      <h4>${escapeHtml(exp.title || exp.role || 'Untitled Position')}</h4>
      <div class="company-name">${escapeHtml(exp.company || '')}</div>
      <div class="date-range">${escapeHtml(exp.dates || exp.date_range || '')}</div>
      ${exp.description ? `<div class="description">${escapeHtml(exp.description)}</div>` : ''}
      ${exp.highlights && exp.highlights.length > 0 ? `
        <ul style="margin-top:var(--space-2); padding-left:var(--space-5); list-style:disc;">
          ${exp.highlights.map((h) => `<li class="text-sm text-secondary" style="margin-bottom:var(--space-1);">${escapeHtml(h)}</li>`).join('')}
        </ul>
      ` : ''}
    </div>
  `).join('');
}

/* ---------- Render Education ---------- */

function renderEducation(education) {
  const container = document.getElementById('profileEducation');
  if (!container) return;

  if (education.length === 0) {
    container.innerHTML = '<span class="text-muted text-sm">No education data extracted yet</span>';
    return;
  }

  container.innerHTML = education.map((edu) => `
    <div class="experience-item" style="border-left-color: var(--accent-purple);">
      <h4>${escapeHtml(edu.degree || edu.title || 'Degree')}</h4>
      <div class="company-name">${escapeHtml(edu.institution || edu.school || '')}</div>
      <div class="date-range">${escapeHtml(edu.dates || edu.year || '')}</div>
      ${edu.gpa ? `<div class="text-sm text-muted mt-2">GPA: ${escapeHtml(edu.gpa)}</div>` : ''}
    </div>
  `).join('');
}

/* ---------- Render Projects ---------- */

function renderProjects(projects) {
  const container = document.getElementById('profileProjects');
  if (!container) return;

  if (projects.length === 0) {
    container.innerHTML = '<span class="text-muted text-sm">No projects extracted yet</span>';
    return;
  }

  container.innerHTML = projects.map((proj) => `
    <div class="experience-item" style="border-left-color: var(--accent-emerald);">
      <h4>${escapeHtml(proj.name || proj.title || 'Project')}</h4>
      ${proj.description ? `<div class="description">${escapeHtml(proj.description)}</div>` : ''}
      ${proj.technologies && proj.technologies.length > 0 ? `
        <div class="skill-tags mt-2">
          ${proj.technologies.map((t) => `<span class="skill-tag">${escapeHtml(t)}</span>`).join('')}
        </div>
      ` : ''}
    </div>
  `).join('');
}

/* ---------- Show Resume File Info ---------- */

function showResumeInfo(data) {
  const card = document.getElementById('resumeInfoCard');
  if (!card) return;

  if (data.resume_filename || data.resume_file) {
    toggleVisible(card, true);
    setText('resumeFileName', data.resume_filename || data.resume_file || '—');
    setText('resumeUploadDate', data.resume_uploaded_at ? formatDate(data.resume_uploaded_at) : '—');
  }
}

/* ---------- Edit Profile Modal ---------- */

function initEditModal() {
  const btnEdit = document.getElementById('btnEditToggle');
  const btnClose = document.getElementById('editModalClose');
  const btnCancel = document.getElementById('editCancelBtn');
  const btnSave = document.getElementById('editSaveBtn');
  const btnReparse = document.getElementById('btnReparse');

  if (btnEdit) {
    btnEdit.addEventListener('click', () => {
      populateEditForm();
      openModal('editProfileModal');
    });
  }

  if (btnClose) {
    btnClose.addEventListener('click', () => closeModal('editProfileModal'));
  }

  if (btnCancel) {
    btnCancel.addEventListener('click', () => closeModal('editProfileModal'));
  }

  if (btnSave) {
    btnSave.addEventListener('click', saveProfile);
  }

  if (btnReparse) {
    btnReparse.addEventListener('click', reparseResume);
  }
}

function populateEditForm() {
  if (!currentProfile) return;

  const setVal = (id, val) => {
    const el = document.getElementById(id);
    if (el) el.value = val || '';
  };

  setVal('editName', currentProfile.name);
  setVal('editEmail', currentProfile.email);
  setVal('editPhone', currentProfile.phone);
  setVal('editLocation', currentProfile.location);
  setVal('editLinkedin', currentProfile.linkedin);
  setVal('editSkills', (currentProfile.skills || []).join(', '));
}

async function saveProfile() {
  const btn = document.getElementById('editSaveBtn');
  setBtnLoading(btn, true, '💾 Saving…');

  const getVal = (id) => {
    const el = document.getElementById(id);
    return el ? el.value.trim() : '';
  };

  const skillsRaw = getVal('editSkills');
  const skills = skillsRaw
    .split(',')
    .map((s) => s.trim())
    .filter((s) => s.length > 0);

  const updates = {
    name: getVal('editName'),
    email: getVal('editEmail'),
    phone: getVal('editPhone'),
    location: getVal('editLocation'),
    linkedin: getVal('editLinkedin'),
    skills: skills,
  };

  try {
    await api('PUT', '/api/profile', updates);
    showToast('Profile updated successfully!', 'success');
    closeModal('editProfileModal');
    loadProfile();
  } catch (err) {
    showToast(`Failed to save: ${err.message}`, 'error');
  } finally {
    setBtnLoading(btn, false);
  }
}

async function reparseResume() {
  const btn = document.getElementById('btnReparse');
  setBtnLoading(btn, true, '🔄 Parsing…');

  try {
    await api('POST', '/api/profile/reparse');
    showToast('Resume re-parsed successfully!', 'success');
    loadProfile();
  } catch (err) {
    showToast(`Re-parse failed: ${err.message}`, 'error');
  } finally {
    setBtnLoading(btn, false);
  }
}

/* ---------- Helpers ---------- */

function setText(id, value) {
  const el = document.getElementById(id);
  if (el) el.textContent = value || '—';
}

function formatFileSize(bytes) {
  if (bytes === 0) return '0 B';
  const k = 1024;
  const sizes = ['B', 'KB', 'MB', 'GB'];
  const i = Math.floor(Math.log(bytes) / Math.log(k));
  return parseFloat((bytes / Math.pow(k, i)).toFixed(1)) + ' ' + sizes[i];
}
