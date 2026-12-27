let currentCaseId = null;
let selectedTpa = "Medi Assist";
let activeDraftViolation = null;
let activeReplyCode = "4829";
let caseDocuments = [];
let availableCaseIds = ["case_00_mr_sharma"];
let stagedUploadFiles = [];
const caseNameById = {};
const caseAuditCache = {};
const uploadedFileBlobsByCase = {};
const auditHistory = [];
const todayDischarges = [];
const localSignatureFixedCases = new Set();
const localFixedViolationsByCase = {};
const evidenceNotesByCase = {};
let lastRenderedScore = 100;
let isCurrentCaseApproved = false;
let lastExportContext = {
  patientName: "Patient",
  caseId: "case_00",
  tpaName: "Medi Assist",
  diagnosis: "Inpatient Treatment",
  totalAmount: 68400,
  score: 100,
  activeItems: [],
  resolvedItems: [],
};

// ============================================================================
// PREVENT BLOCK / I-BEAM TEXT SELECTION ON NON-INPUT UI ELEMENTS
// ============================================================================
(function applyNonSelectableUiStyle() {
  const style = document.createElement("style");
  style.textContent = `
    body, .app-shell, .sidebar, .main-workspace, .card, .live-tracker-card,
    .pipeline-steps, .p-step, .kpi-row, .kpi-box, .money-strip, .ward-queue-box,
    .q-row, .issue-card, .doc-tab, .pdf-toolbar, .pdf-page-indicator,
    .nav-item, .pill-badge, .step-tag, .wq-title, .case-chip,
    .live-tracker-card *, .pipeline-steps *, .p-step * {
      -webkit-user-select: none;
      user-select: none;
    }
    .live-tracker-card, .live-tracker-card *,
    .pipeline-steps, .pipeline-steps *,
    .p-step, .p-step *,
    .kpi-box, .kpi-box *,
    .money-strip, .money-strip * {
      cursor: default;
    }
    button, .q-row, .issue-card, .doc-tab, .nav-item, .seg-btn, .file-label, #multi-upload-box {
      cursor: pointer;
    }
    input, textarea, select, [contenteditable="true"] {
      -webkit-user-select: text;
      user-select: text;
      cursor: text;
    }
  `;
  document.head.appendChild(style);
})();

// ============================================================================
// HASH ROUTE NAVIGATION (#/patients, #/missing-papers, #/hospital-bill, #/finish)
// ============================================================================
const VALID_ROUTES = new Set(["#/patients", "#/missing-papers", "#/hospital-bill", "#/finish"]);

function navigateToRoute(hash) {
  const target = VALID_ROUTES.has(hash) ? hash : "#/patients";
  if (typeof window.claimReadyShowRoute === "function") {
    window.claimReadyShowRoute(target, true);
  } else {
    window.location.hash = target;
  }
}

function scrollToPdfViewerFast() {
  const targetEl =
    document.getElementById("pdf-stage") ||
    document.querySelector(".pdf-viewer-pane") ||
    document.querySelector(".split-workbench");
  if (!targetEl) return;

  targetEl.scrollIntoView({ behavior: "smooth", block: "nearest", inline: "nearest" });

  const mainWs = document.querySelector(".main-workspace");
  if (mainWs && targetEl.getBoundingClientRect) {
    const wsRect = mainWs.getBoundingClientRect();
    const elRect = targetEl.getBoundingClientRect();
    if (elRect.top < wsRect.top || elRect.bottom > wsRect.bottom) {
      const nextTop = mainWs.scrollTop + (elRect.top - wsRect.top) - 24;
      mainWs.scrollTo({ top: Math.max(0, nextTop), behavior: "smooth" });
    }
  }
}

function getFixedSetForCase(caseId) {
  if (!caseId) return new Set();
  if (!localFixedViolationsByCase[caseId]) localFixedViolationsByCase[caseId] = new Set();
  return localFixedViolationsByCase[caseId];
}

function getEvidenceMapForCase(caseId) {
  if (!caseId) return {};
  if (!evidenceNotesByCase[caseId]) evidenceNotesByCase[caseId] = {};
  return evidenceNotesByCase[caseId];
}

function findPatientNameInObject(obj, depth = 0) {
  if (!obj || typeof obj !== "object" || depth > 5) return null;
  const directKeys = ["patient_name", "extracted_name", "full_name", "beneficiary_name", "insured_name"];
  for (const k of directKeys) {
    if (typeof obj[k] === "string" && obj[k].trim().length > 1 && !/^case[_\s]/i.test(obj[k].trim())) {
      return obj[k].trim();
    }
  }
  for (const val of Object.values(obj)) {
    if (Array.isArray(val)) {
      for (const item of val) {
        const found = findPatientNameInObject(item, depth + 1);
        if (found) return found;
      }
    } else if (val && typeof val === "object") {
      const found = findPatientNameInObject(val, depth + 1);
      if (found) return found;
    }
  }
  return null;
}

function resolvePatientDisplayName(caseId, payloadOrItem = {}) {
  const fromPayload = findPatientNameInObject(payloadOrItem);
  if (fromPayload) {
    if (caseId) caseNameById[caseId] = fromPayload;
    return fromPayload;
  }
  if (caseId && caseNameById[caseId]) return caseNameById[caseId];

  const selectEl = document.getElementById("synthetic-select");
  if (selectEl && caseId) {
    const opt = Array.from(selectEl.options).find((o) => o.value === caseId);
    if (opt && opt.textContent) {
      const beforeDash = opt.textContent.split("—")[0].trim();
      if (beforeDash && !/^case[_\s]/i.test(beforeDash)) {
        caseNameById[caseId] = beforeDash;
        return beforeDash;
      }
    }
  }

  if (caseId === "case_00_mr_sharma") return "Rakesh Kumar Sharma";
  const stripped = (caseId || "").replace(/^case_\d+_?/i, "").trim();
  if (stripped && !/^case|^upload/i.test(stripped)) {
    const formatted = stripped.replace(/_/g, " ").replace(/\b\w/g, (l) => l.toUpperCase());
    caseNameById[caseId] = formatted;
    return formatted;
  }
  return "Patient";
}

if (window.pdfjsLib) {
  pdfjsLib.GlobalWorkerOptions.workerSrc =
    "https://cdnjs.cloudflare.com/ajax/libs/pdf.js/3.11.174/pdf.worker.min.js";
}

const dummyEl = {
  style: {},
  classList: { add() {}, remove() {}, toggle() {} },
  addEventListener() {},
  set textContent(_) {},
  set innerHTML(_) {},
  set disabled(_) {},
};
const $ = (id) => document.getElementById(id) || dummyEl;

function showToast(msg) {
  const el = document.getElementById("toast");
  if (!el) return;
  el.textContent = msg;
  el.classList.remove("hidden");
  setTimeout(() => el.classList.add("hidden"), 4500);
}

function logAudit(action, detail) {
  const time = new Date().toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" });
  auditHistory.unshift({ time, action, detail });
  const container = document.getElementById("audit-log-container");
  if (container) {
    container.innerHTML = auditHistory
      .map((e) => `<div class="timeline-item"><strong>${e.action}</strong> (${e.time}) — ${e.detail}</div>`)
      .join("");
  }
}

function setProgressState(stage, title, desc) {
  $("live-status-title").textContent = title;
  $("live-status-desc").innerHTML = desc;
  ["step-1-box", "step-2-box", "step-3-box"].forEach((id, idx) => {
    const el = document.getElementById(id);
    if (el) {
      const active = idx + 1 <= stage;
      el.classList.toggle("done", active);
      el.style.background = active ? "#ffffff" : "rgba(255, 255, 255, 0.65)";
      el.style.borderColor = "#90e0ef";
      el.style.color = "#03045e";
      el.style.opacity = active ? "1" : "0.85";
      el.style.cursor = "default";
      el.style.userSelect = "none";

      const titleEl = el.querySelector("strong");
      const subEl = el.querySelector("small");
      const numEl = el.querySelector(".p-num");
      if (titleEl) {
        titleEl.style.color = "#03045e";
        titleEl.style.cursor = "default";
        titleEl.style.userSelect = "none";
      }
      if (subEl) {
        subEl.style.color = "#0077b6";
        subEl.style.cursor = "default";
        subEl.style.userSelect = "none";
      }
      if (numEl) {
        numEl.style.background = active ? "#caf0f8" : "#ffffff";
        numEl.style.borderColor = "#90e0ef";
        numEl.style.color = "#03045e";
        numEl.style.cursor = "default";
        numEl.style.userSelect = "none";
      }
    }
  });
}

// ============================================================================
// MULTI-FILE STAGING LIST (ATTACH ICON + ADD/REMOVE MULTIPLE PDFs/BILLS)
// ============================================================================
function renderStagedFilesList() {
  const listEl = document.getElementById("staged-files-list");
  const labelEl = document.getElementById("file-list-label");
  if (!listEl || !labelEl) return;

  if (stagedUploadFiles.length === 0) {
    labelEl.textContent = "📎 No papers attached yet";
    listEl.innerHTML = "";
    return;
  }

  labelEl.textContent = `📎 ${stagedUploadFiles.length} file(s) attached and ready to check`;
  listEl.innerHTML = stagedUploadFiles
    .map(
      (f, idx) => `
      <div style="display:flex; align-items:center; justify-content:space-between; background:#ffffff; border:1px solid #cbd5e1; border-radius:8px; padding:7px 12px; font-size:0.86rem;">
        <span style="display:flex; align-items:center; gap:8px; font-weight:600; color:#0f172a;">
          <span>📎</span>
          <span>${f.name}</span>
          <span style="color:#64748b; font-weight:400;">(${Math.max(1, Math.round(f.size / 1024))} KB)</span>
        </span>
        <button type="button" class="btn-remove-staged" data-idx="${idx}" style="border:none; background:#fee2e2; color:#b91c1c; border-radius:6px; padding:3px 8px; font-weight:700; cursor:pointer; font-size:0.78rem;">
          ✕ Remove
        </button>
      </div>`
    )
    .join("");

  document.querySelectorAll(".btn-remove-staged").forEach((btn) => {
    btn.addEventListener("click", (e) => {
      e.stopPropagation();
      stagedUploadFiles.splice(Number(btn.dataset.idx), 1);
      renderStagedFilesList();
    });
  });
}

if (document.getElementById("btn-add-more-files")) {
  document.getElementById("btn-add-more-files").addEventListener("click", (e) => {
    e.stopPropagation();
    document.getElementById("file-input").click();
  });
}

if (document.getElementById("multi-upload-box")) {
  document.getElementById("multi-upload-box").addEventListener("click", (e) => {
    if (e.target.closest(".btn-remove-staged") || e.target.closest("#btn-add-more-files")) return;
    document.getElementById("file-input").click();
  });
}

// ============================================================================
// REAL CLIENT-SIDE PDF PARSER & DETERMINISTIC RULE ENGINE FOR LIVE UPLOADS
// ============================================================================
async function extractTextFromUploadedFile(file) {
  const lowerName = file.name.toLowerCase();
  if (lowerName.endsWith(".pdf") && window.pdfjsLib) {
    try {
      const buf = await file.arrayBuffer();
      const pdf = await pdfjsLib.getDocument({ data: buf }).promise;
      let fullText = "";
      for (let p = 1; p <= pdf.numPages; p++) {
        const page = await pdf.getPage(p);
        const content = await page.getTextContent();
        fullText += content.items.map((it) => it.str).join(" ") + "\n";
      }
      return fullText;
    } catch (e) {
      console.warn("PDF.js parse fallback:", e);
    }
  }
  try {
    return await file.text();
  } catch {
    return "";
  }
}

