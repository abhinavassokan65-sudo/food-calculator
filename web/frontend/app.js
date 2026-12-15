// HealthLens — Standalone Frontend Client for Starlette + SQLite Backend

const SESSION_KEY_STORAGE = 'healthlens_session_api_key';
const ACTIVE_USER_STORAGE = 'healthlens_active_user';

let activeUser = localStorage.getItem(ACTIVE_USER_STORAGE) || 'Me';
let hasServerApiKey = false;
let currentUnitSystem = 'metric';
let currentProfile = null;
let currentTargets = null;
let currentImageData = null; // { base64, mimeType, previewUrl }
let currentAnalysis = null;
let currentAnalysisMode = 'ai_scan';
let sampleMeals = {};
let latestHistoryRows = [];

function todayIsoDate() {
  const now = new Date();
  const offset = now.getTimezoneOffset();
  return new Date(now.getTime() - offset * 60000).toISOString().slice(0, 10);
}

function getBrowserApiKey() {
  return localStorage.getItem(SESSION_KEY_STORAGE)?.trim() || '';
}

async function apiFetch(path, options = {}) {
  const headers = { ...(options.headers || {}) };
  if (!(options.body instanceof FormData) && !headers['Content-Type']) {
    headers['Content-Type'] = 'application/json';
  }
  const browserKey = getBrowserApiKey();
  if (browserKey) headers['x-gemini-key'] = browserKey;

  const res = await fetch(path, { ...options, headers });
  const data = await res.json().catch(() => ({}));
  if (!res.ok) {
    throw new Error(data.error || `Request failed (${res.status})`);
  }
  return data;
}

const els = {
  profileUserInput: document.getElementById('profileUserInput'),
  savedProfilesList: document.getElementById('savedProfilesList'),
  switchProfileBtn: document.getElementById('switchProfileBtn'),
  headerStreakPill: document.getElementById('headerStreakPill'),
  backupBtn: document.getElementById('backupBtn'),
  apiKeyBtn: document.getElementById('apiKeyBtn'),
  apiStatusDot: document.getElementById('apiStatusDot'),
  apiKeyBtnLabel: document.getElementById('apiKeyBtnLabel'),

  tabs: Array.from(document.querySelectorAll('[role="tab"]')),
  panels: Array.from(document.querySelectorAll('[role="tabpanel"]')),

  profileForm: document.getElementById('profileForm'),
  profileSummary: document.getElementById('profileSummary'),
  toggleProfileEditBtn: document.getElementById('toggleProfileEditBtn'),
  unitButtons: document.querySelectorAll('.unit-btn'),
  metricInputs: document.getElementById('metricInputs'),
  imperialInputs: document.getElementById('imperialInputs'),
  heightCm: document.getElementById('heightCm'),
  weightKg: document.getElementById('weightKg'),
  heightFt: document.getElementById('heightFt'),
  heightIn: document.getElementById('heightIn'),
  weightLbs: document.getElementById('weightLbs'),
  ageInput: document.getElementById('ageInput'),
  sexSelect: document.getElementById('sexSelect'),
  activitySelect: document.getElementById('activitySelect'),
  summaryHwText: document.getElementById('summaryHwText'),
  summaryBmiPill: document.getElementById('summaryBmiPill'),
  targetCalories: document.getElementById('targetCalories'),
  targetCarbs: document.getElementById('targetCarbs'),
  targetProtein: document.getElementById('targetProtein'),
  targetFat: document.getElementById('targetFat'),
  dailyVitaminsList: document.getElementById('dailyVitaminsList'),

  dropZone: document.getElementById('dropZone'),
  previewContainer: document.getElementById('previewContainer'),
  uploadPlaceholder: document.getElementById('uploadPlaceholder'),
  foodPreviewImg: document.getElementById('foodPreviewImg'),
  clearPhotoBtn: document.getElementById('clearPhotoBtn'),
  cameraInput: document.getElementById('cameraInput'),
  fileInput: document.getElementById('fileInput'),
  analyzeBtn: document.getElementById('analyzeBtn'),
  scanAlert: document.getElementById('scanAlert'),
  demoChips: document.querySelectorAll('.demo-chip'),

  manualMealForm: document.getElementById('manualMealForm'),
  manualTitle: document.getElementById('manualTitle'),
  manualDate: document.getElementById('manualDate'),
  manualMealType: document.getElementById('manualMealType'),
  manualCalories: document.getElementById('manualCalories'),
  manualCarbs: document.getElementById('manualCarbs'),
  manualProtein: document.getElementById('manualProtein'),
  manualFat: document.getElementById('manualFat'),

  loadingCard: document.getElementById('loadingCard'),
  emptyResultsCard: document.getElementById('emptyResultsCard'),
  resultsCard: document.getElementById('resultsCard'),
  analysisModeBadge: document.getElementById('analysisModeBadge'),
  mealTitle: document.getElementById('mealTitle'),
  mealSummaryNote: document.getElementById('mealSummaryNote'),
  mealCalories: document.getElementById('mealCalories'),
  ringCarb: document.getElementById('ringCarb'),
  ringProt: document.getElementById('ringProt'),
  ringFat: document.getElementById('ringFat'),
  donutMainPct: document.getElementById('donutMainPct'),
  resCarbsVal: document.getElementById('resCarbsVal'),
  resProteinVal: document.getElementById('resProteinVal'),
  resFatVal: document.getElementById('resFatVal'),
  resVitScoreVal: document.getElementById('resVitScoreVal'),
  barCarb: document.getElementById('barCarb'),
  barProt: document.getElementById('barProt'),
  barFat: document.getElementById('barFat'),
  barVit: document.getElementById('barVit'),
  logDateInput: document.getElementById('logDateInput'),
  logMealTypeSelect: document.getElementById('logMealTypeSelect'),
  logMealBtn: document.getElementById('logMealBtn'),
  detectedItemsList: document.getElementById('detectedItemsList'),
  mealVitaminsList: document.getElementById('mealVitaminsList'),
  personalMatchHint: document.getElementById('personalMatchHint'),
  personalMatchGrid: document.getElementById('personalMatchGrid'),

  trackerDateInput: document.getElementById('trackerDateInput'),
  dailyProgressSummary: document.getElementById('dailyProgressSummary'),
  loggedMealsCount: document.getElementById('loggedMealsCount'),
  mealHistoryList: document.getElementById('mealHistoryList'),
  clearLogBtn: document.getElementById('clearLogBtn'),
  quickWaterBtn: document.getElementById('quickWaterBtn'),
  checkinForm: document.getElementById('checkinForm'),
  checkinWeight: document.getElementById('checkinWeight'),
  checkinWater: document.getElementById('checkinWater'),
  checkinSteps: document.getElementById('checkinSteps'),
  checkinMood: document.getElementById('checkinMood'),
  checkinNotes: document.getElementById('checkinNotes'),
  checkinAlert: document.getElementById('checkinAlert'),

  historyWindowSelect: document.getElementById('historyWindowSelect'),
  downloadCsvBtn: document.getElementById('downloadCsvBtn'),
  historyKpiGrid: document.getElementById('historyKpiGrid'),
  caloriesChart: document.getElementById('caloriesChart'),
  macrosWeightChart: document.getElementById('macrosWeightChart'),
  historyTableBody: document.getElementById('historyTableBody'),

  apiKeyDialog: document.getElementById('apiKeyDialog'),
  apiKeyForm: document.getElementById('apiKeyForm'),
  apiKeyInput: document.getElementById('apiKeyInput'),
  apiKeyServerStatus: document.getElementById('apiKeyServerStatus'),
  closeApiDialogBtn: document.getElementById('closeApiDialogBtn'),
  removeApiKeyBtn: document.getElementById('removeApiKeyBtn'),

  backupDialog: document.getElementById('backupDialog'),
  closeBackupDialogBtn: document.getElementById('closeBackupDialogBtn'),
  downloadBackupLink: document.getElementById('downloadBackupLink'),
  restoreFileInput: document.getElementById('restoreFileInput'),
  backupStatusAlert: document.getElementById('backupStatusAlert'),
};

