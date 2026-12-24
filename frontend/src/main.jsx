import { LanguageSwitch, useLocale, t } from "./locale.jsx";
import React, { useEffect, useMemo, useState } from "react";
import { createRoot } from "react-dom/client";
import {
  Brain,
  Camera,
  CalendarDays,
  Check,
  ChevronDown,
  ChevronUp,
  ClipboardList,
  Database,
  Download,
  Edit3,
  Eye,
  FileText,
  Image,
  Keyboard,
  Lock,
  LogOut,
  Plus,
  RefreshCw,
  Search,
  Send,
  Trash2,
  UserRound,
  X,
} from "lucide-react";
import "./styles.css";

const DEMO = import.meta.env.VITE_DEMO === "1";
const LOCAL_HOSTS = new Set(["localhost", "127.0.0.1", "::1"]);
const API_BASE =
  (import.meta.env.PROD ? (import.meta.env.VITE_API_BASE_URL || "").replace(/\/$/, "") : import.meta.env.VITE_API_BASE_URL) ??
  (LOCAL_HOSTS.has(window.location.hostname) ? "http://localhost:8000" : "");

const DOCUMENT_TYPES = [
  ["lab_report", "检验单"],
  ["order_sheet", "医嘱单"],
  ["admission_note", "入院记录"],
  ["progress_note", "病程记录"],
  ["discharge_summary", "出院小结"],
];

const SUMMARY_SECTIONS = [
  ["documents", "资料"],
  ["confirmed_drafts", "确认草稿"],
  ["labs", "检验"],
  ["timeline_events", "时间轴"],
  ["treatments", "治疗"],
  ["fever_events", "发热"],
  ["antibiotics", "抗感染药物"],
  ["microbiology_results", "微生物"],
  ["calendar_todos", "待办事项"],
];

const TEMPLATE_TYPES = [
  ["free_text", "自由文本"],
  ["timeline", "时间轴"],
  ["fever", "发热"],
  ["antibiotic", "抗感染药物"],
  ["lab", "检验"],
  ["microbiology", "微生物"],
  ["treatment", "治疗"],
];

const TREATMENT_CATEGORIES = [
  ["chemotherapy_regimen", "化疗方案"],
  ["supportive", "支持治疗"],
  ["other", "其他治疗"],
];

const SUPPORTIVE_TYPES = ["升白细胞", "输红细胞", "输血小板", "促血小板生成", "免疫球蛋白", "其他支持治疗"];
const SUPPORTIVE_DRUGS = {
  升白细胞: ["瑞白", "G-CSF", "非格司亭", "聚乙二醇重组人粒细胞刺激因子"],
  输红细胞: ["红细胞悬液", "悬浮红细胞", "洗涤红细胞"],
  输血小板: ["单采血小板", "机采血小板", "血小板治疗量"],
  促血小板生成: ["罗普司亭", "TPO", "艾曲泊帕", "海曲泊帕"],
};

const ANTIINFECTIVE_DRUGS = {
  抗细菌: [
    "美罗培南",
    "亚胺培南西司他丁",
    "比阿培南",
    "头孢哌酮舒巴坦",
    "哌拉西林他唑巴坦",
    "头孢他啶",
    "头孢吡肟",
    "氨曲南",
    "万古霉素",
    "替考拉宁",
    "利奈唑胺",
    "达托霉素",
    "左氧氟沙星",
    "莫西沙星",
    "阿米卡星",
    "替加环素",
    "多黏菌素B",
  ],
  抗真菌: ["伏立康唑", "泊沙康唑", "伊曲康唑", "氟康唑", "卡泊芬净", "米卡芬净", "两性霉素B", "脂质体两性霉素B"],
  抗病毒: ["阿昔洛韦", "更昔洛韦", "缬更昔洛韦", "膦甲酸钠", "奥司他韦", "恩替卡韦", "替诺福韦"],
};

const LAB_GROUPS = [
  ["cbc", "血常规", ["WBC", "HGB", "PLT", "NEUT#", "ANC", "NEUT%"]],
  ["liver_renal", "肝肾功", ["ALT", "AST", "TBIL", "ALB", "CREA", "BUN", "UA"]],
  ["electrolyte", "电解质", ["Na", "K", "Cl", "Ca"]],
  ["infection", "感染指标", ["CRP", "PCT"]],
  ["custom", "自定义", []],
];

const CORE_LAB_NAMES = new Set(LAB_GROUPS.flatMap(([, , names]) => names.map((name) => name.toUpperCase())));

const LAB_REFERENCE_RANGES = {
  WBC: { low: 3.5, high: 9.5 },
  HGB: { low: 115, high: 150 },
  PLT: { low: 125, high: 350 },
  "NEUT#": { low: 1.8, high: 6.3 },
  ANC: { low: 1.8, high: 6.3 },
  "NEUT%": { low: 40, high: 75 },
  CRP: { low: 0, high: 10 },
  PCT: { low: 0, high: 0.05 },
  ALT: { low: 7, high: 40 },
  AST: { low: 13, high: 35 },
  TBIL: { low: 3.4, high: 20.5 },
  ALB: { low: 40, high: 55 },
  CREA: { low: 41, high: 81 },
  BUN: { low: 2.9, high: 8.2 },
  UA: { low: 150, high: 360 },
  NA: { low: 137, high: 147 },
  K: { low: 3.5, high: 5.3 },
  CL: { low: 99, high: 110 },
  CA: { low: 2.11, high: 2.52 },
};

function todayIsoDate() {
  const now = new Date();
  const offset = now.getTimezoneOffset() * 60000;
  return new Date(now.getTime() - offset).toISOString().slice(0, 10);
}

function daysAgoIsoDate(days) {
  const now = new Date();
  now.setDate(now.getDate() - days);
  const offset = now.getTimezoneOffset() * 60000;
  return new Date(now.getTime() - offset).toISOString().slice(0, 10);
}

function nowLocalDateTimeInput() {
  const now = new Date();
  const offset = now.getTimezoneOffset() * 60000;
  return new Date(now.getTime() - offset).toISOString().slice(0, 16);
}

async function apiErrorMessage(response) {
  let body = "";
  try {
    body = await response.text();
  } catch {
    body = "";
  }
  let detail = body;
  try {
    const parsed = JSON.parse(body);
    detail = parsed.detail || parsed.message || body;
  } catch {
    detail = body;
  }
  if (response.status === 404) return t("接口不存在，请确认前后端都已更新并重建后端容器。");
  if (response.status === 413) return detail || t("图片过大，请压缩后再上传。");
  if (response.status === 415) return detail || t("文件类型不支持，请上传 JPG、PNG 或 WebP 图片。");
  if (response.status === 401) return t("登录已过期，请重新登录。");
  return detail || t("请求失败：HTTP {}", response.status);
}

function createEmptyTemplate() {
  const today = todayIsoDate();
  return {
  date: nowLocalDateTimeInput(),
  temperature: "",
  context: "",
  drug: "",
  dose: "",
  route: "",
  frequency: "",
  startDate: today,
  endDate: "",
  plannedEndDate: "",
  actualEndDate: "",
  stopReason: "",
  indication: "",
  regimenName: "",
  components: "",
  labDate: today,
  wbc: "",
  neutAbs: "",
  hgb: "",
  plt: "",
  crp: "",
  pct: "",
  alt: "",
  ast: "",
  tbil: "",
  alb: "",
  crea: "",
  bun: "",
  ua: "",
  na: "",
  k: "",
  cl: "",
  ca: "",
  customName: "",
  customValue: "",
  customUnit: "",
  specimen: "",
    organism: "",
    susceptibility: "",
    timelineDate: today,
    timelineType: "other",
    timelineTitle: "",
    timelineDetails: "",
    category: "chemotherapy_regimen",
  supportType: "",
  note: "",
  };
}

const EMPTY_TEMPLATE = createEmptyTemplate();

function createEmptyEpisodeForm() {
  return {
    episode_no: "",
    admission_date: todayIsoDate(),
    discharge_date: "",
    department: "",
    reason: "",
    diagnosis_snapshot: "",
    status: "inpatient",
  };
}