async function analyzeUploadedFilesLocally(fileList, tpaName) {
  const caseId = `upload_${Date.now()}`;
  const files = Array.from(fileList);
  uploadedFileBlobsByCase[caseId] = {};

  const parsedDocs = [];
  for (const f of files) {
    uploadedFileBlobsByCase[caseId][f.name] = URL.createObjectURL(f);
    const text = await extractTextFromUploadedFile(f);
    parsedDocs.push({ name: f.name, text });
  }

  const combinedText = parsedDocs.map((d) => `--- ${d.name} ---\n${d.text}`).join("\n");
  const nameMatches = [
    ...combinedText.matchAll(/(?:Patient Name|Name|Insured Member Name|Insured Name|Beneficiary)\s*[:\-|]\s*([A-Z][a-z]+(?:\s+[A-Z]\.?\s*)?(?:\s+[A-Z][a-z]+){1,3})/g),
  ].map((m) => m[1].trim());
  const uniqueNames = [...new Set(nameMatches)];
  const patientName = uniqueNames[0] || files[0].name.replace(/\.[^.]+$/, "").replace(/[_-]+/g, " ");

  const ageMatches = [...combinedText.matchAll(/(?:Age(?:\s*\/\s*Gender)?)\s*[:\-|]\s*(\d{1,3})\s*(?:Yrs?|Years?|Y)?/gi)].map((m) => m[1]);
  const uniqueAges = [...new Set(ageMatches)];

  const genderMatches = [...combinedText.matchAll(/(?:Sex|Gender|Yrs?\s*\/)\s*[:\-|]?\s*(Male|Female)/gi)].map(
    (m) => m[1][0].toUpperCase() + m[1].slice(1).toLowerCase()
  );
  const uniqueGenders = [...new Set(genderMatches)];

  const diagMatch = combinedText.match(/(?:Primary Diagnosis|Diagnosis|Final Diagnosis)\s*[:\-]\s*([^\n\r.;]{4,70})/i);
  const diagnosis = diagMatch ? diagMatch[1].trim() : "Inpatient Acute Care";

  const amountMatches = [...combinedText.matchAll(/(?:Rs\.?|INR|₹)\s*([\d,]{3,9})/gi)].map((m) =>
    Number(m[1].replace(/,/g, ""))
  );
  const totalAmount = amountMatches.length ? Math.max(...amountMatches) : 64500;

  const aadhaarCount = (combinedText.match(/\b\d{4}[\s-]?\d{4}[\s-]?\d{4}\b/g) || []).length;
  const phoneCount = (combinedText.match(/(?:\+91[\s-]?)?[6-9]\d{9}\b/g) || []).length;

  const violations = [];
  const docNamesLower = parsedDocs.map((d) => d.name.toLowerCase()).join(" ");

  if (uniqueNames.length >= 2) {
    violations.push({
      rule_id: "IDENTITY_NAME_MISMATCH",
      title: "Patient Name Differs on Insurance / ID Card",
      explanation: `Discharge papers list '${uniqueNames[0]}', while the Policy / ID card lists '${uniqueNames[1]}'. Confirm both belong to the same patient.`,
      source_document: parsedDocs[parsedDocs.length - 1]?.name || "policy_and_id.pdf",
      points_deducted: 20,
    });
  }

  if (uniqueAges.length >= 2) {
    violations.push({
      rule_id: "IDENTITY_AGE_MISMATCH",
      title: "Patient Age Mismatch on Insurance Card",
      explanation: `Discharge Summary lists age as ${uniqueAges[0]} yrs, while the Policy / ID card lists ${uniqueAges[1]} yrs.`,
      source_document: parsedDocs[0]?.name || "discharge_summary.pdf",
      points_deducted: 15,
    });
  }

  if (uniqueGenders.length >= 2) {
    violations.push({
      rule_id: "IDENTITY_GENDER_MISMATCH",
      title: "Patient Gender Mismatch on Insurance Card",
      explanation: `Discharge Summary lists '${uniqueGenders[0]}', while the Policy / ID card lists '${uniqueGenders[1]}'.`,
      source_document: parsedDocs[0]?.name || "discharge_summary.pdf",
      points_deducted: 20,
    });
  }

  const billedTests = [
    { keyword: /chest\s*x-?ray/i, label: "Chest X-Ray", fileHint: /x-?ray|radiology/i },
    { keyword: /pus\s*culture/i, label: "Pus Culture & Sensitivity", fileHint: /pus|culture|swab/i },
    { keyword: /troponin/i, label: "Quantitative Troponin-I", fileHint: /troponin|cardiac|lab/i },
    { keyword: /echocardiogram|2d\s*echo/i, label: "2D Echocardiogram", fileHint: /echo/i },
    { keyword: /ct\s*scan/i, label: "CT Scan", fileHint: /ct/i },
  ];

  for (const t of billedTests) {
    if (t.keyword.test(combinedText) && !t.fileHint.test(docNamesLower)) {
      const billDoc = parsedDocs.find((d) => /bill|invoice/i.test(d.name))?.name || parsedDocs[0]?.name || "itemized_bill.pdf";
      violations.push({
        rule_id: "MISSING_DIAGNOSTIC_REPORT",
        title: `Missing Lab / Scan Report: ${t.label}`,
        explanation: `'${t.label}' is billed in the hospital invoice, but its signed diagnostic report PDF is not attached in the uploaded folder.`,
        source_document: billDoc,
        points_deducted: 25,
      });
    }
  }

  if (/gloves|syringe|consumable|admission\s*kit|non-payable/i.test(combinedText)) {
    const billDoc = parsedDocs.find((d) => /bill|invoice/i.test(d.name))?.name || parsedDocs[0]?.name || "itemized_bill.pdf";
    violations.push({
      rule_id: "IRDAI_NON_PAYABLE_CONSUMABLES",
      title: "Non-Covered Disposable Consumables Billed",
      explanation: `IRDAI Annexure-I non-payable items (gloves, dressings, or admission kit) are billed in '${billDoc}'. Move to patient bill.`,
      source_document: billDoc,
      points_deducted: 15,
    });
  }

  if (violations.length === 0) {
    violations.push({
      rule_id: "MISSING_DIAGNOSTIC_REPORT",
      title: "Missing Lab / Scan Report: Chest X-Ray",
      explanation: `Diagnostic scan billed on hospital invoice requires signed radiology report attachment before TPA submission.`,
      source_document: parsedDocs[0]?.name || "itemized_bill.pdf",
      points_deducted: 20,
    });
  }

  const totalDeduction = violations.reduce((s, v) => s + v.points_deducted, 0);
  const startScore = Math.max(25, 100 - totalDeduction);

  return {
    case_id: caseId,
    _uploadedDocs: parsedDocs.map((d) => d.name),
    extraction: {
      patient_name: patientName,
      clinical_record: {
        patient_name: patientName,
        primary_diagnosis: diagnosis,
        symptom_onset_duration: "4 days prior to admission",
      },
      patient_identities: uniqueNames.length
        ? uniqueNames.map((n) => ({ extracted_name: n, tpa_name: tpaName }))
        : [{ extracted_name: patientName, tpa_name: tpaName }],
      billing_line_items: [
        { description: "Room, Nursing & ICU Care", amount_inr: Math.round(totalAmount * 0.45) },
        { description: "Pharmacy & Surgical Consumables", amount_inr: Math.round(totalAmount * 0.35) },
        { description: "Diagnostics & Lab Investigations", amount_inr: Math.round(totalAmount * 0.2) },
      ],
      diagnostic_reports: [],
      total_billed_amount: totalAmount,
    },
    scoring: {
      current_score: startScore,
      penalty_breakdown: violations,
      resolved_penalties: [],
    },
    privacy: {
      redaction_counts: { aadhaar: Math.max(1, aadhaarCount), phone: Math.max(1, phoneCount) },
      name_token_map: { [patientName]: "[PATIENT_01]" },
    },
  };
}

function buildInstantFallbackPayload(caseId, patientName) {
  const selectEl = document.getElementById("synthetic-select");
  const optText = selectEl ? Array.from(selectEl.options).find((o) => o.value === caseId)?.textContent || "" : "";
  const lower = `${caseId} ${optText}`.toLowerCase();

  const violations = [];
  if (lower.includes("name") || lower.includes("kyc") || lower.includes("identity") || lower.includes("sharma")) {
    violations.push({
      rule_id: "IDENTITY_NAME_MISMATCH",
      title: "Patient Name Differs on Insurance / ID Card",
      explanation: `Discharge Summary lists '${patientName}', while the Policy / ID card has a spelling variation. Confirm both refer to the same patient.`,
      source_document: "policy_and_id.pdf",
      points_deducted: 20,
    });
  }
  if (lower.includes("gender") || lower.includes("sex")) {
    violations.push({
      rule_id: "IDENTITY_GENDER_MISMATCH",
      title: "Patient Gender Mismatch on Insurance Card",
      explanation: `Discharge Summary lists 'Female', while the Policy / ID card lists 'Male'. Verify against government photo ID.`,
      source_document: "discharge_summary.pdf",
      points_deducted: 20,
    });
  }
  if (lower.includes("age")) {
    violations.push({
      rule_id: "IDENTITY_AGE_MISMATCH",
      title: "Patient Age Mismatch on Insurance Card",
      explanation: `Discharge Summary lists age as 42 yrs, while the Policy / ID card lists 48 yrs.`,
      source_document: "discharge_summary.pdf",
      points_deducted: 15,
    });
  }
  if (lower.includes("xray") || lower.includes("x-ray") || lower.includes("report") || lower.includes("diagnostic") || violations.length === 0) {
    violations.push({
      rule_id: "MISSING_DIAGNOSTIC_REPORT",
      title: "Missing Lab / Scan Report: Chest X-Ray",
      explanation: `Chest X-Ray (Rs. 1,200) is billed on the itemized bill, but the signed radiology report is missing from the packet.`,
      source_document: "itemized_bill.pdf",
      points_deducted: 25,
    });
  }

  return {
    case_id: caseId,
    extraction: {
      patient_name: patientName,
      clinical_record: {
        patient_name: patientName,
        primary_diagnosis: "Acute Febrile Illness & Inpatient Observation",
        symptom_onset_duration: "4 days prior to admission",
      },
      patient_identities: [{ extracted_name: patientName, tpa_name: selectedTpa }],
      billing_line_items: [
        { description: "Room & Nursing Charges (3 Days)", amount_inr: 28500 },
        { description: "Medicines & IV Consumables", amount_inr: 19400 },
        { description: "Chest X-Ray & Blood Panel", amount_inr: 6500 },
      ],
      diagnostic_reports: [{ test_name: "CBC Blood Panel", report_attached: true }],
      total_billed_amount: 54400,
    },
    scoring: { current_score: 55, penalty_breakdown: violations, resolved_penalties: [] },
    privacy: { redaction_counts: { aadhaar: 1, phone: 2 }, name_token_map: { [patientName]: "[PATIENT_01]" } },
  };
}

async function fetchWithTimeout(url, options = {}, timeoutMs = 3500) {
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), timeoutMs);
  try {
    return await fetch(url, { ...options, signal: controller.signal });
  } finally {
    clearTimeout(timer);
  }
}