function showScanAlert(message, isInfo = false) {
  els.scanAlert.textContent = message;
  els.scanAlert.classList.toggle('info', isInfo);
  els.scanAlert.classList.remove('hidden');
}

function clearScanAlert() {
  els.scanAlert.classList.add('hidden');
  els.scanAlert.textContent = '';
}

function refreshApiStatus() {
  const ready = hasServerApiKey || Boolean(getBrowserApiKey());
  els.apiStatusDot.classList.toggle('connected', ready);
  els.apiKeyBtnLabel.textContent = ready ? 'API Key Ready' : 'API Key Setup';
  if (hasServerApiKey) {
    els.apiKeyServerStatus.textContent =
      'A GEMINI_API_KEY is configured on the backend server. You can also enter a personal override key below.';
  }
}

// ---------------- Accessible Tabs ----------------

function selectTab(tabName) {
  els.tabs.forEach((tab) => {
    const selected = tab.dataset.tab === tabName;
    tab.setAttribute('aria-selected', String(selected));
    tab.setAttribute('tabindex', selected ? '0' : '-1');
  });
  els.panels.forEach((panel) => {
    const match = panel.id === `panel-${tabName}`;
    panel.hidden = !match;
  });
  if (tabName === 'today') loadTodayTracker();
  if (tabName === 'history') loadHistory();
}

function initTabs() {
  els.tabs.forEach((tab, index) => {
    tab.addEventListener('click', () => selectTab(tab.dataset.tab));
    tab.addEventListener('keydown', (e) => {
      let nextIdx = null;
      if (e.key === 'ArrowRight') nextIdx = (index + 1) % els.tabs.length;
      else if (e.key === 'ArrowLeft') nextIdx = (index - 1 + els.tabs.length) % els.tabs.length;
      else if (e.key === 'Home') nextIdx = 0;
      else if (e.key === 'End') nextIdx = els.tabs.length - 1;
      if (nextIdx !== null) {
        e.preventDefault();
        els.tabs[nextIdx].focus();
        selectTab(els.tabs[nextIdx].dataset.tab);
      }
    });
  });
}

// ---------------- Dialog Light-Dismiss Fallback ----------------

function initDialogs() {
  if (!('closedBy' in HTMLDialogElement.prototype)) {
    const outside = (e, dialog) => {
      const r = dialog.getBoundingClientRect();
      return e.clientX < r.left || e.clientX > r.right || e.clientY < r.top || e.clientY > r.bottom;
    };
    for (const dialog of document.querySelectorAll('dialog[closedby="any"]')) {
      let pressedOutside = false;
      dialog.addEventListener('pointerdown', (e) => { pressedOutside = outside(e, dialog); });
      dialog.addEventListener('pointerup', (e) => { if (pressedOutside && outside(e, dialog)) dialog.close(); });
    }
  }
  for (const dialog of document.querySelectorAll('dialog')) {
    dialog.addEventListener('close', () => { dialog.returnValue = ''; });
  }
}

// ---------------- Profile & Targets ----------------

async function loadProfilesList() {
  const data = await apiFetch('/api/profiles');
  els.savedProfilesList.innerHTML = '';
  for (const p of data.profiles || []) {
    const opt = document.createElement('option');
    opt.value = p.display_name;
    els.savedProfilesList.appendChild(opt);
  }
}

async function loadActiveProfile() {
  const data = await apiFetch(`/api/profile?user=${encodeURIComponent(activeUser)}`);
  currentProfile = data.profile;
  currentTargets = data.targets;
  els.downloadBackupLink.href = `/api/backup?user=${encodeURIComponent(activeUser)}`;
  renderProfile();
}