function App() {
  useLocale();
  const [patients, setPatients] = useState([]);
  const [deletedPatients, setDeletedPatients] = useState([]);
  const [drafts, setDrafts] = useState([]);
  const [summary, setSummary] = useState(null);
  const [ocrStatus, setOcrStatus] = useState(null);
  const [authRequired, setAuthRequired] = useState(null);
  const [token, setToken] = useState(() => localStorage.getItem("hpm_token") || "");
  const [currentUser, setCurrentUser] = useState(null);
  const [users, setUsers] = useState([]);
  const [newUser, setNewUser] = useState({ username: "", password: "", display_name: "", is_admin: false });
  const [loginUsername, setLoginUsername] = useState(() => localStorage.getItem("hpm_username") || "doctor");
  const [loginPassword, setLoginPassword] = useState("");
  const [selectedPatientId, setSelectedPatientId] = useState("");
  const [entryEpisodeId, setEntryEpisodeId] = useState("");
  const [episodeFilter, setEpisodeFilter] = useState("all");
  const [episodeForm, setEpisodeForm] = useState(() => createEmptyEpisodeForm());
  const [editingEpisodeId, setEditingEpisodeId] = useState(null);
  const [patientQuery, setPatientQuery] = useState("");
  const [displayLabel, setDisplayLabel] = useState("");
  const [documentType, setDocumentType] = useState("lab_report");
  const [manualType, setManualType] = useState("manual_note");
  const [templateType, setTemplateType] = useState("free_text");
  const [templateFields, setTemplateFields] = useState(() => createEmptyTemplate());
  const [manualText, setManualText] = useState("");
  const [files, setFiles] = useState([]);
  const [assessmentDate, setAssessmentDate] = useState(() => todayIsoDate());
  const [assessmentResult, setAssessmentResult] = useState(null);
  const [assessmentBusy, setAssessmentBusy] = useState(false);
  const [allowExternalAssessment, setAllowExternalAssessment] = useState(false);
  const [expandedDraftId, setExpandedDraftId] = useState(null);
  const [draftEdits, setDraftEdits] = useState({});
  const [draftEditErrors, setDraftEditErrors] = useState({});
  const [draftEpisodeIds, setDraftEpisodeIds] = useState({});
  const [editingRecord, setEditingRecord] = useState(null);
  const [recordEditText, setRecordEditText] = useState("");
  const [recordEditError, setRecordEditError] = useState("");
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState("");

  const selectedPatient = useMemo(
    () => patients.find((patient) => patient.patient_id === selectedPatientId),
    [patients, selectedPatientId]
  );
  const canWriteSelectedPatient = !selectedPatient || Boolean(selectedPatient.is_owner || currentUser?.is_admin);

  const filteredPatients = useMemo(() => {
    const keyword = patientQuery.trim().toLowerCase();
    if (!keyword) return patients;
    return patients.filter((patient) =>
      [patient.patient_id, patient.display_label]
        .filter(Boolean)
        .some((value) => String(value).toLowerCase().includes(keyword))
    );
  }, [patients, patientQuery]);

  function apiFetch(path, options = {}, tokenOverride = token) {
    const headers = new Headers(options.headers || {});
    if (tokenOverride) headers.set("Authorization", `Bearer ${tokenOverride}`);
    return fetch(`${API_BASE}${path}`, { ...options, headers });
  }

  async function refresh(patientId = selectedPatientId, tokenOverride = token) {
    const [patientRes, deletedPatientRes, draftRes, processingDraftRes, ocrRes] = await Promise.all([
      apiFetch("/api/patients", {}, tokenOverride),
      apiFetch("/api/patients-deleted", {}, tokenOverride),
      apiFetch("/api/drafts?status=pending", {}, tokenOverride),
      apiFetch("/api/drafts?status=processing", {}, tokenOverride),
      apiFetch("/api/ocr/status", {}, tokenOverride),
    ]);
    if (patientRes.status === 401 || deletedPatientRes.status === 401 || draftRes.status === 401) {
      logout();
      return;
    }
    const patientData = await patientRes.json();
    const deletedPatientData = deletedPatientRes.ok ? await deletedPatientRes.json() : [];
    const draftData = [
      ...(await draftRes.json()),
      ...(processingDraftRes.ok ? await processingDraftRes.json() : []),
    ].sort((a, b) => b.id - a.id);
    if (ocrRes.ok) setOcrStatus(await ocrRes.json());
    setPatients(patientData);
    if (DEMO && !patientId && tokenOverride && !token && patientData.length === 1) {
      setSelectedPatientId(patientData[0].patient_id);
    }
    setDeletedPatients(deletedPatientData);
    setDrafts(draftData);
    await loadCurrentUser(tokenOverride);
    setDraftEdits((current) => {
      const next = { ...current };
      for (const draft of draftData) {
        if (!next[draft.id]) next[draft.id] = JSON.stringify(draft.payload, null, 2);
      }
      return next;
    });
    setDraftEpisodeIds((current) => {
      const next = { ...current };
      for (const draft of draftData) {
        if (next[draft.id] === undefined) next[draft.id] = draft.admission_episode_id ? String(draft.admission_episode_id) : "";
      }
      return next;
    });
    if (patientId) await loadSummary(patientId, tokenOverride);
    else setSummary(null);
  }

  async function loadSummary(patientId, tokenOverride = token) {
    const res = await apiFetch(`/api/patients/${patientId}/summary`, {}, tokenOverride);
    if (res.status === 401) {
      logout();
      return;
    }
    if (!res.ok) {
      setSummary(null);
      return;
    }
    setSummary(await res.json());
  }

  async function loadCurrentUser(tokenOverride = token) {
    if (!authRequired && authRequired !== null) return;
    const meRes = await apiFetch("/api/users/me", {}, tokenOverride);
    if (!meRes.ok) return;
    const me = await meRes.json();
    setCurrentUser(me);
    if (me?.is_admin) {
      const usersRes = await apiFetch("/api/users", {}, tokenOverride);
      if (usersRes.ok) setUsers(await usersRes.json());
    } else {
      setUsers([]);
    }
  }

  useEffect(() => {
    boot().catch(() => setMessage(t("无法连接后端，请检查 API 地址。")));
    if ("serviceWorker" in navigator) navigator.serviceWorker.register("/sw.js").catch(() => {});
  }, []);

  useEffect(() => {
    if (selectedPatientId) loadSummary(selectedPatientId).catch(() => setSummary(null));
    else setSummary(null);
    setEntryEpisodeId("");
    setEpisodeFilter("all");
    setEpisodeForm(createEmptyEpisodeForm());
    setEditingEpisodeId(null);
  }, [selectedPatientId]);

  useEffect(() => {
    if (!drafts.some((draft) => draft.status === "processing")) return undefined;
    const timer = window.setInterval(() => {
      refresh(selectedPatientId).catch(() => {});
    }, 3000);
    return () => window.clearInterval(timer);
  }, [drafts, selectedPatientId, token]);

  async function boot() {
    const res = await fetch(`${API_BASE}/api/auth/status`);
    const status = await res.json();
    setAuthRequired(status.auth_required);
    if (!status.auth_required || token) await refresh(selectedPatientId, token);
  }

  async function login(event) {
    event.preventDefault();
    setBusy(true);
    setMessage("");
    try {
      const res = await fetch(`${API_BASE}/api/auth/login`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ username: loginUsername.trim() || null, password: loginPassword }),
      });
      if (!res.ok) throw new Error(t("密码不正确"));
      const data = await res.json();
      localStorage.setItem("hpm_token", data.access_token);
      if (data.username || loginUsername.trim()) localStorage.setItem("hpm_username", data.username || loginUsername.trim());
      setToken(data.access_token);
      setCurrentUser(data.username ? { username: data.username, display_name: data.display_name, is_admin: data.is_admin } : null);
      setLoginPassword("");
      setMessage(t("已登录。"));
      await refresh(selectedPatientId, data.access_token);
    } catch (error) {
      setMessage(t("登录失败：{}", error.message));
    } finally {
      setBusy(false);
    }
  }

  function logout() {
    localStorage.removeItem("hpm_token");
    setToken("");
    setCurrentUser(null);
    setUsers([]);
    setPatients([]);
    setDrafts([]);
    setSummary(null);
    setMessage(t("登录已过期，请重新登录。"));
  }

  async function createPatient() {
    setBusy(true);
    setMessage("");
    try {
      const res = await apiFetch("/api/patients", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ display_label: displayLabel || null }),
      });
      if (!res.ok) throw new Error(await apiErrorMessage(res));
      const patient = await res.json();
      setPatients([patient, ...patients]);
      setSelectedPatientId(patient.patient_id);
      setDisplayLabel("");
      setMessage(t("已创建患者 {}", patient.patient_id));
      await loadSummary(patient.patient_id);
    } catch (error) {
      setMessage(t("创建失败：{}", error.message));
    } finally {
      setBusy(false);
    }
  }

  async function deleteSelectedPatient() {
    if (!selectedPatientId) {
      setMessage(t("请先选择要删除的患者。"));
      return;
    }
    const typed = window.prompt(t("患者将移入回收站，全部资料暂时隐藏。请输入完整 patient_id 确认：\n{}", selectedPatientId));
    if (typed !== selectedPatientId) {
      setMessage(t("删除已取消：确认 patient_id 不匹配。"));
      return;
    }
    setBusy(true);
    try {
      const res = await apiFetch(`/api/patients/${selectedPatientId}`, { method: "DELETE" });
      if (res.status === 401) {
        logout();
        return;
      }
      if (!res.ok) throw new Error(await apiErrorMessage(res));
      setMessage(t("患者 {} 已移入回收站，可随时恢复。", selectedPatientId));
      setSelectedPatientId("");
      setSummary(null);
      await refresh("");
    } catch (error) {
      setMessage(t("删除失败：{}", error.message));
    } finally {
      setBusy(false);
    }
  }

  async function restorePatient(patient) {
    if (!patient?.patient_id) return;
    setBusy(true);
    try {
      const res = await apiFetch(`/api/patients/${patient.patient_id}/restore`, { method: "POST" });
      if (!res.ok) throw new Error(await apiErrorMessage(res));
      setMessage(t("患者 {} 已恢复。", patient.patient_id));
      await refresh(patient.patient_id);
      setSelectedPatientId(patient.patient_id);
    } catch (error) {
      setMessage(t("恢复患者失败：{}", error.message));
    } finally {
      setBusy(false);
    }
  }

  async function createUser(event) {
    event.preventDefault();
    if (!newUser.username.trim() || !newUser.password) {
      setMessage(t("请填写用户名和密码。"));
      return;
    }
    setBusy(true);
    try {
      const res = await apiFetch("/api/users", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ ...newUser, username: newUser.username.trim() }),
      });
      if (!res.ok) throw new Error(await apiErrorMessage(res));
      setNewUser({ username: "", password: "", display_name: "", is_admin: false });
      setMessage(t("用户已创建。"));
      await loadCurrentUser();
    } catch (error) {
      setMessage(t("创建用户失败：{}", error.message));
    } finally {
      setBusy(false);
    }
  }

  async function deactivateUser(user) {
    if (!window.confirm(t("停用用户 {}？", user.username))) return;
    setBusy(true);
    try {
      const res = await apiFetch(`/api/users/${user.id}`, { method: "DELETE" });
      if (!res.ok) throw new Error(await apiErrorMessage(res));
      setMessage(t("用户 {} 已停用。", user.username));
      await loadCurrentUser();
    } catch (error) {
      setMessage(t("停用用户失败：{}", error.message));
    } finally {
      setBusy(false);
    }
  }

  async function updatePatientShare(sharedWithAll) {
    if (!selectedPatientId) return;
    setBusy(true);
    try {
      const res = await apiFetch(`/api/patients/${selectedPatientId}/share`, {
        method: "PUT",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ shared_with_all: sharedWithAll }),
      });
      if (!res.ok) throw new Error(await apiErrorMessage(res));
      const updated = await res.json();
      setPatients((current) => current.map((patient) => (patient.patient_id === updated.patient_id ? updated : patient)));
      if (summary?.patient_id === updated.patient_id) setSummary((current) => ({ ...current, ...updated }));
      setMessage(sharedWithAll ? t("患者已共享给其他用户。") : t("患者已取消共享。"));
    } catch (error) {
      setMessage(t("共享设置失败：{}", error.message));
    } finally {
      setBusy(false);
    }
  }

  async function deleteSummaryRecord(recordType, record) {
    if (!selectedPatientId || !record?.id) return;
    const label = record.item_name || record.title || record.drug_name || record.organism || record.original_filename || `#${record.id}`;
    if (!window.confirm(t("确认删除这条记录吗？\n{}", label))) return;
    setBusy(true);
    try {
      const res = await apiFetch(`/api/patients/${selectedPatientId}/records/${recordType}/${record.id}`, { method: "DELETE" });
      if (res.status === 401) {
        logout();
        return;
      }
      if (!res.ok) throw new Error(await apiErrorMessage(res));
      setMessage(t("已删除单条记录。"));
      await refresh(selectedPatientId);
    } catch (error) {
      setMessage(t("删除失败：{}", error.message));
    } finally {
      setBusy(false);
    }
  }

  async function restoreDeletedRecord(item) {
    if (!selectedPatientId || !item?.id) return;
    setBusy(true);
    try {
      const res = await apiFetch(`/api/patients/${selectedPatientId}/deleted-records/${item.id}/restore`, { method: "POST" });
      if (!res.ok) throw new Error(await apiErrorMessage(res));
      setMessage(t("记录已从回收站恢复。"));
      await refresh(selectedPatientId);
    } catch (error) {
      setMessage(t("恢复记录失败：{}", error.message));
    } finally {
      setBusy(false);
    }
  }

  function startEditRecord(recordType, record) {
    setEditingRecord({ recordType, record });
    setRecordEditText(JSON.stringify(recordForEdit(recordType, record), null, 2));
    setRecordEditError("");
  }

  async function saveEditedRecord() {
    if (!selectedPatientId || !editingRecord?.record?.id) return;
    let payload;
    try {
      payload = JSON.parse(recordEditText);
      setRecordEditError("");
    } catch (error) {
      setRecordEditError(error.message);
      return;
    }
    setBusy(true);
    try {
      const res = await apiFetch(`/api/patients/${selectedPatientId}/records/${editingRecord.recordType}/${editingRecord.record.id}`, {
        method: "PUT",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ payload }),
      });
      if (res.status === 401) {
        logout();
        return;
      }
      if (!res.ok) throw new Error(await apiErrorMessage(res));
      setMessage(t("记录已保存。"));
      setEditingRecord(null);
      await refresh(selectedPatientId);
    } catch (error) {
      setMessage(t("保存记录失败：{}", error.message));
    } finally {
      setBusy(false);
    }
  }

  async function savePatientProfile(profile) {
    if (!selectedPatientId) return false;
    setBusy(true);
    try {
      const res = await apiFetch(`/api/patients/${selectedPatientId}`, {
        method: "PUT",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(profile),
      });
      if (res.status === 401) {
        logout();
        return;
      }
      if (!res.ok) throw new Error(await apiErrorMessage(res));
      setMessage(t("患者基本信息已保存。"));
      await refresh(selectedPatientId);
      return true;
    } catch (error) {
      setMessage(t("保存失败：{}", error.message));
      return false;
    } finally {
      setBusy(false);
    }
  }

  async function saveAdmissionEpisode(event) {
    event.preventDefault();
    if (!selectedPatientId) {
      setMessage(t("请先选择患者。"));
      return;
    }
    const body = {
      ...episodeForm,
      episode_no: episodeForm.episode_no ? Number(episodeForm.episode_no) : null,
    };
    setBusy(true);
    try {
      const path = editingEpisodeId
        ? `/api/patients/${selectedPatientId}/admission-episodes/${editingEpisodeId}`
        : `/api/patients/${selectedPatientId}/admission-episodes`;
      const res = await apiFetch(path, {
        method: editingEpisodeId ? "PUT" : "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(body),
      });
      if (res.status === 401) {
        logout();
        return;
      }
      if (!res.ok) throw new Error(await apiErrorMessage(res));
      const episode = await res.json();
      setEntryEpisodeId(String(episode.id));
      setEpisodeFilter(String(episode.id));
      setEpisodeForm(createEmptyEpisodeForm());
      setEditingEpisodeId(null);
      setMessage(editingEpisodeId ? t("住院周期已保存。") : t("住院周期已新建。"));
      await refresh(selectedPatientId);
    } catch (error) {
      setMessage(t("住院周期保存失败：{}", error.message));
    } finally {
      setBusy(false);
    }
  }

  function startEditAdmissionEpisode(episode) {
    setEditingEpisodeId(episode.id);
    setEpisodeForm({
      episode_no: episode.episode_no || "",
      admission_date: episode.admission_date || todayIsoDate(),
      discharge_date: episode.discharge_date || "",
      department: episode.department || "",
      reason: episode.reason || "",
      diagnosis_snapshot: episode.diagnosis_snapshot || "",
      status: episode.status || "inpatient",
    });
  }

  async function deleteAdmissionEpisode(episode) {
    if (!selectedPatientId || !episode?.id) return;
    const ok = window.confirm(t("删除第 {} 次入院周期？相关资料会保留，但会变为未归类。", episode.episode_no));
    if (!ok) return;
    setBusy(true);
    try {
      const res = await apiFetch(`/api/patients/${selectedPatientId}/admission-episodes/${episode.id}`, { method: "DELETE" });
      if (res.status === 401) {
        logout();
        return;
      }
      if (!res.ok) throw new Error(await apiErrorMessage(res));
      if (entryEpisodeId === String(episode.id)) setEntryEpisodeId("");
      if (episodeFilter === String(episode.id)) setEpisodeFilter("all");
      setMessage(t("住院周期已删除，原有关联资料已转为未归类。"));
      await refresh(selectedPatientId);
    } catch (error) {
      setMessage(t("住院周期删除失败：{}", error.message));
    } finally {
      setBusy(false);
    }
  }

  async function createCalendarTodo(todo) {
    if (!selectedPatientId) {
      setMessage(t("请先选择患者。"));
      return false;
    }
    setBusy(true);
    try {
      const res = await apiFetch(`/api/patients/${selectedPatientId}/todos`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ ...todo, admission_episode_id: entryEpisodeId ? Number(entryEpisodeId) : null }),
      });
      if (res.status === 401) {
        logout();
        return false;
      }
      if (!res.ok) throw new Error(await apiErrorMessage(res));
      setMessage(t("待办事项已加入治疗日历。"));
      await refresh(selectedPatientId);
      return true;
    } catch (error) {
      setMessage(t("待办保存失败：{}", error.message));
      return false;
    } finally {
      setBusy(false);
    }
  }

  async function handleReminderAction(reminder, status) {
    if (!selectedPatientId || !reminder?.key) return false;
    setBusy(true);
    try {
      const res = await apiFetch(`/api/patients/${selectedPatientId}/reminders`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ reminder_key: reminder.key, status, note: reminder.note || "" }),
      });
      if (res.status === 401) {
        logout();
        return false;
      }
      if (!res.ok) throw new Error(await apiErrorMessage(res));
      setMessage(status === "confirmed" ? t("提醒已确认处理。") : t("提醒已取消。"));
      await refresh(selectedPatientId);
      return true;
    } catch (error) {
      setMessage(t("提醒处理失败：{}", error.message));
      return false;
    } finally {
      setBusy(false);
    }
  }

  async function runAiAssessment() {
    if (!selectedPatientId) {
      setMessage(t("请先选择患者。"));
      return;
    }
    setAssessmentBusy(true);
    setMessage(t("正在生成 AI 辅助评估，请稍候。"));
    try {
      const res = await apiFetch(`/api/patients/${selectedPatientId}/ai-assessment`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          assessment_date: assessmentDate,
          admission_episode_id: episodeIdForFilter(episodeFilter, summary?.admission_episodes || []),
          allow_external_ai: allowExternalAssessment,
        }),
      });
      if (res.status === 401) {
        logout();
        return;
      }
      if (!res.ok) throw new Error(await apiErrorMessage(res));
      setAssessmentResult(await res.json());
      setMessage(t("AI 辅助评估已生成。"));
    } catch (error) {
      setMessage(t("AI 辅助评估失败：{}", error.message));
    } finally {
      setAssessmentBusy(false);
    }
  }

  async function uploadDocument(event) {
    event.preventDefault();
    if (!files.length) {
      setMessage(t("请先拍照或选择图片。"));
      return;
    }

    setBusy(true);
    setMessage(files.length > 1 ? t("正在上传 {} 张图片，上传后由后台合并 OCR。", files.length) : t("正在上传原图，OCR 将在后台执行。"));
    const form = new FormData();
    form.append("document_type", documentType);
    if (selectedPatientId) form.append("patient_id", selectedPatientId);
    if (!selectedPatientId && displayLabel) form.append("display_label", displayLabel);
    if (entryEpisodeId) form.append("admission_episode_id", entryEpisodeId);
    if (files.length > 1) {
      files.forEach((item) => form.append("files", item));
    } else {
      form.append("file", files[0]);
    }

    try {
      const endpoint = files.length > 1 ? "/api/documents/batch-upload" : "/api/documents/upload";
      const res = await apiFetch(endpoint, { method: "POST", body: form });
      if (!res.ok) throw new Error(await apiErrorMessage(res));
      const data = await res.json();
      setSelectedPatientId(data.patient_id);
      setFiles([]);
      setMessage(
        data.image_count > 1
          ? t("批量 OCR 任务 #{} 已排队，共 {} 张图片；完成后会自动出现在待确认区。", data.job_id, data.image_count)
          : t("OCR 任务 #{} 已排队；完成后会自动出现在待确认区。", data.job_id)
      );
      await refresh(data.patient_id);
    } catch (error) {
      setMessage(t("上传失败：{}", error.message));
    } finally {
      setBusy(false);
    }
  }

  async function analyzeManualInput(event) {
    event.preventDefault();
    const structuredPayload = templateType === "free_text" ? null : buildTemplatePayload(templateType, templateFields);
    const text = templateType === "free_text" ? manualText : buildTemplateText(templateType, templateFields);
    if (templateType === "free_text" && !text.trim()) {
      setMessage(t("请先输入需要归类的文字。"));
      return;
    }
    if (structuredPayload && !hasStructuredPayload(structuredPayload)) {
      setMessage(t("请至少填写一项需要录入的标准字段。"));
      return;
    }

    setBusy(true);
    setMessage(templateType === "free_text" ? t("AI 正在归类手动录入内容，结果会进入待确认区。") : t("正在生成标准化待确认草稿。"));
    try {
      const res = await apiFetch(templateType === "free_text" ? "/api/manual-inputs/analyze" : "/api/manual-inputs/draft", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(
          templateType === "free_text"
            ? {
                text,
                document_type: templateDocumentType(templateType, manualType),
                patient_id: selectedPatientId || null,
                display_label: !selectedPatientId && displayLabel ? displayLabel : null,
                admission_episode_id: entryEpisodeId ? Number(entryEpisodeId) : null,
              }
            : {
                payload: structuredPayload,
                document_type: templateDocumentType(templateType, manualType),
                patient_id: selectedPatientId || null,
                display_label: !selectedPatientId && displayLabel ? displayLabel : null,
                admission_episode_id: entryEpisodeId ? Number(entryEpisodeId) : null,
              }
        ),
      });
      if (!res.ok) throw new Error(await apiErrorMessage(res));
      const data = await res.json();
      setSelectedPatientId(data.patient_id);
      setManualText("");
      setTemplateFields(createEmptyTemplate());
      setMessage(t("已生成手动录入待确认草稿 #{}", data.draft_id));
      await refresh(data.patient_id);
    } catch (error) {
      setMessage(t("手动录入归类失败：{}", error.message));
    } finally {
      setBusy(false);
    }
  }

  function getEditedPayload(draft) {
    try {
      const parsed = JSON.parse(draftEdits[draft.id] || JSON.stringify(draft.payload));
      setDraftEditErrors((current) => ({ ...current, [draft.id]: "" }));
      return parsed;
    } catch (error) {
      setDraftEditErrors((current) => ({ ...current, [draft.id]: error.message }));
      return null;
    }
  }

  async function confirmDraft(draft) {
    const editedPayload = getEditedPayload(draft);
    if (!editedPayload) {
      setMessage(t("结构化 JSON 有语法错误，修正后才能确认入库。"));
      return;
    }

    setBusy(true);
    try {
      const res = await apiFetch(`/api/drafts/${draft.id}/confirm`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          payload: editedPayload,
          admission_episode_id: draftEpisodeIds[draft.id] ? Number(draftEpisodeIds[draft.id]) : draft.admission_episode_id || (entryEpisodeId ? Number(entryEpisodeId) : null),
        }),
      });
      if (!res.ok) throw new Error(await apiErrorMessage(res));
      setSelectedPatientId(draft.patient_id);
      setMessage(t("草稿 #{} 已确认并写入正式库。", draft.id));
      await refresh(draft.patient_id);
    } catch (error) {
      setMessage(t("确认失败：{}", error.message));
    } finally {
      setBusy(false);
    }
  }

  async function rejectDraft(draft) {
    setBusy(true);
    try {
      const res = await apiFetch(`/api/drafts/${draft.id}/reject`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ reviewer_note: "前端拒绝" }),
      });
      if (!res.ok) throw new Error(await apiErrorMessage(res));
      setMessage(t("草稿 #{} 已拒绝。", draft.id));
      await refresh(selectedPatientId);
    } catch (error) {
      setMessage(t("拒绝失败：{}", error.message));
    } finally {
      setBusy(false);
    }
  }

  async function retryOcr(draft) {
    if (!draft.ocr_job?.id) return;
    setBusy(true);
    try {
      const res = await apiFetch(`/api/ocr/jobs/${draft.ocr_job.id}/retry`, { method: "POST" });
      if (!res.ok) throw new Error(await apiErrorMessage(res));
      setMessage(t("OCR 任务 #{} 已重新排队。", draft.ocr_job.id));
      await refresh(draft.patient_id);
    } catch (error) {
      setMessage(t("OCR 重试失败：{}", error.message));
    } finally {
      setBusy(false);
    }
  }

  async function openDocumentImage(draft) {
    try {
      const res = await apiFetch(`/api/documents/${draft.document_id}/image`);
      if (!res.ok) throw new Error(t("无法打开原图"));
      const blob = await res.blob();
      const url = URL.createObjectURL(blob);
      window.open(url, "_blank", "noopener,noreferrer");
    } catch (error) {
      setMessage(error.message);
    }
  }

  async function downloadPatientExport(format) {
    if (format === "fhir.json" && !window.confirm(t("将导出该患者全部已确认检验，可能含敏感资料。继续？"))) return;
    if (!selectedPatientId) {
      setMessage(t("请先选择患者。"));
      return;
    }
    setBusy(true);
    try {
      const res = await apiFetch(`/api/patients/${selectedPatientId}/export.${format}`);
      if (res.status === 401) {
        logout();
        return;
      }
      if (!res.ok) throw new Error(await apiErrorMessage(res));
      const blob = await res.blob();
      const url = URL.createObjectURL(blob);
      const link = document.createElement("a");
      link.href = url;
      link.download = format === "fhir.json" ? "labs.fhir.json" : `${selectedPatientId}-export.${format}`;
      document.body.appendChild(link);
      link.click();
      link.remove();
      URL.revokeObjectURL(url);
      setMessage(t("已下载 {} 导出文件。", format.toUpperCase()));
    } catch (error) {
      setMessage(t("导出失败：{}", error.message));
    } finally {
      setBusy(false);
    }
  }

  if (authRequired === null) {
    return (
      <main className="app-shell">
        <div className="empty">{t("正在连接后端...")}</div>
      </main>
    );
  }

  if (authRequired && !token) {
    return (
      <LoginScreen
        username={loginUsername}
        setUsername={setLoginUsername}
        password={loginPassword}
        setPassword={setLoginPassword}
        onSubmit={login}
        busy={busy}
        message={message}
      />
    );
  }

  return (
    <main className="app-shell">
      <LanguageSwitch />
      <header className="topbar">
        <div>
          <p className="eyebrow">Hematology PWA</p>
          <h1>{t("血液科患者管理")}</h1>
          <p className="build-tag">{DEMO ? t("模拟演示 · 禁用真实资料") : "HemaPWA 1.1.0"}</p>
        </div>
        <div className="top-actions">
          {currentUser && <span className="user-badge">{currentUser.display_name || currentUser.username}</span>}
          <button className="icon-button" onClick={() => refresh()} disabled={busy} title={t("刷新")}>
            <RefreshCw size={20} />
          </button>
          {authRequired && (
            <button className="icon-button" onClick={logout} disabled={busy} title={t("退出登录")}>
              <LogOut size={20} />
            </button>
          )}
        </div>
      </header>

      <PatientPanel
        patients={filteredPatients}
        totalPatients={patients.length}
        patientQuery={patientQuery}
        setPatientQuery={setPatientQuery}
        selectedPatient={selectedPatient}
        selectedPatientId={selectedPatientId}
        setSelectedPatientId={setSelectedPatientId}
        displayLabel={displayLabel}
        setDisplayLabel={setDisplayLabel}
        createPatient={createPatient}
        deleteSelectedPatient={deleteSelectedPatient}
        updatePatientShare={updatePatientShare}
        currentUser={currentUser}
        busy={busy}
      />

      <PatientRecyclePanel patients={deletedPatients} onRestore={restorePatient} busy={busy} />

      <ModuleQuickNav />

      <AdmissionEpisodePanel
        summary={summary}
        selectedPatientId={selectedPatientId}
        entryEpisodeId={entryEpisodeId}
        setEntryEpisodeId={setEntryEpisodeId}
        episodeFilter={episodeFilter}
        setEpisodeFilter={setEpisodeFilter}
        episodeForm={episodeForm}
        setEpisodeForm={setEpisodeForm}
        editingEpisodeId={editingEpisodeId}
        setEditingEpisodeId={setEditingEpisodeId}
        saveAdmissionEpisode={saveAdmissionEpisode}
        startEditAdmissionEpisode={startEditAdmissionEpisode}
        deleteAdmissionEpisode={deleteAdmissionEpisode}
        busy={busy}
      />

      {currentUser?.is_admin && (
        <UserManagementPanel
          users={users}
          newUser={newUser}
          setNewUser={setNewUser}
          createUser={createUser}
          deactivateUser={deactivateUser}
          busy={busy}
        />
      )}

      <UploadPanel
        documentType={documentType}
        setDocumentType={setDocumentType}
        files={files}
        setFiles={setFiles}
        uploadDocument={uploadDocument}
        ocrStatus={ocrStatus}
        busy={busy || !canWriteSelectedPatient}
      />

      <ManualInputPanel
        manualType={manualType}
        setManualType={setManualType}
        templateType={templateType}
        setTemplateType={setTemplateType}
        templateFields={templateFields}
        setTemplateFields={setTemplateFields}
        manualText={manualText}
        setManualText={setManualText}
        analyzeManualInput={analyzeManualInput}
        busy={busy || !canWriteSelectedPatient}
      />

      {message && <div className="notice">{message}</div>}
      {selectedPatient && !canWriteSelectedPatient && <div className="readonly-notice">{t("该患者由其他用户共享，当前账号只有查看权限。")}</div>}

      <DraftsPanel
        drafts={drafts}
        busy={busy}
        expandedDraftId={expandedDraftId}
        setExpandedDraftId={setExpandedDraftId}
        draftEdits={draftEdits}
        setDraftEdits={setDraftEdits}
        draftEditErrors={draftEditErrors}
        draftEpisodeIds={draftEpisodeIds}
        setDraftEpisodeIds={setDraftEpisodeIds}
        episodes={summary?.admission_episodes || []}
        selectedPatientId={selectedPatientId}
        confirmDraft={confirmDraft}
        rejectDraft={rejectDraft}
        retryOcr={retryOcr}
        openDocumentImage={openDocumentImage}
      />

      <SummaryPanel
        summary={summary}
        onExport={downloadPatientExport}
        onDeleteRecord={deleteSummaryRecord}
        onEditRecord={startEditRecord}
        assessmentDate={assessmentDate}
        setAssessmentDate={setAssessmentDate}
        assessmentResult={assessmentResult}
        assessmentBusy={assessmentBusy}
        allowExternalAssessment={allowExternalAssessment}
        setAllowExternalAssessment={setAllowExternalAssessment}
        onRunAssessment={runAiAssessment}
        onSavePatientProfile={savePatientProfile}
        onCreateTodo={createCalendarTodo}
        onHandleReminder={handleReminderAction}
        onRestoreDeletedRecord={restoreDeletedRecord}
        episodeFilter={episodeFilter}
        busy={busy || Boolean(summary && !summary.is_owner)}
      />
      {editingRecord && (
        <RecordEditModal
          editingRecord={editingRecord}
          text={recordEditText}
          setText={setRecordEditText}
          error={recordEditError}
          onSave={saveEditedRecord}
          onClose={() => setEditingRecord(null)}
          busy={busy}
        />
      )}
    </main>
  );
}

function LoginScreen({ username, setUsername, password, setPassword, onSubmit, busy, message }) {
  return (
    <main className="app-shell auth-shell">
      <section className="panel auth-panel">
        <LanguageSwitch />
        <div className="section-title">
          <Lock size={20} />
          <h1>{DEMO ? t("模拟演示 · 仅限虚构资料") : t("医生登录")}</h1>
        </div>
        <form onSubmit={onSubmit} className="manual-form">
          <label>
            <span>{t("用户名")}</span>
            <input
              value={username}
              onChange={(event) => setUsername(event.target.value)}
              autoComplete="username"
              placeholder={t("默认 doctor")}
            />
          </label>
          <label>
            <span>{t("访问密码")}</span>
            <input
              value={password}
              onChange={(event) => setPassword(event.target.value)}
              type="password"
              autoComplete="current-password"
              placeholder={DEMO ? t("输入演示终端显示的密码") : t("输入服务器配置的 APP_PASSWORD")}
            />
          </label>
          <button className="primary" type="submit" disabled={busy}>
            <Lock size={18} />
            {t("登录")}
          </button>
        </form>
        {message && <div className="notice">{message}</div>}
      </section>
    </main>
  );
}

function UserManagementPanel({ users, newUser, setNewUser, createUser, deactivateUser, busy }) {
  function update(key, value) {
    setNewUser((current) => ({ ...current, [key]: value }));
  }

  return (
    <section className="panel user-panel">
      <div className="section-title">
        <UserRound size={18} />
        <h2>{t("用户管理")}</h2>
      </div>
      <form className="user-form" onSubmit={createUser}>
        <input value={newUser.username} onChange={(event) => update("username", event.target.value)} placeholder={t("用户名")} />
        <input value={newUser.display_name} onChange={(event) => update("display_name", event.target.value)} placeholder={t("显示名")} />
        <input value={newUser.password} onChange={(event) => update("password", event.target.value)} type="password" placeholder={t("初始密码")} />
        <label className="check-row">
          <input type="checkbox" checked={newUser.is_admin} onChange={(event) => update("is_admin", event.target.checked)} />
          <span>{t("管理员")}</span>
        </label>
        <button className="primary" type="submit" disabled={busy}>
          <Plus size={18} />
          {t("新增用户")}
        </button>
      </form>
      <div className="user-list">
        {users.map((user) => (
          <div className="user-row" key={user.id}>
            <div>
              <strong>{user.display_name || user.username}</strong>
              <span>{user.username} · {user.is_admin ? t("管理员") : t("医生")} · {user.is_active ? t("启用") : t("已停用")}</span>
            </div>
            {user.is_active && (
              <button className="mini-danger" onClick={() => deactivateUser(user)} disabled={busy} title={t("停用用户")}>
                <Trash2 size={14} />
              </button>
            )}
          </div>
        ))}
      </div>
    </section>
  );
}