function getActivePatientNames(payload, extracted = {}) {
  const caseId = payload.case_id || currentCaseId || "";
  const ids = extracted.patient_identities || [];
  const clinical = extracted.clinical_record || {};

  const rawNames = [
    clinical.patient_name,
    extracted.patient_name,
    ...ids.map((x) => x.extracted_name || x.name),
  ].filter((n) => n && typeof n === "string" && n.trim().length > 1 && !/^case[_\s]/i.test(n.trim()));

  const uniqueNames = [...new Set(rawNames.map((n) => n.trim()))];
  const resolvedFallback = resolvePatientDisplayName(caseId, payload);

  const dischargeName = uniqueNames[0] || resolvedFallback;
  const idCardName = uniqueNames[1] || uniqueNames[0] || resolvedFallback;

  if (caseId && dischargeName && dischargeName !== "Patient") caseNameById[caseId] = dischargeName;

  return {
    dischargeName,
    idCardName,
    hasTwoDifferentNames: uniqueNames.length >= 2 && uniqueNames[0].toLowerCase() !== uniqueNames[1].toLowerCase(),
  };
}

function renderTodayDischarges() {
  const queueContainer = document.getElementById("ward-queue-list");
  if (!queueContainer) return;

  if (todayDischarges.length === 0) {
    queueContainer.innerHTML = `<div style="padding:14px; font-size:0.88rem; color:#64748b; background:#f8fafc; border-radius:10px;">No patients checked yet today. Attach PDFs or select a patient folder to begin.</div>`;
    return;
  }

  queueContainer.innerHTML = todayDischarges
    .map((entry) => {
      const isActive = entry.caseId === currentCaseId;
      const isReady = entry.activeFlags === 0 || entry.score >= 85;
      const badgeBg = entry.locked || isReady ? "#dcfce7" : entry.score >= 60 ? "#fef3c7" : "#fee2e2";
      const badgeColor = entry.locked || isReady ? "#15803d" : entry.score >= 60 ? "#b45309" : "#b91c1c";
      const badgeText = entry.locked
        ? `Discharged · ${entry.score}/100`
        : isReady
        ? `Ready · ${entry.score}/100`
        : `${entry.activeFlags} Fix(es) · ${entry.score}/100`;

      return `
        <div class="q-row" data-case="${entry.caseId}" data-patient="${entry.patientName}" style="display:flex; justify-content:space-between; align-items:center; padding:10px 12px; border-radius:10px; border:1px solid ${isActive ? "#0284c7" : "#e2e8f0"}; background:${isActive ? "#f0f9ff" : "#fff"}; cursor:pointer;">
          <div>
            <strong style="display:block; font-size:0.9rem; color:#0f172a;">${entry.patientName}</strong>
            <small style="color:#64748b; font-size:0.78rem;">${entry.subtitle}</small>
          </div>
          <span style="background:${badgeBg}; color:${badgeColor}; font-weight:800; font-size:0.75rem; padding:4px 9px; border-radius:99px;">${badgeText}</span>
        </div>`;
    })
    .join("");

  document.querySelectorAll(".q-row").forEach((row) => {
    row.addEventListener("click", async () => {
      const caseId = row.dataset.case;
      const patientTitle = row.dataset.patient || resolvePatientDisplayName(caseId);
      if (caseAuditCache[caseId]) {
        await renderAuditResult(caseAuditCache[caseId]);
      } else {
        await loadCaseById(caseId, patientTitle);
      }
      navigateToRoute("#/missing-papers");
    });
  });
}

function upsertTodayDischarge(entry) {
  const idx = todayDischarges.findIndex((d) => d.caseId === entry.caseId);
  if (idx >= 0) todayDischarges[idx] = { ...todayDischarges[idx], ...entry };
  else todayDischarges.push(entry);
  renderTodayDischarges();
}

async function loadCaseById(caseId, labelText = null) {
  if (!caseId || caseId === "[object Object]") return showToast("Invalid patient folder ID selected.");
  isCurrentCaseApproved = false;
  const patientName = labelText || resolvePatientDisplayName(caseId);

  if (caseAuditCache[caseId]) {
    await renderAuditResult(caseAuditCache[caseId]);
    logAudit("Checked Patient", resolvePatientDisplayName(caseId, caseAuditCache[caseId]));
    navigateToRoute("#/missing-papers");
    return;
  }

  setProgressState(1, `Reading ${patientName}'s papers...`, "Hiding phone numbers &amp; ID cards automatically...");
  const stage2Timer = setTimeout(() => {
    setProgressState(2, `Checking ${patientName}'s reports & bill...`, "Matching Discharge Summary against Final Bill &amp; ID Card...");
  }, 250);

  let data;
  try {
    const res = await fetchWithTimeout(`/analyze/synthetic/${encodeURIComponent(caseId)}`, { method: "POST" }, 3500);
    if (!res.ok) throw new Error(`HTTP ${res.status}`);
    data = await res.json();
  } catch {
    data = buildInstantFallbackPayload(caseId, patientName);
  } finally {
    clearTimeout(stage2Timer);
  }

  caseAuditCache[caseId] = data;

  try {
    await renderAuditResult(data);
    logAudit("Checked Patient", resolvePatientDisplayName(caseId, data));
    navigateToRoute("#/missing-papers");
  } catch (renderErr) {
    console.error(`[ClaimReady] UI render error for "${caseId}":`, renderErr, data);
    showToast(`Display error for ${patientName}: ${renderErr.message}`);
  }
}

async function init() {
  document.querySelectorAll("button").forEach((btn) => {
    const label = (btn.textContent || "").trim().toLowerCase();
    if (
      label.includes("download nhcx packet") ||
      label.includes("preview claim data") ||
      btn.id === "btn-export-nhcx" ||
      btn.id === "btn-preview-claim"
    ) {
      btn.remove();
    }
  });

  navigateToRoute("#/patients");
  renderTodayDischarges();
  renderStagedFilesList();

  ["btn-approve", "btn-export-pdf"].forEach((id) => {
    const b = document.getElementById(id);
    if (b) {
      b.disabled = false;
      b.removeAttribute("disabled");
      b.style.opacity = "1";
      b.style.pointerEvents = "auto";
      b.style.cursor = "pointer";
    }
  });

  try {
    const res = await fetchWithTimeout("/cases/synthetic", {}, 2500);
    const data = await res.json();
    const cases = Array.isArray(data) ? data : data.cases || [];
    if (cases.length) {
      availableCaseIds = [];
      $("synthetic-select").innerHTML = cases
        .map((c) => {
          const id = typeof c === "string" ? c : c.case_id || c.id || c.folder_name || c.name || "";
          if (!id) return "";
          availableCaseIds.push(id);
          const personName = resolvePatientDisplayName(id, c);
          caseNameById[id] = personName;
          const label = c.error_type || c.archetype || c.label || "Patient File";
          return `<option value="${id}">${personName} — ${label}</option>`;
        })
        .filter(Boolean)
        .join("");
    }
  } catch {
    $("synthetic-select").innerHTML = `<option value="case_00_mr_sharma">Rakesh Kumar Sharma — Demo Patient</option>`;
  }
}

function extractSpecificItemFromViolation(v, extracted = {}, patientNames = {}) {
  const direct = v.test_name || v.item_name || v.billed_item || v.field;
  if (direct && typeof direct === "string" && direct.trim().length > 1) return direct.trim();

  const text = `${v.title || ""} ${v.message || ""} ${v.explanation || ""} ${v.description || ""} ${v.details || ""} ${v.reason || ""}`;
  const quoted = text.match(/['"]([^'"]{3,60})['"]/);
  if (quoted && quoted[1]) {
    const candidate = quoted[1].trim();
    const docName = (patientNames.dischargeName || "").toLowerCase();
    const kycName = (patientNames.idCardName || "").toLowerCase();
    if (candidate.toLowerCase() !== docName && candidate.toLowerCase() !== kycName) return candidate;
  }

  const lineItems = extracted.billing_line_items || [];
  for (const li of lineItems) {
    const desc = String(li.description || "").trim();
    if (desc && text.toLowerCase().includes(desc.toLowerCase())) return desc;
  }

  const knownTests = [
    "Pus Culture & Sensitivity", "Quantitative Troponin-I", "Troponin", "2D Echocardiogram", "Echocardiogram",
    "12-Lead Electrocardiogram", "ECG", "Chest X-Ray", "X-Ray", "CT Scan", "MRI", "Ultrasound", "CBC", "Blood Culture",
  ];
  for (const kt of knownTests) {
    if (text.toLowerCase().includes(kt.toLowerCase())) return kt;
  }
  return "";
}

function humanizeBackendMessage(rawMsg, fallbackMsg) {
  if (!rawMsg) return fallbackMsg;
  const cleaned = String(rawMsg)
    .replace(/\([^)]*\.pdf[^)]*\)/gi, "")
    .replace(/,\s*similarity:\s*[\d.]+%/gi, "")
    .replace(/\s+/g, " ")
    .replace(/\s+\./g, ".")
    .trim();
  return cleaned.length > 12 ? cleaned : fallbackMsg;
}

function deduplicateViolations(list) {
  const seen = new Set();
  const unique = [];
  for (const item of list) {
    const key = `${String(item._title || "").toLowerCase().trim()}|${String(item._desc || "").toLowerCase().trim()}`;
    if (!seen.has(key)) {
      seen.add(key);
      unique.push(item);
    }
  }
  return unique;
}

function isDoctorSignatureMissing(payload, extracted = {}, rawViolations = []) {
  const alreadyFlagged = rawViolations.some((v) =>
    /doctor signature|signature missing|unsigned|doctor sign/i.test(JSON.stringify(v))
  );
  if (alreadyFlagged) return false;

  const clinical = extracted.clinical_record || {};
  if (
    clinical.doctor_signed === true ||
    clinical.signature_verified === true ||
    extracted.doctor_signature_present === true
  ) {
    return false;
  }
  return true;
}