function renderProfile() {
  if (!currentProfile || !currentTargets) {
    els.profileForm.classList.remove('hidden');
    els.profileSummary.classList.add('hidden');
    els.toggleProfileEditBtn.classList.add('hidden');
    return;
  }

  els.profileForm.classList.add('hidden');
  els.profileSummary.classList.remove('hidden');
  els.toggleProfileEditBtn.classList.remove('hidden');

  els.summaryHwText.textContent = `${Math.round(currentProfile.height_cm)} cm • ${Number(currentProfile.weight_kg).toFixed(1)} kg`;
  els.summaryBmiPill.textContent = `BMI ${currentTargets.bmi} (${currentTargets.bmi_category})`;
  els.targetCalories.textContent = currentTargets.daily_calories.toLocaleString();
  els.targetCarbs.textContent = `${currentTargets.carbs_grams}g`;
  els.targetProtein.textContent = `${currentTargets.protein_grams}g`;
  els.targetFat.textContent = `${currentTargets.fat_grams}g`;

  els.dailyVitaminsList.innerHTML = '';
  const waterChip = document.createElement('span');
  waterChip.className = 'vitamin-chip';
  waterChip.textContent = `Water: ${currentTargets.water_ml.toLocaleString()} ml`;
  els.dailyVitaminsList.appendChild(waterChip);

  for (const vit of currentTargets.vitamins) {
    const chip = document.createElement('span');
    chip.className = 'vitamin-chip';
    chip.textContent = `${vit.name}: ${vit.target}`;
    els.dailyVitaminsList.appendChild(chip);
  }

  els.heightCm.value = currentProfile.height_cm;
  els.weightKg.value = currentProfile.weight_kg;
  els.ageInput.value = currentProfile.age ?? 28;
  els.sexSelect.value = currentProfile.sex ?? 'neutral';
  els.activitySelect.value = String(currentProfile.activity ?? 1.55);

  if (currentAnalysis) renderPersonalComparison(currentAnalysis);
}

// ---------------- Image Upload & Analysis ----------------

async function readImageFileForPreview(file) {
  if (!file || !file.type.startsWith('image/')) {
    throw new Error('Please choose a valid image file (JPEG, PNG, WebP, or camera photo).');
  }
  const dataUrl = await new Promise((resolve, reject) => {
    const reader = new FileReader();
    reader.onload = () => resolve(reader.result);
    reader.onerror = () => reject(new Error('Could not read the selected image file.'));
    reader.readAsDataURL(file);
  });

  const img = await new Promise((resolve, reject) => {
    const el = new Image();
    el.onload = () => resolve(el);
    el.onerror = () => reject(new Error('Image format could not be decoded. Try JPEG or PNG.'));
    el.src = dataUrl;
  });

  const maxDim = 1280;
  let { width, height } = img;
  if (width > maxDim || height > maxDim) {
    const scale = maxDim / Math.max(width, height);
    width = Math.round(width * scale);
    height = Math.round(height * scale);
  }
  const canvas = document.createElement('canvas');
  canvas.width = width;
  canvas.height = height;
  canvas.getContext('2d').drawImage(img, 0, 0, width, height);
  const jpegDataUrl = canvas.toDataURL('image/jpeg', 0.86);
  return { base64: jpegDataUrl.split(',')[1], mimeType: 'image/jpeg', previewUrl: jpegDataUrl };
}

async function handleSelectedFile(file) {
  clearScanAlert();
  try {
    currentImageData = await readImageFileForPreview(file);
    els.foodPreviewImg.src = currentImageData.previewUrl;
    els.previewContainer.classList.remove('hidden');
    els.uploadPlaceholder.classList.add('hidden');
    els.analyzeBtn.disabled = false;
  } catch (err) {
    showScanAlert(err.message);
  }
}

function clearSelectedImage() {
  currentImageData = null;
  els.foodPreviewImg.removeAttribute('src');
  els.previewContainer.classList.add('hidden');
  els.uploadPlaceholder.classList.remove('hidden');
  els.analyzeBtn.disabled = true;
  els.cameraInput.value = '';
  els.fileInput.value = '';
}

function categoryBadgeClass(category) {
  if (category.startsWith('Carbohydrate')) return 'cat-Carbohydrate';
  if (category.startsWith('Protein')) return 'cat-Protein';
  if (category.startsWith('Fat')) return 'cat-Fat';
  if (category.startsWith('Vitamins')) return 'cat-Vitamins';
  return 'cat-Mixed';
}

function updateDonutChart(carbsPct, protPct, fatPct) {
  const radius = 46;
  const circumference = 2 * Math.PI * radius;
  const total = carbsPct + protPct + fatPct || 100;
  const c = (carbsPct / total) * circumference;
  const p = (protPct / total) * circumference;
  const f = (fatPct / total) * circumference;

  els.ringCarb.style.strokeDasharray = `${c} ${circumference}`;
  els.ringCarb.style.strokeDashoffset = '0';
  els.ringProt.style.strokeDasharray = `${p} ${circumference}`;
  els.ringProt.style.strokeDashoffset = `${-c}`;
  els.ringFat.style.strokeDasharray = `${f} ${circumference}`;
  els.ringFat.style.strokeDashoffset = `${-(c + p)}`;
  els.donutMainPct.textContent = `${Math.round(carbsPct + protPct + fatPct)}%`;
}