function PatientPanel({
  patients,
  totalPatients,
  patientQuery,
  setPatientQuery,
  selectedPatient,
  selectedPatientId,
  setSelectedPatientId,
  displayLabel,
  setDisplayLabel,
  createPatient,
  deleteSelectedPatient,
  updatePatientShare,
  currentUser,
  busy,
}) {
  const canManageSelected = selectedPatient && (selectedPatient.is_owner || currentUser?.is_admin);
  return (
    <section className="panel patient-panel" id="patient-module">
      <div className="section-title">
        <UserRound size={18} />
        <h2>{t("患者")}</h2>
      </div>
      <label className="search-box">
        <span>{t("检索患者")}</span>
        <div className="input-with-icon">
          <Search size={18} />
          <input
            value={patientQuery}
            onChange={(event) => setPatientQuery(event.target.value)}
            placeholder={t("床号、备注或 patient_id")}
          />
        </div>
      </label>
      <p className="result-count">{t("显示")} {patients.length} / {totalPatients} {totalPatients === 1 && document.documentElement.lang === "en" ? "patient" : t("位患者")}</p>
      <label>
        <span>{t("选择患者")}</span>
        <select value={selectedPatientId} onChange={(event) => setSelectedPatientId(event.target.value)}>
          <option value="">{t("新建患者")}</option>
          {patients.map((patient) => (
            <option key={patient.patient_id} value={patient.patient_id}>
              {patient.display_label ? `${patient.display_label} · ` : ""}
              {patient.shared_with_all ? t("共享 ·") : ""}
              {patient.patient_id}
            </option>
          ))}
        </select>
      </label>
      {!selectedPatient && (
        <div className="inline-form">
          <input value={displayLabel} onChange={(event) => setDisplayLabel(event.target.value)} placeholder={t("可选备注，如 床号-诊断")} />
          <button onClick={createPatient} disabled={busy}>
            <Plus size={18} />
            {t("新建")}
          </button>
        </div>
      )}
      {selectedPatient && (
        <div className="danger-zone">
          <div>
            <strong>{selectedPatient.display_label || t("未命名患者")}</strong>
            <span>{selectedPatient.patient_id}</span>
            <em className="patient-owner">
              {selectedPatient.owner_username ? t("归属：{}", selectedPatient.owner_username) : t("历史患者")}
              {selectedPatient.shared_with_all ? t("· 已共享") : t("· 未共享")}
            </em>
          </div>
          {canManageSelected && (
            <label className="share-toggle">
              <input
                type="checkbox"
                checked={Boolean(selectedPatient.shared_with_all)}
                onChange={(event) => updatePatientShare(event.target.checked)}
                disabled={busy}
              />
              <span>{t("共享给其他用户")}</span>
            </label>
          )}
          <button className="danger-button" onClick={deleteSelectedPatient} disabled={busy || !canManageSelected}>
            <Trash2 size={18} />
            {t("删除全部资料")}
          </button>
        </div>
      )}
    </section>
  );
}

function PatientRecyclePanel({ patients, onRestore, busy }) {
  const [expanded, setExpanded] = useState(false);
  if (!patients.length) return null;
  return (
    <section className="panel patient-recycle-panel">
      <button className="fold-button" type="button" onClick={() => setExpanded((value) => !value)}>
        {expanded ? <ChevronUp size={16} /> : <ChevronDown size={16} />}
        {t("患者回收站（")}{patients.length}）
      </button>
      {expanded && (
        <div className="recycle-list">
          {patients.map((patient) => (
            <div className="recycle-row" key={patient.patient_id}>
              <div>
                <strong>{patient.display_label || patient.patient_id}</strong>
                <span>{patient.patient_id}</span>
              </div>
              <button className="mini-button" type="button" onClick={() => onRestore(patient)} disabled={busy}>
                {t("恢复")}
              </button>
            </div>
          ))}
        </div>
      )}
    </section>
  );
}

function ModuleQuickNav() {
  const modules = [
    ["patient-module", t("患者")],
    ["episode-module", t("住院周期")],
    ["upload-module", t("拍照上传")],
    ["manual-module", t("手动录入")],
    ["drafts-module", t("待确认")],
    ["basic-info-module", t("基本信息")],
    ["diagnosis-module", t("诊断")],
    ["timeline-module", t("时间轴")],
    ["calendar-module", t("日历")],
    ["labs-module", t("检验")],
    ["fever-module", t("发热")],
    ["micro-module", t("微生物")],
    ["current-treatment-module", t("当前治疗")],
    ["ai-module", t("AI评估")],
    ["stats-module", t("正式库")],
    ["documents-module", t("资料")],
    ["audit-module", t("审计")],
    ["recycle-module", t("回收站")],
  ];

  function jumpTo(id) {
    document.getElementById(id)?.scrollIntoView({ behavior: "smooth", block: "start" });
  }

  return (
    <nav className="module-nav" aria-label={t("模块快速切换")}>
      {modules.map(([id, label]) => (
        <button type="button" key={id} onClick={() => jumpTo(id)}>
          {t(label)}
        </button>
      ))}
    </nav>
  );
}

function AdmissionEpisodePanel({
  summary,
  selectedPatientId,
  entryEpisodeId,
  setEntryEpisodeId,
  episodeFilter,
  setEpisodeFilter,
  episodeForm,
  setEpisodeForm,
  editingEpisodeId,
  setEditingEpisodeId,
  saveAdmissionEpisode,
  startEditAdmissionEpisode,
  deleteAdmissionEpisode,
  busy,
}) {
  const episodes = summary?.admission_episodes || [];
  const latest = latestAdmissionEpisode(episodes);
  const selectedEntry = episodes.find((item) => String(item.id) === String(entryEpisodeId));

  function update(key, value) {
    setEpisodeForm((current) => ({ ...current, [key]: value }));
  }

  return (
    <section className="panel episode-panel" id="episode-module">
      <div className="section-title">
        <CalendarDays size={18} />
        <h2>{t("住院周期")}</h2>
      </div>
      {!selectedPatientId && <p className="muted">{t("选择或新建患者后可管理住院周期。")}</p>}
      {selectedPatientId && (
        <>
          <div className="episode-controls">
            <label>
              <span>{t("录入归属")}</span>
              <select value={entryEpisodeId} onChange={(event) => setEntryEpisodeId(event.target.value)}>
                <option value="">{t("未归类")}</option>
                {episodes.map((episode) => (
                  <option key={episode.id} value={episode.id}>
                    {episodeLabel(episode)}
                  </option>
                ))}
              </select>
            </label>
            <label>
              <span>{t("显示资料")}</span>
              <select value={episodeFilter} onChange={(event) => setEpisodeFilter(event.target.value)}>
                <option value="all">{t("全部资料")}</option>
                <option value="latest" disabled={!latest}>{t("末次入院")}</option>
                {episodes.map((episode) => (
                  <option key={episode.id} value={episode.id}>
                    {episodeLabel(episode)}
                  </option>
                ))}
                <option value="unassigned">{t("未归类资料")}</option>
              </select>
            </label>
          </div>
          <p className="episode-hint">
            {t("当前录入归属：")}{selectedEntry ? episodeLabel(selectedEntry) : t("未归类")}{t("；当前显示：")}{episodeFilterLabel(episodeFilter, episodes)}
          </p>
          <form className="episode-form" onSubmit={saveAdmissionEpisode}>
            <label>
              <span>{t("次数")}</span>
              <input value={episodeForm.episode_no} onChange={(event) => update("episode_no", event.target.value)} placeholder={t("自动")} inputMode="numeric" />
            </label>
            <label>
              <span>{t("入院日期")}</span>
              <input type="date" value={episodeForm.admission_date} onChange={(event) => update("admission_date", event.target.value)} />
            </label>
            <label>
              <span>{t("出院日期")}</span>
              <input type="date" value={episodeForm.discharge_date} onChange={(event) => update("discharge_date", event.target.value)} />
            </label>
            <label>
              <span>{t("状态")}</span>
              <select value={episodeForm.status} onChange={(event) => update("status", event.target.value)}>
                <option value="inpatient">{t("住院中")}</option>
                <option value="discharged">{t("已出院")}</option>
                <option value="planned">{t("计划入院")}</option>
              </select>
            </label>
            <label>
              <span>{t("科室")}</span>
              <input value={episodeForm.department} onChange={(event) => update("department", event.target.value)} placeholder={t("血液科")} />
            </label>
            <label>
              <span>{t("入院原因")}</span>
              <input value={episodeForm.reason} onChange={(event) => update("reason", event.target.value)} placeholder={t("化疗 / 发热 / 评估")} />
            </label>
            <label className="full">
              <span>{t("本次诊断摘要")}</span>
              <textarea value={episodeForm.diagnosis_snapshot} onChange={(event) => update("diagnosis_snapshot", event.target.value)} rows={3} />
            </label>
            <div className="episode-form-actions">
              <button className="primary" type="submit" disabled={busy}>
                <Plus size={18} />
                {editingEpisodeId ? t("保存周期") : t("新建周期")}
              </button>
              {editingEpisodeId && (
                <button type="button" onClick={() => { setEditingEpisodeId(null); setEpisodeForm(createEmptyEpisodeForm()); }} disabled={busy}>
                  {t("取消编辑")}
                </button>
              )}
            </div>
          </form>
          <div className="episode-list">
            {episodes.length === 0 && <p className="muted">{t("暂无住院周期。先新建一次入院，后续上传/录入可归属到该周期。")}</p>}
            {episodes.map((episode) => (
              <div className="episode-row" key={episode.id}>
                <div>
                  <strong>{episodeLabel(episode)}</strong>
                  <span>{[episode.department, episode.reason, episode.status === "discharged" ? t("已出院") : t("住院中")].filter(Boolean).join(" · ")}</span>
                </div>
                <div className="mini-actions">
                  <button className="mini-button" type="button" onClick={() => startEditAdmissionEpisode(episode)} disabled={busy}>
                    <Edit3 size={14} />
                  </button>
                  <button className="mini-danger" type="button" onClick={() => deleteAdmissionEpisode(episode)} disabled={busy}>
                    <Trash2 size={14} />
                  </button>
                </div>
              </div>
            ))}
          </div>
        </>
      )}
    </section>
  );
}

function UploadPanel({ documentType, setDocumentType, files, setFiles, uploadDocument, ocrStatus, busy }) {
  const fileLabel =
    files.length === 0
      ? t("拍照或选择图片")
      : files.length === 1
        ? files[0].name
        : t("已选择 {} 张图片", files.length);
  return (
    <section className="panel upload-panel" id="upload-module">
      <div className="section-title">
        <Camera size={18} />
        <h2>{t("拍照上传")}</h2>
      </div>
      <form onSubmit={uploadDocument} className="upload-form">
        <label>
          <span>{t("资料类型")}</span>
          <select value={documentType} onChange={(event) => setDocumentType(event.target.value)}>
            {DOCUMENT_TYPES.map(([value, label]) => (
              <option key={value} value={value}>
                {t(label)}
              </option>
            ))}
          </select>
        </label>
        <label className="file-picker">
          <Camera size={22} />
          <span>{fileLabel}</span>
          <input
            accept="image/*"
            capture="environment"
            multiple
            type="file"
            onChange={(event) => setFiles(Array.from(event.target.files || []))}
          />
        </label>
        {files.length > 1 && <p className="upload-hint">{t("本次会合并")} {files.length} {t("张图片 OCR，生成一个待确认草稿。")}</p>}
        <button className="primary" type="submit" disabled={busy}>
          <Send size={18} />
          {files.length > 1 ? t("批量上传并解析") : t("上传并解析")}
        </button>
      </form>
      {ocrStatus && (
        <div className={ocrStatus.external_transfer ? "ocr-warning" : "ocr-status"}>
          <strong>OCR：{ocrStatus.provider}{ocrStatus.model ? ` / ${ocrStatus.model}` : ""}</strong>
          <span>{t("单张图片上限")} {ocrStatus.max_upload_mb || 15}MB</span>
          {ocrStatus.external_transfer && (
            <p>
              {t("当前 OCR 会把上传图片发送到外部模型服务；请仅上传测试资料或已脱敏资料。可在服务器设置 ALLOW_EXTERNAL_OCR=false 关闭外部传输。")}
            </p>
          )}
          {ocrStatus.external_transfer && !ocrStatus.external_allowed && <p>{t("外部 OCR 已关闭，上传后会保留待确认草稿但不会识别图片。")}</p>}
        </div>
      )}
    </section>
  );
}

function ManualInputPanel({
  manualType,
  setManualType,
  templateType,
  setTemplateType,
  templateFields,
  setTemplateFields,
  manualText,
  setManualText,
  analyzeManualInput,
  busy,
}) {
  function updateField(key, value) {
    setTemplateFields((current) => ({ ...current, [key]: value }));
  }

  return (
    <section className="panel manual-panel" id="manual-module">
      <div className="section-title">
        <Keyboard size={18} />
        <h2>{t("手动录入")}</h2>
      </div>
      <form onSubmit={analyzeManualInput} className="manual-form">
        <div className="segmented-control">
          {TEMPLATE_TYPES.map(([value, label]) => (
            <button
              key={value}
              type="button"
              className={templateType === value ? "active" : ""}
              onClick={() => setTemplateType(value)}
            >
              {t(label)}
            </button>
          ))}
        </div>
        <label>
          <span>{t("归类方式")}</span>
          <select value={manualType} onChange={(event) => setManualType(event.target.value)}>
            <option value="manual_note">{t("自由文本")}</option>
            <option value="lab_report">{t("检验文字")}</option>
            <option value="order_sheet">{t("医嘱文字")}</option>
            <option value="progress_note">{t("病程文字")}</option>
            <option value="admission_note">{t("入院记录文字")}</option>
            <option value="discharge_summary">{t("出院小结文字")}</option>
          </select>
        </label>
        {templateType === "free_text" ? (
          <label>
            <span>{t("录入内容")}</span>
            <textarea
              value={manualText}
              onChange={(event) => setManualText(event.target.value)}
              placeholder={t("例如：6月7日体温38.5，血培养阳性，予美罗培南1g q8h静滴。")}
              rows={5}
            />
          </label>
        ) : (
          <TemplateFields type={templateType} fields={templateFields} updateField={updateField} />
        )}
        {templateType !== "free_text" && (
          <div className="template-preview">
            <span>{t("将提交的标准化文字")}</span>
            <p>{buildTemplateText(templateType, templateFields) || t("填写字段后自动生成")}</p>
          </div>
        )}
        <button className="primary" type="submit" disabled={busy}>
          <Send size={18} />
          {templateType === "free_text" ? t("AI归类") : t("生成待确认草稿")}
        </button>
      </form>
    </section>
  );
}

function TemplateFields({ type, fields, updateField }) {
  if (type === "timeline") {
    return (
      <div className="template-grid">
        <Field label={t("日期")} type="date" value={fields.timelineDate} onChange={(value) => updateField("timelineDate", value)} />
        <label className="template-field">
          <span>{t("节点类型")}</span>
          <select value={fields.timelineType} onChange={(event) => updateField("timelineType", event.target.value)}>
            <option value="diagnosis">{t("确诊")}</option>
            <option value="key_exam">{t("关键检查")}</option>
            <option value="treatment_node">{t("治疗节点")}</option>
            <option value="response_assessment">{t("疗效评估")}</option>
            <option value="severe_infection">{t("严重感染")}</option>
            <option value="other">{t("其他")}</option>
          </select>
        </label>
        <Field full label={t("标题")} value={fields.timelineTitle} onChange={(value) => updateField("timelineTitle", value)} placeholder={t("如 确诊 Ph+ B-ALL / 第2周期VDCP / MRD阴性")} />
        <label className="template-field full">
          <span>{t("内容")}</span>
          <textarea
            value={fields.timelineDetails}
            onChange={(event) => updateField("timelineDetails", event.target.value)}
            rows={4}
            placeholder={t("关键证据、检查结果、治疗方案、疗效评估或严重感染经过")}
          />
        </label>
      </div>
    );
  }

  if (type === "fever") {
    return (
      <div className="template-grid">
        <Field label={t("发热时间")} type="datetime-local" value={fields.date} onChange={(value) => updateField("date", value)} placeholder="2026-06-09 14:30" />
        <Field label={t("体温")} value={fields.temperature} onChange={(value) => updateField("temperature", value)} placeholder="38.5" />
        <Field full label={t("伴随情况")} value={fields.context} onChange={(value) => updateField("context", value)} placeholder={t("寒战、粒缺、血培养已送检")} />
      </div>
    );
  }

  if (type === "antibiotic") {
    return (
      <div className="template-grid">
        <label className="template-field">
          <span>{t("药名")}</span>
          <input
            value={fields.drug}
            onChange={(event) => updateField("drug", event.target.value)}
            list="antiinfective-drug-options"
            placeholder={t("美罗培南 / 伏立康唑 / 阿昔洛韦")}
          />
          <datalist id="antiinfective-drug-options">
            {Object.entries(ANTIINFECTIVE_DRUGS).flatMap(([group, drugs]) =>
              drugs.map((drug) => <option key={`${group}-${drug}`} value={drug} label={group} />)
            )}
          </datalist>
        </label>
        <Field label={t("剂量")} value={fields.dose} onChange={(value) => updateField("dose", value)} placeholder="1g" />
        <Field label={t("途径")} value={fields.route} onChange={(value) => updateField("route", value)} placeholder={t("静滴")} />
        <Field label={t("频次")} value={fields.frequency} onChange={(value) => updateField("frequency", value)} placeholder="q8h" />
        <Field label={t("开始日期")} type="date" value={fields.startDate} onChange={(value) => updateField("startDate", value)} placeholder="2026-06-09" />
        <Field label={t("预计停用日期")} type="date" value={fields.plannedEndDate} onChange={(value) => updateField("plannedEndDate", value)} placeholder={t("计划疗程结束")} />
        <Field label={t("实际停用日期")} type="date" value={fields.actualEndDate} onChange={(value) => updateField("actualEndDate", value)} placeholder={t("未停可留空")} />
        <Field full label={t("停用原因")} value={fields.stopReason} onChange={(value) => updateField("stopReason", value)} placeholder={t("疗程完成/培养阴性/肝肾功能/不良反应等")} />
        <Field full label={t("适应证")} value={fields.indication} onChange={(value) => updateField("indication", value)} placeholder={t("粒缺发热/血流感染覆盖")} />
      </div>
    );
  }

  if (type === "lab") {
    return (
      <div className="template-grid">
        <Field label={t("日期")} type="date" value={fields.labDate} onChange={(value) => updateField("labDate", value)} placeholder="2026-06-09" />
        <Field label="WBC" value={fields.wbc} onChange={(value) => updateField("wbc", value)} placeholder="0.38" />
        <Field label="NEUT# / ANC" value={fields.neutAbs} onChange={(value) => updateField("neutAbs", value)} placeholder="0.12" />
        <Field label="HGB" value={fields.hgb} onChange={(value) => updateField("hgb", value)} placeholder="72" />
        <Field label="PLT" value={fields.plt} onChange={(value) => updateField("plt", value)} placeholder="18" />
        <Field label="CRP" value={fields.crp} onChange={(value) => updateField("crp", value)} placeholder="96" />
        <Field label="PCT" value={fields.pct} onChange={(value) => updateField("pct", value)} placeholder="0.8" />
        <Field label="ALT" value={fields.alt} onChange={(value) => updateField("alt", value)} placeholder="32" />
        <Field label="AST" value={fields.ast} onChange={(value) => updateField("ast", value)} placeholder="28" />
        <Field label="TBIL" value={fields.tbil} onChange={(value) => updateField("tbil", value)} placeholder="12" />
        <Field label="ALB" value={fields.alb} onChange={(value) => updateField("alb", value)} placeholder="36" />
        <Field label="CREA" value={fields.crea} onChange={(value) => updateField("crea", value)} placeholder="62" />
        <Field label="BUN" value={fields.bun} onChange={(value) => updateField("bun", value)} placeholder="5.1" />
        <Field label="UA" value={fields.ua} onChange={(value) => updateField("ua", value)} placeholder="280" />
        <Field label="Na" value={fields.na} onChange={(value) => updateField("na", value)} placeholder="140" />
        <Field label="K" value={fields.k} onChange={(value) => updateField("k", value)} placeholder="3.8" />
        <Field label="Cl" value={fields.cl} onChange={(value) => updateField("cl", value)} placeholder="103" />
        <Field label="Ca" value={fields.ca} onChange={(value) => updateField("ca", value)} placeholder="2.2" />
        <Field label={t("自定义指标")} value={fields.customName} onChange={(value) => updateField("customName", value)} placeholder="Ferritin" />
        <Field label={t("自定义数值")} value={fields.customValue} onChange={(value) => updateField("customValue", value)} placeholder="1200" />
        <Field label={t("自定义单位")} value={fields.customUnit} onChange={(value) => updateField("customUnit", value)} placeholder="ng/mL" />
      </div>
    );
  }

  if (type === "microbiology") {
    return (
      <div className="template-grid">
        <Field label={t("采样日期")} type="date" value={fields.date} onChange={(value) => updateField("date", value)} placeholder="2026-06-09" />
        <Field label={t("标本")} value={fields.specimen} onChange={(value) => updateField("specimen", value)} placeholder={t("血培养")} />
        <Field label={t("病原体")} value={fields.organism} onChange={(value) => updateField("organism", value)} placeholder={t("大肠埃希菌")} />
        <Field label={t("药敏/结果")} value={fields.susceptibility} onChange={(value) => updateField("susceptibility", value)} placeholder={t("美罗培南敏感")} />
      </div>
    );
  }

  const treatmentCategory = fields.category || "chemotherapy_regimen";

  return (
    <div className="template-grid">
      <label className="template-field">
        <span>{t("治疗类别")}</span>
        <select value={fields.category} onChange={(event) => updateField("category", event.target.value)}>
          <option value="">{t("请选择")}</option>
          {TREATMENT_CATEGORIES.map(([value, label]) => (
            <option key={value} value={value}>{t(label)}</option>
          ))}
        </select>
      </label>
      {treatmentCategory === "chemotherapy_regimen" && (
        <>
          <Field label={t("方案名称")} value={fields.regimenName} onChange={(value) => updateField("regimenName", value)} placeholder="VDCP / Hyper-CVAD / IA" />
          <Field label={t("开始日期")} type="date" value={fields.startDate} onChange={(value) => updateField("startDate", value)} placeholder="2026-06-09" />
          <Field label={t("预计结束日期")} type="date" value={fields.plannedEndDate} onChange={(value) => updateField("plannedEndDate", value)} placeholder={t("计划疗程结束")} />
          <Field label={t("实际停用日期")} type="date" value={fields.actualEndDate} onChange={(value) => updateField("actualEndDate", value)} placeholder={t("如提前停药则填写")} />
          <label className="template-field full">
            <span>{t("组成药物")}</span>
            <textarea
              value={fields.components}
              onChange={(event) => updateField("components", event.target.value)}
              rows={4}
              placeholder={t("每行一个：\n长春新碱 2mg d1,8,15,22\n维奈克拉 100mg qd d1-14\n环磷酰胺 0.4g d2")}
            />
          </label>
          <Field full label={t("停用原因")} value={fields.stopReason} onChange={(value) => updateField("stopReason", value)} placeholder={t("提前停药/毒性/感染/方案调整，可留空")} />
          <Field full label={t("备注")} value={fields.note} onChange={(value) => updateField("note", value)} placeholder={t("疗程、减量原因、不良反应等")} />
        </>
      )}
      {treatmentCategory === "supportive" && (
        <>
          <label className="template-field">
            <span>{t("支持治疗类型")}</span>
            <select value={fields.supportType} onChange={(event) => updateField("supportType", event.target.value)}>
              <option value="">{t("请选择")}</option>
              {SUPPORTIVE_TYPES.map((value) => (
                <option key={value} value={value}>{t(value)}</option>
              ))}
            </select>
          </label>
          <label className="template-field">
            <span>{t("药品/项目")}</span>
            <input
              value={fields.drug}
              onChange={(event) => updateField("drug", event.target.value)}
              list="supportive-drug-options"
              placeholder={t("瑞白 / 罗普司亭 / 红细胞悬液 / 单采血小板")}
            />
            <datalist id="supportive-drug-options">
              {Object.values(SUPPORTIVE_DRUGS).flat().map((value) => (
                <option key={value} value={value} />
              ))}
            </datalist>
          </label>
          <Field label={t("剂量")} value={fields.dose} onChange={(value) => updateField("dose", value)} placeholder={t("300ug / 1治疗量 / 2U")} />
          <Field label={t("频次")} value={fields.frequency} onChange={(value) => updateField("frequency", value)} placeholder={t("qd / st / 连用3天")} />
          <Field label={t("开始日期")} type="date" value={fields.startDate} onChange={(value) => updateField("startDate", value)} placeholder="2026-06-09" />
          <Field label={t("结束日期")} type="date" value={fields.actualEndDate} onChange={(value) => updateField("actualEndDate", value)} placeholder="2026-06-10" />
          <Field full label={t("备注")} value={fields.note} onChange={(value) => updateField("note", value)} placeholder={t("输注反应、升白原因、血小板阈值等")} />
        </>
      )}
      {treatmentCategory === "other" && (
        <>
          <Field label={t("药品/项目")} value={fields.drug} onChange={(value) => updateField("drug", value)} placeholder={t("治疗项目")} />
          <Field label={t("剂量")} value={fields.dose} onChange={(value) => updateField("dose", value)} placeholder={t("按医嘱")} />
          <Field label={t("频次")} value={fields.frequency} onChange={(value) => updateField("frequency", value)} placeholder="qd / st" />
          <Field label={t("开始日期")} type="date" value={fields.startDate} onChange={(value) => updateField("startDate", value)} />
          <Field label={t("结束日期")} type="date" value={fields.actualEndDate} onChange={(value) => updateField("actualEndDate", value)} />
          <Field full label={t("备注")} value={fields.note} onChange={(value) => updateField("note", value)} placeholder={t("说明")} />
        </>
      )}
    </div>
  );
}