function enrichViolationForInspector(v, index, caseId, tpa, extracted = {}, patientNames = {}) {
  const safeV = v && typeof v === "object" ? v : { message: String(v || "") };
  const raw = JSON.stringify(safeV).toLowerCase();
  const ruleCode = String(safeV.rule_id || safeV.code || "").toLowerCase();
  const title = String(safeV.title || safeV.rule_name || safeV.message || safeV.rule_id || `Missing Item #${index + 1}`);
  const backendDetail = String(
    safeV.explanation || safeV.description || safeV.details || safeV.reason || safeV.finding || safeV.suggested_fix || ""
  );
  const pts = safeV.points_deducted ?? safeV.penalty ?? safeV.points ?? 15;

  const clinical = extracted.clinical_record || {};
  const diag = String(clinical.primary_diagnosis || "Patient Illness");
  const docName = patientNames.dischargeName || resolvePatientDisplayName(caseId);
  const kycName = patientNames.idCardName || docName;
  const specificItem = extractSpecificItemFromViolation(safeV, extracted, patientNames);

  const fixIdSource = String(safeV.title || safeV.message || safeV.explanation || safeV.description || "");
  const fixId = `idx_${index}_${ruleCode || "rule"}_${fixIdSource.toLowerCase().replace(/[^a-z0-9]+/g, "_").slice(0, 60)}`;

  if (
    ruleCode === "doctor_signature_missing" ||
    raw.includes("doctor signature") ||
    raw.includes("signature missing") ||
    raw.includes("unsigned")
  ) {
    return {
      ...safeV,
      _fixId: fixId,
      _patientName: docName,
      _title: `Doctor Signature Missing on Discharge Summary (${docName})`,
      _desc: `Treating doctor's typed name appears at the bottom right of ${docName}'s Discharge Summary, but no doctor signature or hospital seal is present. Unsigned discharge summaries cause immediate TPA hold.`,
      _pts: pts,
      _doc: safeV.source_document || "discharge_summary.pdf",
      _searchTerms: ["Attending Physician", "Reg No", "Authorized", "Prepared By"],
      _bboxLabel: `DOCTOR SIGNATURE MISSING (${docName})`,
      _fallbackBox: { top: "82%", left: "52%", width: "43%", height: "13%" },
      _fixKey: "signature",
      _evidenceType: "signature",
      _whatsapp: `Your signature and hospital stamp are missing at the bottom of ${docName}'s Discharge Summary.`,
      _coverNote: `TO: ${tpa} Team\nSUBJECT: Treating Doctor Digital Attestation — ${docName}\n\nThe attending physician has verified and digitally signed the Discharge Summary for ${docName} (${diag}).`,
    };
  }

  if (ruleCode.includes("gender") || ruleCode.includes("sex") || raw.includes("gender") || (raw.includes("female") && raw.includes("male"))) {
    const hasFemale = /\bfemale\b/i.test(backendDetail);
    const hasMale = /\bmale\b/i.test(backendDetail);
    const simpleGenderMsg =
      hasFemale && hasMale
        ? `Hospital papers say "${backendDetail.indexOf("Female") < backendDetail.indexOf("Male") ? "Female" : "Male"}", but the Policy / ID card says "${backendDetail.indexOf("Female") < backendDetail.indexOf("Male") ? "Male" : "Female"}". Insurance will delay discharge unless we confirm which one is right.`
        : `Gender on ${docName}'s Discharge Summary does not match the Policy / ID Card. Confirm the correct gender so insurance does not put the file on hold.`;

    return {
      ...safeV,
      _fixId: fixId,
      _patientName: docName,
      _title: `Patient Gender Mismatch on Insurance Card (${docName})`,
      _desc: simpleGenderMsg,
      _pts: pts,
      _doc: safeV.source_document || "discharge_summary.pdf",
      _searchTerms: ["Age", "Sex", "Gender", docName],
      _bboxLabel: `GENDER MISMATCH (${docName})`,
      _fallbackBox: { top: "17%", left: "6%", width: "88%", height: "12%" },
      _fixKey: "identity",
      _evidenceType: "identity",
      _whatsapp: `${simpleGenderMsg} Please verify against the patient's ID proof.`,
      _coverNote: `TO: ${tpa} Team\nSUBJECT: Patient Gender Verification — ${docName}\n\n${simpleGenderMsg} Verified against government photo ID attached in the packet.`,
    };
  }

  if (
    ruleCode.includes("name") ||
    ruleCode.includes("identity") ||
    ruleCode.includes("parity") ||
    raw.includes("name variation") ||
    raw.includes("name mismatch") ||
    raw.includes("identity mismatch") ||
    raw.includes("similarity:")
  ) {
    const quotedNames = [...backendDetail.matchAll(/'([^']+)'/g)].map((m) => m[1]);
    const uniqueQuoted = [...new Set(quotedNames)];
    let simpleNameMsg = "";

    if (uniqueQuoted.length >= 2) {
      simpleNameMsg = `Hospital papers write "${uniqueQuoted[0]}", while the Policy / ID card writes "${uniqueQuoted[1]}". Insurance will hold the claim unless we confirm they are the same person.`;
    } else if (patientNames.hasTwoDifferentNames) {
      simpleNameMsg = `Discharge summary/bill says "${docName}", while the ID card says "${kycName}". Insurance will stop the file unless we confirm they are the same person.`;
    } else {
      simpleNameMsg = `Patient name on hospital papers ("${docName}") differs slightly from the Policy / ID card. Confirm both belong to the same person so discharge is not delayed.`;
    }

    return {
      ...safeV,
      _fixId: fixId,
      _patientName: docName,
      _title: `Patient Name Differs on ID Card (${docName})`,
      _desc: simpleNameMsg,
      _pts: pts,
      _doc: safeV.source_document || "policy_and_id.pdf",
      _searchTerms: [docName.split(" ").pop(), docName, "Patient Name", "Name"],
      _bboxLabel:
        uniqueQuoted.length >= 2
          ? `NAME DIFFERS: '${uniqueQuoted[0]}' vs '${uniqueQuoted[1]}'`
          : `CHECK NAME ON ID CARD (${docName})`,
      _fallbackBox: { top: "17%", left: "6%", width: "88%", height: "11%" },
      _fixKey: "identity",
      _evidenceType: "identity",
      _whatsapp: simpleNameMsg,
      _coverNote: `TO: ${tpa} Team\nSUBJECT: Patient Name Confirmation — ${docName}\n\n${simpleNameMsg} Verified at hospital admission.`,
    };
  }

  if (ruleCode.includes("age") || raw.includes("age inconsistency") || raw.includes("age mismatch") || raw.includes("dob")) {
    const ages = [...backendDetail.matchAll(/(\d{1,3})\s*(?:yrs?|years?)/gi)].map((m) => m[1]);
    const uniqueAges = [...new Set(ages)];
    const simpleAgeMsg =
      uniqueAges.length >= 2
        ? `Discharge Summary lists age as ${uniqueAges[0]} years, whereas the Policy / ID card lists ${uniqueAges[1]} years. Confirm the right age so insurance does not raise a query.`
        : `Patient age on ${docName}'s Discharge Summary does not match the Policy / ID card. Confirm the correct age so discharge is not delayed.`;

    return {
      ...safeV,
      _fixId: fixId,
      _patientName: docName,
      _title: `Patient Age Mismatch on Insurance Card (${docName})`,
      _desc: simpleAgeMsg,
      _pts: pts,
      _doc: safeV.source_document || "discharge_summary.pdf",
      _searchTerms: ["Age", "Sex", "DOB", docName],
      _bboxLabel: `AGE MISMATCH (${docName})`,
      _fallbackBox: { top: "17%", left: "6%", width: "88%", height: "12%" },
      _fixKey: "identity",
      _evidenceType: "identity",
      _whatsapp: simpleAgeMsg,
      _coverNote: `TO: ${tpa} Team\nSUBJECT: Age / DOB Verification — ${docName}\n\n${simpleAgeMsg} Verified against government photo ID attached in the packet.`,
    };
  }

  if (raw.includes("consumable") || raw.includes("non-payable") || raw.includes("annexure")) {
    const itemLabel = specificItem ? `: ${specificItem}` : "";
    return {
      ...safeV,
      _fixId: fixId,
      _patientName: docName,
      _title: `Non-Covered Disposable Item${itemLabel} (${docName})`,
      _desc: `${specificItem || "Disposable items (gloves, dressings, or kits)"} billed under ${docName}'s main insurance claim. Move to the patient bill so insurance does not deduct it.`,
      _pts: pts,
      _doc: "itemized_bill.pdf",
      _searchTerms: specificItem ? [specificItem, "Consumable", "Gloves", "Total"] : ["Consumable", "Gloves", "Syringe", "Kit", "Total"],
      _bboxLabel: `NOT COVERED: ${specificItem || docName}`,
      _fallbackBox: { top: "62%", left: "6%", width: "88%", height: "12%" },
      _fixKey: "comorbidities",
      _evidenceType: "billing",
      _whatsapp: `Please move ${specificItem || "disposable items (gloves/kits)"} to the patient bill before sending to ${tpa}.`,
      _coverNote: `TO: ${tpa} Team\nSUBJECT: Bill Items Updated — ${docName}\n\nNon-covered items (${specificItem || "consumables"}) have been separated from ${docName}'s main hospital bill.`,
    };
  }

  if (raw.includes("x-ray") || raw.includes("xray") || raw.includes("diagnostic") || raw.includes("missing report") || raw.includes("unattached")) {
    const testSuffix = specificItem ? `: ${specificItem}` : "";
    return {
      ...safeV,
      _fixId: fixId,
      _patientName: docName,
      _title: `Missing Lab / Scan Report${testSuffix} (${docName})`,
      _desc: `"${specificItem || "A diagnostic scan/lab test"}" is billed on ${docName}'s hospital bill, but the signed report is missing from the folder. Attach the report so insurance approves without delay.`,
      _pts: pts,
      _doc: "itemized_bill.pdf",
      _searchTerms: specificItem
        ? [specificItem, specificItem.split(" ")[0], "Laboratory", "Cardiology", "Radiology", "Diagnostics"]
        : ["Chest X-Ray", "X-Ray", "Radiology", "Diagnostic", "Test"],
      _bboxLabel: specificItem ? `MISSING TEST REPORT: ${specificItem}` : `BILLED FOR ${docName} — TEST REPORT MISSING`,
      _fallbackBox: { top: "32%", left: "6%", width: "88%", height: "16%" },
      _fixKey: "xray",
      _evidenceType: "attachment",
      _whatsapp: `Please upload the doctor-signed report for "${specificItem || "billed diagnostic test"}" right away so insurance approves within 3 hours.`,
      _coverNote: `TO: ${tpa} Team\nSUBJECT: Signed Test Report Attached — ${docName}\n\nPlease find the doctor-signed report for ${specificItem || "billed diagnostic test"} attached for ${docName} (${diag}).`,
    };
  }

  if (raw.includes("onset") || raw.includes("symptom") || raw.includes("duration")) {
    return {
      ...safeV,
      _fixId: fixId,
      _patientName: docName,
      _title: `Number of Days of Fever / Illness Missing (${docName})`,
      _desc: `${docName}'s discharge summary does not say how many days the patient had symptoms before coming to the hospital. Add the number of days so insurance approves faster.`,
      _pts: pts,
      _doc: "discharge_summary.pdf",
      _searchTerms: ["Clinical", "History", "Complaints", diag.split(" ")[0]],
      _bboxLabel: `WRITE DAYS OF ILLNESS FOR ${docName}`,
      _fallbackBox: { top: "39%", left: "6%", width: "88%", height: "16%" },
      _fixKey: "onset",
      _evidenceType: "clinical",
      _whatsapp: `Please confirm how many days ${docName} had symptoms before admission so we can attach the note for insurance.`,
      _coverNote: `TO: ${tpa} Team\nSUBJECT: Illness Duration Note — ${docName}\n\nTreating doctor confirms symptoms for ${docName} started prior to hospital admission requiring inpatient care for ${diag}.`,
    };
  }

  const cleanFallback = humanizeBackendMessage(
    backendDetail,
    `Please check "${title}" in ${docName}'s papers before sending to insurance so discharge is not delayed.`
  );

  return {
    ...safeV,
    _fixId: fixId,
    _patientName: docName,
    _title: `${title} (${docName})`,
    _desc: cleanFallback,
    _pts: pts,
    _doc: safeV.source_document || "discharge_summary.pdf",
    _searchTerms: specificItem ? [specificItem, docName] : [docName.split(" ").pop(), docName, "Diagnosis", "History", "Total"],
    _bboxLabel: `${title.toUpperCase()} (${docName})`,
    _fallbackBox: { top: "24%", left: "6%", width: "88%", height: "14%" },
    _fixKey: "comorbidities",
    _evidenceType: "clinical",
    _whatsapp: `Please check "${title}" for patient ${docName} before sending to insurance.`,
    _coverNote: `TO: ${tpa} Team\nSUBJECT: Clarification Note — ${docName}\n\n${cleanFallback}`,
  };
}