function renderAnalysis(analysis, mode = 'ai_scan') {
  currentAnalysis = analysis;
  currentAnalysisMode = mode;
  els.loadingCard.classList.add('hidden');
  els.emptyResultsCard.classList.add('hidden');

  if (!analysis.is_food) {
    els.resultsCard.classList.add('hidden');
    els.emptyResultsCard.classList.remove('hidden');
    showScanAlert(analysis.summary_note || 'No food detected in this photo. Please try a clearer meal photo.');
    return;
  }

  els.resultsCard.classList.remove('hidden');
  els.analysisModeBadge.textContent = mode === 'sample' ? 'Sample Meal Preview' : 'AI Vision Analysis';
  els.mealTitle.textContent = analysis.meal_title;
  els.mealSummaryNote.textContent = analysis.summary_note;
  els.mealCalories.textContent = Math.round(analysis.totals.calories_kcal);

  const t = analysis.totals;
  els.resCarbsVal.textContent = `${t.carbs_g.toFixed(1)}g (${Math.round(t.carbs_pct)}%)`;
  els.resProteinVal.textContent = `${t.protein_g.toFixed(1)}g (${Math.round(t.protein_pct)}%)`;
  els.resFatVal.textContent = `${t.fat_g.toFixed(1)}g (${Math.round(t.fat_pct)}%)`;
  els.resVitScoreVal.textContent = `${Math.round(t.vitamin_richness_pct)}%`;

  els.barCarb.style.width = `${Math.min(100, Math.max(0, t.carbs_pct))}%`;
  els.barProt.style.width = `${Math.min(100, Math.max(0, t.protein_pct))}%`;
  els.barFat.style.width = `${Math.min(100, Math.max(0, t.fat_pct))}%`;
  els.barVit.style.width = `${Math.min(100, Math.max(0, t.vitamin_richness_pct))}%`;
  updateDonutChart(t.carbs_pct, t.protein_pct, t.fat_pct);

  els.detectedItemsList.innerHTML = '';
  for (const item of analysis.items || []) {
    const card = document.createElement('div');
    card.className = 'food-item-card';
    card.innerHTML = `
      <div class="food-item-top">
        <span class="food-item-name"></span>
        <span class="cat-badge ${categoryBadgeClass(item.primary_category)}"></span>
      </div>
      <div class="food-portion"></div>
      <div class="food-macros-line"></div>
      <div class="food-vits-line"></div>
    `;
    card.querySelector('.food-item-name').textContent = item.name;
    card.querySelector('.cat-badge').textContent = item.primary_category;
    card.querySelector('.food-portion').textContent = `${item.estimated_portion} • ${Math.round(item.calories_kcal)} kcal`;
    card.querySelector('.food-macros-line').textContent = `Carbs ${item.carbs_g}g • Protein ${item.protein_g}g • Fat ${item.fat_g}g`;
    card.querySelector('.food-vits-line').textContent = `Vitamins: ${(item.key_vitamins || []).join(', ') || 'Trace micronutrients'}`;
    els.detectedItemsList.appendChild(card);
  }

  els.mealVitaminsList.innerHTML = '';
  for (const vit of analysis.vitamins || []) {
    const vCard = document.createElement('div');
    vCard.className = 'vit-card';
    const dv = Math.min(100, Math.max(0, Math.round(vit.daily_value_pct)));
    vCard.innerHTML = `
      <div class="vit-card-top"><span class="vit-name"></span><span class="vit-dv"></span></div>
      <div class="bar-track"><div class="bar-fill fill-vit" style="width:${dv}%"></div></div>
      <div class="vit-source"></div>
    `;
    vCard.querySelector('.vit-name').textContent = vit.name;
    vCard.querySelector('.vit-dv').textContent = `${vit.amount_estimate} (${Math.round(vit.daily_value_pct)}% DV)`;
    vCard.querySelector('.vit-source').textContent = `From ${vit.source_food}`;
    els.mealVitaminsList.appendChild(vCard);
  }

  renderPersonalComparison(analysis);
}

function renderPersonalComparison(analysis) {
  els.personalMatchGrid.innerHTML = '';
  if (!currentProfile || !currentTargets) {
    els.personalMatchHint.textContent = 'Save your height & weight in Step 1 to see exact remaining daily needs.';
    return;
  }
  const t = analysis.totals;
  const rows = [
    { label: 'Calories Covered', val: `${Math.round((t.calories_kcal / currentTargets.daily_calories) * 100)}%`, sub: `${Math.round(t.calories_kcal)} / ${currentTargets.daily_calories} kcal` },
    { label: 'Carbs Covered', val: `${Math.round((t.carbs_g / currentTargets.carbs_grams) * 100)}%`, sub: `${t.carbs_g.toFixed(1)}g / ${currentTargets.carbs_grams}g` },
    { label: 'Protein Covered', val: `${Math.round((t.protein_g / currentTargets.protein_grams) * 100)}%`, sub: `${t.protein_g.toFixed(1)}g / ${currentTargets.protein_grams}g` },
    { label: 'Fat Covered', val: `${Math.round((t.fat_g / currentTargets.fat_grams) * 100)}%`, sub: `${t.fat_g.toFixed(1)}g / ${currentTargets.fat_grams}g` },
  ];
  els.personalMatchHint.textContent = `Based on your ${Math.round(currentProfile.height_cm)} cm / ${Number(currentProfile.weight_kg).toFixed(1)} kg profile:`;
  for (const row of rows) {
    const box = document.createElement('div');
    box.className = 'match-stat';
    box.innerHTML = `<span></span><strong></strong><span class="sub"></span>`;
    box.querySelector('span').textContent = row.label;
    box.querySelector('strong').textContent = row.val;
    box.querySelector('.sub').textContent = row.sub;
    els.personalMatchGrid.appendChild(box);
  }
}

// ---------------- Today's Progress & Check-in ----------------