function Field({ label, value, onChange, placeholder, full = false, type = "text" }) {
  return (
    <label className={full ? "template-field full" : "template-field"}>
      <span>{t(label)}</span>
      <input type={type} value={value} onChange={(event) => onChange(event.target.value)} placeholder={placeholder} />
    </label>
  );
}

function DraftsPanel({
  drafts,
  busy,
  expandedDraftId,
  setExpandedDraftId,
  draftEdits,
  setDraftEdits,
  draftEditErrors,
  draftEpisodeIds,
  setDraftEpisodeIds,
  episodes,
  selectedPatientId,
  confirmDraft,
  rejectDraft,
  retryOcr,
  openDocumentImage,
}) {
  return (
    <section className="drafts" id="drafts-module">
      <div className="section-title">
        <ClipboardList size={18} />
        <h2>{t("待确认区")}</h2>
      </div>
      {drafts.length === 0 && <div className="empty">{t("暂无待确认草稿")}</div>}
      {drafts.map((draft) => {
        const expanded = expandedDraftId === draft.id;
        const processing = draft.status === "processing";
        const hasImage = draft.document?.content_type?.startsWith("image/");
        return (
          <article className="draft-card" key={draft.id}>
            <div className="draft-head">
              <div>
                <strong>
                  #{draft.id} {typeLabel(draft.document_type)}
                </strong>
                <span>{draft.patient_id}</span>
                {processing && <em className="batch-mark">{t("OCR 后台处理中")}</em>}
                {draft.payload?.batch_info && (
                  <em className="batch-mark">
                    {t("批量 #")}{draft.payload.batch_info.batch_id} · {draft.payload.batch_info.image_count} {t("张")}
                  </em>
                )}
              </div>
              <FileText size={20} />
            </div>
            <PayloadPreview payload={draft.payload} />
            {draft.ocr_job?.status === "failed" && (
              <button className="ghost-button compact" type="button" onClick={() => retryOcr(draft)} disabled={busy}>
                <RefreshCw size={16} />
                {t("重试 OCR")}
              </button>
            )}
            <div className="actions three-actions">
              <button onClick={() => setExpandedDraftId(expanded ? null : draft.id)} disabled={busy || processing}>
                {expanded ? <Edit3 size={18} /> : <Eye size={18} />}
                {expanded ? t("收起编辑") : t("查看编辑")}
              </button>
              <button onClick={() => rejectDraft(draft)} disabled={busy || processing}>
                <X size={18} />
                {t("拒绝")}
              </button>
              <button className="primary" onClick={() => confirmDraft(draft)} disabled={busy || processing}>
                <Check size={18} />
                {t("确认入库")}
              </button>
            </div>
            {expanded && (
              <div className="draft-detail">
                <div className="source-grid">
                  <div>
                    <span>{t("文档")}</span>
                    <strong>{draft.document?.original_filename || "manual-input.txt"}</strong>
                  </div>
                  <div>
                    <span>OCR</span>
                    <strong>{draft.ocr_result?.status || t("无 OCR")}</strong>
                  </div>
                  <div>
                    <span>{t("解析器")}</span>
                    <strong>{draft.parser_name}</strong>
                  </div>
                  <div>
                    <span>{t("入库归属")}</span>
                    <strong>{draftEpisodeText(draft, episodes, selectedPatientId)}</strong>
                  </div>
                </div>
                <label className="draft-episode-select">
                  <span>{t("确认入库到")}</span>
                  {draft.patient_id === selectedPatientId && episodes.length > 0 ? (
                    <select
                      value={draftEpisodeIds[draft.id] ?? ""}
                      onChange={(event) => setDraftEpisodeIds((current) => ({ ...current, [draft.id]: event.target.value }))}
                    >
                      <option value="">{t("未归类")}</option>
                      {episodes.map((episode) => (
                        <option key={episode.id} value={episode.id}>
                          {episodeLabel(episode)}
                        </option>
                      ))}
                    </select>
                  ) : (
                    <input
                      inputMode="numeric"
                      value={draftEpisodeIds[draft.id] ?? ""}
                      onChange={(event) => setDraftEpisodeIds((current) => ({ ...current, [draft.id]: event.target.value }))}
                      placeholder={t("住院周期ID，留空为未归类")}
                    />
                  )}
                </label>
                {hasImage && (
                  <button className="ghost-button" onClick={() => openDocumentImage(draft)} disabled={busy}>
                    <Image size={18} />
                    {t("查看原图")}
                  </button>
                )}
                <div className="ocr-box">
                  <div className="mini-title">{t("OCR 原文")}</div>
                  {draft.ocr_result?.error_message && <p className="warning">{draft.ocr_result.error_message}</p>}
                  <pre>{draft.ocr_result?.raw_text || t("无 OCR 文本；手动录入或 OCR 未返回内容。")}</pre>
                </div>
                <label className="json-editor">
                  <span>{t("结构化 JSON，可修改后确认")}</span>
                  <textarea
                    value={draftEdits[draft.id] || JSON.stringify(draft.payload, null, 2)}
                    onChange={(event) => setDraftEdits((current) => ({ ...current, [draft.id]: event.target.value }))}
                    rows={14}
                  />
                </label>
                {draftEditErrors[draft.id] && <p className="warning">{t("JSON 语法错误：")}{draftEditErrors[draft.id]}</p>}
              </div>
            )}
          </article>
        );
      })}
    </section>
  );
}

function SummaryPanel({
  summary,
  onExport,
  onDeleteRecord,
  onEditRecord,
  assessmentDate,
  setAssessmentDate,
  assessmentResult,
  assessmentBusy,
  allowExternalAssessment,
  setAllowExternalAssessment,
  onRunAssessment,
  onSavePatientProfile,
  onCreateTodo,
  onHandleReminder,
  onRestoreDeletedRecord,
  episodeFilter,
  busy,
}) {
  const [rangeStart, setRangeStart] = useState(() => DEMO ? "2026-01-01" : daysAgoIsoDate(30));
  const [rangeEnd, setRangeEnd] = useState(() => todayIsoDate());
  const episodeScoped = useMemo(() => (summary ? filterSummaryByEpisode(summary, episodeFilter) : null), [summary, episodeFilter]);
  const ranged = useMemo(() => (episodeScoped ? filterSummaryByRange(episodeScoped, rangeStart, rangeEnd) : null), [episodeScoped, rangeStart, rangeEnd]);
  const counts = ranged
    ? [
        [t("资料"), ranged.documents?.length || 0],
        [t("检验"), ranged.labs?.length || 0],
        [t("事件"), episodeScoped.timeline_events?.length || 0],
        [t("治疗"), (ranged.treatments?.length || 0) + (ranged.antibiotics?.length || 0)],
        [t("待办"), ranged.calendar_todos?.length || 0],
        [t("发热"), ranged.fever_events?.length || 0],
        [t("微生物"), ranged.microbiology_results?.length || 0],
      ]
    : [];

  return (
    <section className="summary-panel">
      <div className="section-title">
        <div className="title-inline">
          <Database size={18} />
          <h2>{t("患者资料")}</h2>
        </div>
      </div>
      {!summary && <div className="empty">{t("选择患者后查看已确认入库的信息")}</div>}
      {summary && (
        <>
          <div className="summary-header">
            <strong>{summary.display_label || t("未命名患者")}</strong>
            <span>{summary.patient_id} · {episodeFilterLabel(episodeFilter, summary.admission_episodes || [])}</span>
          </div>
          <DateRangeFilter start={rangeStart} end={rangeEnd} setStart={setRangeStart} setEnd={setRangeEnd} />
          <PatientInfoPanel summary={summary} onSave={onSavePatientProfile} busy={busy} />
          <DiagnosisPanel summary={summary} onSave={onSavePatientProfile} busy={busy} />
          <TimelineList items={sortByDate(episodeScoped.timeline_events || [], "event_date")} onDeleteRecord={onDeleteRecord} onEditRecord={onEditRecord} busy={busy} />
          <TreatmentCalendar
            treatments={ranged.treatments || []}
            antibiotics={ranged.antibiotics || []}
            events={episodeScoped.timeline_events || []}
            feverEvents={ranged.fever_events || []}
            todos={ranged.calendar_todos || []}
            onCreateTodo={onCreateTodo}
            onDeleteRecord={onDeleteRecord}
            reminderActions={ranged.reminder_actions || []}
            onHandleReminder={onHandleReminder}
            />
          <LabList
            items={sortByDate(ranged.labs || [], "measured_at")}
            events={episodeScoped.timeline_events || []}
            treatments={ranged.treatments || []}
            antibiotics={ranged.antibiotics || []}
            onDeleteRecord={onDeleteRecord}
            onEditRecord={onEditRecord}
            busy={busy}
          />
          <FeverList
            items={sortByDate(ranged.fever_events || [], "occurred_at")}
            labs={ranged.labs || []}
            antibiotics={ranged.antibiotics || []}
            onDeleteRecord={onDeleteRecord}
            onEditRecord={onEditRecord}
            busy={busy}
          />
          <MicrobiologyList items={sortByDate(ranged.microbiology_results || [], "collected_at")} onDeleteRecord={onDeleteRecord} onEditRecord={onEditRecord} busy={busy} />
          <CurrentTreatmentList
            treatments={ranged.treatments || []}
            antibiotics={ranged.antibiotics || []}
            onDeleteRecord={onDeleteRecord}
            onEditRecord={onEditRecord}
            busy={busy}
          />
          <AIAssessmentPanel
            assessmentDate={assessmentDate}
            setAssessmentDate={setAssessmentDate}
            result={assessmentResult}
            allowExternal={allowExternalAssessment}
            setAllowExternal={setAllowExternalAssessment}
            busy={busy || assessmentBusy}
            onRun={onRunAssessment}
          />
          <SummaryStatsBlock counts={counts} onExport={onExport} busy={busy} />
          <DocumentsList items={sortByDate(ranged.documents || [], "created_at")} onDeleteRecord={onDeleteRecord} onEditRecord={onEditRecord} busy={busy} />
          <AuditLogList items={summary.audit_logs || []} />
          <RecordRecycleBin items={summary.deleted_records || []} onRestore={onRestoreDeletedRecord} busy={busy} />
        </>
      )}
    </section>
  );
}

function DocumentsList({ items, onDeleteRecord, onEditRecord, busy }) {
  const [expanded, setExpanded] = useState(false);
  const visibleItems = expanded ? items : items.slice(0, 3);

  return (
    <SummaryBlock id="documents-module" title={t("资料记录")} count={items.length}>
      {items.length === 0 && <p className="muted">{t("暂无资料")}</p>}
      {visibleItems.map((item) => (
        <div className="compact-row" key={item.id}>
          <div>
            <strong>{typeLabel(item.document_type)}</strong>
            <span>{item.original_filename}</span>
          </div>
          <div className="row-actions">
            <em className={item.status === "confirmed" ? "status-ok" : "status-wait"}>{statusLabel(item.status)}</em>
            <button className="mini-button" onClick={() => onEditRecord("documents", item)} disabled={busy} title={t("编辑资料记录")}>
              <Edit3 size={14} />
            </button>
            <button className="mini-danger" onClick={() => onDeleteRecord("documents", item)} disabled={busy} title={t("删除资料记录")}>
              <Trash2 size={14} />
            </button>
          </div>
        </div>
      ))}
      {items.length > 3 && (
        <button className="fold-button" onClick={() => setExpanded((current) => !current)}>
          {expanded ? <ChevronUp size={16} /> : <ChevronDown size={16} />}
          {expanded ? t("收起资料记录") : t("查看全部 {} 条资料", items.length)}
        </button>
      )}
    </SummaryBlock>
  );
}

function AuditLogList({ items }) {
  const [expanded, setExpanded] = useState(false);
  const visible = expanded ? items.slice(0, 100) : items.slice(0, 8);
  return (
    <SummaryBlock id="audit-module" title={t("操作审计")} count={items.length}>
      {items.length === 0 && <p className="muted">{t("暂无可查看的审计记录")}</p>}
      <div className="audit-list">
        {visible.map((item) => (
          <div className="audit-row" key={item.id}>
            <div>
              <strong>{auditActionLabel(item.action)} · {item.entity_type}</strong>
              <span>{item.entity_id ? t("记录 {}", item.entity_id) : ""}</span>
            </div>
            <time>{formatDateTimeText(item.created_at)}</time>
          </div>
        ))}
      </div>
      {items.length > 8 && (
        <button className="ghost block-action" onClick={() => setExpanded((value) => !value)}>
          {expanded ? <ChevronUp size={18} /> : <ChevronDown size={18} />}
          {expanded ? t("收起审计记录") : t("展开 {} 条审计记录", items.length)}
        </button>
      )}
    </SummaryBlock>
  );
}

function auditActionLabel(action) {
  return {
    create: t("新建"),
    update: t("修改"),
    delete: t("删除"),
    restore: t("恢复"),
    confirm: t("确认入库"),
    reject: t("拒绝草稿"),
    upload: t("上传"),
    batch_upload: t("批量上传"),
    manual_analyze: t("手动录入"),
    manual_draft: t("标准录入"),
    share_update: t("共享设置"),
    handle: t("处理提醒"),
    assess_local: t("本地评估"),
    assess_external: t("外部AI评估"),
    assess_external_failed: t("外部AI失败"),
  }[action] || action;
}

function RecordRecycleBin({ items, onRestore, busy }) {
  return (
    <SummaryBlock id="recycle-module" title={t("记录回收站")} count={items.length}>
      {items.length === 0 && <p className="muted">{t("暂无可恢复的删除记录")}</p>}
      <div className="recycle-list">
        {items.map((item) => (
          <div className="recycle-row" key={item.id}>
            <div>
              <strong>{deletedRecordLabel(item)}</strong>
              <span>{formatDateTimeText(item.deleted_at)}</span>
            </div>
            <button className="mini-button" type="button" onClick={() => onRestore(item)} disabled={busy}>
              {t("恢复")}
            </button>
          </div>
        ))}
      </div>
    </SummaryBlock>
  );
}

function deletedRecordLabel(item) {
  const data = item.snapshot || {};
  const type = t(Object.fromEntries(SUMMARY_SECTIONS)[item.record_type]) || (item.record_type === "admission_episodes" ? t("住院周期") : item.record_type);
  const detail = data.item_name || data.title || data.drug_name || data.organism || data.original_filename || data.episode_no;
  return detail ? `${type} · ${detail}` : type;
}

function SummaryStatsBlock({ counts, onExport, busy }) {
  return (
    <SummaryBlock id="stats-module" title={t("正式库汇总")} count={counts.reduce((sum, [, value]) => sum + value, 0)}>
      <div className="summary-stats">
        {counts.map(([label, value]) => (
          <div className="stat-tile" key={label}>
            <span>{t(label)}</span>
            <strong>{value}</strong>
          </div>
        ))}
      </div>
      <div className="summary-actions block-actions">
        <button className="ghost-button compact" onClick={() => onExport("json")} disabled={busy} title={t("导出完整 JSON")}>
          <Download size={16} />
          JSON
        </button>
        <button className="ghost-button compact" onClick={() => onExport("fhir.json")} disabled={busy} title={t("导出已确认检验（所有日期，仅限所有者或管理员）")}>
          <Download size={16} />
          FHIR R4
        </button>
        <button className="ghost-button compact" onClick={() => onExport("zip")} disabled={busy} title={t("导出 CSV 压缩包")}>
          <Download size={16} />
          ZIP
        </button>
      </div>
    </SummaryBlock>
  );
}

function DateRangeFilter({ start, end, setStart, setEnd }) {
  const active = Boolean(start || end);
  return (
    <section className="range-filter">
      <div>
        <strong>{t("显示范围")}</strong>
        <span>{t("基本信息不变，时间轴始终显示全部；检验、治疗、发热等按入院区间筛选。")}</span>
      </div>
      <label>
        <span>{t("开始")}</span>
        <input type="date" value={start} onChange={(event) => setStart(event.target.value)} />
      </label>
      <label>
        <span>{t("结束")}</span>
        <input type="date" value={end} onChange={(event) => setEnd(event.target.value)} />
      </label>
      <button className="ghost-button compact" type="button" onClick={() => { setStart(""); setEnd(""); }} disabled={!active}>
        {t("全部")}
      </button>
    </section>
  );
}