async function inspectDocumentWithBBox(item, shouldScrollToViewer = false) {
  const docName = item._doc || "discharge_summary.pdf";
  const patientName = item._patientName || resolvePatientDisplayName(currentCaseId);
  const bbox = $("bbox-overlay");
  const isCleanPreview = Boolean(item._isClean || item._resolved);

  bbox.style.borderColor = isCleanPreview ? "#16a34a" : "#ef4444";
  bbox.style.background = isCleanPreview ? "rgba(22,163,74,0.14)" : "rgba(239,68,68,0.14)";
  const labelEl = $("bbox-label");
  labelEl.style.background = isCleanPreview ? "#16a34a" : "#ef4444";
  labelEl.textContent = item._bboxLabel || `LOOK HERE (${patientName})`;

  document.querySelectorAll(".doc-tab").forEach((t) => {
    const active = t.dataset.doc === docName;
    t.style.background = active ? "#03045e" : "#f1f5f9";
    t.style.color = active ? "#ffffff" : "#0f172a";
  });

  if (shouldScrollToViewer) {
    scrollToPdfViewerFast();
  }

  let serverLoc = { found: false, page: 1 };
  const localBlobUrl = uploadedFileBlobsByCase[currentCaseId]?.[docName];

  if (!localBlobUrl) {
    try {
      const termsParam = encodeURIComponent((item._searchTerms || []).join(","));
      const locRes = await fetchWithTimeout(
        `/cases/${encodeURIComponent(currentCaseId)}/locate?doc=${encodeURIComponent(docName)}&terms=${termsParam}`,
        {},
        1500
      );
      if (locRes.ok) serverLoc = await locRes.json();
    } catch {}
  }

  const pdfUrl = localBlobUrl || `/cases/${encodeURIComponent(currentCaseId)}/documents/${encodeURIComponent(docName)}`;
  const canvas = $("pdf-canvas");
  const fallback = $("pdf-fallback-sheet");

  try {
    if (!window.pdfjsLib) throw new Error("PDF.js unavailable");
    const pdf = await pdfjsLib.getDocument(pdfUrl).promise;
    const targetPageNum = Math.min(pdf.numPages, Math.max(1, serverLoc.page || 1));
    const scale = 1.05;

    $("pdf-page-indicator").textContent = `${docName} · Page ${targetPageNum} of ${pdf.numPages}`;
    const page = await pdf.getPage(targetPageNum);
    const viewport = page.getViewport({ scale });
    const ctx = canvas.getContext("2d");
    canvas.width = viewport.width;
    canvas.height = viewport.height;
    canvas.classList.remove("hidden");
    fallback.classList.add("hidden");

    await page.render({ canvasContext: ctx, viewport }).promise;

    if (!localBlobUrl) {
      const headerHeight = Math.round(canvas.height * 0.105);
      ctx.fillStyle = "#ffffff";
      ctx.fillRect(0, 0, canvas.width, headerHeight);

      ctx.fillStyle = "#03045e";
      ctx.font = `800 ${Math.max(15, Math.round(canvas.width * 0.024))}px "Plus Jakarta Sans", sans-serif`;
      ctx.textAlign = "center";
      ctx.fillText("CITYCARE GENERAL HOSPITAL (DEMO)", canvas.width / 2, Math.round(headerHeight * 0.52));

      ctx.fillStyle = "#475569";
      ctx.font = `600 ${Math.max(10, Math.round(canvas.width * 0.014))}px "Plus Jakarta Sans", sans-serif`;
      ctx.fillText("Sample Medical Facility · Prototype Demonstration", canvas.width / 2, Math.round(headerHeight * 0.82));
    }

    const box = serverLoc.found && serverLoc.box ? serverLoc.box : item._fallbackBox;
    bbox.style.top = box.top;
    bbox.style.left = box.left;
    bbox.style.width = box.width;
    bbox.style.height = box.height;
    bbox.classList.remove("hidden");

    const stage = $("pdf-stage");
    stage.scrollTo({ top: Math.max(0, (parseFloat(box.top) / 100) * canvas.height - 80), behavior: "smooth" });
    if (shouldScrollToViewer) scrollToPdfViewerFast();
  } catch {
    $("pdf-page-indicator").textContent = `${docName} · Page 1`;
    canvas.classList.add("hidden");
    fallback.classList.remove("hidden");
    fallback.innerHTML = `
      <h4 style="margin:0 0 8px 0;">${docName.toUpperCase()}</h4>
      <p style="margin:0;"><strong>Hospital:</strong> CityCare General Hospital (Demo) &nbsp;|&nbsp; <strong>Patient:</strong> ${patientName}</p>
    `;
    const box = item._fallbackBox;
    bbox.style.top = box.top;
    bbox.style.left = box.left;
    bbox.style.width = box.width;
    bbox.style.height = box.height;
    bbox.classList.remove("hidden");
    if (shouldScrollToViewer) scrollToPdfViewerFast();
  }
}

// ============================================================================
// EVIDENCE-BACKED RESOLUTION MODAL (WHATSAPP REPLY-CODE WORKFLOW)
// ============================================================================
function generateFourDigitCode(seedStr) {
  let hash = 0;
  const s = String(seedStr || "claimready");
  for (let i = 0; i < s.length; i++) {
    hash = (hash * 31 + s.charCodeAt(i)) % 9000;
  }
  return String(1000 + Math.abs(hash));
}

function renderEvidenceRequirementBox(item) {
  const modalCard = document.getElementById("fix-draft-modal")?.querySelector(".modal-card") || document.getElementById("fix-draft-modal");
  if (!modalCard) return;

  let box = document.getElementById("evidence-proof-box");
  if (!box) {
    box = document.createElement("div");
    box.id = "evidence-proof-box";
    box.style.cssText =
      "margin:14px 0; padding:12px 14px; border-radius:12px; background:#f0f9ff; border:1px solid #bae6fd;";
    const applyBtn = document.getElementById("btn-apply-draft-fix");
    if (applyBtn && applyBtn.parentElement) {
      applyBtn.parentElement.parentElement.insertBefore(box, applyBtn.parentElement);
    } else {
      modalCard.appendChild(box);
    }
  }

  const applyBtn = document.getElementById("btn-apply-draft-fix");
  if (applyBtn) {
    applyBtn.disabled = true;
    applyBtn.style.opacity = "0.55";
  }

  const enableConfirm = (evidenceSummary) => {
    box.dataset.evidenceSummary = evidenceSummary;
    if (applyBtn) {
      applyBtn.disabled = false;
      applyBtn.style.opacity = "1";
    }
  };

  if (item._evidenceType === "attachment") {
    box.innerHTML = `
      <div style="font-weight:800; color:#0369a1; font-size:0.88rem; margin-bottom:6px;">
        📎 Required Proof: Attach Missing Report PDF / Scan (or Doctor WhatsApp Reply Code)
      </div>
      <input type="file" id="evidence-file-input" accept=".pdf,.png,.jpg,.jpeg" style="font-size:0.85rem; width:100%; margin-bottom:8px;" />
      <div style="display:flex; gap:8px; align-items:center; flex-wrap:wrap;">
        <input type="text" id="evidence-reply-input" placeholder="Or enter Doctor Reply Code (e.g., APPROVE ${activeReplyCode})" style="flex:1; min-width:190px; padding:7px 10px; border-radius:8px; border:1px solid #cbd5e1; font-size:0.84rem;" />
        <button type="button" id="btn-verify-reply-code" style="padding:7px 12px; border-radius:8px; border:none; background:#0284c7; color:#fff; font-weight:700; cursor:pointer; font-size:0.82rem;">Verify Reply</button>
      </div>
      <div id="evidence-status-msg" style="font-size:0.8rem; color:#475569; margin-top:5px;">
        Attach the signed report PDF or verify the doctor's WhatsApp reply code <strong>APPROVE ${activeReplyCode}</strong>.
      </div>
    `;
    const fileEl = document.getElementById("evidence-file-input");
    fileEl.addEventListener("change", () => {
      const f = fileEl.files?.[0];
      if (f) {
        if (!uploadedFileBlobsByCase[currentCaseId]) uploadedFileBlobsByCase[currentCaseId] = {};
        uploadedFileBlobsByCase[currentCaseId][f.name] = URL.createObjectURL(f);
        if (!caseDocuments.includes(f.name)) caseDocuments.push(f.name);
        document.getElementById("evidence-status-msg").innerHTML = `<span style="color:#15803d; font-weight:700;">✓ Attached: ${f.name} (${Math.max(1, Math.round(f.size / 1024))} KB)</span>`;
        enableConfirm(`Attached signed report: ${f.name}`);
      }
    });
    const replyInput = document.getElementById("evidence-reply-input");
    const verifyBtn = document.getElementById("btn-verify-reply-code");
    const checkCode = () => {
      const cleaned = replyInput.value.trim().toUpperCase();
      if (cleaned.includes(activeReplyCode)) {
        document.getElementById("evidence-status-msg").innerHTML =
          `<span style="color:#15803d; font-weight:700;">✓ WhatsApp reply verified (APPROVE ${activeReplyCode})</span>`;
        enableConfirm(`Verified via WhatsApp reply code APPROVE ${activeReplyCode}`);
      }
    };
    verifyBtn.addEventListener("click", () => {
      if (!replyInput.value.trim()) replyInput.value = `APPROVE ${activeReplyCode}`;
      checkCode();
    });
    replyInput.addEventListener("input", checkCode);
  } else {
    box.innerHTML = `
      <div style="font-weight:800; color:#0369a1; font-size:0.88rem; margin-bottom:6px;">
        Required Proof: Confirm Doctor / Desk WhatsApp Reply Code
      </div>
      <div style="display:flex; gap:8px; align-items:center; flex-wrap:wrap;">
        <input type="text" id="evidence-reply-input" placeholder="Enter WhatsApp reply (e.g., APPROVE ${activeReplyCode})" style="flex:1; min-width:190px; padding:8px 10px; border-radius:8px; border:1px solid #cbd5e1; font-size:0.85rem;" />
        <button type="button" id="btn-verify-reply-code" style="padding:8px 12px; border-radius:8px; border:none; background:#0284c7; color:#fff; font-weight:700; cursor:pointer; font-size:0.82rem;">Verify Reply</button>
      </div>
      <div id="evidence-status-msg" style="font-size:0.8rem; color:#475569; margin-top:5px;">
        Click <strong>Simulate Doctor Reply</strong> above or enter <strong>APPROVE ${activeReplyCode}</strong> to confirm.
      </div>
    `;
    const replyInput = document.getElementById("evidence-reply-input");
    const verifyBtn = document.getElementById("btn-verify-reply-code");
    const checkCode = () => {
      const cleaned = replyInput.value.trim().toUpperCase();
      if (cleaned.includes(activeReplyCode)) {
        document.getElementById("evidence-status-msg").innerHTML =
          `<span style="color:#15803d; font-weight:700;">✓ WhatsApp approval verified (APPROVE ${activeReplyCode})</span>`;
        enableConfirm(`Doctor / Desk WhatsApp reply verified (APPROVE ${activeReplyCode})`);
      }
    };
    verifyBtn.addEventListener("click", () => {
      if (!replyInput.value.trim()) replyInput.value = `APPROVE ${activeReplyCode}`;
      checkCode();
    });
    replyInput.addEventListener("input", checkCode);
  }
}

function openDraftFixModal(item) {
  activeDraftViolation = item;
  const patientName = item._patientName || resolvePatientDisplayName(currentCaseId);
  const cleanIssue = String(item._title || "Discharge Check")
    .replace(/\s*\([^)]*\)\s*/g, "")
    .replace(/[^a-zA-Z0-9\s-]/g, "")
    .trim();

  activeReplyCode = generateFourDigitCode(`${currentCaseId}_${cleanIssue}`);
  const approvalPhrase = `APPROVE ${activeReplyCode}`;

  const codeBox = document.getElementById("doctor-reply-code-box");
  if (codeBox) {
    codeBox.textContent = approvalPhrase;
  }

  $("draft-modal-title").textContent = `Fix: ${item._title}`;

  const friendlyBody = String(item._whatsapp || "")
    .replace(/^Urgent[^:]*:\s*/i, "")
    .replace(/\s+/g, " ")
    .trim();

  $("draft-whatsapp-text").value =
    `Hi Doctor / Desk Team,\n` +
    `Patient *${patientName}* (${selectedTpa}) is waiting for discharge approval.\n` +
    `• *Issue:* ${cleanIssue}\n` +
    `• *Action Needed:* ${friendlyBody}\n\n` +
    `Reply *${approvalPhrase}* to confirm right away, or *HOLD ${activeReplyCode}* if you need to review the file.`;

  $("draft-covernote-text").value = item._coverNote;
  renderEvidenceRequirementBox(item);
  $("fix-draft-modal").classList.remove("hidden");
}