async function loadTodayTracker() {
  const selectedDate = els.trackerDateInput.value || todayIsoDate();
  const [mealsData, checkinData] = await Promise.all([
    apiFetch(`/api/meals?user=${encodeURIComponent(activeUser)}&date=${encodeURIComponent(selectedDate)}`),
    apiFetch(`/api/checkins?user=${encodeURIComponent(activeUser)}&date=${encodeURIComponent(selectedDate)}`),
  ]);

  const totals = mealsData.totals;
  const targets = mealsData.targets || currentTargets;
  const checkin = checkinData.checkin;
  const waterMl = checkin ? checkin.water_ml : 0;

  els.dailyProgressSummary.innerHTML = '';
  const stats = [
    { label: 'Calories', val: `${Math.round(totals.calories_kcal)} kcal`, pct: targets ? (totals.calories_kcal / targets.daily_calories) * 100 : 0, sub: targets ? `/ ${targets.daily_calories} kcal` : '', color: 'fill-vit' },
    { label: 'Carbs', val: `${totals.carbs_g.toFixed(1)}g`, pct: targets ? (totals.carbs_g / targets.carbs_grams) * 100 : 0, sub: targets ? `/ ${targets.carbs_grams}g` : '', color: 'fill-carb' },
    { label: 'Protein', val: `${totals.protein_g.toFixed(1)}g`, pct: targets ? (totals.protein_g / targets.protein_grams) * 100 : 0, sub: targets ? `/ ${targets.protein_grams}g` : '', color: 'fill-prot' },
    { label: 'Fat', val: `${totals.fat_g.toFixed(1)}g`, pct: targets ? (totals.fat_g / targets.fat_grams) * 100 : 0, sub: targets ? `/ ${targets.fat_grams}g` : '', color: 'fill-fat' },
    { label: 'Water', val: `${waterMl} ml`, pct: targets ? (waterMl / targets.water_ml) * 100 : 0, sub: targets ? `/ ${targets.water_ml} ml` : '', color: 'fill-vit' },
  ];

  for (const s of stats) {
    const box = document.createElement('div');
    box.className = 'match-stat';
    const clamped = Math.min(100, Math.max(0, Math.round(s.pct)));
    box.innerHTML = `<span></span><strong></strong><span class="sub"></span><div class="bar-track"><div class="bar-fill ${s.color}" style="width:${clamped}%"></div></div>`;
    box.querySelector('span').textContent = s.label;
    box.querySelector('strong').textContent = s.val;
    box.querySelector('.sub').textContent = s.sub;
    els.dailyProgressSummary.appendChild(box);
  }

  const meals = mealsData.meals || [];
  els.loggedMealsCount.textContent = `${meals.length} meal${meals.length === 1 ? '' : 's'}`;
  els.mealHistoryList.innerHTML = '';
  if (meals.length === 0) {
    els.mealHistoryList.innerHTML = '<p class="muted-empty">No meals logged for this date yet.</p>';
  } else {
    for (const meal of meals) {
      const row = document.createElement('div');
      row.className = 'history-row';
      row.innerHTML = `
        <div>
          <strong class="h-title"></strong>
          <div class="h-meta"></div>
        </div>
        <button type="button" class="btn btn-danger-ghost btn-sm">Delete</button>
      `;
      row.querySelector('.h-title').textContent = `${meal.title} (${meal.meal_type} • ${meal.logged_time})`;
      row.querySelector('.h-meta').textContent = `${Math.round(meal.calories_kcal)} kcal • C ${Number(meal.carbs_g).toFixed(1)}g • P ${Number(meal.protein_g).toFixed(1)}g • F ${Number(meal.fat_g).toFixed(1)}g`;
      row.querySelector('button').addEventListener('click', async () => {
        await apiFetch(`/api/meals/${meal.id}?user=${encodeURIComponent(activeUser)}`, { method: 'DELETE' });
        await loadTodayTracker();
        await refreshHeaderStreak();
      });
      els.mealHistoryList.appendChild(row);
    }
  }

  els.checkinWeight.value = checkin?.weight_kg ?? currentProfile?.weight_kg ?? '';
  els.checkinWater.value = checkin?.water_ml ?? 0;
  els.checkinSteps.value = checkin?.steps ?? 0;
  els.checkinMood.value = checkin?.mood || 'Balanced';
  els.checkinNotes.value = checkin?.notes || '';
}

async function refreshHeaderStreak() {
  const data = await apiFetch(`/api/history?user=${encodeURIComponent(activeUser)}&days=30`);
  els.headerStreakPill.textContent = `${data.streak || 0}d streak`;
}

// ---------------- History & SVG Charts ----------------

async function loadHistory() {
  const win = els.historyWindowSelect.value;
  const data = await apiFetch(`/api/history?user=${encodeURIComponent(activeUser)}&days=${encodeURIComponent(win)}`);
  const rows = data.history || [];
  latestHistoryRows = rows;
  els.headerStreakPill.textContent = `${data.streak || 0}d streak`;

  const activeMeals = rows.filter((r) => r.meal_count > 0);
  const avgCal = activeMeals.length ? activeMeals.reduce((a, r) => a + r.calories_kcal, 0) / activeMeals.length : 0;
  const avgProt = activeMeals.length ? activeMeals.reduce((a, r) => a + r.protein_g, 0) / activeMeals.length : 0;
  const weightRows = rows.filter((r) => r.weight_kg !== null && r.weight_kg !== undefined);
  const latestWeight = weightRows.length ? `${Number(weightRows[weightRows.length - 1].weight_kg).toFixed(1)} kg` : '—';

  els.historyKpiGrid.innerHTML = '';
  const kpis = [
    { label: 'Days Recorded', val: String(rows.length) },
    { label: 'Current Streak', val: `${data.streak || 0} days` },
    { label: 'Avg Calories', val: `${Math.round(avgCal)} kcal` },
    { label: 'Avg Protein', val: `${avgProt.toFixed(1)}g` },
    { label: 'Latest Weight', val: latestWeight },
  ];
  for (const k of kpis) {
    const box = document.createElement('div');
    box.className = 'match-stat';
    box.innerHTML = `<span></span><strong></strong>`;
    box.querySelector('span').textContent = k.label;
    box.querySelector('strong').textContent = k.val;
    els.historyKpiGrid.appendChild(box);
  }

  renderCalorieSvgChart(rows, data.targets);
  renderMacrosSvgChart(rows);
  renderHistoryTable(rows);
}