function PatientInfoPanel({ summary, onSave, busy }) {
  const [form, setForm] = useState(() => patientProfileFromSummary(summary));
  const [editing, setEditing] = useState(() => !hasPatientInfo(summary));
  useEffect(() => setForm(patientProfileFromSummary(summary)), [
    summary.patient_id,
    summary.display_label,
    summary.sex,
    summary.birth_date,
    summary.diagnosis,
    summary.diagnosis_code,
    summary.diagnosis_detail,
    summary.disease_status,
  ]);
  useEffect(() => setEditing(!hasPatientInfo(summary)), [summary.patient_id]);

  function update(key, value) {
    setForm((current) => ({ ...current, [key]: value }));
  }

  async function save() {
    const ok = await onSave(form);
    if (ok) setEditing(false);
  }

  if (!editing) {
    return (
      <SummaryBlock id="basic-info-module" title={t("基本信息")} count={hasPatientInfo(summary) ? 1 : 0}>
        <div className="display-grid">
          <DisplayItem label={t("显示标签")} value={summary.display_label} />
          <DisplayItem label={t("性别")} value={t(summary.sex)} />
          <DisplayItem label={t("出生日期")} value={summary.birth_date} />
          <DisplayItem label={t("年龄")} value={summary.age} />
        </div>
        <button className="ghost-button compact block-action" onClick={() => setEditing(true)} disabled={busy}>
          <Edit3 size={16} />
          {t("编辑基本信息")}
        </button>
      </SummaryBlock>
    );
  }

  return (
    <SummaryBlock id="basic-info-module" title={t("基本信息")} count={summary.age ? 1 : 0}>
      <div className="profile-grid">
        <Field label={t("显示标签")} value={form.display_label} onChange={(value) => update("display_label", value)} placeholder={t("如 C24 / 床号-诊断")} />
        <label>
          <span>{t("性别")}</span>
          <select value={form.sex} onChange={(event) => update("sex", event.target.value)}>
            <option value="">{t("未记录")}</option>
            <option value="男">{t("男")}</option>
            <option value="女">{t("女")}</option>
            <option value="其他">{t("其他")}</option>
          </select>
        </label>
        <DateWheelPicker label={t("出生日期")} value={form.birth_date} onChange={(value) => update("birth_date", value)} />
        <div className="readonly-tile">
          <span>{t("年龄")}</span>
          <strong>{calculateAge(form.birth_date) ?? summary.age ?? t("未记录")}</strong>
        </div>
      </div>
      <button className="primary block-action" onClick={save} disabled={busy}>
        <Check size={18} />
        {t("保存基本信息")}
      </button>
    </SummaryBlock>
  );
}

function DateWheelPicker({ label, value, onChange }) {
  const currentYear = new Date().getFullYear();
  const [yearValue, monthValue, dayValue] = parseDateParts(value);
  const years = Array.from({ length: 120 }, (_, index) => String(currentYear - index));
  const months = Array.from({ length: 12 }, (_, index) => String(index + 1).padStart(2, "0"));
  const maxDay = daysInMonth(Number(yearValue) || currentYear, Number(monthValue) || 1);
  const days = Array.from({ length: maxDay }, (_, index) => String(index + 1).padStart(2, "0"));

  function updatePart(nextYear, nextMonth, nextDay) {
    if (!nextYear || !nextMonth || !nextDay) {
      onChange("");
      return;
    }
    const clampedDay = String(Math.min(Number(nextDay), daysInMonth(Number(nextYear), Number(nextMonth)))).padStart(2, "0");
    onChange(`${nextYear}-${nextMonth}-${clampedDay}`);
  }

  return (
    <label className="date-wheel-field">
      <span>{t(label)}</span>
      <div className="date-wheel">
        <select value={yearValue} onChange={(event) => updatePart(event.target.value, monthValue || "01", dayValue || "01")}>
          <option value="">{t("年")}</option>
          {years.map((year) => <option key={year} value={year}>{year}</option>)}
        </select>
        <select value={monthValue} onChange={(event) => updatePart(yearValue || String(currentYear), event.target.value, dayValue || "01")}>
          <option value="">{t("月")}</option>
          {months.map((month) => <option key={month} value={month}>{month}</option>)}
        </select>
        <select value={dayValue && Number(dayValue) <= maxDay ? dayValue : ""} onChange={(event) => updatePart(yearValue || String(currentYear), monthValue || "01", event.target.value)}>
          <option value="">{t("日")}</option>
          {days.map((day) => <option key={day} value={day}>{day}</option>)}
        </select>
      </div>
    </label>
  );
}

function DiagnosisPanel({ summary, onSave, busy }) {
  const [form, setForm] = useState(() => patientProfileFromSummary(summary));
  const [editing, setEditing] = useState(() => !hasDiagnosisInfo(summary));
  useEffect(() => setForm(patientProfileFromSummary(summary)), [
    summary.patient_id,
    summary.display_label,
    summary.sex,
    summary.birth_date,
    summary.diagnosis,
    summary.diagnosis_code,
    summary.diagnosis_detail,
    summary.disease_status,
  ]);
  useEffect(() => setEditing(!hasDiagnosisInfo(summary)), [summary.patient_id]);

  function update(key, value) {
    setForm((current) => ({ ...current, [key]: value }));
  }

  async function save() {
    const ok = await onSave(form);
    if (ok) setEditing(false);
  }

  if (!editing) {
    return (
      <SummaryBlock id="diagnosis-module" title={t("诊断")} count={hasDiagnosisInfo(summary) ? 1 : 0}>
        <div className="display-grid single">
          <DisplayItem label={t("主诊断")} value={summary.diagnosis} />
          {summary.diagnosis_code && <DisplayItem label={t("内部标准编码")} value={summary.diagnosis_code} />}
          <DisplayItem label={t("疾病状态")} value={summary.disease_status} />
          <DisplayItem label={t("诊断详情")} value={summary.diagnosis_detail} />
        </div>
        <button className="ghost-button compact block-action" onClick={() => setEditing(true)} disabled={busy}>
          <Edit3 size={16} />
          {t("编辑诊断")}
        </button>
      </SummaryBlock>
    );
  }

  return (
    <SummaryBlock id="diagnosis-module" title={t("诊断")} count={summary.diagnosis ? 1 : 0}>
      <div className="diagnosis-form">
        <Field label={t("主诊断")} value={form.diagnosis} onChange={(value) => update("diagnosis", value)} placeholder={t("如 Ph+ B-ALL")} />
        <Field label={t("疾病状态")} value={form.disease_status} onChange={(value) => update("disease_status", value)} placeholder={t("初治 / CR / MRD阴性 / 复发 / 移植后")} />
        <label>
          <span>{t("诊断详情")}</span>
          <textarea
            value={form.diagnosis_detail}
            onChange={(event) => update("diagnosis_detail", event.target.value)}
            rows={4}
            placeholder={t("分型、危险度、融合基因、MRD、移植状态等")}
          />
        </label>
      </div>
      <button className="primary block-action" onClick={save} disabled={busy}>
        <Check size={18} />
        {t("保存诊断")}
      </button>
    </SummaryBlock>
  );
}

function DisplayItem({ label, value }) {
  return (
    <div className="display-item">
      <span>{t(label)}</span>
      <strong>{value || t("未记录")}</strong>
    </div>
  );
}

function LabList({ items, events, treatments, antibiotics, onDeleteRecord, onEditRecord, busy }) {
  const [activeGroup, setActiveGroup] = useState("cbc");
  const [resultsExpanded, setResultsExpanded] = useState(false);
  const group = LAB_GROUPS.find(([key]) => key === activeGroup) || LAB_GROUPS[0];
  const groupItems = items.filter((item) => labBelongsToGroup(item.item_name, group));
  const visibleGroupItems = resultsExpanded ? groupItems : groupItems.slice(0, 4);
  const metrics = uniqueLabNames(groupItems);
  const [selectedMetric, setSelectedMetric] = useState("");
  const activeMetric = metrics.includes(selectedMetric) ? selectedMetric : metrics[0] || "";
  const metricItems = groupItems
    .filter((item) => normalizeLabName(item.item_name) === normalizeLabName(activeMetric))
    .sort((a, b) => String(a.measured_at || "").localeCompare(String(b.measured_at || "")));
  const nodes = buildClinicalNodes(events, treatments, antibiotics);
  useEffect(() => {
    setResultsExpanded(false);
  }, [activeGroup]);

  return (
    <SummaryBlock id="labs-module" title={t("检验指标")} count={items.length}>
      {items.length === 0 && <p className="muted">{t("暂无检验指标")}</p>}
      {items.length > 0 && (
        <div className="lab-group-tabs">
          {LAB_GROUPS.map(([key, label]) => (
            <button key={key} className={activeGroup === key ? "active" : ""} onClick={() => setActiveGroup(key)}>
              {t(label)}
            </button>
          ))}
        </div>
      )}
      {metrics.length > 0 && (
        <div className="metric-pills">
          {metrics.map((name) => (
            <button key={name} className={activeMetric === name ? "active" : ""} onClick={() => setSelectedMetric(name)}>
              {name}
            </button>
          ))}
        </div>
      )}
      {activeMetric && <LabTrendChart metric={activeMetric} items={metricItems} nodes={nodes} />}
      {items.length > 0 && metrics.length === 0 && <p className="muted">{t("该分组暂无指标")}</p>}
      <div className="lab-grid">
        {visibleGroupItems.map((item) => (
          <div className={item.abnormal_flag ? `lab-tile ${item.abnormal_flag}` : "lab-tile"} key={item.id}>
            <div className="tile-head">
              <span>{item.item_name}</span>
              <div className="mini-actions">
                <button className="mini-button" onClick={() => onEditRecord("labs", item)} disabled={busy} title={t("编辑检验指标")}>
                  <Edit3 size={14} />
                </button>
                <button className="mini-danger" onClick={() => onDeleteRecord("labs", item)} disabled={busy} title={t("删除检验指标")}>
                  <Trash2 size={14} />
                </button>
              </div>
            </div>
            <strong>{displayValue(item.value)}</strong>
            <small>{[item.unit, item.measured_at].filter(Boolean).join(" · ") || t("未记录单位/日期")}</small>
            {item.abnormal_flag && <em>{item.abnormal_flag === "suspicious" ? t("需核对") : t("异常")}</em>}
          </div>
        ))}
      </div>
      {groupItems.length > 4 && (
        <button className="ghost block-action" onClick={() => setResultsExpanded((value) => !value)}>
          {resultsExpanded ? <ChevronUp size={18} /> : <ChevronDown size={18} />}
          {resultsExpanded ? t("收起检验结果") : t("展开全部 {} 条检验结果", groupItems.length)}
        </button>
      )}
    </SummaryBlock>
  );
}

function LabTrendChart({ metric, items, nodes }) {
  const points = items
    .filter((item) => item.value !== null && item.value !== undefined && parseDateMs(item.measured_at) !== null)
    .sort((a, b) => parseDateMs(a.measured_at) - parseDateMs(b.measured_at));
  const values = points.map((item) => Number(item.value)).filter((value) => Number.isFinite(value));
  if (points.length < 2 || values.length < 2) {
    return (
      <div className="trend-card">
        <div className="trend-head">
          <strong>{metric} {t("趋势")}</strong>
          <span>{points.length} {t("次记录")}</span>
        </div>
        <p className="muted">{t("至少需要 2 次带日期的结果才能显示趋势")}</p>
      </div>
    );
  }

  const width = 340;
  const height = 156;
  const pad = 28;
  const referenceRange = referenceRangeForMetric(metric, points);
  const rangeValues = referenceRange ? [referenceRange.low, referenceRange.high].filter((value) => Number.isFinite(value)) : [];
  const scaledValues = [...values, ...rangeValues];
  const min = Math.min(...scaledValues);
  const max = Math.max(...scaledValues);
  const spread = max === min ? 1 : max - min;
  const unit = points.find((item) => item.unit)?.unit || "";
  const labTimes = points.map((item) => parseDateMs(item.measured_at));
  const relevantNodes = nodes.filter((node) => metricAllowsClinicalNodes(metric) && nodeOverlapsLabDates(node, labTimes) && nodeTargetsMetric(node, metric));
  const nodeTimes = relevantNodes.map((node) => parseDateMs(node.date)).filter((value) => value !== null);
  const timeValues = [...labTimes, ...nodeTimes];
  const minTime = Math.min(...timeValues);
  const maxTime = Math.max(...timeValues);
  const timeSpread = maxTime === minTime ? 1 : maxTime - minTime;
  const xForTime = (time) => pad + ((time - minTime) / timeSpread) * (width - pad * 2);
  const coords = points.map((item) => {
    const x = xForTime(parseDateMs(item.measured_at));
    const y = height - pad - ((Number(item.value) - min) / spread) * (height - pad * 2);
    return { x, y, item };
  });
  const yForValue = (value) => height - pad - ((Number(value) - min) / spread) * (height - pad * 2);
  const positionedNodes = stackTrendNodes(relevantNodes, xForTime, width, pad);
  const tickTimes = trendTickTimes(timeValues);
  const path = coords.map((point, index) => `${index === 0 ? "M" : "L"} ${point.x} ${point.y}`).join(" ");

  return (
    <div className="trend-card">
      <div className="trend-head">
        <strong>{metric} {t("趋势")}</strong>
        <span>{points.length} {t("次记录")}</span>
      </div>
      <svg className="trend-svg" viewBox={`0 0 ${width} ${height}`} role="img" aria-label={`${metric} trend`}>
        <text className="axis-unit" x={pad} y="14">{unit ? t("单位：{}", unit) : t("单位未记录")}</text>
        <line x1={pad} y1={height - pad} x2={width - pad} y2={height - pad} />
        <line x1={pad} y1={pad} x2={pad} y2={height - pad} />
        {tickTimes.map((time) => (
          <text className="time-tick angled" key={time} x={xForTime(time)} y={height - 6} textAnchor="end" transform={`rotate(-45 ${xForTime(time)} ${height - 6})`}>
            {shortDateLabel(time)}
          </text>
        ))}
        <text className="axis-tick" x={pad - 5} y={pad + 4} textAnchor="end">{displayValue(max)}</text>
        <text className="axis-tick" x={pad - 5} y={height - pad + 4} textAnchor="end">{displayValue(min)}</text>
        {referenceRange && (
          <g className="reference-range">
            <line className="ref-line" x1={pad} x2={width - pad} y1={yForValue(referenceRange.low)} y2={yForValue(referenceRange.low)} />
            <line className="ref-line" x1={pad} x2={width - pad} y1={yForValue(referenceRange.high)} y2={yForValue(referenceRange.high)} />
            <text className="ref-label" x={width - pad} y={Math.max(24, yForValue(referenceRange.high) - 3)} textAnchor="end">{t("正常上限")}</text>
            <text className="ref-label" x={width - pad} y={Math.min(height - 8, yForValue(referenceRange.low) + 10)} textAnchor="end">{t("正常下限")}</text>
          </g>
        )}
        <path d={path} />
        {relevantNodes.map((node, index) => {
          const nodeTime = parseDateMs(node.date);
          if (nodeTime === null) return null;
          const x = xForTime(nodeTime);
          return <line key={`${node.date}-${node.label}-${index}`} className={`node-line ${node.type || "event"}`} x1={x} x2={x} y1={pad} y2={height - pad} />;
        })}
        {coords.map((point) => (
          <g key={`${point.item.id}-${point.x}`}>
            <circle cx={point.x} cy={point.y} r="4" />
            <text className="point-label" x={point.x} y={Math.max(24, point.y - 8)} textAnchor="middle">
              {displayValue(point.item.value)}
            </text>
          </g>
        ))}
      </svg>
      <div className="trend-range">
        <span>{points[0]?.measured_at}</span>
        <strong>
          {displayValue(points[points.length - 1]?.value)} {points[points.length - 1]?.unit || ""}
        </strong>
        <span>{points[points.length - 1]?.measured_at}</span>
      </div>
      {relevantNodes.length > 0 && (
        <div className="node-rail" style={{ minHeight: `${Math.max(60, (Math.max(...positionedNodes.map((node) => node.layer)) + 1) * 26)}px` }}>
          {positionedNodes.map((node, index) => (
            <span
              className={`node-pill ${node.type || "event"}`}
              key={`${node.date}-${node.label}-${index}`}
              style={{ left: `${node.leftPercent}%`, top: `${node.layer * 25}px` }}
              title={node.date ? `${node.date} ${node.label}` : node.label}
            >
              {compactTrendNodeLabel(node)}
            </span>
          ))}
        </div>
      )}
    </div>
  );
}

function TimelineList({ items, onDeleteRecord, onEditRecord, busy }) {
  const [expanded, setExpanded] = useState(false);
  const focusedItems = items.filter(isCareTimelineEvent);
  const visibleItems = focusedItems.length ? focusedItems : items.filter((item) => item.event_type !== "lab_report").slice(0, 8);
  const displayItems = expanded ? visibleItems.slice(0, 20) : visibleItems.slice(0, 3);

  return (
    <SummaryBlock id="timeline-module" title={t("诊疗时间轴")} count={visibleItems.length}>
      {items.length === 0 && <p className="muted">{t("暂无时间轴事件")}</p>}
      {items.length > 0 && visibleItems.length === 0 && <p className="muted">{t("暂无确诊、治疗、评估或严重感染节点")}</p>}
      <div className="timeline-list">
        {displayItems.map((item) => (
          <div className="timeline-item" key={item.id}>
            <time>{item.event_date || t("日期未明")}</time>
            <div>
              <div className="timeline-title">
                <strong>{item.title || item.event_type}</strong>
                <div className="mini-actions">
                  <button className="mini-button" onClick={() => onEditRecord("timeline_events", item)} disabled={busy} title={t("编辑时间轴事件")}>
                    <Edit3 size={14} />
                  </button>
                  <button className="mini-danger" onClick={() => onDeleteRecord("timeline_events", item)} disabled={busy} title={t("删除时间轴事件")}>
                    <Trash2 size={14} />
                  </button>
                </div>
              </div>
              <span>{item.event_type}</span>
              {item.details && <p>{detailsText(item.details)}</p>}
            </div>
          </div>
        ))}
      </div>
      {visibleItems.length > 3 && (
        <button className="fold-button" onClick={() => setExpanded((current) => !current)}>
          {expanded ? <ChevronUp size={16} /> : <ChevronDown size={16} />}
          {expanded ? t("收起时间轴") : t("展开全部 {} 条时间轴", visibleItems.length)}
        </button>
      )}
    </SummaryBlock>
  );
}

function CurrentTreatmentList({ treatments, antibiotics, onDeleteRecord, onEditRecord, busy }) {
  const items = recentTreatmentItems(treatments, antibiotics);
  const groups = groupCurrentTreatments(items);

  return (
    <SummaryBlock id="current-treatment-module" title={t("当前治疗")} count={items.length}>
      {items.length === 0 && <p className="muted">{t("暂无近1月内治疗或抗感染记录")}</p>}
      {items.length > 0 && <TreatmentVisualBoard items={items} />}
      {groups.map(([groupName, groupItems]) => (
        <div className="treatment-group" key={groupName}>
          <div className="treatment-group-head">
            <strong>{groupName}</strong>
            <span>{groupItems.length}</span>
          </div>
          <div className="med-list">
            {groupItems.map((item) => (
              <div className="med-card" key={`${item.recordType}-${item.id}`}>
                <div className="med-head">
                  <strong>{treatmentDisplayName(item)}</strong>
                  <span className={item.active ? "status-ok" : "status-wait"}>{item.active ? t("进行中") : t("已停止")}</span>
                  <div className="mini-actions">
                    <button className="mini-button" onClick={() => onEditRecord(item.recordType, item)} disabled={busy} title={t("编辑治疗记录")}>
                      <Edit3 size={14} />
                    </button>
                    <button className="mini-danger" onClick={() => onDeleteRecord(item.recordType, item)} disabled={busy} title={t("删除治疗记录")}>
                      <Trash2 size={14} />
                    </button>
                  </div>
                </div>
                {item.components?.length > 0 && (
                  <div className="component-list">
                    {item.components.map((component, index) => (
                      <span key={`${component.drug_name || component}-${index}`}>
                        {component.drug_name || component}
                        {component.dose ? ` ${component.dose}` : ""}
                        {component.day ? ` ${component.day}` : ""}
                      </span>
                    ))}
                  </div>
                )}
                <dl>
                  <div>
                    <dt>{t("剂量")}</dt>
                    <dd>{item.dose || t("未记录")}</dd>
                  </div>
                  <div>
                    <dt>{t("途径")}</dt>
                    <dd>{item.route || t("未记录")}</dd>
                  </div>
                  <div>
                    <dt>{t("频次")}</dt>
                    <dd>{item.frequency || t("未记录")}</dd>
                  </div>
                  {(item.order_type || item.order_status || item.order_time) && (
                    <div>
                      <dt>{t("医嘱")}</dt>
                      <dd>{[item.order_type, item.order_status, item.order_time].filter(Boolean).join(" · ")}</dd>
                    </div>
                  )}
                  <div>
                    <dt>{t("日期")}</dt>
                    <dd>{treatmentDateText(item)}</dd>
                  </div>
                  {item.support_type && (
                    <div>
                      <dt>{t("支持类型")}</dt>
                      <dd>{item.support_type}</dd>
                    </div>
                  )}
                </dl>
                {item.stop_reason && <p className="med-note">{t("停用原因：")}{item.stop_reason}</p>}
                {item.note && <p className="med-note">{item.note}</p>}
              </div>
            ))}
          </div>
        </div>
      ))}
    </SummaryBlock>
  );
}