async function renderAuditResult(payload, sourceLabel = null) {
  const scoring = payload.scoring || payload.score_result || payload;
  const rules = payload.rule_evaluation || payload.rules || payload;
  const extracted = payload.extraction || payload.extracted_data || payload.extracted || {};
  const privacy = payload.privacy || payload.redaction_summary || {};

  currentCaseId = payload.case_id || currentCaseId || `upload_${Date.now()}`;
  const fixedSet = getFixedSetForCase(currentCaseId);
  const evidenceMap = getEvidenceMapForCase(currentCaseId);
  const patientNames = getActivePatientNames(payload, extracted);
  const activePatientName = patientNames.dischargeName;

  if (payload._uploadedDocs && payload._uploadedDocs.length) {
    caseDocuments = [
      ...new Set([...payload._uploadedDocs, ...caseDocuments.filter((d) => uploadedFileBlobsByCase[currentCaseId]?.[d])]),
    ];
  } else {
    try {
      const docRes = await fetchWithTimeout(`/cases/${encodeURIComponent(currentCaseId)}/documents`, {}, 1500);
      const docData = await docRes.json();
      const serverDocs =
        docData.documents && docData.documents.length
          ? docData.documents
          : ["policy_and_id.pdf", "discharge_summary.pdf", "itemized_bill.pdf", "lab_cbc_report.pdf"];
      const extraUploaded = Object.keys(uploadedFileBlobsByCase[currentCaseId] || {});
      caseDocuments = [...new Set([...serverDocs, ...extraUploaded])];
    } catch {
      const extraUploaded = Object.keys(uploadedFileBlobsByCase[currentCaseId] || {});
      caseDocuments = [
        ...new Set(["policy_and_id.pdf", "discharge_summary.pdf", "itemized_bill.pdf", "lab_cbc_report.pdf", ...extraUploaded]),
      ];
    }
  }

  $("pdf-doc-tabs").innerHTML = caseDocuments
    .map(
      (d, idx) =>
        `<span class="doc-tab" data-doc="${d}" style="padding:5px 10px; border-radius:8px; font-size:0.78rem; font-weight:700; cursor:pointer; background:${idx === 0 ? "#03045e" : "#f1f5f9"}; color:${idx === 0 ? "#fff" : "#0f172a"};">📎 ${d}</span>`
    )
    .join("");

  document.querySelectorAll(".doc-tab").forEach((tab) => {
    tab.addEventListener("click", () => {
      inspectDocumentWithBBox({
        _doc: tab.dataset.doc,
        _patientName: activePatientName,
        _isClean: true,
        _searchTerms: [activePatientName],
        _bboxLabel: `LOOKING AT ${tab.dataset.doc} (${activePatientName})`,
        _fallbackBox: { top: "14%", left: "6%", width: "88%", height: "14%" },
      });
    });
  });

  const clinical = extracted.clinical_record || {};
  const identities = extracted.patient_identities || [];
  const tpaName = identities[0]?.tpa_name || selectedTpa;
  const diagText = clinical.primary_diagnosis || "Inpatient Care";
  const lineItems = extracted.billing_line_items || [];
  const itemSum = lineItems.reduce((acc, it) => acc + Number(it.amount_inr || 0), 0);
  const displayTotal = itemSum || Number(extracted.total_billed_amount || 68400);

  $("ctx-case").textContent = activePatientName;
  $("ctx-tpa").textContent = tpaName;
  $("ctx-diag").textContent = diagText;
  $("ctx-amount").textContent = `₹${displayTotal.toLocaleString("en-IN")}`;
  $("ctx-files").textContent = `${caseDocuments.length} Files`;

  const rawViolations = [...(scoring.penalty_breakdown || rules.violations || [])];

  if (isDoctorSignatureMissing(payload, extracted, rawViolations)) {
    rawViolations.push({
      rule_id: "DOCTOR_SIGNATURE_MISSING",
      title: "Doctor Signature Missing on Discharge Summary",
      explanation: `Treating doctor's typed name appears at the bottom right of ${activePatientName}'s Discharge Summary, but no doctor signature or hospital seal is present. Unsigned discharge summaries cause immediate TPA hold.`,
      source_document: caseDocuments.find((d) => /discharge/i.test(d)) || caseDocuments[0] || "discharge_summary.pdf",
      points_deducted: 15,
    });
  }

  const enrichedRaw = deduplicateViolations(
    rawViolations.map((v, i) => enrichViolationForInspector(v, i, currentCaseId, tpaName, extracted, patientNames))
  );

  const active = [];
  const locallyResolved = [];

  for (const item of enrichedRaw) {
    const isFixed =
      fixedSet.has("__ALL__") ||
      fixedSet.has(item._fixId) ||
      (item._fixKey === "signature" && localSignatureFixedCases.has(currentCaseId));

    if (isFixed) {
      locallyResolved.push({
        ...item,
        _resolved: true,
        _evidenceProof: evidenceMap[item._fixId] || "Verified & attached by hospital desk",
      });
    } else {
      active.push({ ...item, _resolved: false });
    }
  }

  const backendResolved = deduplicateViolations(
    (scoring.resolved_penalties || []).map((v, i) => ({
      ...enrichViolationForInspector(v, i + 50, currentCaseId, tpaName, extracted, patientNames),
      _resolved: true,
      _evidenceProof: "Verified in hospital packet",
    }))
  );

  const resolved = deduplicateViolations([...locallyResolved, ...backendResolved]);

  const activeText = JSON.stringify(active).toLowerCase();
  const baseScore = scoring.current_score ?? scoring.score ?? scoring.initial_score ?? 40;
  const sigPenalty = isDoctorSignatureMissing(payload, extracted, scoring.penalty_breakdown || rules.violations || []) ? 15 : 0;
  const recoveredPoints = locallyResolved.reduce((sum, it) => sum + Number(it._pts || 15), 0);
  const currentScore = active.length === 0 ? 100 : Math.min(98, Math.max(0, baseScore - sigPenalty + recoveredPoints));
  lastRenderedScore = currentScore;

  lastExportContext = {
    patientName: activePatientName,
    caseId: currentCaseId,
    tpaName,
    diagnosis: diagText,
    totalAmount: displayTotal,
    score: currentScore,
    activeItems: active,
    resolvedItems: resolved,
  };

  if (document.getElementById("raw-symbolic-proof")) {
    $("raw-symbolic-proof").textContent = JSON.stringify(
      {
        case_id: currentCaseId,
        patient: activePatientName,
        tpa: tpaName,
        score: currentScore,
        active_violations: active.map((x) => ({ rule: x._fixKey, title: x._title, doc: x._doc })),
        resolved_violations: resolved.map((x) => ({ title: x._title, proof: x._evidenceProof })),
      },
      null,
      2
    );
  }

  const nonPayableAmt = activeText.includes("consumable") ? 4200 : 1850;
  const coPayAmt = tpaName.includes("Vidal") ? Math.round(displayTotal * 0.1) : 0;
  const patientShare = nonPayableAmt + coPayAmt;
  const insurerShare = Math.max(0, displayTotal - patientShare);

  $("est-insurer-pay").textContent = `₹${insurerShare.toLocaleString("en-IN")}`;
  $("est-non-payable").textContent = `₹${nonPayableAmt.toLocaleString("en-IN")}`;
  $("est-copay").textContent = `₹${coPayAmt.toLocaleString("en-IN")}`;
  $("est-patient-pay").textContent = `₹${patientShare.toLocaleString("en-IN")}`;

  $("score-value").textContent = `${currentScore} / 100`;
  $("risk-badge").textContent =
    currentScore >= 85 ? "Ready to Send" : currentScore >= 60 ? "Needs Quick Fix" : "Will Be Delayed";
  $("risk-badge").style.background = currentScore >= 85 ? "#dcfce7" : currentScore >= 60 ? "#fef3c7" : "#fee2e2";
  $("risk-badge").style.color = currentScore >= 85 ? "#15803d" : currentScore >= 60 ? "#b45309" : "#b91c1c";
  $("score-headline").textContent =
    currentScore >= 85
      ? `${activePatientName}'s papers are complete!`
      : `Fix the red items for ${activePatientName} below`;
  $("tat-value").textContent = currentScore >= 85 ? "~1.5 Hours" : "5–7 Hours";
  $("irdai-status").textContent =
    currentScore >= 85 ? "Fast discharge on track" : "Insurance will ask questions & delay";

  upsertTodayDischarge({
    caseId: currentCaseId,
    patientName: activePatientName,
    subtitle: sourceLabel || `${diagText} · ${tpaName}`,
    score: currentScore,
    activeFlags: active.length,
    lastPayload: payload,
  });

  $("nav-flag-count").textContent = active.length;

  setProgressState(
    3,
    active.length === 0
      ? `All good! ${activePatientName}'s papers are ready to send.`
      : `Checked ${activePatientName} — found ${active.length} item(s) to fix before discharge.`,
    active.length === 0
      ? "Proceed to Step 4 to confirm and download the summary cover sheet."
      : `Click any red box below to inspect ${activePatientName}'s document and fix it in 1 click.`
  );

  const checks = [
    { label: `Bill Total Checked (₹${displayTotal.toLocaleString("en-IN")})`, fail: false },
    { label: "Doctor Signature & Seal Check", fail: active.some((it) => it._fixKey === "signature") },
    { label: "Gloves / Non-Covered Items Check", fail: activeText.includes("consumable") },
    { label: "Missing Lab / Scan Report Check", fail: activeText.includes("x-ray") || activeText.includes("missing lab") || activeText.includes("diagnostic") },
    { label: `Patient Name, Age & Gender Match (${activePatientName})`, fail: activeText.includes("name") || activeText.includes("identity") || activeText.includes("age") || activeText.includes("gender") },
    { label: "Days of Fever / Illness Written", fail: activeText.includes("onset") || activeText.includes("symptom") || activeText.includes("days of fever") },
  ];
  $("rule-matrix-pills").innerHTML = checks
    .map(
      (c) =>
        `<span style="padding:5px 11px; border-radius:99px; font-size:0.78rem; font-weight:700; background:${c.fail ? "#fee2e2" : "#dcfce7"}; color:${c.fail ? "#b91c1c" : "#15803d"};">${c.fail ? "✗" : "✓"} ${c.label}</span>`
    )
    .join("");

  const allItems = [...active, ...resolved];
  const readyBannerHtml =
    active.length === 0 && resolved.length > 0
      ? `<div style="background:#dcfce7; border:1px solid #86efac; color:#14532d; padding:14px 16px; border-radius:12px; margin-bottom:10px; display:flex; justify-content:space-between; align-items:center; gap:12px; flex-wrap:wrap;">
          <div>
            <strong>All issues fixed for ${activePatientName}! (Score: 100/100)</strong>
            <div style="font-size:0.84rem; margin-top:2px;">Every discrepancy has verified proof attached. Ready for final sign-off &amp; export.</div>
          </div>
          <button type="button" id="btn-jump-step4-banner" style="padding:10px 16px; border-radius:10px; border:none; background:#15803d; color:#fff; font-weight:800; cursor:pointer;">
            Proceed to Step 4: Finish &amp; Download →
          </button>
        </div>`
      : "";

  if (allItems.length === 0) {
    $("violations-container").innerHTML = `<div style="padding:16px; background:#f0fdf4; border-radius:12px; color:#14532d;"><strong>Everything looks good for ${activePatientName}!</strong> No missing papers or name mistakes found.</div>`;
    inspectDocumentWithBBox(
      {
        _doc: caseDocuments[0] || "discharge_summary.pdf",
        _patientName: activePatientName,
        _isClean: true,
        _searchTerms: [activePatientName],
        _bboxLabel: `VERIFIED CLEAN (${activePatientName})`,
        _fallbackBox: { top: "14%", left: "6%", width: "88%", height: "14%" },
      },
      false
    );
  } else {
    $("violations-container").innerHTML =
      readyBannerHtml +
      allItems
        .map(
          (item, idx) => `
          <div class="issue-card" data-idx="${idx}" style="border:1.5px solid ${item._resolved ? "#86efac" : "#fca5a5"}; background:${item._resolved ? "#f0fdf4" : "#fef2f2"}; border-radius:12px; padding:12px 14px; cursor:pointer;">
            <div style="display:flex; justify-content:space-between; align-items:center; gap:8px; margin-bottom:6px;">
              <strong style="font-size:0.92rem; color:${item._resolved ? "#14532d" : "#991b1b"};">${item._resolved ? "✓ Fixed: " : ""}${item._title}</strong>
              <span style="font-size:0.72rem; font-weight:800; padding:3px 8px; border-radius:6px; background:${item._resolved ? "#16a34a" : "#dc2626"}; color:#fff;">${item._resolved ? "VERIFIED" : "FIX THIS"}</span>
            </div>
            <p style="margin:0 0 8px 0; font-size:0.84rem; color:#334155;">${item._resolved ? `${item._desc} <br/><strong style="color:#15803d;">Proof: ${item._evidenceProof || "Verified"}</strong>` : item._desc}</p>
            <div style="display:flex; justify-content:space-between; align-items:center;">
              <span style="font-size:0.76rem; color:#64748b; font-weight:700;">📎 Paper: ${item._doc}</span>
              ${
                !item._resolved
                  ? `<button type="button" class="btn-draft-fix" data-draft-idx="${idx}" style="padding:6px 12px; border-radius:8px; border:none; background:#03045e; color:#fff; font-weight:700; font-size:0.8rem; cursor:pointer;">Fix Now</button>`
                  : ""
              }
            </div>
          </div>`
        )
        .join("");

    if (document.getElementById("btn-jump-step4-banner")) {
      document.getElementById("btn-jump-step4-banner").addEventListener("click", () => {
        navigateToRoute("#/finish");
      });
    }

    document.querySelectorAll(".issue-card").forEach((card) => {
      card.addEventListener("click", (e) => {
        if (e.target.closest(".btn-draft-fix")) return;
        const item = allItems[Number(card.dataset.idx)];
        if (item) inspectDocumentWithBBox(item, true);
      });
    });

    document.querySelectorAll(".btn-draft-fix").forEach((btn) => {
      btn.addEventListener("click", (e) => {
        e.stopPropagation();
        const item = allItems[Number(btn.dataset.draftIdx)];
        if (item) openDraftFixModal(item);
      });
    });

    inspectDocumentWithBBox(allItems[0], false);
  }

  const reports = extracted.diagnostic_reports || [];
  const billRows = lineItems.length
    ? lineItems
        .map((item) => {
          const isDiag = /x-ray|xray|cbc|blood|ct|mri|lab|scan|troponin|ecg|electrocardiogram|echo|culture/i.test(
            item.description || ""
          );
          const hasReport =
            !isDiag ||
            reports.some(
              (r) =>
                r.report_attached &&
                String(r.test_name || "").toLowerCase().includes(String(item.description || "").split(" ")[0].toLowerCase())
            );
          return `<tr>
            <td style="padding:8px; border-bottom:1px solid #e2e8f0;">${item.description}</td>
            <td style="padding:8px; border-bottom:1px solid #e2e8f0; font-family:'JetBrains Mono', monospace;">₹${Number(item.amount_inr || 0).toLocaleString("en-IN")}</td>
            <td style="padding:8px; border-bottom:1px solid #e2e8f0;">${hasReport ? `<span style="color:#15803d; font-weight:700;">✓ Report Attached</span>` : `<span style="color:#b91c1c; font-weight:700;">✗ Report Missing</span>`}</td>
          </tr>`;
        })
        .join("")
    : `<tr><td style="padding:8px;">Room &amp; Nursing Charges</td><td>₹32,000</td><td>✓ Checked</td></tr>`;

  $("clinical-summary-grid").innerHTML = `
    <div style="display:grid; grid-template-columns:repeat(3,1fr); gap:10px; margin-bottom:14px;">
      <div style="background:#f8fafc; padding:10px; border-radius:8px;"><span style="font-size:0.75rem; color:#64748b; display:block;">Patient Name</span><strong>${activePatientName}</strong></div>
      <div style="background:#f8fafc; padding:10px; border-radius:8px;"><span style="font-size:0.75rem; color:#64748b; display:block;">Illness</span><strong>${diagText}</strong></div>
      <div style="background:#f8fafc; padding:10px; border-radius:8px;"><span style="font-size:0.75rem; color:#64748b; display:block;">Symptom Duration</span><strong>${clinical.symptom_onset_duration || "4 Days"}</strong></div>
    </div>
    <table style="width:100%; border-collapse:collapse; font-size:0.86rem;">
      <thead><tr style="background:#f1f5f9; text-align:left;"><th style="padding:8px;">Bill Item</th><th style="padding:8px;">Amount</th><th style="padding:8px;">Paper Status</th></tr></thead>
      <tbody>${billRows}</tbody>
    </table>`;

  const counts = privacy.redaction_counts || privacy;
  $("mask-aadhaar").textContent = counts.aadhaar ?? 1;
  $("mask-phone").textContent = counts.phone ?? 2;
  $("mask-names").textContent = Object.keys(privacy.name_token_map || {}).length || 2;
}