function renderCalorieSvgChart(rows, targets) {
  if (!rows.length) {
    els.caloriesChart.innerHTML = '<p class="muted-empty">No history data yet.</p>';
    return;
  }
  const W = 520;
  const H = 200;
  const pad = { top: 18, right: 16, bottom: 28, left: 44 };
  const innerW = W - pad.left - pad.right;
  const innerH = H - pad.top - pad.bottom;
  const targetVal = targets ? targets.daily_calories : 0;
  const maxVal = Math.max(targetVal * 1.15, ...rows.map((r) => r.calories_kcal), 500);
  const barW = Math.max(8, Math.min(34, innerW / rows.length - 6));
  const step = innerW / rows.length;

  let svg = `<svg viewBox="0 0 ${W} ${H}" width="100%" role="img" aria-label="Daily calorie chart">`;
  if (targetVal > 0) {
    const ty = pad.top + innerH - (targetVal / maxVal) * innerH;
    svg += `<line x1="${pad.left}" y1="${ty.toFixed(1)}" x2="${W - pad.right}" y2="${ty.toFixed(1)}" stroke="#0284c7" stroke-dasharray="5 4" stroke-width="1.8" />`;
  }
  rows.forEach((r, i) => {
    const bh = (r.calories_kcal / maxVal) * innerH;
    const x = pad.left + i * step + (step - barW) / 2;
    const y = pad.top + innerH - bh;
    svg += `<rect x="${x.toFixed(1)}" y="${y.toFixed(1)}" width="${barW.toFixed(1)}" height="${bh.toFixed(1)}" rx="4" fill="#0f9f74"><title>${r.log_date}: ${Math.round(r.calories_kcal)} kcal</title></rect>`;
    if (rows.length <= 10 || i === 0 || i === rows.length - 1 || i % Math.ceil(rows.length / 6) === 0) {
      svg += `<text x="${(x + barW / 2).toFixed(1)}" y="${H - 8}" text-anchor="middle" font-size="10" fill="#4b635d">${r.log_date.slice(5)}</text>`;
    }
  });
  svg += `<text x="6" y="${pad.top + 8}" font-size="10" fill="#4b635d">${Math.round(maxVal)}</text>`;
  svg += `<text x="6" y="${pad.top + innerH}" font-size="10" fill="#4b635d">0</text>`;
  svg += `</svg>`;
  els.caloriesChart.innerHTML = svg;
}

function renderMacrosSvgChart(rows) {
  if (!rows.length) {
    els.macrosWeightChart.innerHTML = '<p class="muted-empty">No macro history yet.</p>';
    return;
  }
  const W = 520;
  const H = 200;
  const pad = { top: 18, right: 16, bottom: 28, left: 40 };
  const innerW = W - pad.left - pad.right;
  const innerH = H - pad.top - pad.bottom;
  const maxGrams = Math.max(...rows.map((r) => r.carbs_g + r.protein_g + r.fat_g), 100);
  const barW = Math.max(8, Math.min(34, innerW / rows.length - 6));
  const step = innerW / rows.length;

  let svg = `<svg viewBox="0 0 ${W} ${H}" width="100%" role="img" aria-label="Daily macros stacked chart">`;
  rows.forEach((r, i) => {
    const x = pad.left + i * step + (step - barW) / 2;
    const hCarb = (r.carbs_g / maxGrams) * innerH;
    const hProt = (r.protein_g / maxGrams) * innerH;
    const hFat = (r.fat_g / maxGrams) * innerH;

    const yCarb = pad.top + innerH - hCarb;
    const yProt = yCarb - hProt;
    const yFat = yProt - hFat;

    svg += `<rect x="${x.toFixed(1)}" y="${yCarb.toFixed(1)}" width="${barW.toFixed(1)}" height="${hCarb.toFixed(1)}" fill="#f59e0b"><title>${r.log_date} Carbs: ${r.carbs_g}g</title></rect>`;
    svg += `<rect x="${x.toFixed(1)}" y="${yProt.toFixed(1)}" width="${barW.toFixed(1)}" height="${hProt.toFixed(1)}" fill="#10b981"><title>${r.log_date} Protein: ${r.protein_g}g</title></rect>`;
    svg += `<rect x="${x.toFixed(1)}" y="${yFat.toFixed(1)}" width="${barW.toFixed(1)}" height="${hFat.toFixed(1)}" fill="#6366f1"><title>${r.log_date} Fat: ${r.fat_g}g</title></rect>`;

    if (rows.length <= 10 || i === 0 || i === rows.length - 1 || i % Math.ceil(rows.length / 6) === 0) {
      svg += `<text x="${(x + barW / 2).toFixed(1)}" y="${H - 8}" text-anchor="middle" font-size="10" fill="#4b635d">${r.log_date.slice(5)}</text>`;
    }
  });
  svg += `<text x="6" y="${pad.top + 8}" font-size="10" fill="#4b635d">${Math.round(maxGrams)}g</text>`;
  svg += `</svg>`;
  els.macrosWeightChart.innerHTML = svg;
}

function renderHistoryTable(rows) {
  els.historyTableBody.innerHTML = '';
  const ordered = [...rows].reverse();
  if (!ordered.length) {
    const tr = document.createElement('tr');
    tr.innerHTML = `<td colspan="10">No progress entries recorded yet.</td>`;
    els.historyTableBody.appendChild(tr);
    return;
  }
  for (const r of ordered) {
    const tr = document.createElement('tr');
    const cells = [
      { tag: 'th', label: 'Date', val: r.log_date },
      { tag: 'td', label: 'Meals', val: String(r.meal_count) },
      { tag: 'td', label: 'Calories', val: `${Math.round(r.calories_kcal)} kcal` },
      { tag: 'td', label: 'Carbs', val: `${r.carbs_g.toFixed(1)}g` },
      { tag: 'td', label: 'Protein', val: `${r.protein_g.toFixed(1)}g` },
      { tag: 'td', label: 'Fat', val: `${r.fat_g.toFixed(1)}g` },
      { tag: 'td', label: 'Weight', val: r.weight_kg != null ? `${Number(r.weight_kg).toFixed(1)} kg` : '—' },
      { tag: 'td', label: 'Water', val: `${r.water_ml} ml` },
      { tag: 'td', label: 'Steps', val: String(r.steps) },
      { tag: 'td', label: 'Mood', val: r.mood || '—' },
    ];
    for (const c of cells) {
      const cell = document.createElement(c.tag);
      if (c.tag === 'td') cell.dataset.label = c.label;
      cell.textContent = c.val;
      tr.appendChild(cell);
    }
    els.historyTableBody.appendChild(tr);
  }
}

// ---------------- Event Wiring ----------------