function TreatmentVisualBoard({ items }) {
  const dayMs = 24 * 60 * 60 * 1000;
  const today = parseDateMs(todayIsoDate());
  const dateValues = (items || [])
    .flatMap((item) => [item.start_date, treatmentActualEndDate(item), treatmentPlannedEndDate(item)])
    .map(parseDateMs)
    .filter((time) => time !== null);
  const minTime = Math.min(today - 30 * dayMs, ...dateValues);
  const maxTime = Math.max(today + 14 * dayMs, ...dateValues);
  const span = Math.max(maxTime - minTime, dayMs);
  const ticks = [minTime, minTime + span / 2, maxTime];
  const todayLeft = clampPercent(((today - minTime) / span) * 100);

  return (
    <div className="treatment-board">
      <div className="treatment-board-head">
        <strong>{t("当前治疗总览")}</strong>
        <span>{t("近1月治疗 + 未来预停")}</span>
      </div>
      <div className="treatment-board-body">
        <div className="today-marker" style={{ left: `${todayLeft}%` }}>
          <span>{t("今天")}</span>
        </div>
        {(items || []).map((item) => {
          const start = parseDateMs(item.start_date) ?? minTime;
          const actualEnd = parseDateMs(treatmentActualEndDate(item));
          const plannedEnd = parseDateMs(treatmentPlannedEndDate(item));
          const end = actualEnd ?? plannedEnd ?? today;
          const left = clampPercent(((Math.max(start, minTime) - minTime) / span) * 100);
          const right = clampPercent(((Math.min(end, maxTime) - minTime) / span) * 100);
          const width = Math.max(3, right - left);
          const plannedLeft = plannedEnd === null ? null : clampPercent(((plannedEnd - minTime) / span) * 100);
          return (
            <div className="treatment-lane" key={`${item.recordType}-${item.id}`}>
              <div className="treatment-lane-label">
                <strong>{compactTreatmentName(item)}</strong>
                <span>{treatmentDateText(item)}</span>
              </div>
              <div className="treatment-lane-track">
                <div
                  className={`treatment-bar ${treatmentVisualClass(item)}${item.active ? "" : " stopped"}`}
                  style={{ left: `${left}%`, width: `${width}%` }}
                  title={`${treatmentDisplayName(item)} ${treatmentDateText(item)}`}
                />
                {plannedLeft !== null && plannedLeft >= 0 && plannedLeft <= 100 && <span className="planned-marker" style={{ left: `${plannedLeft}%` }} title={t("预计停用")} />}
              </div>
            </div>
          );
        })}
      </div>
      <div className="treatment-board-axis">
        {ticks.map((time) => (
          <span key={time}>{shortDateLabel(time)}</span>
        ))}
      </div>
    </div>
  );
}

function treatmentVisualClass(item) {
  if (item.recordType === "antibiotics") return "anti";
  if (isChemoTreatment(item)) return "chemo";
  return "support";
}

function compactTreatmentName(item) {
  const name = treatmentDisplayName(item);
  if (name.length <= 16) return name;
  return `${name.slice(0, 15)}...`;
}

function clampPercent(value) {
  if (!Number.isFinite(value)) return 0;
  return Math.min(100, Math.max(0, value));
}

function shortDateLabel(time) {
  const date = new Date(time);
  const month = String(date.getMonth() + 1).padStart(2, "0");
  const day = String(date.getDate()).padStart(2, "0");
  return `${month}/${day}`;
}

function TreatmentCalendar({ treatments, antibiotics, events, feverEvents, todos, reminderActions, onCreateTodo, onDeleteRecord, onHandleReminder }) {
  const [todoForm, setTodoForm] = useState({ due_date: todayIsoDate(), title: "", details: "" });
  const [selectedDay, setSelectedDay] = useState(todayIsoDate());
  const calendarItems = buildCalendarItems(treatments, antibiotics, events, feverEvents, todos);
  const initialDate = initialCalendarDate(calendarItems);
  const [cursor, setCursor] = useState(initialDate);
  const calendarSignature = calendarItems.map((item) => `${item.date}:${item.label}`).join("|");
  useEffect(() => {
    setCursor(initialCalendarDate(calendarItems));
  }, [calendarSignature]);
  const handledReminderKeys = new Set(
    (reminderActions || [])
      .filter((item) => ["confirmed", "cancelled"].includes(item.status))
      .map((item) => item.reminder_key)
  );
  const reminders = buildStopReminders(treatments, antibiotics).filter((item) => !handledReminderKeys.has(item.key));
  const monthDays = buildMonthDays(cursor);
  const monthKey = `${cursor.getFullYear()}-${String(cursor.getMonth() + 1).padStart(2, "0")}`;
  const todayItems = calendarItems.filter((item) => item.date === todayIsoDate() && ["todo", "med-plan"].includes(item.type));
  const selectedDayItems = calendarItems.filter((item) => item.date === selectedDay);
  const itemsByDay = calendarItems.reduce((acc, item) => {
    if (!item.date?.startsWith(monthKey)) return acc;
    acc[item.date] = [...(acc[item.date] || []), item];
    return acc;
  }, {});

  async function addTodo(event) {
    event.preventDefault();
    if (!todoForm.title.trim()) return;
    const ok = await onCreateTodo({ ...todoForm, due_date: todoForm.due_date || todayIsoDate(), title: todoForm.title.trim(), status: "pending" });
    if (ok) setTodoForm({ due_date: todoForm.due_date || todayIsoDate(), title: "", details: "" });
  }

  return (
    <SummaryBlock id="calendar-module" title={t("治疗日历")} count={calendarItems.length}>
      {calendarItems.length === 0 && <p className="muted">{t("暂无可进入日历的治疗、抗感染、发热或关键事件")}</p>}
      <form className="todo-form" onSubmit={addTodo}>
        <label>
          <span>{t("待办日期")}</span>
          <input type="date" value={todoForm.due_date} onChange={(event) => setTodoForm((current) => ({ ...current, due_date: event.target.value }))} />
        </label>
        <label>
          <span>{t("待办事项")}</span>
          <input value={todoForm.title} onChange={(event) => setTodoForm((current) => ({ ...current, title: event.target.value }))} placeholder={t("如 复查血常规 / 评估停药 / 门诊随访")} />
        </label>
        <label className="todo-details">
          <span>{t("备注")}</span>
          <input value={todoForm.details} onChange={(event) => setTodoForm((current) => ({ ...current, details: event.target.value }))} placeholder={t("可选")} />
        </label>
        <button className="primary" type="submit">
          <Plus size={18} />
          {t("添加")}
        </button>
      </form>
      <div className="today-todos">
        <strong>{t("今日待办")}</strong>
        {todayItems.length === 0 && <span>{t("暂无今日待办或预停治疗")}</span>}
        {todayItems.map((item, index) => (
          <div className={`today-todo ${item.type}`} key={`${item.label}-${index}`}>
            <span>{item.label}</span>
            <em>{item.note || typeText(item.type)}</em>
          </div>
        ))}
      </div>
      {reminders.length > 0 && (
        <div className="reminder-list">
          {reminders.slice(0, 4).map((item) => (
            <div className={item.urgent ? "reminder-item urgent" : "reminder-item"} key={item.key}>
              <CalendarDays size={16} />
              <div>
                <strong>{item.label}</strong>
                <span>{item.date} · {item.note}</span>
              </div>
              <div className="reminder-actions">
                <button type="button" className="mini-button" onClick={() => onHandleReminder?.(item, "confirmed")} title={t("确认后不再提示")}>
                  <Check size={14} />
                  {t("确认")}
                </button>
                <button type="button" className="mini-danger" onClick={() => onHandleReminder?.(item, "cancelled")} title={t("取消后不再提示")}>
                  <X size={14} />
                  {t("取消")}
                </button>
              </div>
            </div>
          ))}
        </div>
      )}
      <div className="calendar-nav">
        <button onClick={() => setCursor(addMonths(cursor, -1))}>{t("上月")}</button>
        <strong>{cursor.toLocaleDateString(document.documentElement.lang, {year:"numeric", month:"short"})}</strong>
        <button onClick={() => setCursor(addMonths(cursor, 1))}>{t("下月")}</button>
      </div>
      <div className="calendar-grid">
        {[t("一"), t("二"), t("三"), t("四"), t("五"), t("六"), document.documentElement.lang === "en" ? "Sun" : "日"].map((day) => (
          <span className="calendar-weekday" key={day}>{day}</span>
        ))}
        {monthDays.map((day) => {
          const key = dateKey(day);
          const dayItems = itemsByDay[key] || [];
          return (
            <button
              type="button"
              className={key === selectedDay ? "calendar-day selected-day" : day.getMonth() === cursor.getMonth() ? "calendar-day" : "calendar-day muted-day"}
              key={key}
              onClick={() => setSelectedDay(key)}
            >
              <strong>{day.getDate()}</strong>
              {dayItems.map((item, index) => (
                <span className={`calendar-chip ${item.type}`} key={`${item.label}-${index}`}>{item.label}</span>
              ))}
            </button>
          );
        })}
      </div>
      <div className="day-detail">
        <div className="day-detail-head">
          <strong>{selectedDay} {t("日程")}</strong>
          <span>{selectedDayItems.length}</span>
        </div>
        {selectedDayItems.length === 0 && <p className="muted">{t("这一天暂无日历内容")}</p>}
        {selectedDayItems.map((item, index) => (
          <div className={`day-detail-item ${item.type}`} key={`${item.label}-${index}`}>
            <div>
              <strong>{item.label}</strong>
              <span>{item.note || typeText(item.type)}</span>
            </div>
            {item.recordType === "calendar_todos" && (
              <button className="mini-danger" type="button" onClick={() => onDeleteRecord("calendar_todos", item.record)} title={t("删除待办")}>
                <Trash2 size={14} />
              </button>
            )}
          </div>
        ))}
      </div>
    </SummaryBlock>
  );
}

function AIAssessmentPanel({ assessmentDate, setAssessmentDate, result, allowExternal, setAllowExternal, busy, onRun }) {
  const risks = result?.risks || [];
  const suggestions = result?.suggestions || [];
  const warnings = result?.warnings || [];

  return (
    <SummaryBlock id="ai-module" title={t("AI辅助评估")} count={risks.length + suggestions.length}>
      <div className="ai-assessment-control">
        <label>
          <span>{t("评估日期")}</span>
          <input type="date" value={assessmentDate} onChange={(event) => setAssessmentDate(event.target.value)} />
        </label>
        <button className="primary" onClick={onRun} disabled={busy}>
          <Brain size={18} />
          {t("生成评估")}
        </button>
      </div>
      <label className="check-row ai-external-consent">
        <input type="checkbox" checked={allowExternal} onChange={(event) => setAllowExternal(event.target.checked)} />
        <span>{t("允许本次将可能含敏感信息的摘要发送到外部 AI；未勾选时仅运行本地规则")}</span>
      </label>
      <p className="safety-note">{t("仅用于资料整理和风险核对，不构成诊断或医嘱；所有处理必须由医生确认。")}</p>
      {!result && <p className="muted">{t("选择日期后生成当日风险提示、依据和需核对事项。")}</p>}
      {result && (
        <div className="ai-result">
          <div className="ai-summary">
            <strong>{result.summary || t("辅助评估已生成")}</strong>
            <span>{result.mode === "rule_based_review" ? t("本地规则") : t("AI模型")} · {result.assessment_date}</span>
          </div>
          {warnings.map((warning) => (
            <p className="warning" key={warning}>{warning}</p>
          ))}
          {risks.length > 0 && (
            <div className="ai-list">
              <span className="mini-title">{t("风险提示")}</span>
              {risks.map((risk, index) => (
                <div className={`ai-card ${risk.level || "medium"}`} key={`${risk.title}-${index}`}>
                  <strong>{risk.title}</strong>
                  <small>{risk.level || "medium"}</small>
                  <p>{(risk.evidence || []).join("；") || t("暂无明确证据")}</p>
                </div>
              ))}
            </div>
          )}
          {suggestions.length > 0 && (
            <div className="ai-list">
              <span className="mini-title">{t("需核对事项")}</span>
              {suggestions.map((item, index) => (
                <div className={`ai-card ${item.priority || "medium"}`} key={`${item.area}-${index}`}>
                  <strong>{item.area}</strong>
                  <p>{item.suggestion}</p>
                  {item.evidence?.length > 0 && <small>{t("依据：")}{item.evidence.join("；")}</small>}
                  <em>{item.doctor_action || t("需医生确认")}</em>
                </div>
              ))}
            </div>
          )}
        </div>
      )}
    </SummaryBlock>
  );
}

function FeverList({ items, labs, antibiotics, onDeleteRecord, onEditRecord, busy }) {
  const [expanded, setExpanded] = useState(false);
  const visibleItems = expanded ? items : items.slice(0, 3);
  return (
    <SummaryBlock id="fever-module" title={t("发热事件")} count={items.length}>
      {items.length === 0 && <p className="muted">{t("暂无发热记录")}</p>}
      <FeverTrendChart fevers={items} labs={labs} antibiotics={antibiotics} />
      {visibleItems.map((item) => (
        <div className="compact-row" key={item.id}>
          <div>
            <strong>{item.temperature_c ? `${item.temperature_c} ℃` : t("体温未记录")}</strong>
            <span>{item.context || t("无备注")}</span>
          </div>
          <div className="row-actions">
            <em>{formatDateTimeText(item.occurred_at) || t("日期未明")}</em>
            <button className="mini-button" onClick={() => onEditRecord("fever_events", item)} disabled={busy} title={t("编辑发热记录")}>
              <Edit3 size={14} />
            </button>
            <button className="mini-danger" onClick={() => onDeleteRecord("fever_events", item)} disabled={busy} title={t("删除发热记录")}>
              <Trash2 size={14} />
            </button>
          </div>
        </div>
      ))}
      {items.length > 3 && (
        <button className="fold-button" onClick={() => setExpanded((current) => !current)}>
          {expanded ? <ChevronUp size={16} /> : <ChevronDown size={16} />}
          {expanded ? t("收起发热明细") : t("查看全部 {} 条发热明细", items.length)}
        </button>
      )}
    </SummaryBlock>
  );
}

function FeverTrendChart({ fevers, labs, antibiotics }) {
  const feverPoints = (fevers || [])
    .filter((item) => item.temperature_c !== null && item.temperature_c !== undefined && parseDateTimeMs(item.occurred_at) !== null)
    .map((item) => ({ date: item.occurred_at, value: Number(item.temperature_c), label: t("体温") }));
  const neutPoints = (labs || [])
    .filter((item) => isNeutrophilTrendLab(item.item_name) && item.value !== null && item.value !== undefined && parseDateMs(item.measured_at) !== null)
    .map((item) => ({ date: item.measured_at, value: Number(item.value), label: item.item_name }));
  const antiNodes = buildAntiinfectiveTrendNodes(antibiotics || []);
  const times = [
    ...feverPoints.map((item) => parseDateTimeMs(item.date)),
    ...neutPoints.map((item) => parseDateMs(item.date)),
    ...antiNodes.map((item) => parseDateMs(item.date)),
  ].filter((time) => time !== null);
  if (!times.length || (!feverPoints.length && !neutPoints.length)) return null;

  const width = 340;
  const height = 154;
  const pad = 28;
  const minTime = Math.min(...times);
  const maxTime = Math.max(...times);
  const timeSpread = maxTime === minTime ? 1 : maxTime - minTime;
  const xForTime = (time) => pad + ((time - minTime) / timeSpread) * (width - pad * 2);
  const tempValues = feverPoints.map((point) => point.value);
  const tempMin = Math.min(36, ...tempValues);
  const tempMax = Math.max(40, ...tempValues);
  const tempSpread = tempMax === tempMin ? 1 : tempMax - tempMin;
  const neutValues = neutPoints.map((point) => point.value).filter((value) => Number.isFinite(value));
  const neutMin = neutValues.length ? Math.min(...neutValues) : 0;
  const neutMax = neutValues.length ? Math.max(...neutValues) : 1;
  const neutSpread = neutMax === neutMin ? 1 : neutMax - neutMin;
  const yForTemp = (value) => height - pad - ((value - tempMin) / tempSpread) * (height - pad * 2);
  const yForNeut = (value) => height - pad - ((value - neutMin) / neutSpread) * (height - pad * 2);
  const pathFor = (points, yForValue) =>
    points
      .sort((a, b) => (a.time ?? parseDateMs(a.date)) - (b.time ?? parseDateMs(b.date)))
      .map((point, index) => `${index === 0 ? "M" : "L"} ${xForTime(point.time ?? parseDateMs(point.date))} ${yForValue(point.value)}`)
      .join(" ");
  const feverTrendPoints = feverPoints.map((point) => ({ ...point, time: parseDateTimeMs(point.date) })).sort((a, b) => a.time - b.time);
  const neutTrendPoints = neutPoints.map((point) => ({ ...point, time: parseDateMs(point.date) })).sort((a, b) => a.time - b.time);
  const tickTimes = trendTickTimes(times);

  return (
    <div className="trend-card fever-trend">
      <div className="trend-head">
        <strong>{t("发热/感染趋势")}</strong>
        <span>{t("体温 · 中性粒/WBC · 抗感染")}</span>
      </div>
      <svg className="trend-svg fever-trend-svg" viewBox={`0 0 ${width} ${height}`} role="img" aria-label="fever trend">
        <line x1={pad} y1={height - pad} x2={width - pad} y2={height - pad} />
        <line x1={pad} y1={pad} x2={pad} y2={height - pad} />
        {tickTimes.map((time) => (
          <text className="time-tick angled" key={time} x={xForTime(time)} y={height - 7} textAnchor="end" transform={`rotate(-45 ${xForTime(time)} ${height - 7})`}>{formatTrendTime(time)}</text>
        ))}
        {antiNodes.map((node, index) => {
          const x = xForTime(parseDateMs(node.date));
          return (
            <g key={`${node.date}-${node.label}-${index}`}>
              <line className={`anti-line ${node.type}`} x1={x} x2={x} y1={pad} y2={height - pad} />
              <text className="anti-label" x={x} y={pad - 4} textAnchor="middle">{compactTrendNodeLabel(node)}</text>
            </g>
          );
        })}
        {feverTrendPoints.length > 0 && <path className="fever-line" d={pathFor(feverTrendPoints, yForTemp)} />}
        {neutTrendPoints.length > 0 && <path className="neut-line" d={pathFor(neutTrendPoints, yForNeut)} />}
        {feverTrendPoints.map((point, index) => (
          <circle className="fever-dot" key={`${point.date}-${index}`} cx={xForTime(point.time)} cy={yForTemp(point.value)} r="3.5" />
        ))}
        {neutTrendPoints.map((point, index) => (
          <circle className="neut-dot" key={`${point.date}-${index}`} cx={xForTime(point.time)} cy={yForNeut(point.value)} r="3" />
        ))}
      </svg>
      <div className="trend-legend">
        <span className="legend-fever">{t("体温")}</span>
        <span className="legend-neut">{t("中性粒/WBC")}</span>
        <span className="legend-anti">{t("抗感染节点")}</span>
      </div>
    </div>
  );
}

function MicrobiologyList({ items, onDeleteRecord, onEditRecord, busy }) {
  return (
    <SummaryBlock id="micro-module" title={t("微生物结果")} count={items.length}>
      {items.length === 0 && <p className="muted">{t("暂无微生物结果")}</p>}
      {items.slice(0, 8).map((item) => (
        <div className="micro-card" key={item.id}>
          <div>
            <strong>{item.organism || t("未记录病原体")}</strong>
            <span>{item.specimen || t("标本未记录")}</span>
          </div>
          <p>{detailsText(item.susceptibility) || t("药敏/结果未记录")}</p>
          <div className="row-actions">
            <em>{item.collected_at || t("日期未明")}</em>
            <button className="mini-button" onClick={() => onEditRecord("microbiology_results", item)} disabled={busy} title={t("编辑微生物记录")}>
              <Edit3 size={14} />
            </button>
            <button className="mini-danger" onClick={() => onDeleteRecord("microbiology_results", item)} disabled={busy} title={t("删除微生物记录")}>
              <Trash2 size={14} />
            </button>
          </div>
        </div>
      ))}
    </SummaryBlock>
  );
}

function SummaryBlock({ id, title, count, children }) {
  return (
    <article className="summary-block" id={id}>
      <div className="summary-block-head">
        <strong>{title}</strong>
        <span>{count}</span>
      </div>
      {children}
    </article>
  );
}

function RecordEditModal({ editingRecord, text, setText, error, onSave, onClose, busy }) {
  const label = Object.fromEntries(SUMMARY_SECTIONS)[editingRecord.recordType] || editingRecord.recordType;
  const parsed = parseJsonSafe(text);
  const fields = recordEditFields(editingRecord.recordType);
  function updateField(key, value, mode = "text") {
    const base = parsed || recordForEdit(editingRecord.recordType, editingRecord.record);
    let nextValue = value;
    if (mode === "number") nextValue = value === "" ? null : Number(value);
    if (mode === "json") {
      try {
        nextValue = value.trim() ? JSON.parse(value) : null;
      } catch {
        nextValue = value;
      }
    }
    setText(JSON.stringify({ ...base, [key]: nextValue }, null, 2));
  }
  return (
    <div className="modal-backdrop">
      <section className="record-edit-modal">
        <div className="modal-head">
          <div>
            <span>{t("编辑正式库条目")}</span>
            <strong>{t(label)} #{editingRecord.record.id}</strong>
          </div>
          <button className="icon-button" onClick={onClose} disabled={busy} title={t("关闭")}>
            <X size={18} />
          </button>
        </div>
        {parsed && fields.length > 0 && (
          <div className="record-field-grid">
            {fields.map((field) => (
              <RecordEditField key={field.key} field={field} value={parsed[field.key]} onChange={updateField} />
            ))}
          </div>
        )}
        <details className="advanced-json">
          <summary>{t("高级 JSON 编辑")}</summary>
          <label className="json-editor">
            <span>{t("只修改需要保存的字段，必须保持 JSON 格式")}</span>
            <textarea value={text} onChange={(event) => setText(event.target.value)} rows={12} />
          </label>
        </details>
        {error && <p className="warning">{t("JSON 语法错误：")}{error}</p>}
        <div className="actions two-actions">
          <button onClick={onClose} disabled={busy}>{t("取消")}</button>
          <button className="primary" onClick={onSave} disabled={busy}>
            <Check size={18} />
            {t("保存修改")}
          </button>
        </div>
      </section>
    </div>
  );
}