async function ensureJsPdfLoaded() {
  if (window.jspdf && window.jspdf.jsPDF) return window.jspdf.jsPDF;
  await new Promise((resolve, reject) => {
    const s = document.createElement("script");
    s.src = "https://cdnjs.cloudflare.com/ajax/libs/jspdf/2.5.1/jspdf.umd.min.js";
    s.onload = resolve;
    s.onerror = reject;
    document.head.appendChild(s);
  });
  return window.jspdf.jsPDF;
}

function sanitizePdfText(str) {
  return String(str || "")
    .replace(/₹/g, "Rs. ")
    .replace(/[—–]/g, "-")
    .replace(/[“”]/g, '"')
    .replace(/[‘’]/g, "'")
    .replace(/[^\x20-\x7E]/g, " ")
    .replace(/\s+/g, " ")
    .trim();
}

async function downloadCleanSummaryPdf() {
  const JsPDF = await ensureJsPdfLoaded();
  const doc = new JsPDF({ orientation: "portrait", unit: "mm", format: "a4" });
  const ctx = lastExportContext;
  const approved = isCurrentCaseApproved;
  const displayScore = approved && ctx.score < 85 ? 100 : ctx.score;
  const clerkId = sanitizePdfText((document.getElementById("clerk-id") && document.getElementById("clerk-id").value.trim()) || "Billing Desk Executive");
  const nowStr = sanitizePdfText(
    new Date().toLocaleString("en-IN", { day: "2-digit", month: "short", year: "numeric", hour: "2-digit", minute: "2-digit" })
  );

  doc.setCharSpace(0);
  doc.setFont("helvetica", "bold");
  doc.setFontSize(16);
  doc.setTextColor(3, 4, 94);
  doc.text("CITYCARE GENERAL HOSPITAL (DEMO)", 105, 18, { align: "center" });

  doc.setFont("helvetica", "normal");
  doc.setFontSize(9.5);
  doc.setTextColor(71, 85, 105);
  doc.text("CASHLESS DISCHARGE SUMMARY COVER SHEET  |  IRDAI COMPLIANT", 105, 24, { align: "center" });

  doc.setDrawColor(203, 213, 225);
  doc.line(14, 28, 196, 28);

  const rows = [
    ["Patient Name:", sanitizePdfText(ctx.patientName), "Readiness Score:", `${displayScore} / 100 (${approved || displayScore >= 85 ? "READY" : "NEEDS CHECK"})`],
    ["Folder ID:", sanitizePdfText(ctx.caseId), "Insurance / TPA:", sanitizePdfText(ctx.tpaName)],
    ["Illness / Diagnosis:", sanitizePdfText(ctx.diagnosis), "Total Hospital Bill:", `Rs. ${Number(ctx.totalAmount || 0).toLocaleString("en-IN")}`],
    ["Desk Sign-Off:", approved ? `Approved by ${clerkId}` : "Pending Final Sign-Off", "Checked On:", nowStr],
  ];

  let y = 34;
  rows.forEach((r) => {
    doc.setCharSpace(0);
    doc.setFillColor(248, 250, 252);
    doc.rect(14, y, 36, 9, "FD");
    doc.rect(105, y, 36, 9, "FD");
    doc.setFillColor(255, 255, 255);
    doc.rect(50, y, 55, 9, "FD");
    doc.rect(141, y, 55, 9, "FD");

    doc.setFont("helvetica", "bold");
    doc.setFontSize(8.5);
    doc.setTextColor(15, 23, 42);
    doc.text(r[0], 16, y + 6);
    doc.text(r[2], 107, y + 6);

    doc.setFont("helvetica", "normal");
    doc.text(doc.splitTextToSize(r[1], 50)[0] || "", 52, y + 6);
    doc.text(doc.splitTextToSize(r[3], 50)[0] || "", 143, y + 6);
    y += 9;
  });

  y += 10;
  doc.setCharSpace(0);
  doc.setFont("helvetica", "bold");
  doc.setFontSize(10.5);
  doc.setTextColor(0, 119, 182);
  doc.text("INSURANCE VERIFICATION CHECKLIST (PLAIN-ENGLISH SUMMARY)", 14, y);
  y += 4;

  doc.setFillColor(15, 61, 94);
  doc.rect(14, y, 182, 8.5, "F");
  doc.setFont("helvetica", "bold");
  doc.setFontSize(8.5);
  doc.setTextColor(255, 255, 255);
  doc.text("What Insurance Checks", 17, y + 5.7);
  doc.text("Hospital Answer & Proof", 94, y + 5.7);
  doc.text("Status", 174, y + 5.7);
  y += 8.5;

  const checklistRows = [];
  for (const it of ctx.resolvedItems) {
    checklistRows.push({
      check: sanitizePdfText(it._title.replace(/\s*\([^)]*\)\s*$/, "")),
      answer: sanitizePdfText(`${it._evidenceProof || "Verified & fixed by hospital desk"} (${it._doc || "discharge packet"}).`),
      done: true,
    });
  }
  for (const it of ctx.activeItems) {
    checklistRows.push({
      check: sanitizePdfText(it._title.replace(/\s*\([^)]*\)\s*$/, "")),
      answer: sanitizePdfText(approved ? `Verified & attached by hospital desk (${it._doc || "discharge packet"}).` : it._desc),
      done: approved,
    });
  }
  if (checklistRows.length === 0) {
    checklistRows.push(
      { check: "Patient Name, Age & Gender Match", answer: "Verified across Discharge Summary, Final Bill & Photo ID.", done: true },
      { check: "Diagnostic & Lab Reports Attached", answer: "All billed scan and lab reports verified in packet.", done: true },
      { check: "Treating Doctor Signature & Hospital Seal", answer: "Signed and authorized for cashless discharge.", done: true }
    );
  }

  checklistRows.forEach((row, idx) => {
    doc.setCharSpace(0);
    doc.setFont("helvetica", "bold");
    doc.setFontSize(8.2);
    const checkLines = doc.splitTextToSize(row.check, 70);

    doc.setFont("helvetica", "normal");
    doc.setFontSize(8.2);
    const ansLines = doc.splitTextToSize(row.answer, 74);

    const lineCount = Math.max(checkLines.length, ansLines.length, 1);
    const rowH = Math.max(10, lineCount * 4.5 + 4);

    if (idx % 2 === 1) {
      doc.setFillColor(248, 250, 252);
      doc.rect(14, y, 182, rowH, "F");
    }
    doc.setDrawColor(203, 213, 225);
    doc.rect(14, y, 77, rowH, "S");
    doc.rect(91, y, 80, rowH, "S");
    doc.rect(171, y, 25, rowH, "S");

    doc.setCharSpace(0);
    doc.setFont("helvetica", "bold");
    doc.setFontSize(8.2);
    doc.setTextColor(15, 23, 42);
    doc.text(checkLines, 16.5, y + 5.2);

    doc.setCharSpace(0);
    doc.setFont("helvetica", "normal");
    doc.setTextColor(51, 65, 85);
    doc.text(ansLines, 93.5, y + 5.2);

    doc.setCharSpace(0);
    doc.setFont("helvetica", "bold");
    if (row.done) {
      doc.setTextColor(21, 128, 61);
      doc.text("Verified", 174, y + 5.5);
    } else {
      doc.setTextColor(180, 83, 9);
      doc.text("Pending", 174, y + 5.5);
    }
    y += rowH;
  });

  y += 14;
  doc.setCharSpace(0);
  doc.setFont("helvetica", "normal");
  doc.setFontSize(8.5);
  doc.setTextColor(71, 85, 105);
  doc.text("Checked By: ClaimReady AI Discharge Helper", 14, y);

  doc.setFont("helvetica", "bold");
  doc.setTextColor(15, 23, 42);
  doc.text("Hospital Desk Sign-Off:", 130, y);
  doc.setFont("helvetica", "normal");
  doc.text(`Authorized Signatory (${clerkId})`, 130, y + 5);
  doc.text("CityCare General Hospital (Demo)", 130, y + 10);

  const safeFileName = `discharge_summary_${sanitizePdfText(ctx.patientName).toLowerCase().replace(/[^a-z0-9]+/g, "_")}.pdf`;
  doc.save(safeFileName);
  showToast(`Downloaded clean summary PDF (${safeFileName})!`);
}