function initEvents() {
  els.profileUserInput.value = activeUser;
  els.switchProfileBtn.addEventListener('click', async () => {
    const val = els.profileUserInput.value.trim() || 'Me';
    activeUser = val;
    localStorage.setItem(ACTIVE_USER_STORAGE, activeUser);
    await loadActiveProfile();
    await refreshHeaderStreak();
    await loadTodayTracker();
    await loadHistory();
  });

  els.unitButtons.forEach((btn) => {
    btn.addEventListener('click', () => {
      currentUnitSystem = btn.dataset.unit;
      els.unitButtons.forEach((b) => b.classList.toggle('active', b === btn));
      els.metricInputs.classList.toggle('hidden', currentUnitSystem !== 'metric');
      els.imperialInputs.classList.toggle('hidden', currentUnitSystem !== 'imperial');
    });
  });

  els.profileForm.addEventListener('submit', async (e) => {
    e.preventDefault();
    let heightCm;
    let weightKg;
    if (currentUnitSystem === 'metric') {
      heightCm = parseFloat(els.heightCm.value);
      weightKg = parseFloat(els.weightKg.value);
    } else {
      heightCm = ((parseFloat(els.heightFt.value) || 0) * 12 + (parseFloat(els.heightIn.value) || 0)) * 2.54;
      weightKg = parseFloat(els.weightLbs.value) * 0.45359237;
    }
    try {
      clearScanAlert();
      const data = await apiFetch('/api/profile', {
        method: 'PUT',
        body: JSON.stringify({
          user: activeUser,
          display_name: activeUser,
          height_cm: heightCm,
          weight_kg: weightKg,
          age: parseInt(els.ageInput.value, 10) || 28,
          sex: els.sexSelect.value,
          activity: parseFloat(els.activitySelect.value) || 1.55,
          unit_system: currentUnitSystem,
        }),
      });
      currentProfile = data.profile;
      currentTargets = data.targets;
      renderProfile();
      await loadProfilesList();
    } catch (err) {
      showScanAlert(err.message);
    }
  });

  els.toggleProfileEditBtn.addEventListener('click', () => {
    els.profileSummary.classList.add('hidden');
    els.profileForm.classList.remove('hidden');
  });

  els.cameraInput.addEventListener('change', (e) => {
    if (e.target.files?.[0]) handleSelectedFile(e.target.files[0]);
  });
  els.fileInput.addEventListener('change', (e) => {
    if (e.target.files?.[0]) handleSelectedFile(e.target.files[0]);
  });
  els.clearPhotoBtn.addEventListener('click', clearSelectedImage);

  els.dropZone.addEventListener('dragover', (e) => { e.preventDefault(); els.dropZone.classList.add('drag-over'); });
  els.dropZone.addEventListener('dragleave', () => els.dropZone.classList.remove('drag-over'));
  els.dropZone.addEventListener('drop', (e) => {
    e.preventDefault();
    els.dropZone.classList.remove('drag-over');
    if (e.dataTransfer?.files?.[0]) handleSelectedFile(e.dataTransfer.files[0]);
  });
  window.addEventListener('paste', (e) => {
    const file = e.clipboardData?.files?.[0];
    if (file && file.type.startsWith('image/')) handleSelectedFile(file);
  });

  els.analyzeBtn.addEventListener('click', async () => {
    if (!currentImageData) return;
    if (!hasServerApiKey && !getBrowserApiKey()) {
      showScanAlert('Please add a Gemini API key in API Key Setup, or try a Sample Meal below.', true);
      els.apiKeyDialog.showModal();
      return;
    }

    clearScanAlert();
    els.emptyResultsCard.classList.add('hidden');
    els.resultsCard.classList.add('hidden');
    els.loadingCard.classList.remove('hidden');
    els.analyzeBtn.disabled = true;

    try {
      const data = await apiFetch('/api/analyze', {
        method: 'POST',
        body: JSON.stringify({
          image_base64: currentImageData.base64,
          mime_type: currentImageData.mimeType,
        }),
      });
      renderAnalysis(data.analysis, 'ai_scan');
    } catch (err) {
      els.loadingCard.classList.add('hidden');
      els.emptyResultsCard.classList.remove('hidden');
      showScanAlert(err.message);
    } finally {
      els.analyzeBtn.disabled = !currentImageData;
    }
  });

  els.demoChips.forEach((chip) => {
    chip.addEventListener('click', () => {
      clearScanAlert();
      const sample = sampleMeals[chip.dataset.sample];
      if (sample) renderAnalysis(sample, 'sample');
    });
  });

  els.logMealBtn.addEventListener('click', async () => {
    if (!currentAnalysis) return;
    const logDate = els.logDateInput.value || todayIsoDate();
    const timeStr = new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit', hour12: false });
    await apiFetch('/api/meals', {
      method: 'POST',
      body: JSON.stringify({
        user: activeUser,
        log_date: logDate,
        logged_time: timeStr,
        meal_type: els.logMealTypeSelect.value,
        title: currentAnalysis.meal_title,
        summary_note: currentAnalysis.summary_note,
        calories_kcal: currentAnalysis.totals.calories_kcal,
        carbs_g: currentAnalysis.totals.carbs_g,
        protein_g: currentAnalysis.totals.protein_g,
        fat_g: currentAnalysis.totals.fat_g,
        vitamin_richness_pct: currentAnalysis.totals.vitamin_richness_pct,
        items: currentAnalysis.items,
        vitamins: currentAnalysis.vitamins,
        source: currentAnalysisMode,
      }),
    });
    showScanAlert(`Saved "${currentAnalysis.meal_title}" to ${logDate}!`, true);
    await refreshHeaderStreak();
  });

  els.manualMealForm.addEventListener('submit', async (e) => {
    e.preventDefault();
    const title = els.manualTitle.value.trim();
    if (!title) return;
    const logDate = els.manualDate.value || todayIsoDate();
    const timeStr = new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit', hour12: false });
    await apiFetch('/api/meals', {
      method: 'POST',
      body: JSON.stringify({
        user: activeUser,
        log_date: logDate,
        logged_time: timeStr,
        meal_type: els.manualMealType.value,
        title,
        calories_kcal: parseFloat(els.manualCalories.value) || 0,
        carbs_g: parseFloat(els.manualCarbs.value) || 0,
        protein_g: parseFloat(els.manualProtein.value) || 0,
        fat_g: parseFloat(els.manualFat.value) || 0,
        source: 'manual',
      }),
    });
    els.manualTitle.value = '';
    showScanAlert(`Added "${title}" to ${logDate}!`, true);
    await refreshHeaderStreak();
  });

  els.trackerDateInput.addEventListener('change', loadTodayTracker);
  els.clearLogBtn.addEventListener('click', async () => {
    const selectedDate = els.trackerDateInput.value || todayIsoDate();
    await apiFetch(`/api/meals?user=${encodeURIComponent(activeUser)}&date=${encodeURIComponent(selectedDate)}`, {
      method: 'DELETE',
    });
    await loadTodayTracker();
    await refreshHeaderStreak();
  });

  els.quickWaterBtn.addEventListener('click', async () => {
    const selectedDate = els.trackerDateInput.value || todayIsoDate();
    const nextWater = (parseInt(els.checkinWater.value, 10) || 0) + 250;
    await apiFetch('/api/checkins', {
      method: 'PUT',
      body: JSON.stringify({
        user: activeUser,
        log_date: selectedDate,
        weight_kg: els.checkinWeight.value ? parseFloat(els.checkinWeight.value) : null,
        water_ml: nextWater,
        steps: parseInt(els.checkinSteps.value, 10) || 0,
        mood: els.checkinMood.value,
        notes: els.checkinNotes.value,
      }),
    });
    await loadTodayTracker();
    await refreshHeaderStreak();
  });

  els.checkinForm.addEventListener('submit', async (e) => {
    e.preventDefault();
    const selectedDate = els.trackerDateInput.value || todayIsoDate();
    await apiFetch('/api/checkins', {
      method: 'PUT',
      body: JSON.stringify({
        user: activeUser,
        log_date: selectedDate,
        weight_kg: els.checkinWeight.value ? parseFloat(els.checkinWeight.value) : null,
        water_ml: parseInt(els.checkinWater.value, 10) || 0,
        steps: parseInt(els.checkinSteps.value, 10) || 0,
        mood: els.checkinMood.value,
        notes: els.checkinNotes.value,
      }),
    });
    els.checkinAlert.textContent = `Saved check-in for ${selectedDate}!`;
    els.checkinAlert.classList.remove('hidden');
    await loadTodayTracker();
    await refreshHeaderStreak();
  });

  els.historyWindowSelect.addEventListener('change', loadHistory);
  els.downloadCsvBtn.addEventListener('click', () => {
    const headers = ['log_date', 'meal_count', 'calories_kcal', 'carbs_g', 'protein_g', 'fat_g', 'weight_kg', 'water_ml', 'steps', 'mood'];
    const lines = [headers.join(',')];
    for (const r of latestHistoryRows) {
      lines.push(headers.map((h) => JSON.stringify(r[h] ?? '')).join(','));
    }
    const blob = new Blob([lines.join('\n')], { type: 'text/csv;charset=utf-8' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = `healthlens-progress-${activeUser}.csv`;
    a.click();
    URL.revokeObjectURL(url);
  });

  // API Key Dialog
  els.apiKeyBtn.addEventListener('click', () => {
    els.apiKeyInput.value = getBrowserApiKey();
    els.apiKeyDialog.showModal();
  });
  els.closeApiDialogBtn.addEventListener('click', () => els.apiKeyDialog.close());
  els.removeApiKeyBtn.addEventListener('click', () => {
    localStorage.removeItem(SESSION_KEY_STORAGE);
    els.apiKeyInput.value = '';
    refreshApiStatus();
    els.apiKeyDialog.close();
  });
  els.apiKeyForm.addEventListener('submit', (e) => {
    e.preventDefault();
    const val = els.apiKeyInput.value.trim();
    if (val) localStorage.setItem(SESSION_KEY_STORAGE, val);
    else localStorage.removeItem(SESSION_KEY_STORAGE);
    refreshApiStatus();
    clearScanAlert();
    els.apiKeyDialog.close();
  });

  // Backup Dialog
  els.backupBtn.addEventListener('click', () => {
    els.backupStatusAlert.classList.add('hidden');
    els.backupDialog.showModal();
  });
  els.closeBackupDialogBtn.addEventListener('click', () => els.backupDialog.close());
  els.restoreFileInput.addEventListener('change', async (e) => {
    const file = e.target.files?.[0];
    if (!file) return;
    try {
      const payload = JSON.parse(await file.text());
      const res = await apiFetch(`/api/backup/import?user=${encodeURIComponent(activeUser)}`, {
        method: 'POST',
        body: JSON.stringify(payload),
      });
      els.backupStatusAlert.textContent = `Restored ${res.imported.meals_imported} meals and ${res.imported.checkins_imported} check-ins.`;
      els.backupStatusAlert.classList.remove('hidden');
      await loadActiveProfile();
      await refreshHeaderStreak();
    } catch (err) {
      els.backupStatusAlert.textContent = `Restore failed: ${err.message}`;
      els.backupStatusAlert.classList.remove('hidden');
    }
  });
}

async function initApp() {
  const today = todayIsoDate();
  els.logDateInput.value = today;
  els.manualDate.value = today;
  els.trackerDateInput.value = today;

  initTabs();
  initDialogs();
  initEvents();

  const [health, samples] = await Promise.all([
    apiFetch('/api/health'),
    apiFetch('/api/samples'),
  ]);
  hasServerApiKey = Boolean(health.has_server_api_key);
  sampleMeals = samples.samples || {};
  refreshApiStatus();

  await Promise.all([loadProfilesList(), loadActiveProfile(), refreshHeaderStreak()]);
}

initApp().catch((err) => showScanAlert(`Startup error: ${err.message}`));