function RecordEditField({ field, value, onChange }) {
  const raw = field.mode === "json" ? JSON.stringify(value ?? null, null, 2) : inputValueForField(field, value);
  if (field.type === "textarea" || field.mode === "json") {
    return (
      <label className="template-field full">
        <span>{field.label}</span>
        <textarea rows={field.mode === "json" ? 5 : 3} value={raw} onChange={(event) => onChange(field.key, event.target.value, field.mode)} />
      </label>
    );
  }
  if (field.options) {
    return (
      <label className="template-field">
        <span>{field.label}</span>
        <select value={raw} onChange={(event) => onChange(field.key, event.target.value, field.mode)}>
          <option value="">{t("未记录")}</option>
          {field.options.map((option) => (
            <option key={option} value={option}>{t(option)}</option>
          ))}
        </select>
      </label>
    );
  }
  return (
    <label className="template-field">
      <span>{field.label}</span>
      <input type={field.type || "text"} value={raw} onChange={(event) => onChange(field.key, event.target.value, field.mode)} />
    </label>
  );
}

function inputValueForField(field, value) {
  if (value === null || value === undefined) return "";
  if (field.type === "datetime-local") return String(value).replace(" ", "T").slice(0, 16);
  return value;
}

function parseJsonSafe(value) {
  try {
    return JSON.parse(value);
  } catch {
    return null;
  }
}

function recordEditFields(recordType) {
  const commonTreatment = [
    { key: "admission_episode_id", label: t("住院周期ID"), mode: "number" },
    { key: "drug_name", label: t("药品/项目") },
    { key: "dose", label: t("剂量") },
    { key: "route", label: t("途径") },
    { key: "frequency", label: t("频次") },
    { key: "start_date", label: t("开始日期"), type: "date" },
    { key: "planned_end_date", label: t("预计结束"), type: "date" },
    { key: "actual_end_date", label: t("实际停用"), type: "date" },
    { key: "stop_reason", label: t("停用原因"), type: "textarea" },
    { key: "order_time", label: t("医嘱时间"), type: "datetime-local" },
    { key: "order_type", label: t("医嘱类型"), options: ["长期医嘱", "临时医嘱"] },
    { key: "order_status", label: t("医嘱状态"), options: ["执行中", "已停止", "未执行"] },
  ];
  return {
    documents: [
      { key: "admission_episode_id", label: t("住院周期ID"), mode: "number" },
      { key: "document_type", label: t("资料类型"), options: DOCUMENT_TYPES.map(([value]) => value) },
      { key: "original_filename", label: t("文件名") },
      { key: "status", label: t("状态"), options: ["draft_pending", "confirmed", "rejected"] },
    ],
    labs: [
      { key: "admission_episode_id", label: t("住院周期ID"), mode: "number" },
      { key: "item_name", label: t("指标") },
      { key: "value", label: t("数值"), mode: "number" },
      { key: "unit", label: t("单位") },
      { key: "reference_range", label: t("参考范围") },
      { key: "abnormal_flag", label: t("异常标记"), options: ["flagged", "suspicious"] },
      { key: "measured_at", label: t("检验日期"), type: "date" },
    ],
    timeline_events: [
      { key: "admission_episode_id", label: t("住院周期ID"), mode: "number" },
      { key: "event_type", label: t("事件类型") },
      { key: "event_date", label: t("日期"), type: "date" },
      { key: "title", label: t("标题") },
      { key: "details", label: t("详情 JSON"), mode: "json" },
    ],
    treatments: [
      { key: "category", label: t("类别"), options: ["chemotherapy_regimen", "supportive", "other"] },
      { key: "regimen_name", label: t("方案名") },
      ...commonTreatment,
      { key: "support_type", label: t("支持治疗类型"), options: SUPPORTIVE_TYPES },
      { key: "components", label: t("组成药物 JSON"), mode: "json" },
      { key: "note", label: t("备注"), type: "textarea" },
    ],
    fever_events: [
      { key: "admission_episode_id", label: t("住院周期ID"), mode: "number" },
      { key: "occurred_at", label: t("发热时间"), type: "datetime-local" },
      { key: "temperature_c", label: t("体温"), mode: "number" },
      { key: "context", label: t("伴随情况"), type: "textarea" },
    ],
    antibiotics: [...commonTreatment, { key: "indication", label: t("适应证"), type: "textarea" }],
    microbiology_results: [
      { key: "admission_episode_id", label: t("住院周期ID"), mode: "number" },
      { key: "specimen", label: t("标本") },
      { key: "organism", label: t("病原体") },
      { key: "susceptibility", label: t("药敏/结果 JSON或文字"), mode: "json" },
      { key: "collected_at", label: t("采样日期"), type: "date" },
    ],
    calendar_todos: [
      { key: "admission_episode_id", label: t("住院周期ID"), mode: "number" },
      { key: "due_date", label: t("日期"), type: "date" },
      { key: "title", label: t("待办事项") },
      { key: "details", label: t("备注"), type: "textarea" },
      { key: "status", label: t("状态"), options: ["pending", "done", "cancelled"] },
    ],
  }[recordType] || [];
}

function PayloadPreview({ payload }) {
  return (
    <div className="payload">
      {payload?.warnings?.map((warning) => (
        <p className="warning" key={warning}>
          {warning}
        </p>
      ))}
      {SUMMARY_SECTIONS.map(([key, label]) => {
        const items = payload?.[key] || [];
        if (!items.length) return null;
        return (
          <div className="payload-section" key={key}>
            <span>
              {t(label)} · {items.length}
            </span>
            {key === "labs" && Array.isArray(items) ? (
              <>
                <ul className="lab-review">
                  {items.map((lab, index) => (
                    <li key={index}>
                      <div>
                        <strong>{String(lab?.item_name || t("未命名项目"))}</strong>
                        <small>{String(lab?.measured_at || t("日期待核对"))}</small>
                      </div>
                      <div>
                        <strong>{String(lab?.value ?? t("缺值"))} {String(lab?.unit || "")}</strong>
                        <small>{String(lab?.abnormal_flag || "")} {String(lab?.reference_range || "")}</small>
                      </div>
                    </li>
                  ))}
                </ul>
                <details><summary>{t("查看全部原始字段")}</summary><pre>{JSON.stringify(items, null, 2)}</pre></details>
              </>
            ) : <pre>{JSON.stringify(items.slice(0, 3), null, 2)}</pre>}
          </div>
        );
      })}
    </div>
  );
}

function typeLabel(type) {
  return t(Object.fromEntries(DOCUMENT_TYPES)[type]) || type;
}

function statusLabel(status) {
  return {
    confirmed: t("已入库"),
    draft_pending: t("待确认"),
    rejected: t("已拒绝"),
  }[status] || status;
}

function displayValue(value) {
  if (value === null || value === undefined || value === "") return "--";
  return value;
}

function latestAdmissionEpisode(episodes = []) {
  return [...episodes].sort((a, b) => {
    const noDiff = Number(b.episode_no || 0) - Number(a.episode_no || 0);
    if (noDiff !== 0) return noDiff;
    return String(b.admission_date || b.created_at || "").localeCompare(String(a.admission_date || a.created_at || ""));
  })[0] || null;
}

function episodeLabel(episode) {
  if (!episode) return t("未归类");
  const range = dateRange(episode.admission_date, episode.discharge_date || (episode.status === "inpatient" ? t("住院中") : ""));
  return t("第{}次入院 · {}", episode.episode_no, range);
}

function draftEpisodeText(draft, episodes = [], selectedPatientId = "") {
  if (!draft?.admission_episode_id) return t("未归类");
  if (draft.patient_id !== selectedPatientId) return t("周期ID {}", draft.admission_episode_id);
  const episode = episodes.find((item) => String(item.id) === String(draft.admission_episode_id));
  return episode ? episodeLabel(episode) : t("周期ID {}", draft.admission_episode_id);
}

function episodeFilterLabel(filter, episodes = []) {
  if (filter === "all") return t("全部资料");
  if (filter === "latest") {
    const latest = latestAdmissionEpisode(episodes);
    return latest ? t("末次入院：{}", episodeLabel(latest)) : t("末次入院");
  }
  if (filter === "unassigned") return t("未归类资料");
  const episode = episodes.find((item) => String(item.id) === String(filter));
  return episode ? episodeLabel(episode) : t("指定住院周期");
}

function episodeIdForFilter(filter, episodes = []) {
  if (filter === "latest") return latestAdmissionEpisode(episodes)?.id || null;
  if (filter === "all" || filter === "unassigned" || !filter) return null;
  const numeric = Number(filter);
  return Number.isFinite(numeric) && numeric > 0 ? numeric : null;
}

function filterSummaryByEpisode(summary, filter) {
  if (!summary || !filter || filter === "all") return summary;
  const latest = filter === "latest" ? latestAdmissionEpisode(summary.admission_episodes || []) : null;
  const targetId = latest ? latest.id : filter;
  const match = (item) => {
    const value = item?.admission_episode_id;
    if (filter === "unassigned") return value === null || value === undefined || value === "";
    if (targetId === "latest" || !targetId) return true;
    return String(value) === String(targetId);
  };
  return {
    ...summary,
    documents: (summary.documents || []).filter(match),
    confirmed_drafts: (summary.confirmed_drafts || []).filter(match),
    labs: (summary.labs || []).filter(match),
    timeline_events: (summary.timeline_events || []).filter(match),
    treatments: (summary.treatments || []).filter(match),
    fever_events: (summary.fever_events || []).filter(match),
    antibiotics: (summary.antibiotics || []).filter(match),
    microbiology_results: (summary.microbiology_results || []).filter(match),
    calendar_todos: (summary.calendar_todos || []).filter(match),
  };
}

function filterSummaryByRange(summary, start, end) {
  if (!start && !end) return summary;
  return {
    ...summary,
    documents: filterByDateRange(summary.documents || [], "created_at", start, end),
    confirmed_drafts: filterByDateRange(summary.confirmed_drafts || [], "confirmed_at", start, end),
    labs: filterByDateRange(summary.labs || [], "measured_at", start, end),
    treatments: filterTherapyByRange(summary.treatments || [], start, end),
    fever_events: filterByDateRange(summary.fever_events || [], "occurred_at", start, end),
    antibiotics: filterTherapyByRange(summary.antibiotics || [], start, end),
    microbiology_results: filterByDateRange(summary.microbiology_results || [], "collected_at", start, end),
    calendar_todos: filterByDateRange(summary.calendar_todos || [], "due_date", start, end),
    reminder_actions: summary.reminder_actions || [],
    timeline_events: summary.timeline_events || [],
  };
}

function filterByDateRange(items, key, start, end) {
  if (!start && !end) return items;
  return (items || []).filter((item) => isDateWithinRange(item?.[key], start, end));
}

function filterTherapyByRange(items, start, end) {
  if (!start && !end) return items;
  return (items || []).filter((item) => {
    const dates = [
      item.start_date,
      item.end_date,
      item.planned_end_date,
      item.actual_end_date,
    ].filter(Boolean);
    if (dates.some((date) => isDateWithinRange(date, start, end))) return true;
    const startMs = parseDateMs(start);
    const endMs = parseDateMs(end);
    const itemStart = parseDateMs(item.start_date);
    const itemEnd = parseDateMs(item.actual_end_date || item.end_date || item.planned_end_date);
    if (itemStart === null) return false;
    const rangeStart = startMs ?? Number.NEGATIVE_INFINITY;
    const rangeEnd = endMs ?? Number.POSITIVE_INFINITY;
    return itemStart <= rangeEnd && (itemEnd ?? Number.POSITIVE_INFINITY) >= rangeStart;
  });
}

function isDateWithinRange(value, start, end) {
  const time = parseDateMs(value);
  if (time === null) return false;
  const startMs = parseDateMs(start);
  const endMs = parseDateMs(end);
  if (startMs !== null && time < startMs) return false;
  if (endMs !== null && time > endMs) return false;
  return true;
}

function patientProfileFromSummary(summary) {
  return {
    display_label: summary.display_label || "",
    sex: summary.sex || "",
    birth_date: summary.birth_date || "",
    diagnosis: summary.diagnosis || "",
    diagnosis_detail: summary.diagnosis_detail || "",
    disease_status: summary.disease_status || "",
  };
}

function hasPatientInfo(summary) {
  return Boolean(summary?.display_label || summary?.sex || summary?.birth_date || summary?.age);
}

function hasDiagnosisInfo(summary) {
  return Boolean(summary?.diagnosis || summary?.diagnosis_detail || summary?.disease_status);
}

function recordForEdit(recordType, record) {
  const fields = {
    documents: ["admission_episode_id", "document_type", "original_filename", "status"],
    labs: ["admission_episode_id", "item_name", "value", "unit", "reference_range", "abnormal_flag", "measured_at"],
    timeline_events: ["admission_episode_id", "event_type", "event_date", "title", "details"],
    treatments: [
      "admission_episode_id",
      "drug_name",
      "regimen_name",
      "components",
      "dose",
      "route",
      "frequency",
      "start_date",
      "end_date",
      "planned_end_date",
      "actual_end_date",
      "stop_reason",
      "order_time",
      "order_type",
      "order_status",
      "category",
      "support_type",
      "note",
    ],
    fever_events: ["admission_episode_id", "occurred_at", "temperature_c", "context"],
    antibiotics: ["admission_episode_id", "drug_name", "dose", "route", "frequency", "start_date", "end_date", "planned_end_date", "actual_end_date", "stop_reason", "order_time", "order_type", "order_status", "indication"],
    microbiology_results: ["admission_episode_id", "specimen", "organism", "susceptibility", "collected_at"],
    calendar_todos: ["admission_episode_id", "due_date", "title", "details", "status"],
  }[recordType] || [];
  return Object.fromEntries(fields.map((field) => [field, record?.[field] ?? null]));
}

function calculateAge(birthDate) {
  const birth = parseDateMs(birthDate);
  if (birth === null) return null;
  const birthObj = new Date(birth);
  const today = new Date();
  let age = today.getFullYear() - birthObj.getFullYear();
  const beforeBirthday =
    today.getMonth() < birthObj.getMonth() ||
    (today.getMonth() === birthObj.getMonth() && today.getDate() < birthObj.getDate());
  if (beforeBirthday) age -= 1;
  return age >= 0 ? age : null;
}

function parseDateParts(value) {
  const normalized = String(value || "").slice(0, 10);
  const match = normalized.match(/^(\d{4})-(\d{2})-(\d{2})$/);
  return match ? [match[1], match[2], match[3]] : ["", "", ""];
}

function daysInMonth(year, month) {
  return new Date(year, month, 0).getDate();
}

function dateRange(start, end) {
  if (start && end && start !== end) return `${start} - ${end}`;
  return start || end || t("未记录");
}

function treatmentDisplayName(item) {
  if (item.regimen_name) return t("{}方案", item.regimen_name);
  if (item.support_type) return `${item.support_type}${item.drug_name ? ` · ${item.drug_name}` : ""}`;
  return item.drug_name || item.category || t("治疗");
}

function treatmentActualEndDate(item) {
  return item.actual_end_date || item.end_date || "";
}

function treatmentPlannedEndDate(item) {
  return item.planned_end_date || "";
}

function treatmentDateText(item) {
  const actual = treatmentActualEndDate(item);
  const planned = treatmentPlannedEndDate(item);
  if (planned && actual && planned !== actual) return t("{} - 实际 {}（原计划 {}）", item.start_date || t("未记录"), actual, planned);
  if (planned && !actual) return t("{} - 预计 {}", item.start_date || t("未记录"), planned);
  return dateRange(item.start_date, actual);
}

function recentTreatmentItems(treatments, antibiotics) {
  const today = parseDateMs(todayIsoDate());
  const windowStart = today - 30 * 24 * 60 * 60 * 1000;
  const normalize = (item, recordType) => {
    const start = parseDateMs(item.start_date);
    const end = parseDateMs(treatmentActualEndDate(item));
    const active = !end || end >= today;
    const recent = (end || start || today) >= windowStart;
    return { ...item, recordType, active, recent };
  };
  return [
    ...(treatments || []).map((item) => normalize(item, "treatments")),
    ...(antibiotics || []).map((item) => ({ ...normalize(item, "antibiotics"), category: t("抗感染药物") })),
  ]
    .filter((item) => item.recordType === "antibiotics" || isMajorTreatment(item))
    .filter((item) => item.recent)
    .sort((a, b) =>
      String(b.start_date || treatmentActualEndDate(b) || b.end_date || "").localeCompare(
        String(a.start_date || treatmentActualEndDate(a) || a.end_date || "")
      )
    );
}

function groupCurrentTreatments(items) {
  const groups = new Map();
  for (const item of items) {
    const name = treatmentGroupName(item);
    groups.set(name, [...(groups.get(name) || []), item]);
  }
  return Array.from(groups.entries());
}

function treatmentGroupName(item) {
  if (item.recordType === "antibiotics") return t("抗感染药物");
  const text = `${item.category || ""} ${item.support_type || ""} ${item.drug_name || ""}`.toLowerCase();
  if (isChemoTreatment(item)) return t("化疗/靶向/免疫");
  if (["升白", "g-csf", "输血", "血小板", "红细胞", "支持"].some((keyword) => text.includes(keyword.toLowerCase()))) return t("支持治疗");
  return item.category || t("其他治疗");
}

function detailsText(details) {
  if (!details) return "";
  if (typeof details === "string") return details;
  if (typeof details === "number") return String(details);
  if (details.text_excerpt) return details.text_excerpt;
  if (details.items !== undefined) return t("提取项目 {} 项", details.items);
  return Object.entries(details)
    .slice(0, 4)
    .map(([key, value]) => `${key}: ${typeof value === "object" ? JSON.stringify(value) : value}`)
    .join("；");
}

function normalizeLabName(name) {
  const normalized = String(name || "").trim().toUpperCase();
  if (["ANC", "NEUT", "NEUT#", "NEUT ABS", "NEUTABS"].includes(normalized)) return "NEUT#";
  return normalized;
}

function labBelongsToGroup(itemName, group) {
  const normalized = normalizeLabName(itemName);
  const names = group[2].map((name) => normalizeLabName(name));
  if (group[0] === "custom") return !CORE_LAB_NAMES.has(normalized);
  return names.includes(normalized);
}

function uniqueLabNames(items) {
  const seen = new Set();
  return items
    .map((item) => item.item_name)
    .filter(Boolean)
    .filter((name) => {
      const normalized = normalizeLabName(name);
      if (seen.has(normalized)) return false;
      seen.add(normalized);
      return true;
    });
}

function referenceRangeForMetric(metric, items = []) {
  const fromRecord = items.map((item) => parseReferenceRange(item.reference_range)).find(Boolean);
  if (fromRecord) return fromRecord;
  return LAB_REFERENCE_RANGES[normalizeLabName(metric)] || null;
}

function parseReferenceRange(value) {
  if (!value) return null;
  const match = String(value).match(/([<>]?\d+(?:\.\d+)?)\s*[-~－—到至]\s*([<>]?\d+(?:\.\d+)?)/);
  if (!match) return null;
  const low = Number(match[1].replace(/[<>]/g, ""));
  const high = Number(match[2].replace(/[<>]/g, ""));
  if (!Number.isFinite(low) || !Number.isFinite(high)) return null;
  return { low, high };
}

function isCareTimelineEvent(item) {
  const text = `${item.event_type || ""} ${item.title || ""} ${detailsText(item.details)}`.toLowerCase();
  const keywords = [
    "diagnosis",
    "diagnosed",
    "确诊",
    "诊断",
    "化疗",
    "治疗",
    "评估",
    "疗效",
    "mrd",
    "cr",
    "复发",
    "感染",
    "sepsis",
    "菌血症",
    "肺炎",
  ];
  return keywords.some((keyword) => text.includes(keyword.toLowerCase()));
}

function buildClinicalNodes(events, treatments, antibiotics) {
  const eventNodes = (events || [])
    .filter(isCareTimelineEvent)
    .map((event) => ({ date: event.event_date, label: event.title || event.event_type, type: "event" }));
  const treatmentNodes = (treatments || []).flatMap((item) => {
    const targets = supportMetricTargets(item);
    return [
      item.start_date && { date: item.start_date, label: t("{}开始", treatmentDisplayName(item)), type: "med-start", targets },
      calendarPlanDate(item) && { date: calendarPlanDate(item), label: t("{}预计结束", treatmentDisplayName(item)), type: "med-plan", targets },
      calendarStopDate(item) && { date: calendarStopDate(item), label: t("{}停用", treatmentDisplayName(item)), type: "med-stop", targets },
    ];
  });
  const antibioticNodes = (antibiotics || []).flatMap((item) => [
    item.start_date && { date: item.start_date, label: t("{}开始", item.drug_name || t("抗感染药物")), type: "med-start" },
    calendarPlanDate(item) && { date: calendarPlanDate(item), label: t("{}预计停用", item.drug_name || t("抗感染药物")), type: "med-plan" },
    calendarStopDate(item) && { date: calendarStopDate(item), label: t("{}停用", item.drug_name || t("抗感染药物")), type: "med-stop" },
  ]);
  return [...eventNodes, ...treatmentNodes, ...antibioticNodes]
    .filter(Boolean)
    .filter((node) => node.date || node.label)
    .sort((a, b) => String(b.date || "").localeCompare(String(a.date || "")));
}