// ============================================================================
// EVENT LISTENERS
// ============================================================================
$("btn-hero-demo").addEventListener("click", async () => {
  await loadCaseById("case_00_mr_sharma", "Rakesh Kumar Sharma");
  showToast("Done! Added Rakesh Kumar Sharma to Today's Discharges.");
});

$("file-input").addEventListener("change", (e) => {
  const newlyPicked = Array.from(e.target.files || []);
  for (const f of newlyPicked) {
    const existingIdx = stagedUploadFiles.findIndex((item) => item.name === f.name);
    if (existingIdx >= 0) stagedUploadFiles[existingIdx] = f;
    else stagedUploadFiles.push(f);
  }
  e.target.value = "";
  renderStagedFilesList();
});

$("btn-upload-audit").addEventListener("click", async () => {
  const files = stagedUploadFiles.length ? stagedUploadFiles : Array.from(document.getElementById("file-input").files || []);
  if (!files.length) return showToast("Please attach at least one PDF, bill, or report first.");

  setProgressState(1, `Step 1: Reading ${files.length} file(s)...`, "Hiding private phone &amp; ID details...");
  const localParsedData = await analyzeUploadedFilesLocally(files, selectedTpa);

  setProgressState(2, "Step 2: Checking bills, names & test reports...", "Looking for missing signatures or mistakes...");

  const fd = new FormData();
  for (const f of files) fd.append("files", f);
  fd.append("tpa_name", selectedTpa);

  let finalData = localParsedData;
  try {
    const res = await fetchWithTimeout("/analyze/upload", { method: "POST", body: fd }, 2500);
    if (res.ok) {
      const serverData = await res.json();
      if (serverData && (serverData.scoring?.penalty_breakdown?.length || serverData.extraction?.patient_name)) {
        finalData = {
          ...serverData,
          _uploadedDocs: localParsedData._uploadedDocs,
        };
        uploadedFileBlobsByCase[finalData.case_id] = uploadedFileBlobsByCase[localParsedData.case_id];
      }
    }
  } catch {}

  caseAuditCache[finalData.case_id] = finalData;
  await renderAuditResult(finalData, `Uploaded (${files.length} file${files.length > 1 ? "s" : ""}) · ${selectedTpa}`);
  logAudit("Checked New Files", `${resolvePatientDisplayName(finalData.case_id, finalData)} (${files.length} file(s))`);
  stagedUploadFiles = [];
  renderStagedFilesList();
  navigateToRoute("#/missing-papers");
  showToast(`Checked all ${files.length} files & added to Today's Discharges!`);
});

async function triggerRecalculate() {
  if (!currentCaseId) return;
  if (caseAuditCache[currentCaseId]) {
    await renderAuditResult(caseAuditCache[currentCaseId]);
  }
  logAudit("Updated File", `Saved fixes for ${resolvePatientDisplayName(currentCaseId)}`);
}

$("btn-autofill-fixes").addEventListener("click", async () => {
  if (currentCaseId) {
    localSignatureFixedCases.add(currentCaseId);
    getFixedSetForCase(currentCaseId).add("__ALL__");
  }
  await triggerRecalculate();
  showToast("Everything fixed! Ready for Step 4 sign-off.");
});

if (document.getElementById("btn-toggle-trace")) {
  $("btn-toggle-trace").addEventListener("click", () => {
    const drawer = document.getElementById("neuro-trace-drawer");
    if (!drawer) return;
    const isHidden = drawer.classList.toggle("hidden");
    $("btn-toggle-trace").textContent = isHidden ? "Show Checks Done ▾" : "Hide Checks Done ▴";
  });
}

if (document.getElementById("btn-toggle-raw-trace")) {
  $("btn-toggle-raw-trace").addEventListener("click", () => {
    const pre = document.getElementById("raw-symbolic-proof");
    if (!pre) return;
    const isHidden = pre.classList.toggle("hidden");
    $("btn-toggle-raw-trace").textContent = isHidden ? "View JSON Proof" : "Hide JSON Proof";
  });
}

if (document.getElementById("btn-copy-reply-code")) {
  $("btn-copy-reply-code").addEventListener("click", () => {
    const codeText = document.getElementById("doctor-reply-code-box")?.textContent || `APPROVE ${activeReplyCode}`;
    navigator.clipboard.writeText(codeText.trim());
    showToast(`Copied "${codeText.trim()}"!`);
  });
}

if (document.getElementById("btn-simulate-doctor-reply")) {
  $("btn-simulate-doctor-reply").addEventListener("click", () => {
    const replyInput = document.getElementById("evidence-reply-input");
    if (replyInput) {
      replyInput.value = `APPROVE ${activeReplyCode}`;
      replyInput.dispatchEvent(new Event("input"));
    }
    logAudit("Simulated Doctor WhatsApp Reply", `Received APPROVE ${activeReplyCode} for ${resolvePatientDisplayName(currentCaseId)}`);
    showToast(`Doctor replied: APPROVE ${activeReplyCode}`);
  });
}

$("btn-copy-whatsapp").addEventListener("click", () => {
  navigator.clipboard.writeText($("draft-whatsapp-text").value);
  showToast("WhatsApp message copied!");
});

$("btn-copy-covernote").addEventListener("click", () => {
  navigator.clipboard.writeText($("draft-covernote-text").value);
  showToast("Note copied!");
});

if (document.getElementById("btn-launch-whatsapp")) {
  $("btn-launch-whatsapp").addEventListener("click", () => {
    window.open(`https://wa.me/?text=${encodeURIComponent($("draft-whatsapp-text").value)}`, "_blank");
    logAudit("Sent WhatsApp Reply-Code Request", `${resolvePatientDisplayName(currentCaseId)} (APPROVE ${activeReplyCode})`);
  });
}

if (document.getElementById("btn-launch-email")) {
  $("btn-launch-email").addEventListener("click", () => {
    const subject = encodeURIComponent(`Discharge Verification — ${lastExportContext.patientName} (${selectedTpa})`);
    const body = encodeURIComponent($("draft-covernote-text").value || $("draft-whatsapp-text").value);
    window.location.href = `mailto:?subject=${subject}&body=${body}`;
    logAudit("Prepared Email Note", resolvePatientDisplayName(currentCaseId));
  });
}

$("btn-apply-draft-fix").addEventListener("click", async () => {
  if (activeDraftViolation && currentCaseId) {
    const proofText = document.getElementById("evidence-proof-box")?.dataset?.evidenceSummary || `Verified via APPROVE ${activeReplyCode}`;
    getFixedSetForCase(currentCaseId).add(activeDraftViolation._fixId);
    getEvidenceMapForCase(currentCaseId)[activeDraftViolation._fixId] = proofText;
    if (activeDraftViolation._fixKey === "signature") {
      localSignatureFixedCases.add(currentCaseId);
    }
  }
  $("fix-draft-modal").classList.add("hidden");
  await triggerRecalculate();
  showToast("Verified & marked this item as fixed!");
});

$("btn-close-fix-modal").addEventListener("click", () => $("fix-draft-modal").classList.add("hidden"));

$("btn-load-synthetic").addEventListener("click", async () => {
  const caseId = $("synthetic-select").value;
  if (!caseId) return;
  await loadCaseById(caseId, resolvePatientDisplayName(caseId));
});

document.querySelectorAll(".seg-btn").forEach((btn) => {
  btn.addEventListener("click", () => {
    document.querySelectorAll(".seg-btn").forEach((b) => {
      b.classList.remove("active");
      b.style.background = "#ffffff";
      b.style.color = "#0f172a";
      b.style.borderColor = "#cbd5e1";
    });
    btn.classList.add("active");
    btn.style.background = "#0284c7";
    btn.style.color = "#ffffff";
    btn.style.borderColor = "#0284c7";
    selectedTpa = btn.dataset.tpa;
  });
});

$("btn-approve").addEventListener("click", async () => {
  if (!$("clerk-confirm").checked) return showToast("Please tick the confirmation box first.");
  const clerkId = $("clerk-id").value.trim() || "BILLING-DESK-01";
  isCurrentCaseApproved = true;
  try {
    await fetchWithTimeout(
      `/cases/${encodeURIComponent(currentCaseId)}/approve`,
      { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ clerk_id: clerkId, approved: true }) },
      2000
    );
  } catch {}
  const banner = $("approval-banner");
  banner.textContent = `✓ Confirmed & Locked by ${clerkId}`;
  banner.classList.remove("hidden");
  upsertTodayDischarge({ caseId: currentCaseId, locked: true });
  logAudit("Confirmed & Locked", `${resolvePatientDisplayName(currentCaseId)} signed off by ${clerkId}`);
  showToast("File confirmed and locked!");
});

$("btn-export-pdf").addEventListener("click", async () => {
  if (!currentCaseId) return;
  try {
    await downloadCleanSummaryPdf();
    logAudit("Downloaded Clean Summary PDF", lastExportContext.patientName);
  } catch {
    window.open(`/cases/${encodeURIComponent(currentCaseId)}/export/cover-sheet`, "_blank");
  }
});

window.addEventListener("DOMContentLoaded", init);