function parseDateMs(value) {
  if (!value) return null;
  const normalized = String(value).slice(0, 10).replace(/\//g, "-");
  const time = new Date(`${normalized}T00:00:00`).getTime();
  return Number.isFinite(time) ? time : null;
}

function parseDateTimeMs(value) {
  if (!value) return null;
  const raw = String(value).trim().replace(/\//g, "-");
  const normalized = raw.includes("T") ? raw : raw.replace(" ", "T");
  const datePart = normalized.slice(0, 10);
  const timePart = normalized.match(/T(\d{1,2}):?(\d{2})?/)?.slice(1, 3);
  const iso = timePart ? `${datePart}T${String(timePart[0]).padStart(2, "0")}:${timePart[1] || "00"}:00` : `${datePart}T00:00:00`;
  const time = new Date(iso).getTime();
  return Number.isFinite(time) ? time : null;
}

function trendTickTimes(times) {
  const unique = Array.from(new Set(times.filter((time) => time !== null))).sort((a, b) => a - b);
  if (unique.length <= 4) return unique;
  return [unique[0], unique[Math.floor(unique.length / 3)], unique[Math.floor((unique.length * 2) / 3)], unique[unique.length - 1]];
}

function formatTrendTime(time) {
  const date = new Date(time);
  const month = String(date.getMonth() + 1).padStart(2, "0");
  const day = String(date.getDate()).padStart(2, "0");
  const hour = String(date.getHours()).padStart(2, "0");
  return t("{}-{} {}时", month, day, hour);
}

function formatDateTimeText(value) {
  if (!value) return "";
  const text = String(value).replace("T", " ");
  return text.length >= 16 ? text.slice(0, 16) : text;
}

function nodeOverlapsLabDates(node, labTimes) {
  const nodeTime = parseDateMs(node.date);
  if (nodeTime === null) return false;
  const sevenDays = 7 * 24 * 60 * 60 * 1000;
  return labTimes.some((labTime) => Math.abs(nodeTime - labTime) <= sevenDays);
}

function nodeTargetsMetric(node, metric) {
  if (!node.targets?.length) return true;
  const normalized = normalizeLabName(metric);
  return node.targets.some((target) => normalizeLabName(target) === normalized);
}

function metricAllowsClinicalNodes(metric) {
  const normalized = normalizeLabName(metric);
  const hiddenGroups = ["liver_renal", "electrolyte", "custom"];
  return !hiddenGroups.some((key) => {
    const group = LAB_GROUPS.find(([groupKey]) => groupKey === key);
    return group && labBelongsToGroup(normalized, group);
  });
}

function compactTrendNodeLabel(node) {
  const label = String(node.label || "");
  return label
    .replace(/方案/g, "")
    .replace(/抗感染药物/g, "")
    .replace(/预计停用/g, t("预停"))
    .replace(/预计结束/g, t("预停"))
    .replace(/开始/g, t("始"))
    .replace(/停用/g, t("停"))
    .replace(/升白细胞 · /g, "")
    .replace(/输红细胞 · /g, t("输红"))
    .replace(/输血小板 · /g, t("输板"))
    .slice(0, 12);
}

function stackTrendNodes(nodes, xForTime, width, pad) {
  const occupied = [];
  return nodes
    .map((node) => {
      const time = parseDateMs(node.date);
      const x = time === null ? pad : xForTime(time);
      return { ...node, x };
    })
    .sort((a, b) => a.x - b.x || String(a.date || "").localeCompare(String(b.date || "")))
    .map((node) => {
      let layer = 0;
      while (occupied[layer] !== undefined && Math.abs(node.x - occupied[layer]) < 54) layer += 1;
      occupied[layer] = node.x;
      const leftPercent = Math.max(0, Math.min(100, (node.x / width) * 100));
      return { ...node, layer, leftPercent };
    });
}

function supportMetricTargets(item) {
  const text = `${item.support_type || ""} ${item.drug_name || ""} ${item.note || ""}`.toLowerCase();
  if (["升白", "g-csf", "粒细胞", "非格司亭", "瑞白"].some((keyword) => text.includes(keyword.toLowerCase()))) {
    return ["WBC", "NEUT%"];
  }
  if (["输红", "红细胞", "rbc"].some((keyword) => text.includes(keyword.toLowerCase()))) {
    return ["HGB"];
  }
  if (["输血小板", "血小板", "罗普司亭", "tpo", "艾曲泊帕", "海曲泊帕"].some((keyword) => text.includes(keyword.toLowerCase()))) {
    return ["PLT"];
  }
  return null;
}

function isNeutrophilTrendLab(name) {
  const normalized = normalizeLabName(name);
  return ["NEUT", "NEUT#", "ANC", "NEUT%", "WBC"].includes(normalized);
}

function buildAntiinfectiveTrendNodes(antibiotics) {
  return (antibiotics || []).flatMap((item) => [
    item.start_date && { date: item.start_date, label: t("{}始", item.drug_name || t("抗感染")), type: "med-start" },
    treatmentPlannedEndDate(item) && { date: treatmentPlannedEndDate(item), label: t("{}预停", item.drug_name || t("抗感染")), type: "med-plan" },
    treatmentActualEndDate(item) && { date: treatmentActualEndDate(item), label: t("{}停", item.drug_name || t("抗感染")), type: "med-stop" },
  ]).filter(Boolean);
}

function dateKey(date) {
  const offset = date.getTimezoneOffset() * 60000;
  return new Date(date.getTime() - offset).toISOString().slice(0, 10);
}

function addMonths(date, amount) {
  return new Date(date.getFullYear(), date.getMonth() + amount, 1);
}

function buildMonthDays(cursor) {
  const first = new Date(cursor.getFullYear(), cursor.getMonth(), 1);
  const mondayOffset = (first.getDay() + 6) % 7;
  const start = new Date(first);
  start.setDate(first.getDate() - mondayOffset);
  return Array.from({ length: 42 }, (_, index) => {
    const day = new Date(start);
    day.setDate(start.getDate() + index);
    return day;
  });
}

function initialCalendarDate(items) {
  const times = items.map((item) => parseDateMs(item.date)).filter((value) => value !== null);
  if (!times.length) return new Date();
  return new Date(Math.max(...times));
}

function calendarPlanDate(item) {
  const planned = treatmentPlannedEndDate(item);
  const actual = treatmentActualEndDate(item);
  if (!planned || planned === item.start_date || planned === actual) return "";
  return planned;
}

function calendarStopDate(item) {
  const actual = treatmentActualEndDate(item);
  if (!actual || actual === item.start_date) return "";
  return actual;
}

function buildCalendarItems(treatments, antibiotics, events, feverEvents, todos = []) {
  const treatmentItems = (treatments || []).flatMap((item) => [
    item.start_date && { date: item.start_date, type: "med-start", label: t("{}开始", treatmentDisplayName(item)), note: t("治疗开始") },
    calendarPlanDate(item) && { date: calendarPlanDate(item), type: "med-plan", label: t("{}预计结束", treatmentDisplayName(item)), note: t("预停治疗") },
    calendarStopDate(item) && { date: calendarStopDate(item), type: "med-stop", label: t("{}停用", treatmentDisplayName(item)), note: item.stop_reason || t("实际停用") },
  ]);
  const antibioticItems = (antibiotics || []).flatMap((item) => [
    item.start_date && { date: item.start_date, type: "med-start", label: t("{}开始", item.drug_name || t("抗感染药物")), note: item.indication || t("抗感染开始") },
    calendarPlanDate(item) && { date: calendarPlanDate(item), type: "med-plan", label: t("{}预计停用", item.drug_name || t("抗感染药物")), note: t("预停抗感染药物") },
    calendarStopDate(item) && { date: calendarStopDate(item), type: "med-stop", label: t("{}停用", item.drug_name || t("抗感染药物")), note: item.stop_reason || t("实际停用") },
  ]);
  const eventItems = (events || [])
    .filter(isCareTimelineEvent)
    .map((item) => item.event_date && { date: item.event_date, type: "event", label: item.title || item.event_type, note: item.event_type || t("时间轴节点") });
  const feverItems = (feverEvents || []).map((item) => item.occurred_at && { date: item.occurred_at, type: "fever", label: t("{}℃发热", item.temperature_c || ""), note: item.context || t("发热事件") });
  const todoItems = (todos || []).map((item) => item.due_date && {
    date: item.due_date,
    type: "todo",
    label: item.title || t("待办事项"),
    note: item.details || typeText("todo"),
    recordType: "calendar_todos",
    record: item,
  });
  return [...treatmentItems, ...antibioticItems, ...eventItems, ...feverItems, ...todoItems]
    .filter(Boolean)
    .filter((item) => parseDateMs(item.date) !== null)
    .sort((a, b) => String(a.date).localeCompare(String(b.date)));
}

function typeText(type) {
  return {
    "med-start": t("开始"),
    "med-plan": t("预计停用"),
    "med-stop": t("停用"),
    event: t("诊疗节点"),
    fever: t("发热"),
    todo: t("待办事项"),
  }[type] || t("日历事项");
}

function isChemoTreatment(item) {
  const text = `${item.category || ""} ${item.regimen_name || ""} ${item.drug_name || ""}`.toLowerCase();
  return ["chemo", "化疗", "靶向", "免疫", "target", "immun", "vdcp", "vp", "da", "hypercvad", "环磷酰胺", "阿糖胞苷", "长春新碱", "维奈克拉", "氟马替尼", "伊马替尼", "达沙替尼"].some((keyword) => text.includes(keyword.toLowerCase()));
}

function isMajorTreatment(item) {
  if (item.category === "supportive") return false;
  return isChemoTreatment(item);
}

function buildStopReminders(treatments, antibiotics) {
  const today = parseDateMs(todayIsoDate());
  const recentPast = today - 7 * 24 * 60 * 60 * 1000;
  const nextFourteenDays = today + 14 * 24 * 60 * 60 * 1000;
  const rows = [
    ...(treatments || []).map((item) => ({ ...item, recordType: "treatments", kind: isChemoTreatment(item) ? t("停化疗") : t("停治疗") })),
    ...(antibiotics || []).map((item) => ({ ...item, recordType: "antibiotics", kind: t("停抗感染药物") })),
  ];
  return rows
    .filter((item) => parseDateMs(treatmentPlannedEndDate(item) || treatmentActualEndDate(item)) !== null)
    .map((item) => {
      const date = treatmentPlannedEndDate(item) || treatmentActualEndDate(item);
      const time = parseDateMs(date);
      const overdue = time < today;
      const urgent = time >= today && time <= nextFourteenDays;
      return {
        key: `${item.recordType}:${item.id}:${date}:stop`,
        date,
        label: `${item.kind}：${treatmentDisplayName(item) || t("未命名")}`,
        note: overdue ? t("已到期，请核对是否已停用") : urgent ? t("未来14天内到期") : t("后续到期"),
        urgent: overdue || urgent,
        time,
      };
    })
    .filter((item) => item.time >= recentPast && item.time <= nextFourteenDays)
    .sort((a, b) => a.time - b.time);
}

function templateDocumentType(templateType, fallback) {
  if (templateType === "lab") return "lab_report";
  if (templateType === "antibiotic") return "order_sheet";
  if (templateType === "treatment") return "order_sheet";
  if (templateType === "timeline") return "manual_note";
  return fallback;
}

function buildTemplatePayload(type, fields) {
  if (type === "timeline") {
    return {
      timeline_events: [
        {
          event_type: fields.timelineType || "other",
          event_date: fields.timelineDate || todayIsoDate(),
          title: fields.timelineTitle || "时间轴节点",
          details: fields.timelineDetails || null,
        },
      ],
      warnings: [],
    };
  }

  if (type === "fever") {
    return {
      fever_events: [
        {
          occurred_at: fields.date || todayIsoDate(),
          temperature_c: numericOrNull(fields.temperature),
          context: fields.context || null,
        },
      ],
      timeline_events: fields.temperature
        ? [{ event_type: "fever", event_date: fields.date || todayIsoDate(), title: `${fields.temperature}℃ 发热`, details: fields.context || null }]
        : [],
      warnings: [],
    };
  }

  if (type === "antibiotic") {
    return {
      antibiotics: [
        {
          drug_name: fields.drug || "抗感染药物",
          dose: fields.dose || null,
          route: fields.route || null,
          frequency: fields.frequency || null,
          start_date: fields.startDate || todayIsoDate(),
          end_date: fields.actualEndDate || null,
          planned_end_date: fields.plannedEndDate || null,
          actual_end_date: fields.actualEndDate || null,
          stop_reason: fields.stopReason || null,
          indication: fields.indication || null,
        },
      ],
      warnings: [],
    };
  }

  if (type === "lab") {
    const measuredAt = fields.labDate || todayIsoDate();
    const labs = [
      labPayloadItem("WBC", fields.wbc, "×10^9/L", measuredAt),
      labPayloadItem("NEUT#", fields.neutAbs, "×10^9/L", measuredAt),
      labPayloadItem("HGB", fields.hgb, "g/L", measuredAt),
      labPayloadItem("PLT", fields.plt, "×10^9/L", measuredAt),
      labPayloadItem("CRP", fields.crp, "mg/L", measuredAt),
      labPayloadItem("PCT", fields.pct, "ng/mL", measuredAt),
      labPayloadItem("ALT", fields.alt, "U/L", measuredAt),
      labPayloadItem("AST", fields.ast, "U/L", measuredAt),
      labPayloadItem("TBIL", fields.tbil, "umol/L", measuredAt),
      labPayloadItem("ALB", fields.alb, "g/L", measuredAt),
      labPayloadItem("CREA", fields.crea, "umol/L", measuredAt),
      labPayloadItem("BUN", fields.bun, "mmol/L", measuredAt),
      labPayloadItem("UA", fields.ua, "umol/L", measuredAt),
      labPayloadItem("Na", fields.na, "mmol/L", measuredAt),
      labPayloadItem("K", fields.k, "mmol/L", measuredAt),
      labPayloadItem("Cl", fields.cl, "mmol/L", measuredAt),
      labPayloadItem("Ca", fields.ca, "mmol/L", measuredAt),
      fields.customName && fields.customValue ? labPayloadItem(fields.customName, fields.customValue, fields.customUnit || null, measuredAt) : null,
    ].filter(Boolean);
    return {
      labs,
      timeline_events: [{ event_type: "lab_report", event_date: measuredAt, title: "检验结果", details: { items: labs.length } }],
      warnings: [],
    };
  }

  if (type === "microbiology") {
    return {
      microbiology_results: [
        {
          specimen: fields.specimen || null,
          organism: fields.organism || null,
          susceptibility: fields.susceptibility || null,
          collected_at: fields.date || todayIsoDate(),
        },
      ],
      warnings: [],
    };
  }

  if (type === "treatment") {
    const category = fields.category || "chemotherapy_regimen";
    const base = {
      start_date: fields.startDate || todayIsoDate(),
      planned_end_date: fields.plannedEndDate || null,
      actual_end_date: fields.actualEndDate || null,
      end_date: fields.actualEndDate || null,
      stop_reason: fields.stopReason || null,
      category,
      note: fields.note || null,
    };
    if (category === "chemotherapy_regimen") {
      const regimenName = normalizeRegimenName(fields.regimenName);
      return {
        treatments: [
          {
            ...base,
            drug_name: regimenName ? `${regimenName}方案` : "化疗方案",
            regimen_name: regimenName || null,
            components: parseTreatmentComponents(fields.components),
            dose: null,
            route: null,
            frequency: null,
            support_type: null,
          },
        ],
        warnings: [],
      };
    }
    return {
      treatments: [
        {
          ...base,
          drug_name: fields.drug || "治疗项目",
          regimen_name: null,
          components: null,
          dose: fields.dose || null,
          route: fields.route || null,
          frequency: fields.frequency || null,
          support_type: category === "supportive" ? fields.supportType || null : null,
        },
      ],
      warnings: [],
    };
  }

  return {};
}

function hasStructuredPayload(payload) {
  return ["labs", "timeline_events", "treatments", "fever_events", "antibiotics", "microbiology_results"].some((key) => (payload[key] || []).length > 0);
}

function numericOrNull(value) {
  if (value === "" || value === null || value === undefined) return null;
  const numeric = Number(String(value).replace(/[<>]/g, "").trim());
  return Number.isFinite(numeric) ? numeric : null;
}

function labPayloadItem(itemName, rawValue, unit, measuredAt) {
  if (rawValue === "" || rawValue === null || rawValue === undefined) return null;
  return {
    item_name: itemName,
    value: numericOrNull(rawValue),
    unit,
    reference_range: null,
    abnormal_flag: String(rawValue).trim().startsWith("<") || String(rawValue).trim().startsWith(">") ? "flagged" : null,
    measured_at: measuredAt,
  };
}

function normalizeRegimenName(value) {
  return String(value || "").replace(/方案$/g, "").trim();
}

function parseTreatmentComponents(value) {
  const lines = String(value || "")
    .split(/[\n；;]+/)
    .map((line) => line.trim())
    .filter(Boolean);
  return lines.map((line) => {
    const dose = line.match(/\b\d+(?:\.\d+)?\s*(?:mg|g|ug|μg|U|IU|ml|mL|片|粒|治疗量)\b/i)?.[0] || null;
    const day = line.match(/\b(d\d+(?:[-,，]\d+)*)\b/i)?.[1] || null;
    const drugName = line.replace(dose || "", "").replace(day || "", "").replace(/^[\s，,;；]+|[\s，,;；]+$/g, "");
    return { drug_name: drugName || line, dose, day };
  });
}

function buildTemplateText(type, fields) {
  if (type === "timeline") {
    return compactSentence([
      `${fields.timelineDate || "未记录日期"} 时间轴节点`,
      fields.timelineType && `类型：${fields.timelineType}`,
      fields.timelineTitle && `标题：${fields.timelineTitle}`,
      fields.timelineDetails && `内容：${fields.timelineDetails}`,
    ]);
  }

  if (type === "fever") {
    return compactSentence([
      `${fields.date || "未记录日期"} 发热事件`,
      fields.temperature && `体温 ${fields.temperature} ℃`,
      fields.context && `情况：${fields.context}`,
    ]);
  }

  if (type === "antibiotic") {
    return compactSentence([
      `${fields.startDate || "未记录开始日期"} 使用抗感染药物`,
      fields.drug && `药物：${fields.drug}`,
      fields.dose && `剂量：${fields.dose}`,
      fields.route && `途径：${fields.route}`,
      fields.frequency && `频次：${fields.frequency}`,
      fields.plannedEndDate && `预计结束日期：${fields.plannedEndDate}`,
      fields.actualEndDate && `实际停用日期：${fields.actualEndDate}`,
      fields.stopReason && `停用原因：${fields.stopReason}`,
      fields.indication && `适应证：${fields.indication}`,
    ]);
  }

  if (type === "lab") {
    return compactSentence([
      `${fields.labDate || "未记录日期"} 检验结果`,
      fields.wbc && `WBC ${fields.wbc} ×10^9/L`,
      fields.neutAbs && `NEUT# ${fields.neutAbs} ×10^9/L`,
      fields.hgb && `HGB ${fields.hgb} g/L`,
      fields.plt && `PLT ${fields.plt} ×10^9/L`,
      fields.crp && `CRP ${fields.crp} mg/L`,
      fields.pct && `PCT ${fields.pct} ng/mL`,
      fields.alt && `ALT ${fields.alt} U/L`,
      fields.ast && `AST ${fields.ast} U/L`,
      fields.tbil && `TBIL ${fields.tbil} umol/L`,
      fields.alb && `ALB ${fields.alb} g/L`,
      fields.crea && `CREA ${fields.crea} umol/L`,
      fields.bun && `BUN ${fields.bun} mmol/L`,
      fields.ua && `UA ${fields.ua} umol/L`,
      fields.na && `Na ${fields.na} mmol/L`,
      fields.k && `K ${fields.k} mmol/L`,
      fields.cl && `Cl ${fields.cl} mmol/L`,
      fields.ca && `Ca ${fields.ca} mmol/L`,
      fields.customName &&
        fields.customValue &&
        `CUSTOM_LAB: name=${fields.customName}; value=${fields.customValue}; unit=${fields.customUnit || ""}`,
    ]);
  }

  if (type === "microbiology") {
    return compactSentence([
      `${fields.date || "未记录日期"} 微生物结果`,
      fields.specimen && `标本：${fields.specimen}`,
      fields.organism && `病原体：${fields.organism}`,
      fields.susceptibility && `药敏/结果：${fields.susceptibility}`,
    ]);
  }

  if (type === "treatment") {
    const category = fields.category || "chemotherapy_regimen";
    return compactSentence([
      `${fields.startDate || "未记录开始日期"} 治疗记录`,
      `类别：${category}`,
      category === "chemotherapy_regimen" && fields.regimenName && `化疗方案：${fields.regimenName}方案`,
      category === "supportive" && fields.supportType && `支持治疗类型：${fields.supportType}`,
      category !== "chemotherapy_regimen" && fields.drug && `药物/项目：${fields.drug}`,
      category !== "chemotherapy_regimen" && fields.dose && `剂量：${fields.dose}`,
      category !== "chemotherapy_regimen" && fields.frequency && `频次：${fields.frequency}`,
      category === "chemotherapy_regimen" && fields.plannedEndDate && `预计结束日期：${fields.plannedEndDate}`,
      fields.actualEndDate && `${category === "chemotherapy_regimen" ? "实际停用日期" : "结束日期"}：${fields.actualEndDate}`,
      category === "chemotherapy_regimen" && fields.components && `组成药物：${fields.components}`,
      category === "chemotherapy_regimen" && fields.stopReason && `停用原因：${fields.stopReason}`,
      fields.note && `备注：${fields.note}`,
    ]);
  }

  return "";
}

function compactSentence(parts) {
  return parts.filter(Boolean).join("；") + (parts.filter(Boolean).length ? "。" : "");
}

function sortByDate(items, key) {
  return [...items].sort((a, b) => String(b[key] || "").localeCompare(String(a[key] || "")));
}

createRoot(document.getElementById("root")).render(<App />);
