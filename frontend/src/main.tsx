import {ScrubNumber,ZoomControl} from "./ScrubNumber";
import {Splitter} from "./Splitter";
import {TimingPanel} from "./TimingPanel";
import {sample,simulateTiming} from "./timing";
import "@fontsource-variable/inter";
import "@fontsource/jetbrains-mono/500.css";
import React, { useState, useEffect, useRef, useMemo } from "react";
import { createRoot } from "react-dom/client";
import {
  Activity,
  ArrowDownToLine,
  ArrowLeft,
  ArrowRight,
  ArrowUpRight,
  BookOpen,
  Braces,
  Cable,
  ChartNoAxesCombined,
  Check,
  CheckCircle2,
  ChevronDown,
  ChevronLeft,
  ChevronRight,
  ChevronsRight,
  CircleHelp,
  Clipboard,
  Clock,
  Code2,
  Command,
  Database,
  FileCode2,
  FileInput,
  FilePlus2,
  FolderOpen,
  GitBranch,
  Grip,
  Home,
  Layers,
  LayoutDashboard,
  ListTree,
  Maximize,
  Minus,
  Moon,
  Network,
  PanelLeft,
  Pause,
  Play,
  Plus,
  Redo2,
  RefreshCw,
  Save,
  Search,
  Settings2,
  ShieldCheck,
  SlidersHorizontal,
  SquareFunction,
  Sun,
  Table2,
  Undo2,
  Upload,
  Workflow,
  X,
  Zap,
} from "lucide-react";
import "./styles.css";
import katex from "katex";
import "katex/dist/katex.min.css";
import { zipSync, strToU8 } from "fflate";

type Value = 0 | 1 | "X";
type Spec = {
  variables: string[];
  outputs: { name: string; values: Value[] }[];
};
type Output = {
  name: string;
  expression: string;
  patterns: string[];
  primes: string[];
  essential: string[];
  rounds: any[];
  chart: any;
  chart_certified: boolean;
  cover_trace: any[];
};
type Result = {
  spec: Spec;
  minimization: {
    form: string;
    status: string;
    outputs: Output[];
    shared: any[];
    literal_count: number;
    term_count: number;
    timing_ms: number;
    method: string;
    [k: string]: any;
  };
  kmap: any;
  hazard?: any;
  circuit: any;
  verification: any;
  verilog: any;
  metrics: any;
  elapsed_ms: number;
};
type Settings = {
  form: "SOP" | "POS";
  method: "petrick" | "bnb" | "auto";
  objective: string;
  library: "standard" | "nand" | "nor";
  fan_in: number;
  costs: Record<string, number>;
  delays: Record<string, number>;
};
const defaults: Settings = {
  form: "SOP",
  method: "petrick",
  objective: "literals",
  library: "standard",
  fan_in: 4,
  costs: { AND: 1, OR: 1, NOT: 1, NAND: 1, NOR: 1 },
  delays: { AND: 1, OR: 1, NOT: 1, NAND: 1, NOR: 1 },
};
const EXAMPLES = [
  {
    name: "Karnaugh 4 biến",
    detail: "Nhóm ô và tối giản biểu thức",
    expression: "F(A,B,C,D) = Σm(0,1,2,5,6,7,8,9,10,14)",
    tag: "4 biến",
  },
  {
    name: "Cổng XOR",
    detail: "Hàm loại trừ hai đầu vào",
    expression: "F = A XOR B",
    tag: "2 biến",
  },
  {
    name: "Half Adder",
    detail: "Bộ cộng nửa · hai đầu ra",
    expression: "S = A XOR B\nC = AB",
    tag: "2 đầu ra",
  },
  {
    name: "Full Adder",
    detail: "Bộ cộng toàn phần",
    expression: "S = A XOR B XOR C\nCout = AB + AC + BC",
    tag: "2 đầu ra",
  },
  {
    name: "Half Subtractor",
    detail: "Bộ trừ nửa",
    expression: "D = A XOR B\nBorrow = A'B",
    tag: "2 đầu ra",
  },
  {
    name: "Full Subtractor",
    detail: "Bộ trừ toàn phần",
    expression: "D = A XOR B XOR C\nBorrow = A'B + A'C + BC",
    tag: "2 đầu ra",
  },
  {
    name: "Majority",
    detail: "Ba biến, đa số phiếu",
    expression: "F = AB + BC + AC",
    tag: "3 biến",
  },
  {
    name: "Multiplexer 2:1",
    detail: "Mạch chọn dữ liệu",
    expression: "F = S'A + SB",
    tag: "3 biến",
  },
  {
    name: "Multiplexer 4:1",
    detail: "Bốn kênh dữ liệu",
    expression: "F = S'T'A + S'TB + ST'C + STD",
    tag: "6 biến",
  },
  {
    name: "Don't Care",
    detail: "Tối giản với trạng thái X",
    expression: "F(A,B,C,D) = Σm(1,3,7,11) + d(0,2,5)",
    tag: "4 biến",
  },
  {
    name: "Shared implicants",
    detail: "Dùng chung tích",
    expression: "Y = AB + CD\nG = AB + EF",
    tag: "2 đầu ra",
  },
  {
    name: "Petrick",
    detail: "Nhiều nghiệm tối ưu",
    expression: "F(A,B,C) = Σm(1,2,3,4,5,6)",
    tag: "3 biến",
  },
  {
    name: "Karnaugh 5 biến",
    detail: "Hai lớp Gray",
    expression: "Y = AB + CDE",
    tag: "5 biến",
  },
  {
    name: "Karnaugh 6 biến",
    detail: "Bốn lớp Gray",
    expression: "Y = ABC + DEF",
    tag: "6 biến",
  },
  {
    name: "Xnor",
    detail: "Kiểm tra bằng nhau",
    expression: "F = A XNOR B",
    tag: "2 biến",
  },
  {
    name: "Hazard",
    detail: "AB + A′C · B=C=1, chuyển A từ 1 về 0",
    expression: "F = AB + A'C",
    tag: "3 biến",
  },
];
const initialExpression = EXAMPLES[0].expression;
const tabs = [
  ["overview", "Tổng quan", "Overview", LayoutDashboard],
  ["input", "Nhập hàm Bool", "Boolean input", SquareFunction],
  ["truth", "Bảng chân lý", "Truth table", Table2],
  ["kmap", "Bìa Karnaugh", "Karnaugh map", Grip],
  ["qmc", "Quine–McCluskey", "Quine–McCluskey", Layers],
  ["min", "Tối giản logic", "Minimization", ListTree],
  ["circuit", "Mạch logic", "Logic circuit", Workflow],
  ["verilog", "Mã Verilog", "Verilog", Code2],
  ["verify", "Kiểm chứng", "Verification", ShieldCheck],
  ["benchmark", "Thực nghiệm", "Benchmark", ChartNoAxesCombined],
  ["lab", "Phòng thuật toán", "Algorithm lab", BookOpen],
] as const;
const groups = [
  ["THIẾT KẾ", [0, 1, 2]],
  ["TỔNG HỢP", [3, 4, 5, 6]],
  ["KIỂM THỬ & HỌC TẬP", [7, 8, 9, 10]],
] as const;
const storageKey = "logicsynth.project.v1";
const readSaved = () => {
  try {
    return JSON.parse(localStorage.getItem(storageKey) || "{}");
  } catch {
    return {};
  }
};
const saved = readSaved() ?? {};
type ListFields = { inputVars: string; inputList: string; dc: string };
function readListFields(data: Partial<ListFields> & { source?: string; specEdit?: Spec }): ListFields {
  const { inputVars, inputList, dc, source, specEdit } = data;
  if (typeof inputVars === "string" && typeof inputList === "string" && typeof dc === "string")
    return { inputVars, inputList, dc };
  // Older v1.1 saves contain only the last normalized truth table.
  if ((source === "minterms" || source === "maxterms") &&
      specEdit?.outputs?.length === 1 && Array.isArray(specEdit.variables)) {
    const indices = (value: Value) => specEdit.outputs[0].values
      .flatMap((bit, i) => bit === value ? [i] : []).join(",");
    return { inputVars: specEdit.variables.join(","),
      inputList: indices(source === "minterms" ? 1 : 0), dc: indices("X") };
  }
  return { inputVars: "A,B,C,D", inputList: "0,1,2,5,6,7,8,9,10,14", dc: "" };
}
const initialLists = readListFields(saved);
function listPayload(source: string, fields: ListFields) {
  const split = (text: string) => text.split(/[\s,]+/).filter(Boolean);
  const variables = split(fields.inputVars);
  return { variables, outputs: [{
    name: variables.includes("F") ? "Y" : "F",
    [source]: split(fields.inputList).map(Number),
    dont_care: split(fields.dc).map(Number),
  }] };
}
const colors = [
  "#6366f1",
  "#0ea5e9",
  "#10b981",
  "#f59e0b",
  "#ec4899",
  "#8b5cf6",
  "#ef4444",
  "#64748b",
];
const formatNum = (v: any) =>
  typeof v === "number"
    ? new Intl.NumberFormat("vi-VN", { maximumFractionDigits: 3 }).format(v)
    : String(v ?? "—");
function download(
  name: string,
  content: string | Uint8Array<ArrayBuffer>,
  mime = "text/plain",
) {
  const a = document.createElement("a");
  a.href = URL.createObjectURL(new Blob([content], { type: mime }));
  a.download = name;
  a.click();
  setTimeout(() => URL.revokeObjectURL(a.href), 1000);
}
function pretty(v: any) {
  return JSON.stringify(v, null, 2);
}
function IconButton({
  title,
  children,
  onClick,
  disabled = false,
}: {
  title: string;
  children: React.ReactNode;
  onClick: () => void;
  disabled?: boolean;
}) {
  return (
    <button
      className="icon-btn"
      title={title}
      aria-label={title}
      onClick={onClick}
      disabled={disabled}
    >
      {children}
    </button>
  );
}
function Empty({ onRun }: { onRun: () => void }) {
  return (
    <div className="empty">
      <div className="empty-icon">
        <SquareFunction size={29} />
      </div>
      <h3>Chưa có kết quả tổng hợp</h3>
      <p>Nhập một hàm Boolean hợp lệ và bắt đầu phân tích.</p>
      <button className="primary" onClick={onRun}>
        <Play size={15} /> Phân tích hàm
      </button>
    </div>
  );
}
function Formula({ text }: { text?: string }) {
  const expr = text || "—";
  const math = expr
    .replace(
      /([A-Za-z][A-Za-z0-9_]*)'/g,
      (_, v) => "\\overline{" + v.replaceAll("_", "\\_") + "}",
    )
    .replaceAll("·", "\\cdot ")
    .replaceAll("⊕", "\\oplus ");
  return (
    <span
      className="formula"
      aria-label={expr}
      dangerouslySetInnerHTML={{
        __html: katex.renderToString(math, {
          throwOnError: false,
          output: "htmlAndMathml",
          strict: false,
          trust: false,
        }),
      }}
    />
  );
}
function Status({ result }: { result: Result | null }) {
  const ok =
    result?.minimization?.status === "proven_optimal" ||
    result?.minimization?.status === "optimal" ||
    result?.minimization?.status === "Proven optimal";
  return (
    <span className={"status-chip " + (ok ? "success" : "neutral")}>
      <span className="status-dot" />
      {result
        ? ok
          ? "Tối ưu chính xác"
          : String(result.minimization.status).replaceAll("_", " ")
        : "Chưa tổng hợp"}
    </span>
  );
}
function App() {
  const [screen, setScreen] = useState<"workspace" | "home">("workspace"),
    [tab, setTab] = useState("overview"),
    [expr, setExpr] = useState<string>(saved.expr || initialExpression),
    [specEdit, setSpecEdit] = useState<Spec | null>(saved.specEdit || null),
    [source, setSource] = useState<string>(saved.source || "expression"),
    [cfg, setCfg] = useState<Settings>({ ...defaults, ...saved.cfg }),
    [project, setProject] = useState(saved.project || "Mạch chưa đặt tên"),
    [theme, setTheme] = useState<"light" | "dark">(saved.theme || "light"),
    [lang, setLang] = useState(saved.lang || "vi"),
    [mode, setMode] = useState<"expert" | "guided" | "present">("expert"),
    [result, setResult] = useState<Result | null>(null),
    [busy, setBusy] = useState(false),
    [error, setError] = useState(""),
    [toast, setToast] = useState(""),
    [sidebar, setSidebar] = useState(false),
    [showSettings, setShowSettings] = useState(false),
    [outIndex, setOutIndex] = useState(0),
    [suggestions, setSuggestions] = useState<string[]>([]),
    [history, setHistory] = useState<string[]>([]),
    [redo, setRedo] = useState<string[]>([]),
    [examples, setExamples] = useState(false),
    [inputVars, setInputVars] = useState(initialLists.inputVars),
    [inputList, setInputList] = useState(initialLists.inputList),
    [dc, setDc] = useState(initialLists.dc),
    [page, setPage] = useState(0),
    [dirty, setDirty] = useState(false),
    [online, setOnline] = useState(true),
    [benchmark, setBenchmark] = useState<any>(null);
  const inputRef = useRef<HTMLInputElement>(null),
    textRef = useRef<HTMLTextAreaElement>(null),
    abortRef = useRef<AbortController | null>(null);
  const notify = (s: string) => {
    setToast(s);
    window.setTimeout(() => setToast(""), 3000);
  };
  const t = (a: string, b: string) => (lang === "en" ? b : a);
  useEffect(() => {
    document.querySelector(".main")?.scrollTo(0, 0);
  }, [tab, screen, mode]);
  useEffect(() => {
    if (mode !== "present") return;
    const onExit = () => {
      if (!document.fullscreenElement) setMode("expert");
    };
    document.addEventListener("fullscreenchange", onExit);
    document.documentElement.requestFullscreen?.().catch(() => {});
    return () => {
      document.removeEventListener("fullscreenchange", onExit);
      if (document.fullscreenElement) document.exitFullscreen().catch(() => {});
    };
  }, [mode]);
  const select = (id: string) => {
    setTab(id);
    setScreen("workspace");
    setSidebar(false);
    setPage(0);
  };
  const updateExpr = (x: string) => {
    setHistory((h) => [...h, expr].slice(-100));
    setRedo([]);
    setExpr(x);
    setDirty(true);
    setSource("expression");
  };
  const updateEditor = (x: string, pos: number) => {
    updateExpr(x);
    const partial = x
      .slice(0, pos)
      .match(/(?:^|[\s(])([A-Za-z]{2,})$/)?.[1]
      ?.toUpperCase();
    setSuggestions(
      partial
        ? ["AND", "OR", "NOT", "XOR", "NAND", "NOR", "XNOR"].filter(
            (o) => o.startsWith(partial) && o !== partial,
          )
        : [],
    );
  };
  const applySuggestion = (operator: string) => {
    const cursor = textRef.current?.selectionStart ?? expr.length;
    const head = expr.slice(0, cursor).replace(/[A-Za-z]+$/, operator + " ");
    updateExpr(head + expr.slice(cursor));
    setSuggestions([]);
    requestAnimationFrame(() => {
      textRef.current?.focus();
      textRef.current?.setSelectionRange(head.length, head.length);
    });
  };
  const undo = () => {
    if (!history.length) return;
    setRedo((r) => [expr, ...r]);
    setExpr(history.at(-1)!);
    setHistory((h) => h.slice(0, -1));
    setDirty(true);
  };
  const redoFn = () => {
    if (!redo.length) return;
    setHistory((h) => [...h, expr]);
    setExpr(redo[0]);
    setRedo((r) => r.slice(1));
    setDirty(true);
  };
  function projectData() {
    return { expr, specEdit, source, cfg, project, theme, lang, inputVars, inputList, dc };
  }
  function payload() {
    if (source === "table" && specEdit) return specEdit;
    if (source === "minterms" || source === "maxterms")
      return listPayload(source, { inputVars, inputList, dc });
    return { expression: expr };
  }
  async function run(override?: any, config = cfg) {
    abortRef.current?.abort();
    const controller = new AbortController();
    abortRef.current = controller;
    setBusy(true);
    setError("");
    try {
      const resp = await fetch("/api/analyze", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ ...(override || payload()), ...config }),
        signal: controller.signal,
      });
      const json = await resp.json();
      if (!resp.ok)
        throw Error(
          typeof json.detail === "string"
            ? json.detail
            : JSON.stringify(json.detail || json),
        );
      setResult(json);
      setSpecEdit(json.spec);
      setOutIndex(0);
      setPage(0);
      setDirty(false);
      setOnline(true);
      if (override || dirty || result)
        notify(t("Đã tổng hợp và kiểm chứng", "Analysis completed"));
    } catch (e) {
      if ((e as Error).name !== "AbortError") {
        setError((e as Error).message || "Lỗi không xác định");
        setOnline(false);
      }
    } finally {
      if (abortRef.current === controller) setBusy(false);
    }
  }
  useEffect(() => {
    run();
  }, []);
  useEffect(() => {
    try {
      localStorage.setItem(
        storageKey,
        JSON.stringify(projectData()),
      );
    } catch {}
    document.documentElement.dataset.theme = theme;
  }, [expr, specEdit, source, cfg, project, theme, lang, inputVars, inputList, dc]);
  useEffect(() => {
    const fn = (e: KeyboardEvent) => {
      if ((e.ctrlKey || e.metaKey) && e.key === "s") {
        e.preventDefault();
        save("Đã lưu dự án");
      }
      if ((e.ctrlKey || e.metaKey) && e.key === "Enter") {
        e.preventDefault();
        run();
      }
      if (
        mode === "present" &&
        !(
          e.target instanceof HTMLInputElement ||
          e.target instanceof HTMLTextAreaElement ||
          e.target instanceof HTMLSelectElement
        ) &&
        ["ArrowRight", "ArrowLeft"].includes(e.key)
      ) {
        const i = tabs.findIndex((x) => x[0] === tab);
        select(
          tabs[
            Math.max(
              0,
              Math.min(tabs.length - 1, i + (e.key === "ArrowRight" ? 1 : -1)),
            )
          ][0],
        );
      }
      if (e.key === "Escape") setMode("expert");
    };
    window.addEventListener("keydown", fn);
    return () => window.removeEventListener("keydown", fn);
  }, [expr, cfg, mode, tab, source, specEdit, inputVars, inputList, dc, project, theme, lang]);
  const current = result?.minimization.outputs[outIndex],
    spec = specEdit || result?.spec;
  function editCell(o: number, i: number) {
    if (!spec) return;
    const next = {
      ...spec,
      outputs: spec.outputs.map((v, j) =>
        j === o
          ? {
              ...v,
              values: v.values.map((value, k) =>
                k === i ? (value === 0 ? 1 : value === 1 ? "X" : 0) : value,
              ),
            }
          : v,
      ),
    };
    setSpecEdit(next);
    setSource("table");
    setDirty(true);
  }
  function useExample(e: (typeof EXAMPLES)[number]) {
    setExpr(e.expression);
    setProject(e.name);
    setSource("expression");
    setExamples(false);
    setScreen("workspace");
    setTab("overview");
    run({ expression: e.expression });
  }
  function save(message = "Đã lưu dự án trên thiết bị") {
    try {
      localStorage.setItem(
        storageKey,
        JSON.stringify(projectData()),
      );
      notify(message);
    } catch {
      notify("Không thể lưu cục bộ. Hãy xuất JSON.");
    }
  }
  function importFile(f?: File) {
    if (!f) return;
    f.text().then(async (str) => {
      try {
        if (f.name.toLowerCase().endsWith(".pla")) {
          const response = await fetch("/api/pla", {method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify({text:str})});
          const data = await response.json();
          if(!response.ok) throw Error(data.detail);
          setSpecEdit(data);
          setSource("table");
          run(data);
        } else if (f.name.toLowerCase().endsWith(".csv")) {
          const rows = str
            .trim()
            .split(/\r?\n/)
            .map((l) => l.split(",").map((s) => s.trim()));
          const hdr = rows.shift()!;
          const n = Math.log2(rows.length);
          if (
            !Number.isInteger(n) ||
            n < 1 ||
            n > 16 ||
            hdr.length <= n ||
            new Set(hdr).size !== hdr.length
          )
            throw Error(
              "CSV cần đủ 2^n hàng, các cột biến trước đầu ra và tiêu đề duy nhất.",
            );
          const seen = new Set<number>();
          for (const r of rows) {
            if (
              r.length !== hdr.length ||
              r.slice(0, n).some((v) => !["0", "1"].includes(v)) ||
              r.slice(n).some((v) => !["0", "1", "X", "x"].includes(v))
            )
              throw Error("Giá trị CSV không hợp lệ.");
            const i = parseInt(r.slice(0, n).join(""), 2);
            if (seen.has(i)) throw Error("CSV bị lặp tổ hợp đầu vào.");
            seen.add(i);
          }
          const variables = hdr.slice(0, n),
            outputs = hdr.slice(n).map((name, j) => {
              const values = Array<Value>(2 ** n).fill("X");
              rows.forEach((r) => {
                const i = parseInt(r.slice(0, n).join(""), 2);
                values[i] =
                  r[n + j].toUpperCase() === "X"
                    ? "X"
                    : (Number(r[n + j]) as 0 | 1);
              });
              return { name, values };
            });
          setSpecEdit({ variables, outputs });
          setSource("table");
          run({ variables, outputs });
        } else {
          const data = JSON.parse(str);
          if (data.source === "minterms" || data.source === "maxterms") {
            const fields = readListFields(data);
            setInputVars(fields.inputVars);
            setInputList(fields.inputList);
            setDc(fields.dc);
            setSource(data.source);
            run(listPayload(data.source, fields));
          } else if (data.expr || data.expression) {
            const x = data.expr || data.expression;
            setExpr(x);
            setSource("expression");
            run({ expression: x });
          } else {
            const value = data.spec || data.specEdit || data;
            setSpecEdit(value);
            setSource("table");
            run(value);
          }
        }
        setProject(f.name.replace(/\.[^.]+$/, ""));
        setTab("overview");
        setScreen("workspace");
        notify("Đã nhập tệp");
      } catch (e) {
        setError("Tệp không đúng định dạng: " + (e as Error).message);
      }
    });
  }
  function exportProject() {
    download(
      "logicsynth-project.json",
      pretty({ project, expr, specEdit, source, cfg, inputVars, inputList, dc, result }),
      "application/json",
    );
    notify("Đã xuất dự án");
  }
  function changeSetting<K extends keyof Settings>(key: K, val: Settings[K]) {
    setCfg((c) => ({ ...c, [key]: val }));
    setDirty(true);
  }
  const activeTab = tabs.find((x) => x[0] === tab)!;
  const guided = ["input", "truth", "min", "circuit", "verify", "verilog"];
  const guideIndex = guided.indexOf(tab);
  const outPicker =
    result && result.spec.outputs.length > 1 ? (
      <select
        aria-label="Đầu ra"
        value={outIndex}
        onChange={(e) => setOutIndex(Number(e.target.value))}
      >
        {result.spec.outputs.map((o, i) => (
          <option key={o.name} value={i}>
            {o.name}
          </option>
        ))}
      </select>
    ) : null;
  const renderTruth = (compact = false) =>
    spec ? (
      <TruthTable
        spec={spec}
        page={page}
        setPage={setPage}
        editCell={editCell}
        compact={compact}
      />
    ) : (
      <Empty onRun={run} />
    );
  const renderFormula = () =>
    result ? (
      <div className="result-formulas">
        {result.minimization.outputs.map((o) => (
          <div className="formula-row" key={o.name}>
            <span>{o.name}</span>
            <Formula text={o.expression} />
            <IconButton
              title="Sao chép"
              onClick={() => {
                navigator.clipboard?.writeText(o.expression);
                notify("Đã sao chép");
              }}
            >
              <Clipboard size={14} />
            </IconButton>
          </div>
        ))}
      </div>
    ) : (
      <Empty onRun={run} />
    );
  const renderInput = () => (
    <section className="surface input-box">
      <div className="section-head">
        <div>
          <h2>{t("Đặc tả hàm Boolean", "Boolean specification")}</h2>
          <p>
            {t(
              "Chọn phương thức nhập dữ liệu đầu vào của bạn.",
              "Choose an input method.",
            )}
          </p>
        </div>
        <button className="text-button" onClick={() => setExamples(true)}>
          <FolderOpen size={15} /> {t("Thư viện mẫu", "Examples")}
        </button>
      </div>
      <div className="segmented source-switch">
        {[
          ["expression", "Biểu thức"],
          ["table", "Bảng chân lý"],
          ["minterms", "Minterm"],
          ["maxterms", "Maxterm"],
        ].map(([id, name]) => (
          <button
            key={id}
            className={source === id ? "selected" : ""}
            onClick={() => {
              setSource(id);
              setDirty(true);
              setPage(0);
            }}
          >
            {name}
          </button>
        ))}
      </div>
      {source === "expression" ? (
        <>
          <label className="field-label" htmlFor="expression">
            Biểu thức Boolean
          </label>
          <div className={"editor " + (error ? "editor-error" : "")}>
            <div className="line-nums">
              {expr.split("\n").map((_, i) => (
                <span key={i}>{i + 1}</span>
              ))}
            </div>
            <textarea
              id="expression"
              ref={textRef}
              spellCheck={false}
              value={expr}
              onChange={(e) =>
                updateEditor(e.target.value, e.target.selectionStart)
              }
              onKeyDown={(e) => {
                if (e.key === "Tab" && suggestions.length) {
                  e.preventDefault();
                  applySuggestion(suggestions[0]);
                }
                if (e.key === "Escape") setSuggestions([]);
              }}
              placeholder="F = A'B + BC + AC'"
            />
          </div>
          {suggestions.length > 0 && (
            <div className="suggestions">
              <span>Gợi ý</span>
              {suggestions.map((op) => (
                <button key={op} onClick={() => applySuggestion(op)}>
                  {op}
                </button>
              ))}
              <small>Tab để chèn</small>
            </div>
          )}
          <div className="symbol-row">
            {[
              "'",
              " + ",
              "·",
              " XOR ",
              " NAND ",
              " NOR ",
              " XNOR ",
              "(",
              ")",
              "Σm(",
              "ΠM(",
              " + d(",
            ].map((s) => (
              <button
                key={s}
                onClick={() => {
                  const at = textRef.current?.selectionStart ?? expr.length,
                    end = textRef.current?.selectionEnd ?? at;
                  updateExpr(expr.slice(0, at) + s + expr.slice(end));
                  requestAnimationFrame(() => {
                    textRef.current?.focus();
                    textRef.current?.setSelectionRange(
                      at + s.length,
                      at + s.length,
                    );
                  });
                }}
              >
                {s.trim()}
              </button>
            ))}
          </div>
          <p className="hint">
            AND: AB, A·B · OR: A+B · NOT: A′ · Mỗi đầu ra trên một dòng.
          </p>
        </>
      ) : source === "table" ? (
        <>
          {!spec ? (
            <button
              className="secondary"
              onClick={() => {
                setSpecEdit({
                  variables: ["A", "B"],
                  outputs: [{ name: "F", values: [0, 0, 0, 0] }],
                });
                setDirty(true);
              }}
            >
              <Plus size={15} /> Tạo bảng mới
            </button>
          ) : (
            renderTruth(true)
          )}
          <div className="inline-fields">
            <button
              className="secondary"
              onClick={() => {
                const n = Math.max(
                  1,
                  Math.min(16, Number(prompt("Số biến (1–16)", "3")) || 3),
                );
                setSpecEdit({
                  variables: Array.from({ length: n }, (_, i) =>
                    String.fromCharCode(65 + i),
                  ),
                  outputs: [
                    { name: n >= 6 ? "Y" : "F", values: Array(2 ** n).fill(0) },
                  ],
                });
                setDirty(true);
              }}
            >
              <Settings2 size={15} /> Tạo bảng n biến
            </button>
            <button
              className="secondary"
              disabled={!spec}
              onClick={() => {
                if (!spec) return;
                setSpecEdit({
                  ...spec,
                  outputs: [
                    ...spec.outputs,
                    {
                      name: "F" + (spec.outputs.length + 1),
                      values: Array(2 ** spec.variables.length).fill(0),
                    },
                  ],
                });
                setDirty(true);
              }}
            >
              <Plus size={15} /> Đầu ra
            </button>
          </div>
        </>
      ) : (
        <div className="list-inputs">
          <label>
            Biến đầu vào
            <input
              value={inputVars}
              onChange={(e) => {
                setInputVars(e.target.value);
                setDirty(true);
              }}
              placeholder="A,B,C,D"
            />
          </label>
          <label>
            {source === "minterms" ? "Danh sách minterm" : "Danh sách maxterm"}
            <input
              value={inputList}
              onChange={(e) => {
                setInputList(e.target.value);
                setDirty(true);
              }}
              placeholder="0,1,2,5"
            />
          </label>
          <label>
            Don't care
            <input
              value={dc}
              onChange={(e) => {
                setDc(e.target.value);
                setDirty(true);
              }}
              placeholder="Không bắt buộc"
            />
          </label>
        </div>
      )}
      {error && (
        <div className="error-box" role="alert">
          <strong>Lỗi phân tích</strong>
          <p>{error}</p>
        </div>
      )}
      <div className="input-footer">
        <span>
          <span
            className="status-dot"
            style={{ background: dirty ? "#d97706" : "#059669" }}
          />
          {dirty ? "Thay đổi chưa tổng hợp" : "Dữ liệu có thể chỉnh sửa"}
        </span>
        <button className="primary" onClick={() => run()} disabled={busy}>
          {busy ? <RefreshCw className="spin" size={15} /> : <Zap size={15} />}{" "}
          {busy ? "Đang xử lý…" : "Tổng hợp logic"} <kbd>Ctrl ↵</kbd>
        </button>
      </div>
    </section>
  );
  const isVerifyPass = (v: any) =>
    v?.passed === true ||
    v?.pass === true ||
    v?.equivalent === true ||
    v?.status === "PASS" ||
    v?.status === "pass";
  let content: React.ReactNode;
  if (tab === "overview")
    content = (
      <div className="bench">
        <div className="bench-input">{renderInput()}</div>
        {result && (
          <>
            {(dirty || error) && (
              <div className="stale">
                Công thức và sơ đồ bên dưới thuộc lần chạy trước.
              </div>
            )}
            <div className="equation">
              {renderFormula()}
              <button className="text-button" onClick={() => select("min")}>
                {result.minimization.form} · {result.minimization.literal_count}{" "}
                literal <ArrowUpRight size={15} />
              </button>
            </div>
            <div className="bench-tabs">
              {[
                ["circuit", "Mạch logic"],
                ["truth", "Bảng chân lý"],
                ["kmap", "Karnaugh"],
                ["qmc", "Quine–McCluskey"],
              ].map(([id, label]) => (
                <button key={id} onClick={() => select(id)}>
                  {label}
                  <ArrowUpRight size={14} />
                </button>
              ))}
            </div>
            <Circuit result={result} notify={notify} />
          </>
        )}
      </div>
    );
  else if (tab === "input") content = renderInput();
  else if (tab === "truth")
    content = (
      <section className="surface">
        <div className="section-head">
          <div>
            <h2>Bảng chân lý tương tác</h2>
            <p>Thứ tự biến từ bit cao đến bit thấp. Click đầu ra: 0 → 1 → X.</p>
          </div>
          <button
            className="secondary"
            onClick={() => {
              if (spec)
                download(
                  "truth-table.csv",
                  [
                    [
                      ...spec.variables,
                      ...spec.outputs.map((o) => o.name),
                    ].join(","),
                    ...Array.from(
                      { length: 2 ** spec.variables.length },
                      (_, i) =>
                        [
                          ...i.toString(2).padStart(spec.variables.length, "0"),
                          ...spec.outputs.map((o) => o.values[i]),
                        ].join(","),
                    ),
                  ].join("\n"),
                  "text/csv",
                );
            }}
          >
            <ArrowDownToLine size={15} /> CSV
          </button>
        </div>
        {renderTruth()}
        <div className="section-foot">
          <button className="primary" onClick={() => run()} disabled={busy}>
            <Zap size={15} /> Tổng hợp lại bảng
          </button>
        </div>
      </section>
    );
  else if (tab === "kmap")
    content = result ? (
      <KMap
        result={result}
        index={outIndex}
        editCell={editCell}
        dirtySpec={spec}
        picker={outPicker}
        onRun={() => run()}
      />
    ) : (
      <Empty onRun={run} />
    );
  else if (tab === "qmc")
    content =
      result && current ? (
        <QMC output={current} picker={outPicker} />
      ) : (
        <Empty onRun={run} />
      );
  else if (tab === "min")
    content =
      result && current ? (
        <Minimization result={result} output={current} picker={outPicker} />
      ) : (
        <Empty onRun={run} />
      );
  else if (tab === "circuit")
    content = result ? (
      <Circuit result={result} notify={notify} />
    ) : (
      <Empty onRun={run} />
    );
  else if (tab === "verilog")
    content = result ? (
      <Verilog result={result} notify={notify} />
    ) : (
      <Empty onRun={run} />
    );
  else if (tab === "verify")
    content = result ? (
      <Verification
        result={result}
        onRun={() => run()}
        passed={isVerifyPass(result.verification)}
      />
    ) : (
      <Empty onRun={run} />
    );
  else if (tab === "benchmark")
    content = <Benchmark value={benchmark} setValue={setBenchmark} />;
  else content = <AlgorithmLab />;
  return (
    <div
      className={
        "app " +
        (mode === "present" ? "presentation" : "") +
        (sidebar ? " menu-open" : "") +
        (showSettings ? " configure" : "")
      }
    >
      <header className="topbar">
        <div className="brand-wrap">
          <IconButton title="Menu" onClick={() => setSidebar(!sidebar)}>
            <PanelLeft size={19} />
          </IconButton>
          <button className="brand" onClick={() => setScreen("home")}>
            <div className="brand-icon">
              <svg viewBox="0 0 32 32" width="25" height="25" fill="none">
                <path
                  d="M5 7h11a8 8 0 1 1 0 16H5m0-12h6m-6 9h6m13-5h4"
                  stroke="white"
                  strokeWidth="2.3"
                  strokeLinecap="round"
                />
                <circle cx="5" cy="11" r="2" fill="#a5f3fc" />
                <circle cx="5" cy="20" r="2" fill="#a5f3fc" />
              </svg>
            </div>
            <span>
              Logic<span className="brand-accent">Synth</span>
              <small>STUDIO</small>
            </span>
          </button>
        </div>
        <div className="top-project">
          <ChevronRight size={15} />
          <FolderOpen size={16} />
          <input
            aria-label="Tên dự án"
            value={project}
            onChange={(e) => setProject(e.target.value)}
          />
          <span className="saved-label">
            <Check size={12} /> Đã lưu cục bộ
          </span>
        </div>
        <div className="toolbar">
          <IconButton
            title="Hoàn tác"
            onClick={undo}
            disabled={!history.length}
          >
            <Undo2 size={18} />
          </IconButton>
          <IconButton title="Làm lại" onClick={redoFn} disabled={!redo.length}>
            <Redo2 size={18} />
          </IconButton>
          <span className="toolbar-divider" />
          <IconButton title="Lưu dự án" onClick={() => save()}>
            <Save size={17} />
          </IconButton>
          <IconButton
            title="Nhập tệp"
            onClick={() => inputRef.current?.click()}
          >
            <Upload size={17} />
          </IconButton>
          <IconButton title="Xuất dự án" onClick={exportProject}>
            <ArrowDownToLine size={17} />
          </IconButton>
          <span className="toolbar-divider" />
          <IconButton
            title="Đổi giao diện"
            onClick={() => setTheme(theme === "dark" ? "light" : "dark")}
          >
            {theme === "dark" ? <Sun size={18} /> : <Moon size={18} />}
          </IconButton>
          <button
            className="lang-btn"
            onClick={() => setLang(lang === "vi" ? "en" : "vi")}
          >
            {lang === "vi" ? "VI" : "EN"}
          </button>
          <IconButton
            title="Cài đặt"
            onClick={() => setShowSettings(!showSettings)}
          >
            <Settings2 size={18} />
          </IconButton>
          <button
            className="primary top-run"
            onClick={() => run()}
            disabled={busy}
          >
            {busy ? (
              <RefreshCw size={15} className="spin" />
            ) : (
              <Play size={15} fill="currentColor" />
            )}
            {t("Chạy", "Run")}
          </button>
        </div>
        <input
          type="file"
          accept=".json,.csv,.pla"
          ref={inputRef}
          hidden
          onChange={(e) => {
            importFile(e.target.files?.[0]);
            e.target.value = "";
          }}
        />
      </header>
      <div className="body">
        <aside className={"sidebar " + (sidebar ? "open" : "")}>
          <div className="sidebar-top">
            <button
              className={"nav-home " + (screen === "home" ? "active" : "")}
              onClick={() => {
                setScreen("home");
                setSidebar(false);
              }}
            >
              <Home size={18} /> {t("Trang chủ", "Home")}
            </button>
            <button
              className="new-project"
              onClick={() => {
                setProject("Mạch chưa đặt tên");
                setExpr("F = A + B");
                setSource("expression");
                setScreen("workspace");
                setTab("input");
                setSpecEdit(null);
                setSidebar(false);
                setResult(null);
                setDirty(true);
              }}
            >
              <Plus size={16} /> {t("Dự án mới", "New project")}
            </button>
          </div>
          {groups.map(([name, indices]) => (
            <div className="nav-group" key={name}>
              <div className="nav-heading">{name}</div>
              {indices.map((i) => {
                const [id, vi, en, Icon] = tabs[i];
                return (
                  <button
                    className={
                      "nav-item " +
                      (screen === "workspace" && tab === id ? "active" : "")
                    }
                    key={id}
                    aria-current={
                      screen === "workspace" && tab === id ? "page" : undefined
                    }
                    onClick={() => select(id)}
                  >
                    <Icon size={18} />
                    <span>{t(vi, en)}</span>
                    {screen === "workspace" && tab === id && (
                      <span className="active-mark" />
                    )}
                  </button>
                );
              })}
            </div>
          ))}
          <div className="sidebar-bottom">
            <div className="univ-mark">
              <BookOpen size={17} />
            </div>
            <div>
              <b>Toán rời rạc</b>
              <small>VJU · Đề tài 35</small>
            </div>
          </div>
        </aside>
        {mode !== "present" && <Splitter side="left" />}
        <main className="main" data-view={screen === "home" ? "home" : tab}>
          {mode === "present" ? (
            <nav className="projector">
              <strong>LogicSynth</strong>
              <span>
                {tabs.findIndex((x) => x[0] === tab) + 1} / {tabs.length}
              </span>
              <progress
                value={tabs.findIndex((x) => x[0] === tab) + 1}
                max={tabs.length}
              />
              <IconButton
                title="Trang trước"
                disabled={tab === "overview"}
                onClick={() =>
                  select(tabs[tabs.findIndex((x) => x[0] === tab) - 1][0])
                }
              >
                <ChevronLeft />
              </IconButton>
              <IconButton
                title="Trang sau"
                disabled={tab === "lab"}
                onClick={() =>
                  select(tabs[tabs.findIndex((x) => x[0] === tab) + 1][0])
                }
              >
                <ChevronRight />
              </IconButton>
              <button onClick={() => setMode("expert")}>Thoát · Esc</button>
            </nav>
          ) : (
            <div className="main-header">
              <div className="breadcrumb">
                <span>{screen === "home" ? "LogicSynth" : "Workspace"}</span>
                <ChevronRight size={13} />
                <strong>
                  {screen === "home"
                    ? t("Trang chủ", "Home")
                    : t(activeTab[1], activeTab[2])}
                </strong>
              </div>
              {screen === "workspace" && (
                <div className="live-status" role="status">
                  {busy ? (
                    <button
                      onClick={() => {
                        abortRef.current?.abort();
                        setBusy(false);
                      }}
                    >
                      Đang chạy · Hủy
                    </button>
                  ) : error ? (
                    "Dữ liệu chưa hợp lệ"
                  ) : dirty ? (
                    "Đã sửa · Kết quả cũ"
                  ) : (
                    <Status result={result} />
                  )}
                </div>
              )}
              <div className="mode-select">
                <button
                  className={mode === "guided" ? "active" : ""}
                  onClick={() => {
                    setMode("guided");
                    select("input");
                  }}
                >
                  Hướng dẫn
                </button>
                <button
                  className={mode === "expert" ? "active" : ""}
                  onClick={() => setMode("expert")}
                >
                  Chuyên gia
                </button>
                <IconButton
                  title="Trình chiếu"
                  onClick={() => {
                    setScreen("workspace");
                    setMode("present");
                  }}
                >
                  <Maximize size={15} />
                </IconButton>
              </div>
            </div>
          )}
          {screen === "workspace" ? (
            <>
              <div className="workspace-title">
                <div className="workspace-title-icon">
                  {React.createElement(activeTab[3], { size: 24 })}
                </div>
                <div>
                  <h1>{t(activeTab[1], activeTab[2])}</h1>
                  <p>
                    {tab === "overview"
                      ? "Interactive Digital Logic Studio"
                      : "LogicSynth · " + activeTab[2]}
                  </p>
                </div>
                <span className="spacer" />
                {busy && (
                  <button
                    className="secondary"
                    onClick={() => {
                      abortRef.current?.abort();
                      setBusy(false);
                    }}
                  >
                    <X size={14} /> Hủy tác vụ
                  </button>
                )}
                <div role="status">
                  {busy ? (
                    "Đang phân tích…"
                  ) : dirty ? (
                    "Đã sửa · Hãy chạy lại"
                  ) : (
                    <Status result={result} />
                  )}
                </div>
              </div>
              {mode === "guided" && (
                <div className="guided-steps">
                  {guided.map((id, i) => (
                    <button
                      className={
                        tab === id ? "current" : guideIndex > i ? "done" : ""
                      }
                      key={id}
                      onClick={() => select(id)}
                    >
                      <span>
                        {guideIndex > i ? <Check size={13} /> : i + 1}
                      </span>
                      {tabs.find((x) => x[0] === id)?.[1]}
                    </button>
                  ))}
                </div>
              )}
              <div className="content" key={tab}>
                {content}
              </div>
              {mode === "guided" && (
                <div className="guided-footer">
                  <button
                    className="secondary"
                    disabled={guideIndex <= 0}
                    onClick={() => select(guided[guideIndex - 1])}
                  >
                    <ArrowLeft size={15} /> Trước
                  </button>
                  <button
                    className="primary"
                    disabled={guideIndex >= guided.length - 1 || guideIndex < 0}
                    onClick={() => select(guided[guideIndex + 1])}
                  >
                    Tiếp theo <ArrowRight size={15} />
                  </button>
                </div>
              )}
            </>
          ) : (
            <HomeScreen
              project={project}
              result={result}
              open={() => select("overview")}
              example={useExample}
            />
          )}
        </main>
        {screen === "workspace" && mode !== "present" && <Splitter side="right" />}
        {screen === "workspace" && mode !== "present" && (
          <aside
            className={"inspector " + (showSettings ? "settings-open" : "")}
          >
            <div className="inspector-heading">
              <h3>
                <SlidersHorizontal size={17} /> Cấu hình
              </h3>
              <button
                className="icon-btn small"
                onClick={() => setShowSettings(!showSettings)}
                title="Đóng"
              >
                <X size={16} />
              </button>
            </div>
            <div className="inspector-body">
              <div className="ins-section">
                <h4>THUẬT TOÁN</h4>
                <label>Dạng chuẩn</label>
                <div className="segmented">
                  <button
                    className={cfg.form === "SOP" ? "selected" : ""}
                    onClick={() => changeSetting("form", "SOP")}
                  >
                    SOP
                  </button>
                  <button
                    className={cfg.form === "POS" ? "selected" : ""}
                    onClick={() => changeSetting("form", "POS")}
                  >
                    POS
                  </button>
                </div>
                <p className="hint">
                  SOP · Tổng của các tích
                  <br />
                  POS · Tích của các tổng
                </p>
                <label>Phương pháp phủ</label>
                <select
                  aria-label="Phương pháp phủ"
                  value={cfg.method}
                  onChange={(e) =>
                    changeSetting(
                      "method",
                      e.target.value as Settings["method"],
                    )
                  }
                >
                  <option value="auto">Tự động · Petrick / B&amp;B</option>
                  <option value="petrick">Petrick's Method</option>
                  <option value="bnb">Branch and Bound</option>
                </select>
                <label>Hàm mục tiêu</label>
                <select
                  aria-label="Hàm mục tiêu"
                  value={cfg.objective}
                  onChange={(e) => changeSetting("objective", e.target.value)}
                >
                  <option value="literals">Literal → số term</option>
                  <option value="combined">Tổng literal + term</option>
                  <option value="terms">Số term → literal</option>
                </select>
              </div>
              <div className="ins-section">
                <h4>THƯ VIỆN CỔNG</h4>
                <label>Ánh xạ công nghệ</label>
                <div className="gate-options">
                  {[
                    ["standard", "AND / OR / NOT"],
                    ["nand", "NAND Only"],
                    ["nor", "NOR Only"],
                  ].map(([v, l]) => (
                    <button
                      key={v}
                      className={cfg.library === v ? "selected" : ""}
                      onClick={() =>
                        changeSetting("library", v as Settings["library"])
                      }
                    >
                      <span className="radio-dot" />
                      {l}
                    </button>
                  ))}
                </div>
                <label>
                  Fan-in tối đa <strong>{cfg.fan_in}</strong>
                </label>
                <input
                  aria-label="Fan-in tối đa"
                  type="range"
                  min={2}
                  max={8}
                  value={cfg.fan_in}
                  onChange={(e) =>
                    changeSetting("fan_in", Number(e.target.value))
                  }
                />
                <details>
                  <summary>Chi phí & độ trễ cổng</summary>
                  <div className="cost-grid">
                    <span>Cổng</span>
                    <span>Cost</span>
                    <span>Delay</span>
                    {Object.keys(cfg.costs).map((k) => (
                      <React.Fragment key={k}>
                        <span>{k}</span>
                        <ScrubNumber label={k+" cost"} value={cfg.costs[k]}
                          change={v=>changeSetting("costs",{...cfg.costs,[k]:v})}/>
                        <ScrubNumber label={k+" delay"} value={cfg.delays[k]}
                          change={v=>changeSetting("delays",{...cfg.delays,[k]:v})}/>
                      </React.Fragment>
                    ))}
                  </div>
                </details>
                <button
                  className="primary wide"
                  disabled={busy}
                  onClick={() => run()}
                >
                  <Zap size={15} /> Áp dụng cấu hình
                </button>
              </div>
              <div className="ins-section">
                <h4>KẾT QUẢ TỔNG HỢP</h4>
                {result ? (
                  <>
                    <div className="ins-data">
                      <span>Số đầu vào</span>
                      <b>{result.spec.variables.length}</b>
                    </div>
                    <div className="ins-data">
                      <span>Số đầu ra</span>
                      <b>{result.spec.outputs.length}</b>
                    </div>
                    <div className="ins-data">
                      <span>Literal</span>
                      <b>{result.minimization.literal_count}</b>
                    </div>
                    <div className="ins-data">
                      <span>Term</span>
                      <b>{result.minimization.term_count}</b>
                    </div>
                    <div className="ins-data">
                      <span>Thời gian</span>
                      <b>
                        {formatNum(
                          result.elapsed_ms ?? result.minimization.timing_ms,
                        )}{" "}
                        ms
                      </b>
                    </div>
                    <div className="ins-state">
                      <ShieldCheck size={17} />
                      <div>
                        <b>
                          {isVerifyPass(result.verification)
                            ? "Kiểm chứng thành công"
                            : "Xem báo cáo kiểm chứng"}
                        </b>
                        <small>Đặc tả ban đầu ↔ mạch logic</small>
                      </div>
                    </div>
                  </>
                ) : (
                  <p className="hint">Kết quả hiển thị sau khi tổng hợp.</p>
                )}
              </div>
              <div className="ins-section">
                <h4>TÀI LIỆU</h4>
                <button className="text-button" onClick={() => select("lab")}>
                  <BookOpen size={16} /> Lý thuyết và chứng minh{" "}
                  <ArrowUpRight size={13} />
                </button>
              </div>
            </div>
          </aside>
        )}
      </div>
      <footer className="statusbar">
        <span>
          <span className={"status-dot " + (online ? "green" : "red")} />
          {online ? "Local workspace" : "Kiểm tra đầu vào / API"}
        </span>
        <span className="status-divider" />
        <span>
          {result ? result.spec.variables.length : 0} biến ·{" "}
          {result ? result.spec.outputs.length : 0} đầu ra
        </span>
        <span className="status-divider" />
        <span>
          <Clock size={12} />{" "}
          {result
            ? formatNum(result.elapsed_ms ?? result.minimization.timing_ms) +
              " ms"
            : "—"}
        </span>
        <span className="spacer" />
        <span className="footer-brand">
          LogicSynth v2.0 · Đại học Việt Nhật
        </span>
      </footer>
      {toast && (
        <div className="toast" role="status">
          <CheckCircle2 size={20} />
          {toast}
          <IconButton title="Đóng" onClick={() => setToast("")}>
            <X size={14} />
          </IconButton>
        </div>
      )}
      {examples && (
        <div className="modal-shade" onClick={() => setExamples(false)}>
          <div className="modal" onClick={(e) => e.stopPropagation()}>
            <div className="section-head">
              <div>
                <h2>Thư viện bài mẫu</h2>
                <p>Chọn một bài để bắt đầu phân tích.</p>
              </div>
              <IconButton title="Đóng" onClick={() => setExamples(false)}>
                <X size={20} />
              </IconButton>
            </div>
            <div className="example-grid">
              {EXAMPLES.map((e) => (
                <ExampleCard key={e.name} e={e} onClick={() => useExample(e)} />
              ))}
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
function Metric({
  label,
  number,
  icon,
  detail,
  good,
}: {
  label: string;
  number: any;
  icon: React.ReactNode;
  detail: string;
  good?: boolean;
}) {
  return (
    <div className="metric">
      <div className="metric-label">
        <span>{label}</span>
        <span>{icon}</span>
      </div>
      <div className={"metric-number " + (good ? "positive" : "")}>
        {number}
      </div>
      <small>{detail}</small>
    </div>
  );
}
function ExampleCard({
  e,
  onClick,
}: {
  e: (typeof EXAMPLES)[number];
  onClick: () => void;
}) {
  return (
    <button className="example-card" onClick={onClick}>
      <div className="example-top">
        <span className="example-icon">
          <Workflow size={20} />
        </span>
        <span className="subtle-tag">{e.tag}</span>
      </div>
      <b>{e.name}</b>
      <p>{e.detail}</p>
      <span className="example-link">
        Mở bài mẫu <ArrowRight size={14} />
      </span>
    </button>
  );
}
function HomeScreen({
  project,
  result,
  open,
  example,
}: {
  project: string;
  result: Result | null;
  open: () => void;
  example: (e: (typeof EXAMPLES)[number]) => void;
}) {
  const [query, setQuery] = useState("");
  const matches = EXAMPLES.filter((e) =>
    [e.name, e.detail, e.tag]
      .join(" ")
      .toLowerCase()
      .includes(query.toLowerCase().trim()),
  );
  return (
    <div className="home-content">
      <div className="home-hero">
        <div className="eyebrow">LOGICSYNTH · VJU</div>
        <h1>Thư viện mạch logic</h1>
        <p>
          Chọn bài mẫu để xem bảng chân lý, từng bước tối giản và mạch tương
          ứng.
        </p>
        <input
          type="search"
          aria-label="Tìm bài mẫu"
          placeholder="Tìm theo tên, số biến hoặc loại mạch…"
          value={query}
          onChange={(e) => setQuery(e.target.value)}
        />
      </div>
      <section>
        <h2>Dự án gần đây</h2>
        <button className="recent" onClick={open}>
          <FolderOpen size={25} />
          <div>
            <b>{project}</b>
            <p>
              {result
                ? result.spec.variables.length +
                  " biến · " +
                  result.spec.outputs.length +
                  " đầu ra"
                : "Dự án cục bộ"}
            </p>
          </div>
          <ArrowUpRight size={18} />
        </button>
      </section>
      <section>
        <h2>Bài mẫu · {matches.length}</h2>
        {!matches.length && <p>Không có kết quả phù hợp.</p>}
        <div className="example-grid">
          {matches.map((e) => (
            <ExampleCard key={e.name} e={e} onClick={() => example(e)} />
          ))}
        </div>
      </section>
    </div>
  );
}
function TruthTable({
  spec,
  page,
  setPage,
  editCell,
  compact,
}: {
  spec: Spec;
  page: number;
  setPage: (n: number) => void;
  editCell: (o: number, i: number) => void;
  compact?: boolean;
}) {
  const total = 2 ** spec.variables.length,
    count = compact ? 8 : 32;
  const [filter, setFilter] = useState("all"),
    [column, setColumn] = useState(0);
  const out = spec.outputs[column] || spec.outputs[0];
  const rows = useMemo(
    () =>
      out.values.flatMap((v, i) =>
        filter === "all" || String(v) === filter ? [i] : [],
      ),
    [filter, out],
  );
  const last = Math.max(0, Math.ceil(rows.length / count) - 1),
    pos = Math.min(page, last),
    start = pos * count,
    end = Math.min(start + count, rows.length);
  return (
    <>
      {!compact && (
        <div className="truth-filter">
          {spec.outputs.length > 1 && (
            <select
              aria-label="Lọc theo đầu ra"
              value={column}
              onChange={(e) => {
                setColumn(+e.target.value);
                setPage(0);
              }}
            >
              {spec.outputs.map((o, i) => (
                <option key={i} value={i}>
                  {o.name}
                </option>
              ))}
            </select>
          )}
          {["all", "1", "0", "X"].map((f) => (
            <button
              key={f}
              aria-pressed={filter === f}
              onClick={() => {
                setFilter(f);
                setPage(0);
              }}
            >
              {f === "all" ? "Tất cả" : out.name + " = " + f}{" "}
              <b>
                {f === "all"
                  ? total
                  : out.values.filter((v) => String(v) === f).length}
              </b>
            </button>
          ))}
        </div>
      )}
      <div className="table-scroll" style={{ maxHeight: compact ? 265 : 550 }}>
        <table className="truth-table">
          <thead>
            <tr>
              <th># / m</th>
              {spec.variables.map((v) => (
                <th key={v}>{v}</th>
              ))}
              {spec.outputs.map((o) => (
                <th key={o.name} className="output-col">
                  {o.name}
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {rows.slice(start, end).map((i) => (
              <tr key={i}>
                <td className="muted">{i}</td>
                {i
                  .toString(2)
                  .padStart(spec.variables.length, "0")
                  .split("")
                  .map((v, k) => (
                    <td key={k} className={"binary b" + v}>
                      {v}
                    </td>
                  ))}
                {spec.outputs.map((o, k) => (
                  <td key={k} className="output-col">
                    <button
                      className={"bit val-" + o.values[i]}
                      onClick={() => editCell(k, i)}
                      aria-label={o.name + " m" + i + " = " + o.values[i]}
                    >
                      {o.values[i]}
                    </button>
                  </td>
                ))}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <div className="table-pager">
        <span>
          {rows.length ? formatNum(start + 1) : 0}–{formatNum(end)} /{" "}
          {formatNum(rows.length)} hàng
        </span>
        <div>
          <IconButton
            title="Trang trước"
            disabled={pos === 0}
            onClick={() => setPage(pos - 1)}
          >
            <ChevronLeft size={17} />
          </IconButton>
          <span>
            {pos + 1} / {last + 1}
          </span>
          <IconButton
            title="Trang sau"
            disabled={pos === last}
            onClick={() => setPage(pos + 1)}
          >
            <ChevronRight size={17} />
          </IconButton>
        </div>
      </div>
    </>
  );
}
function KMap({
  result,
  index,
  editCell,
  dirtySpec,
  picker,
  onRun,
}: {
  result: Result;
  index: number;
  editCell: (o: number, i: number) => void;
  dirtySpec?: Spec | null;
  picker: React.ReactNode;
  onRun: () => void;
}) {
  const km = result.kmap?.outputs?.[index] || result.kmap || {},
    layers = km.layers || [],
    groups = km.groups || [];
  const [hover, setHover] = useState<number | null>(null),
    [lock, pin] = useState<number | null>(null);
  const active = hover ?? lock,
    axes = result.kmap as any;
  const modified = dirtySpec && dirtySpec !== result.spec;
  useEffect(() => {
    pin(null);
    setHover(null);
  }, [index, result]);
  return (
    <div className={"maps " + (layers.length === 1 ? "single" : "")}>
      <section className="surface">
        <div className="section-head">
          <div>
            <h2>Bản đồ Karnaugh</h2>
            <p>
              Mã Gray · {result.spec.variables.length} biến · Dạng{" "}
              {result.minimization.form}
            </p>
          </div>
          {picker}
        </div>
        {!layers.length ? (
          <p className="empty-small">
            Bìa Karnaugh chỉ hỗ trợ từ 1 đến 6 biến.
          </p>
        ) : (
          <>
            <div className="kmap-grid">
              {layers.map((l: any, j: number) => (
                <div className="kmap-layer" key={j}>
                  {layers.length > 1 && (
                    <h4>
                      {axes.layer_variables.join("")} = {l.label}
                    </h4>
                  )}
                  <table className="kmap">
                    <thead>
                      <tr>
                        <th>
                          {axes.row_variables.join("") || "–"} /{" "}
                          {axes.col_variables.join("")}
                        </th>
                        {(l.cols || []).map((col: any, i: number) => (
                          <th key={i}>{col}</th>
                        ))}
                      </tr>
                    </thead>
                    <tbody>
                      {(l.cells || []).map((row: any[], r: number) => (
                        <tr key={r}>
                          <th>{l.rows?.[r]}</th>
                          {row.map((c: any, k: number) => {
                            const ids = (
                                modified ? [] : c.groups || []
                              ) as number[],
                              value =
                                dirtySpec?.outputs?.[index]?.values?.[
                                  c.index
                                ] ?? c.value;
                            return (
                              <td
                                className={
                                  "kmap-cell " +
                                  (active === null
                                    ? ""
                                    : ids.includes(active)
                                      ? "group-hover"
                                      : "faded")
                                }
                                key={k}
                              >
                                <button
                                  aria-label={"m" + c.index + " = " + value}
                                  onMouseEnter={() =>
                                    setHover(
                                      lock === null ? (ids[0] ?? null) : null,
                                    )
                                  }
                                  onMouseLeave={() => setHover(null)}
                                  onClick={() => editCell(index, c.index)}
                                  style={{
                                    background: ids.length
                                      ? colors[ids[0] % colors.length] + "24"
                                      : undefined,
                                  }}
                                >
                                  {!modified &&
                                    ids.map((id, j) => (
                                      <i
                                        className="outline"
                                        key={id}
                                        style={{
                                          inset: 2 + j * 3,
                                          borderColor:
                                            colors[id % colors.length],
                                        }}
                                      />
                                    ))}
                                  <span className="cell-index">m{c.index}</span>
                                  <b>{value}</b>
                                  <div className="group-dots">
                                    {ids.map((id, i) => (
                                      <i
                                        key={i}
                                        style={{
                                          background:
                                            colors[id % colors.length],
                                        }}
                                      />
                                    ))}
                                  </div>
                                </button>
                              </td>
                            );
                          })}
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              ))}
            </div>
            <div className="section-foot">
              <button className="secondary" onClick={onRun}>
                <RefreshCw size={15} /> Cập nhật nhóm từ bản đồ
              </button>
            </div>
          </>
        )}
      </section>
      <section className="surface">
        <div className="section-head">
          <div>
            <h2>Nhóm implicant</h2>
            <p>
              {modified
                ? "Đã sửa ô. Cập nhật để tính lại nhóm."
                : "Chọn một nhóm để giữ vùng sáng."}
            </p>
          </div>
          <span className="subtle-tag">{groups.length} nhóm</span>
        </div>
        <div className="group-list">
          {!modified &&
            groups.map((g: any, i: number) => (
              <button
                key={i}
                aria-pressed={active === i}
                onClick={() => {
                  setHover(null);
                  pin(lock === i ? null : i);
                }}
                onBlur={() => setHover(null)}
                onMouseEnter={() => setHover(g.id ?? i)}
                onMouseLeave={() => setHover(null)}
              >
                <span
                  className="group-color"
                  style={{ background: colors[(g.id ?? i) % colors.length] }}
                />
                <Formula text={g.expression ?? g.pattern} />
                <small>
                  {g.size} ô · {g.pattern}
                </small>
                {active === i && <em>{g.reason}</em>}
              </button>
            ))}
        </div>
      </section>
    </div>
  );
}
function StepControls({
  step,
  setStep,
  max,
  play,
  setPlay,
  speed,
  setSpeed,
}: {
  step: number;
  setStep: (v: number) => void;
  max: number;
  play: boolean;
  setPlay: (v: boolean) => void;
  speed: number;
  setSpeed: (v: number) => void;
}) {
  useEffect(() => {
    if (!play) return;
    const timer = window.setInterval(() => {
      if (step >= max - 1) {
        setPlay(false);
        return;
      }
      setStep(step + 1);
    }, 2200 / speed);
    return () => clearInterval(timer);
  }, [play, step, speed, max]);
  return (
    <div className="step-controls">
      <IconButton
        title="Reset"
        onClick={() => {
          setPlay(false);
          setStep(0);
        }}
      >
        <RefreshCw size={16} />
      </IconButton>
      <IconButton
        title="Bước trước"
        onClick={() => setStep(Math.max(0, step - 1))}
        disabled={step === 0}
      >
        <ChevronLeft size={18} />
      </IconButton>
      <button
        className="primary"
        onClick={() => {
          if (!play && step === max - 1) setStep(0);
          setPlay(!play);
        }}
      >
        {play ? <Pause size={15} /> : <Play size={15} />}{" "}
        {play ? "Tạm dừng" : "Phát"}
      </button>
      <IconButton
        title="Bước tiếp"
        onClick={() => setStep(Math.min(max - 1, step + 1))}
        disabled={step >= max - 1}
      >
        <ChevronRight size={18} />
      </IconButton>
      <input
        type="range"
        min={0}
        max={Math.max(0, max - 1)}
        value={Math.min(step, max - 1)}
        onChange={(e) => setStep(Number(e.target.value))}
        aria-label="Chọn bước"
      />
      <span className="step-label">
        {Math.min(step + 1, max)} / {max}
      </span>
      <select
        value={speed}
        onChange={(e) => setSpeed(Number(e.target.value))}
        aria-label="Tốc độ"
      >
        <option value=".5">0.5×</option>
        <option value="1">1×</option>
        <option value="2">2×</option>
      </select>
    </div>
  );
}
function QMC({ output, picker }: { output: Output; picker: React.ReactNode }) {
  const [step, setStep] = useState(0),
    [play, setPlay] = useState(false),
    [speed, setSpeed] = useState(1);
  useEffect(() => setStep(0), [output]);
  const rounds = output.rounds || [],
    r = rounds[Math.min(step, rounds.length - 1)];
  return (
    <>
      <section className="surface">
        <div className="section-head">
          <div>
            <h2>Quine–McCluskey</h2>
            <p>
              Gộp implicant chỉ khác đúng một bit, lặp đến khi không thể gộp.
            </p>
          </div>
          {picker}
        </div>
        <StepControls
          step={step}
          setStep={setStep}
          max={Math.max(1, rounds.length)}
          play={play}
          setPlay={setPlay}
          speed={speed}
          setSpeed={setSpeed}
        />
        {r ? (
          <div key={step} className="trace-content">
            <div aria-live="polite" className="round-info">
              Vòng {step + 1} · {r.used.length} mẫu đã gộp · {r.primes.length}{" "}
              nguyên tố
            </div>
            <div className="compare-grid">
              <div>
                <h3>Nhóm theo số bit 1</h3>
                <div className="qmc-groups">
                  {Object.entries(r.groups || {}).map(([k, v]) => (
                    <div className="qmc-group" key={k}>
                      <h4>{k} bit 1</h4>
                      {(v as string[]).map((p, i) => (
                        <code
                          className={(r.used || []).includes(p) ? "used" : ""}
                          key={i}
                        >
                          {p}
                          {(r.used || []).includes(p) && <Check size={13} />}
                        </code>
                      ))}
                    </div>
                  ))}
                </div>
              </div>
              <div>
                <h3>
                  {r.comparisons.length
                    ? "Gộp các cặp khác một bit"
                    : "Kết thúc gộp"}
                </h3>
                {!r.comparisons.length && (
                  <p>
                    {r.note || "Không còn cặp nào khác đúng một bit cố định."}
                  </p>
                )}
                <div className="compare-list">
                  {(r.comparisons || [])
                    .slice(0, 500)
                    .map((x: any, i: number) => (
                      <div
                        key={i}
                        style={{ animationDelay: Math.min(i, 8) * 45 + "ms" }}
                      >
                        {[x.left, x.right].map((v: string, k) => (
                          <React.Fragment key={k}>
                            {k > 0 && <span>+</span>}
                            <code>
                              {v
                                .split("")
                                .map((bit, j) =>
                                  bit !== x.combined?.[j] ? (
                                    <mark key={j}>{bit}</mark>
                                  ) : (
                                    bit
                                  ),
                                )}
                            </code>
                          </React.Fragment>
                        ))}
                        <ArrowRight size={14} />
                        <code className="combine">{x.combined ?? "×"}</code>
                      </div>
                    ))}
                </div>
              </div>
            </div>
            <p className="hint">
              Bit được tô màu thay bằng dấu “–” sau khi gộp.
            </p>
          </div>
        ) : (
          <p className="hint">Không có vòng lặp gộp (hàm hằng hoặc rỗng).</p>
        )}
      </section>
      <section className="surface">
        <div className="section-head">
          <div>
            <h2>{output.chart_certified ? "Prime implicant chart" : "Bảng phủ khả thi"}</h2>
            <p>{output.chart_certified ? "Implicant thiết yếu có ô phủ độc nhất." : "QM đã dừng. Các mẫu chưa được chứng nhận nguyên tố."}</p>
          </div>
          <span className="subtle-tag">{output.chart_certified ? output.primes.length+" PI" : "Chưa chứng nhận"}</span>
        </div>
        {output.chart?.columns?.length * output.chart?.rows?.length > 20000
          ? <p className="hint">Bảng quá lớn để hiển thị. Xem dữ liệu chart trong JSON của dự án.</p>
          : <PrimeChart chart={output.chart} />}
      </section>
    </>
  );
}
function PrimeChart({ chart }: { chart: any }) {
  return (
    <div className="table-scroll">
      <table className="prime-chart">
        <thead>
          <tr>
            <th>Implicant</th>
            {(chart?.columns || []).map((m: any) => (
              <th key={m}>m{m}</th>
            ))}
          </tr>
        </thead>
        <tbody>
          {(chart?.rows || []).map((r: any, i: number) => (
            <tr key={i}>
              <th>
                {r.pattern}
                {r.essential && <span className="essential">E</span>}
              </th>
              {(chart.columns || []).map((m: any) => (
                <td key={m}>
                  {(r.covers || []).includes(m) ? (
                    <span className="cover-dot" title={"Phủ m" + m}>
                      ●
                    </span>
                  ) : (
                    "·"
                  )}
                </td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
function Minimization({
  result,
  output,
  picker,
}: {
  result: Result;
  output: Output;
  picker: React.ReactNode;
}) {
  const [step, setStep] = useState(0),
    [play, setPlay] = useState(false),
    [speed, setSpeed] = useState(1);
  const trace = output.cover_trace || result.minimization.cover_trace || [];
  useEffect(() => setStep(0), [output]);
  return (
    <>
      <section className="surface">
        <div className="section-head">
          <div>
            <h2>Nghiệm tối giản {result.minimization.form}</h2>
            <p>
              {result.minimization.method==="auto" ? "Tự động · Petrick / B&B" : ["bnb", "branch_and_bound"].includes(result.minimization.method)
                ? "Branch and Bound"
                : "Petrick's Method"}{" "}
              · Phủ các ô bắt buộc
            </p>
          </div>
          <Status result={result} />
        </div>
        <div className="formula-block">
          {output.name} = <Formula text={output.expression} />
        </div>
        <div className="stats-grid three">
          <Metric
            label="Literal"
            number={result.minimization.literal_count}
            icon={<SquareFunction size={15} />}
            detail="Chi phí literal"
          />
          <Metric
            label="Term"
            number={result.minimization.term_count}
            icon={<Layers size={15} />}
            detail="Số term"
          />
          <Metric
            label="Essential PI"
            number={output.chart_certified ? output.essential.length : "—"}
            icon={<CheckCircle2 size={15} />}
            detail={output.chart_certified ? (result.spec.outputs.length > 1 ? "Xét riêng đầu ra" : "Implicant thiết yếu") : "Chưa chứng nhận"}
          />
        </div>
      </section>
      <section className="surface">
        <div className="section-head">
          <div>
            <h2>Quá trình chọn phủ</h2>
            <p>Dữ liệu trace từ thuật toán.</p>
          </div>
          {picker}
        </div>
        {output.chart?.columns?.length * output.chart?.rows?.length > 20000
          ? <p className="hint">Bảng quá lớn để hiển thị. Xem dữ liệu chart trong JSON của dự án.</p>
          : <PrimeChart chart={output.chart} />}
        <div className="cover-bounds">
          <span>
            Cận dưới <b>{result.minimization.lower_bound ?? "—"}</b>
          </span>
          <span>
            Cận trên <b>{result.minimization.upper_bound ?? "—"}</b>
          </span>
          <span>
            Gap{" "}
            <b>
              {result.minimization.gap === undefined
                ? "—"
                : formatNum(result.minimization.gap * 100) + "%"}
            </b>
          </span>
        </div>
        {(result.minimization.warnings || []).map((w: string, i: number) => (
          <div className="notice" key={i}>
            <CircleHelp size={17} />
            {w}
          </div>
        ))}
        <StepControls
          step={step}
          setStep={setStep}
          max={Math.max(1, trace.length)}
          play={play}
          setPlay={setPlay}
          speed={speed}
          setSpeed={setSpeed}
        />
        {trace.length ? (
          <>
            <CoverVisualization trace={trace} step={step} />
            <div className="trace-event">
              <div className="trace-index">BƯỚC {step + 1}</div>
              <h3>
                {String(
                  trace[Math.min(step, trace.length - 1)].type || "Trạng thái",
                ).replaceAll("_", " ")}
              </h3>
              {Object.entries(trace[Math.min(step, trace.length - 1)])
                .filter(([k]) => k !== "type")
                .map(([key, val]) => (
                  <div className="trace-kv" key={key}>
                    <b>{key.replaceAll("_", " ")}</b>
                    <code>
                      {typeof val === "object"
                        ? JSON.stringify(val)
                        : String(val)}
                    </code>
                  </div>
                ))}
            </div>
          </>
        ) : (
          <p className="hint">
            Các implicant thiết yếu đủ để phủ hoặc không có tập phủ cần tìm.
          </p>
        )}
      </section>
      {result.minimization.shared?.length > 0 && (
        <section className="surface">
          <h2>Chia sẻ implicant</h2>
          <div className="group-list">
            {result.minimization.shared.map((s: any, i) => (
              <div key={i}>
                <span
                  className="group-color"
                  style={{ background: colors[i % colors.length] }}
                />
                <code>{s.pattern}</code>
                <span>{(s.outputs || []).join(", ")}</span>
              </div>
            ))}
          </div>
        </section>
      )}
    </>
  );
}
function CoverVisualization({ trace, step }: { trace: any[]; step: number }) {
  const event = trace[Math.min(step, trace.length - 1)];
  if (!event) return null;
  if (event.type === "petrick")
    return (
      <div className="petrick-visual">
        <h4>Điều kiện phủ m{event.column}</h4>
        <div className="formula-block">
          P = P · (
          {(event.clause || []).map((i: number) => "p" + i).join(" + ")})
        </div>
        <div className="cover-bounds">
          <span>
            Khai triển <b>{event.expanded_count}</b>
          </span>
          <span>
            Loại hấp thụ <b>{event.absorbed}</b>
          </span>
        </div>
        <div className="candidate-chips">
          {(event.products || []).slice(0, 60).map((v: number[], i: number) => (
            <code key={i}>{v.map((j) => "p" + j).join("·") || "1"}</code>
          ))}
        </div>
        {event.truncated && (
          <p className="hint">Trace ứng viên được rút gọn.</p>
        )}
      </div>
    );
  const seen = trace
    .slice(0, step + 1)
    .filter((e) => typeof e.node === "number")
    .slice(-100);
  if (!seen.length) return null;
  const byId = Object.fromEntries(seen.map((e) => [e.node, e]));
  const depth = (e: any): number =>
    byId[e.parent] ? depth(byId[e.parent]) + 1 : 0;
  const depths: Record<number, any[]> = {};
  seen.forEach((e) => (depths[depth(e)] ??= []).push(e));
  const map: Record<number, { x: number; y: number }> = {};
  const max = Math.max(1, ...Object.values(depths).map((x) => x.length));
  const width = Math.max(390, max * 116 + 30);
  Object.entries(depths).forEach(([key, items]) =>
    items.forEach((e, i) => {
      map[e.node] = {
        x: width / 2 + (i - (items.length - 1) / 2) * 116,
        y: Number(key) * 76 + 38,
      };
    }),
  );
  const height = Math.max(105, Object.keys(depths).length * 76);
  return (
    <div className="cover-tree">
      <h4>Cây tìm kiếm đến bước hiện tại</h4>
      <div className="table-scroll">
        <svg
          viewBox={`0 0 ${width} ${height}`}
          width={width}
          height={height}
          role="img"
          aria-label="Cây Branch and Bound"
        >
          {seen.map((e) => {
            const p = map[e.parent],
              c = map[e.node];
            return p ? (
              <path
                key={"edge" + e.node}
                d={`M${p.x} ${p.y + 19} L${c.x} ${c.y - 19}`}
                stroke="#94a3b8"
                strokeWidth="1.4"
                strokeDasharray={e.type === "prune" ? "4 3" : undefined}
              />
            ) : null;
          })}
          {seen.map((e) => {
            const c = map[e.node],
              pruned = e.type === "prune",
              best = e.type === "solution" || e.type === "best",
              active = event.node === e.node;
            return (
              <g key={e.node} transform={`translate(${c.x} ${c.y})`}>
                <rect
                  x="-49"
                  y="-20"
                  width="98"
                  height="40"
                  rx="6"
                  fill={pruned ? "#fef2f2" : best ? "#d1fae5" : "#eef2ff"}
                  stroke={pruned ? "#dc2626" : best ? "#059669" : "#6366f1"}
                  strokeWidth={active ? 2.5 : 1}
                />
                <text
                  textAnchor="middle"
                  y="-4"
                  fontSize="10"
                  fill={pruned ? "#b91c1c" : "#4338ca"}
                  fontWeight="bold"
                >
                  {"#" + e.node + " · " + e.type}
                </text>
                <text textAnchor="middle" y="11" fontSize="10" fill="#475569">
                  {e.lower_bound
                    ? "LB " + e.lower_bound.join(",")
                    : "p " + (e.selected || []).join(",")}
                </text>
              </g>
            );
          })}
        </svg>
      </div>
      <p className="hint">
        Nút đỏ: nhánh bị cắt. Nút viền đậm: bước hiện tại. Hiển thị tối đa 100
        nút gần nhất.
      </p>
    </div>
  );
}
function Circuit({
  result,
  notify,
}: {
  result: Result;
  notify: (s: string) => void;
}) {
  const circuit = result.circuit,
    large = (circuit?.nodes || []).length > 500,
    nodes: any[] = large ? [] : circuit?.nodes || [],
    edges: any[] = large ? [] : circuit?.edges || [];
  const [inputs, setInputs] = useState<Record<string, number>>({}),
    [settled, setSignal] = useState<any>({ values: {}, outputs: {} }),
    [zoom, setZoom] = useState(1),
    [pan, setPan] = useState({ x: 0, y: 0 }),
    [offsets, setOffsets] = useState<Record<string, { x: number; y: number }>>(
      {},
    ),
    [full, setFull] = useState(false),
    [hover, setHover] = useState<string | null>(null);
  const [trace,setTrace] = useState<ReturnType<typeof simulateTiming> | null>(null);
  const [comparison,setComparison] = useState<ReturnType<typeof simulateTiming> | null>(null);
  const [cursor,seek] = useState(0);
  function toggle(v:string) {
    const next={...inputs,[v]:inputs[v]?0:1};
    setInputs(next);
    try {
      const timing=simulateTiming(nodes,inputs,next);
      const alt = result.hazard?.circuit.nodes;
      const other = alt && alt.length <= 500 ? simulateTiming(alt,inputs,next) : null;
      setComparison(other);
      setTrace(timing);
      seek(Math.max(timing.end,other?.end || 0));
    } catch (err) {
      setTrace(null);
      notify((err as Error).message);
    }
  }
  const signal=trace ? {
    values:Object.fromEntries(trace.waves.map(w=>[w.gate.id,sample(w.events,cursor)])),
    outputs:Object.fromEntries(trace.waves.filter(w=>w.gate.type==="OUTPUT").map(w=>[w.gate.label,sample(w.events,cursor)])),
  }:settled;
  const drag = useRef<any>(null),
    canvas = useRef<SVGSVGElement>(null);
  useEffect(() => {
    setTrace(null);
    setInputs(Object.fromEntries(result.spec.variables.map((v) => [v, 0])));
    setOffsets({});
    setPan({ x: 0, y: 0 });
  }, [result]);
  useEffect(() => {
    const ac = new AbortController();
    fetch("/api/simulate", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ circuit, inputs }),
      signal: ac.signal,
    })
      .then((r) => r.json())
      .then(setSignal)
      .catch(() => {});
    return () => ac.abort();
  }, [inputs, circuit]);
  const levels = useMemo(() => {
    const x: Record<number, any[]> = {};
    const rightmost =
      Math.max(
        0,
        ...nodes.filter((n) => n.type !== "OUTPUT").map((n) => n.level ?? 0),
      ) + 1;
    nodes.forEach((n) => {
      const level = n.type === "OUTPUT" ? rightmost : (n.level ?? 0);
      (x[level] ??= []).push(n);
    });
    return x;
  }, [nodes]);
  const layout = useMemo(() => {
    const m: Record<string, { x: number; y: number }> = {};
    const count = Math.max(1, ...Object.values(levels).map((l) => l.length)),
      height = Math.max(270, count * 90 + 44);
    Object.entries(levels).forEach(([level, ns]) =>
      ns.forEach(
        (n, i) =>
          (m[n.id] = {
            x: 65 + Number(level) * 170 + (offsets[n.id]?.x || 0),
            y:
              height / 2 +
              (i - (ns.length - 1) / 2) * 78 +
              (offsets[n.id]?.y || 0),
          }),
      ),
    );
    return {
      m,
      height,
      width: Math.max(
        600,
        160 + Math.max(0, ...Object.keys(levels).map(Number)) * 170,
      ),
    };
  }, [levels, offsets]);
  const fit = () => {
    const parent = canvas.current?.parentElement;
    if (!parent) return;
    setZoom(
      Math.max(
        0.05,
        Math.min(
          full ? 1.65 : 1.1,
          (parent.clientWidth - 26) / layout.width,
          (parent.clientHeight - 42) / layout.height,
        ),
      ),
    );
    setPan({ x: 0, y: 0 });
  };
  useEffect(() => {
    const parent = canvas.current?.parentElement;
    if (!parent) return;
    const ob = new ResizeObserver(fit);
    ob.observe(parent);
    fit();
    return () => ob.disconnect();
  }, [result, full, layout.width, layout.height]);
  const nodeMap = Object.fromEntries(nodes.map((n) => [n.id, n]));
  const widthFor = (n: any) =>
    ["INPUT", "OUTPUT", "CONST"].includes(n?.type) ? 35 : 62;
  const active = (id: string) => signal.values?.[id] === 1;
  const pathSet = new Set<string>();
  if (hover) {
    const visit = (id: string) => {
      if (pathSet.has(id)) return;
      pathSet.add(id);
      (nodeMap[id]?.inputs || []).forEach(visit);
    };
    visit(hover);
  }
  function exportSvg(png = false) {
    if (!canvas.current) return;
    const svg = canvas.current.cloneNode(true) as SVGSVGElement;
    svg.setAttribute("xmlns", "http://www.w3.org/2000/svg");
    svg.setAttribute("width", String(layout.width));
    svg.setAttribute("height", String(layout.height));
    const str = new XMLSerializer().serializeToString(svg);
    if (!png) download("logic-circuit.svg", str, "image/svg+xml");
    else {
      const img = new Image();
      img.onload = () => {
        const c = document.createElement("canvas");
        c.width = layout.width * 2;
        c.height = layout.height * 2;
        const ctx = c.getContext("2d");
        if (!ctx) return;
        ctx.fillStyle = "#ffffff";
        ctx.fillRect(0, 0, c.width, c.height);
        ctx.drawImage(img, 0, 0, c.width, c.height);
        const a = document.createElement("a");
        a.href = c.toDataURL("image/png");
        a.download = "logic-circuit.png";
        a.click();
      };
      img.src = "data:image/svg+xml;charset=utf-8," + encodeURIComponent(str);
    }
  }
  if (large)
    return (
      <section className="surface">
        <div className="section-head">
          <div>
            <h2>Mạch quy mô lớn</h2>
            <p>
              {circuit.nodes.length} nút. Không dựng toàn bộ SVG để bảo vệ hiệu
              năng trình duyệt.
            </p>
          </div>
          <button
            className="primary"
            onClick={() =>
              download(
                "circuit-netlist.json",
                pretty(circuit),
                "application/json",
              )
            }
          >
            <ArrowDownToLine size={15} /> Netlist JSON
          </button>
        </div>
        <div className="stats-grid three">
          <Metric
            label="Số cổng"
            number={circuit.metrics?.gate_count}
            detail="Netlist đã tạo"
            icon={<Cable size={17} />}
          />
          <Metric
            label="Độ sâu"
            number={circuit.metrics?.logic_depth}
            detail="Các tầng cổng"
            icon={<Layers size={17} />}
          />
          <Metric
            label="Chi phí"
            number={formatNum(circuit.metrics?.total_cost)}
            detail="Theo cấu hình"
            icon={<Activity size={17} />}
          />
        </div>
      </section>
    );
  return (
    <>
      <section
        className={"surface circuit-surface " + (full ? "circuit-full" : "")}
      >
        <div className="section-head">
          <div>
            <h2>Sơ đồ mạch logic</h2>
            <p>
              {circuit?.library?.toUpperCase()} · Mô phỏng giá trị tín hiệu theo
              netlist
            </p>
          </div>
          <div className="inline-fields">
            <IconButton title="Xuất SVG" onClick={() => exportSvg()}>
              <ArrowDownToLine size={17} />
            </IconButton>
            <button className="secondary" onClick={() => exportSvg(true)}>
              PNG
            </button>
            <IconButton title="Toàn màn hình" onClick={() => setFull(!full)}>
              {full ? <X size={17} /> : <Maximize size={17} />}
            </IconButton>
          </div>
        </div>
        <div className="simulation-bar">
          <span className="sim-status">
            <span className="status-dot green" /> Mô phỏng trực tiếp
          </span>
          <div className="sim-switches">
            {result.spec.variables.map((v) => (
              <button
                key={v}
                aria-pressed={!!inputs[v]}
                className={inputs[v] ? "on" : ""}
                onClick={() => toggle(v)}
              >
                <span>{v}</span>
                <b>{inputs[v] || 0}</b>
              </button>
            ))}
          </div>
          <span className="spacer" />
          <div className="sim-outputs">
            {Object.entries(signal?.outputs || {}).map(([k, v]) => (
              <span key={k}>
                {k} = <b>{String(v)}</b>
              </span>
            ))}
          </div>
        </div>
        <div
          className="circuit-canvas"
          onPointerDown={(e) => {
            if (e.target === e.currentTarget || e.target === canvas.current)
              drag.current = {
                kind: "pan",
                x: e.clientX,
                y: e.clientY,
                start: pan,
              };
            e.currentTarget.setPointerCapture(e.pointerId);
          }}
          onPointerMove={(e) => {
            const d = drag.current;
            if (!d) return;
            if (d.kind === "pan")
              setPan({
                x: d.start.x + (e.clientX - d.x),
                y: d.start.y + (e.clientY - d.y),
              });
            else
              setOffsets((o) => ({
                ...o,
                [d.id]: {
                  x: d.start.x + (e.clientX - d.x) / zoom,
                  y: d.start.y + (e.clientY - d.y) / zoom,
                },
              }));
          }}
          onPointerUp={() => {
            drag.current = null;
          }}
          onPointerCancel={() => {
            drag.current = null;
          }}
        >
          <svg
            ref={canvas}
            width={layout.width}
            height={layout.height}
            viewBox={`0 0 ${layout.width} ${layout.height}`}
            style={{
              transform: `translate(${pan.x}px,${pan.y}px) scale(${zoom})`,
              transformOrigin: "center center",
            }}
            role="img"
            aria-label="Sơ đồ mạch logic"
          >
            <defs>
              <marker
                id="arrow"
                markerWidth="4"
                markerHeight="4"
                refX="3"
                refY="2"
                orient="auto"
              >
                <path d="M0 0L4 2L0 4" fill="#94a3b8" />
              </marker>
            </defs>
            {edges.map((e: any, i: number) => {
              const a = layout.m[e.source],
                b = layout.m[e.target];
              if (!a || !b) return null;
              const target = nodeMap[e.target],
                sources = target?.inputs || [],
                idx = e.input_index ?? sources.indexOf(e.source),
                sy = a.y,
                ty =
                  b.y +
                  (sources.length > 1
                    ? (idx - (sources.length - 1) / 2) *
                      Math.min(12, 28 / (sources.length - 1))
                    : 0),
                x1 =
                  a.x +
                    (
                      { NOT: 31, AND: 25, OR: 28, NAND: 33, NOR: 36 } as Record<
                        string,
                        number
                      >
                    )[nodeMap[e.source].type] || a.x + 17,
                x2 =
                  b.x -
                  (["OR", "NOR"].includes(target.type)
                    ? 20 + 10 * ((ty - b.y) / 24) ** 2
                    : target.type === "NOT"
                      ? 28
                      : widthFor(target) === 35
                        ? 17
                        : 30),
                middle = (x1 + x2) / 2 + ((i % 5) - 2) * 8;
              const skip = b.x - a.x > 240;
              const channel =
                sy <= layout.height / 2
                  ? 10 + (i % 5) * 5
                  : layout.height - 10 - (i % 5) * 5;
              const route = skip
                ? `M${x1} ${sy} H${x1 + 20 + (i % 4) * 9} V${channel} H${x2 - 20 - (i % 4) * 9} V${ty} H${x2}`
                : `M${x1} ${sy} H${middle} V${ty} H${x2}`;
              return (
                <path
                  className={active(e.source) ? "hot-wire" : ""}
                  key={i}
                  d={route}
                  fill="none"
                  stroke={active(e.source) ? "#059669" : "#94a3b8"}
                  strokeWidth={
                    pathSet.has(e.source) && pathSet.has(e.target) ? 3 : 1.8
                  }
                  strokeLinejoin="round"
                  opacity={hover && !pathSet.has(e.source) ? 0.55 : 1}
                />
              );
            })}
            {nodes.map((n) => {
              const pos = layout.m[n.id];
              if (!pos) return null;
              const { x, y } = pos,
                stroke = active(n.id) ? "#059669" : "#64748b",
                fill = active(n.id) ? "#d1fae5" : "#f8fafc",
                label = String(n.label || n.type),
                inout = ["INPUT", "OUTPUT", "CONST"].includes(n.type);
              let shape: React.ReactNode;
              if (inout)
                shape = (
                  <>
                    <rect
                      x="-17"
                      y="-17"
                      width="34"
                      height="34"
                      rx="8"
                      fill={fill}
                      stroke={stroke}
                      strokeWidth="1.6"
                    />
                    <text
                      x="0"
                      y="5"
                      textAnchor="middle"
                      fill={stroke}
                      fontSize="14"
                      fontWeight="700"
                    >
                      {signal.values?.[n.id] ?? n.value ?? 0}
                    </text>
                    <text
                      x="0"
                      y="-25"
                      fontSize="13"
                      fontWeight="700"
                      fill="#64748b"
                      textAnchor="middle"
                    >
                      {label}
                    </text>
                  </>
                );
              else if (n.type === "NOT")
                shape = (
                  <>
                    <path
                      d="M-28 -24 L23 0 L-28 24 Z"
                      stroke={stroke}
                      fill={fill}
                      strokeWidth="1.8"
                    />
                    <circle
                      cx="27"
                      cy="0"
                      r="4"
                      stroke={stroke}
                      fill="#fff"
                      strokeWidth="1.5"
                    />
                  </>
                );
              else if (n.type === "OR" || n.type === "NOR")
                shape = (
                  <>
                    <path
                      d="M-30 -24 Q-7 -20 -1 -24 Q19 -20 28 0 Q19 20 -1 24 Q-7 20 -30 24 Q-10 0 -30 -24 Z"
                      fill={fill}
                      stroke={stroke}
                      strokeWidth="1.8"
                    />
                    {n.type === "NOR" && (
                      <circle
                        cx="32"
                        cy="0"
                        r="4"
                        fill="#fff"
                        stroke={stroke}
                        strokeWidth="1.5"
                      />
                    )}
                  </>
                );
              else
                shape = (
                  <>
                    <path
                      d="M-30 -24 H1 A24 24 0 0 1 1 24 H-30 Z"
                      fill={fill}
                      stroke={stroke}
                      strokeWidth="1.8"
                    />
                    {n.type === "NAND" && (
                      <circle
                        cx="29"
                        cy="0"
                        r="4"
                        stroke={stroke}
                        fill="#fff"
                        strokeWidth="1.5"
                      />
                    )}
                  </>
                );
              return (
                <g
                  transform={`translate(${x} ${y})`}
                  key={n.id}
                  style={{ cursor: "grab" }}
                  onMouseEnter={() => setHover(n.id)}
                  onMouseLeave={() => setHover(null)}
                  onPointerDown={(e) => {
                    e.stopPropagation();
                    e.currentTarget.setPointerCapture(e.pointerId);
                    drag.current = {
                      kind: "node",
                      id: n.id,
                      x: e.clientX,
                      y: e.clientY,
                      start: offsets[n.id] || { x: 0, y: 0 },
                    };
                  }}
                >
                  {shape}
                  {!inout && (
                    <>
                      <text
                        y="-31"
                        fontSize="11"
                        textAnchor="middle"
                        fill="#64748b"
                      >
                        {n.type}
                      </text>
                      <text
                        y="4"
                        fontSize="13"
                        fontWeight="700"
                        textAnchor="middle"
                        fill={stroke}
                      >
                        {signal.values?.[n.id] ?? "?"}
                      </text>
                    </>
                  )}
                </g>
              );
            })}
          </svg>
          <svg
            className="circuit-minimap"
            viewBox={`0 0 ${layout.width} ${layout.height}`}
            aria-label="Bản đồ thu nhỏ"
          >
            {edges.map((e: any, i: number) => {
              const a = layout.m[e.source],
                b = layout.m[e.target];
              return a && b ? (
                <path
                  key={i}
                  d={`M${a.x} ${a.y} L${b.x} ${b.y}`}
                  stroke="#94a3b8"
                  strokeWidth={5}
                />
              ) : null;
            })}
            {nodes.map((n) => {
              const p = layout.m[n.id];
              return p ? (
                <rect
                  key={n.id}
                  x={p.x - 22}
                  y={p.y - 15}
                  width={44}
                  height={30}
                  rx={6}
                  fill={active(n.id) ? "#059669" : "#818cf8"}
                />
              ) : null;
            })}
          </svg>
          <div className="canvas-tools">
            <IconButton
              title="Thu nhỏ"
              onClick={() => setZoom((z) => Math.max(0.05, z - 0.15))}
            >
              <Minus size={17} />
            </IconButton>
            <ZoomControl zoom={zoom} change={setZoom} fit={fit}/>
            <IconButton
              title="Phóng to"
              onClick={() => setZoom((z) => Math.min(3, z + 0.15))}
            >
              <Plus size={17} />
            </IconButton>
            <IconButton
              title="Vừa màn hình"
              onClick={() => {
                fit();
              }}
            >
              <Maximize size={15} />
            </IconButton>
            <IconButton
              title="Bố trí tự động"
              onClick={() => {
                setOffsets({});
                fit();
              }}
            >
              <RefreshCw size={16} />
            </IconButton>
          </div>
        </div>
        <div className="circuit-legend">
          <span>
            <i style={{ background: "#059669" }} />
            Logic 1
          </span>
          <span>
            <i style={{ background: "#94a3b8" }} />
            Logic 0
          </span>
          <span>
            Nhấp đầu vào · Kéo cổng và khung vẽ · Di chuột theo dấu tín hiệu
          </span>
        </div>
      </section>
      {result.hazard && <details className="surface" data-testid="consensus">
        <summary style={{cursor:"pointer"}}>Hazard tĩnh 1 · {result.hazard.risks.length} cặp ON cần phủ chung</summary>
        {result.hazard.outputs.map((o:any)=><p key={o.name}>Mạch bù · {o.name} = {o.expression}</p>)}
        <p className="hint">Đã kiểm tra tương đương trên bảng chân lý. Đổi một đầu vào để so sánh hai dạng sóng với cùng độ trễ cổng.</p>
      </details>}
      {trace && <TimingPanel comparison={comparison} trace={trace} time={cursor} seek={seek}/>}
      <section className="surface">
        <div className="section-head">
          <div>
            <h2>So sánh công nghệ</h2>
            <p>Chi phí theo cấu hình thư viện và mức logic.</p>
          </div>
        </div>
        <div className="table-scroll">
          <table>
            <thead>
              <tr>
                <th>Thư viện</th>
                <th>Cổng</th>
                <th>Literal</th>
                <th>Chi phí</th>
                <th>Độ sâu</th>
                <th>Độ trễ</th>
              </tr>
            </thead>
            <tbody>
              {(
                (result as any).comparison || [
                  circuit?.metrics || result.metrics,
                ]
              ).map((m: any, i: number) => (
                <tr key={i}>
                  <th>{m.library || circuit.library}</th>
                  <td>{m.gate_count}</td>
                  <td>
                    {m.literal_count ?? result.minimization.literal_count}
                  </td>
                  <td>{formatNum(m.total_cost)}</td>
                  <td>{m.logic_depth}</td>
                  <td>{formatNum(m.estimated_delay)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>
    </>
  );
}
function Verilog({
  result,
  notify,
}: {
  result: Result;
  notify: (s: string) => void;
}) {
  const [file, setFile] = useState("behavioral"),
    v = result.verilog || {},
    files = v.files || {
      "behavioral.v": v.behavioral,
      "structural.v": v.structural,
      "testbench.v": v.testbench,
    };
  const code = v[file] || files[file + ".v"] || "";
  function highlight(line: string) {
    return line
      .split(
        /(\b(?:module|endmodule|input|output|wire|assign|reg|initial|begin|end|if|else|integer|and|or|not|nand|nor)\b|\/\/.*|\$\w+|\b\d+'[bhd][01xXzZ0-9]+\b)/g,
      )
      .map((s, i) => (
        <span key={i} className={i % 2 ? "code-key" : ""}>
          {s}
        </span>
      ));
  }
  return (
    <>
      <section className="surface">
        <div className="section-head">
          <div>
            <h2>Verilog HDL</h2>
            <p>Mã nguồn tự sinh từ đặc tả và netlist.</p>
          </div>
          <div className="inline-fields">
            <button
              className="secondary"
              onClick={() => {
                navigator.clipboard?.writeText(code);
                notify("Đã sao chép");
              }}
            >
              <Clipboard size={15} /> Copy
            </button>
            <button
              className="primary"
              onClick={() => download(file + ".v", code)}
            >
              <ArrowDownToLine size={15} /> Tải .v
            </button>
          </div>
        </div>
        <div className="code-tabs">
          {[
            ["behavioral", "behavioral.v"],
            ["structural", "structural.v"],
            ["testbench", "testbench.v"],
          ].map(([k, l]) => (
            <button
              className={k === file ? "active" : ""}
              key={k}
              onClick={() => setFile(k)}
            >
              <FileCode2 size={15} />
              {l}
            </button>
          ))}
        </div>
        <div className="code-editor">
          {String(code)
            .split("\n")
            .map((line, i) => (
              <div className="code-line" key={i}>
                <span className="code-num">{i + 1}</span>
                <code>{highlight(line)}</code>
              </div>
            ))}
        </div>
        <div className="section-foot">
          <button
            className="secondary"
            onClick={() => {
              const zipped = zipSync(
                Object.fromEntries(
                  Object.entries(files).map(([name, data]) => [
                    name,
                    strToU8(String(data ?? "")),
                  ]),
                ),
              );
              download(
                "logicsynth-verilog.zip",
                new Uint8Array(zipped),
                "application/zip",
              );
            }}
          >
            <ArrowDownToLine size={15} /> Xuất tất cả (.ZIP)
          </button>
        </div>
      </section>
      <section className="surface">
        <h2>Icarus Verilog</h2>
        <p className="hint">
          Kết quả từ trình biên dịch, nếu môi trường có hỗ trợ.
        </p>
        <pre className="console">
          {v.compiler?.status || "Chưa có thông tin"}\n{v.compiler?.log || ""}
        </pre>
      </section>
    </>
  );
}
function Verification({
  result,
  onRun,
  passed,
}: {
  result: Result;
  onRun: () => void;
  passed: boolean;
}) {
  const v = result.verification || {};
  return (
    <>
      <section className="surface">
        <div className="section-head">
          <div>
            <h2>Kiểm chứng tương đương</h2>
            <p>Duyệt toàn bộ tổ hợp đầu vào và bỏ qua X riêng từng đầu ra.</p>
          </div>
          <button className="primary" onClick={onRun}>
            <RefreshCw size={15} /> Kiểm chứng lại
          </button>
        </div>
        <div
          className={"verification-banner " + (passed ? "passed" : "failed")}
        >
          <ShieldCheck size={46} />
          <div>
            <h2>{passed ? "PASS — Tương đương" : "FAIL / Chưa xác nhận"}</h2>
            <p>
              {passed
                ? "Không tìm thấy sai khác tại các đầu ra xác định."
                : "Xem log hoặc phản ví dụ để xác định sai khác."}
            </p>
          </div>
        </div>
        <div className="stats-grid three">
          <Metric
            label="Tổ hợp"
            number={formatNum(
              v.checked_combinations ?? 2 ** result.spec.variables.length,
            )}
            detail="Bộ đầu vào"
            icon={<Table2 size={17} />}
          />
          <Metric
            label="Sai khác"
            number={v.mismatches ?? "—"}
            detail="Đầu ra xác định"
            icon={<Activity size={17} />}
          />
          <Metric
            label="Thời gian"
            number={formatNum(v.elapsed_ms) + " ms"}
            detail="Kiểm chứng"
            icon={<Clock size={17} />}
          />
        </div>
      </section>
      <section className="surface">
        <h2>Đối chiếu từng lớp</h2>
        <div className="table-scroll">
          <table>
            <thead>
              <tr>
                <th>Tiêu chí</th>
                <th>Trạng thái</th>
                <th>Sai khác</th>
              </tr>
            </thead>
            <tbody>
              {(v.checks || []).map((c: any, i: number) => (
                <tr key={i}>
                  <td>{c.name}</td>
                  <td>
                    <span className={c.status === "pass" ? "positive" : ""}>
                      {String(c.status).toUpperCase()}
                    </span>
                  </td>
                  <td>{c.mismatches}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        {v.counterexamples?.length > 0 && (
          <>
            <h3>Phản ví dụ</h3>
            <pre>{pretty(v.counterexamples)}</pre>
          </>
        )}
      </section>
    </>
  );
}
function Benchmark({
  value,
  setValue,
}: {
  value: any;
  setValue: (v: any) => void;
}) {
  const [loading, setLoading] = useState(false),
    [error, setError] = useState("");
  const run = () => {
    setLoading(true);
    setError("");
    fetch("/api/benchmark")
      .then((r) => r.json())
      .then(setValue)
      .catch((e) => setError(String(e)))
      .finally(() => setLoading(false));
  };
  useEffect(() => {
    if (!value) run();
  }, []);
  const rows = value?.rows || [];
  const scale = Math.max(
    1,
    ...rows.flatMap((r: any) => [
      Number(r.our_literals) || 0,
      Number(r.reference_literals) || 0,
    ]),
  );
  return (
    <>
      <section className="surface">
        <div className="section-head">
          <div>
            <h2>Benchmark MCNC / Espresso / ABC</h2>
            <p>Chỉ hiển thị số đo thật; không mô phỏng dữ liệu thực nghiệm.</p>
          </div>
          <button className="primary" onClick={run} disabled={loading}>
            <RefreshCw size={15} className={loading ? "spin" : ""} />{" "}
            {loading ? "Đang tải" : "Làm mới kết quả"}
          </button>
        </div>
        {error && (
          <div className="error-box" role="alert">
            {error}
          </div>
        )}
        <div className="notice">
          <Activity size={20} />
          <div>
            <b>{value?.status || "Đang tải dữ liệu"}</b>
            <p>{value?.message || "Đọc kết quả từ benchmark runner."}</p>
            <small>{value?.tool || ""}</small>
          </div>
        </div>
        {rows.length > 0 && (
          <div className="benchmark-bars">
            <p className="hint">
              Cùng thang đo 0–{scale} literal. Chạy lại phép đo bằng python -m
              benchmarks.runner.
            </p>
            {rows.map((r: any, i: number) => {
              const max = scale;
              return (
                <div key={i}>
                  <b>{r.name}</b>
                  <div>
                    <span>LogicSynth</span>
                    <i
                      style={{
                        width: (70 * (r.our_literals || 0)) / max + "%",
                      }}
                    />
                    <strong>{r.our_literals ?? "—"}</strong>
                  </div>
                  <div>
                    <span>Reference</span>
                    <i
                      className="reference"
                      style={{
                        width: (70 * (r.reference_literals || 0)) / max + "%",
                      }}
                    />
                    <strong>{r.reference_literals ?? "—"}</strong>
                  </div>
                </div>
              );
            })}
          </div>
        )}
      </section>
      <section className="surface">
        <div className="section-head">
          <h2>Kết quả đo</h2>
          <button
            className="secondary"
            disabled={!rows.length}
            onClick={() => {
              const keys = Object.keys(rows[0]);
              download(
                "benchmark.csv",
                [
                  keys.join(","),
                  ...rows.map((r: any) =>
                    keys.map((k) => JSON.stringify(r[k] ?? "")).join(","),
                  ),
                ].join("\n"),
                "text/csv",
              );
            }}
          >
            <ArrowDownToLine size={15} /> CSV
          </button>
        </div>
        <div className="table-scroll">
          <table>
            <thead>
              <tr>
                <th>Mạch</th>
                <th>Biến</th>
                <th>Đầu ra</th>
                <th>Literal (LS)</th>
                <th>Reference</th>
                <th>Median (ms)</th>
                <th>Trạng thái</th>
                <th>Tương đương</th>
              </tr>
            </thead>
            <tbody>
              {rows.map((r: any, i: number) => (
                <tr key={i}>
                  <td>{r.name}</td>
                  <td>{r.variables}</td>
                  <td>{r.outputs}</td>
                  <td>{r.our_literals}</td>
                  <td>{r.reference_literals ?? "—"}</td>
                  <td>{formatNum(r.our_ms)}</td>
                  <td>{String(r.our_status || "—").replaceAll("_", " ")}</td>
                  <td>
                    {r.our_equivalent === true && r.reference_status === "pass"
                      ? "PASS"
                      : "—"}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        {!rows.length && <p className="hint">Chưa có phép đo để đối sánh.</p>}
      </section>
    </>
  );
}
function AlgorithmLab() {
  const notes = [
    {
      id: "T1",
      title: "Implicant nguyên tố và SOP tối thiểu",
      def: "Implicant là một tích các literal không bao phủ điểm OFF. Prime implicant không thể bỏ thêm literal mà vẫn là implicant.",
      proof:
        "Nếu một term trong SOP tối thiểu literal chưa là prime, có thể bỏ ít nhất một literal để thu được implicant rộng hơn. Mọi điểm ON đã phủ vẫn được phủ, không thêm OFF, đồng thời giảm tổng literal. Mâu thuẫn tính tối thiểu.",
      formula: "m ≤ f;  m = ∏ literal",
      pseudo: "repeat for each term: remove literals when cube remains valid",
      example: "AB + AB′ → A",
    },
    {
      id: "T2",
      title: "Tính đúng đắn Quine–McCluskey",
      def: "Hai cube có cùng vị trí dấu gạch và khác đúng một bit có hợp chính là cube bỏ bit khác nhau.",
      proof:
        "Theo luật phân phối, u·x + u·x′ = u. Mọi cube hợp lệ bậc k chứa hai nửa hợp lệ bậc k−1, vì vậy quy nạp theo số dấu gạch cho thấy QMC sinh mọi cube hợp lệ nếu không bị giới hạn. Cube không mở rộng được là prime. Tối đa 3ⁿ cube; so sánh đôi có cận trên thô O(9ⁿ·n), bộ nhớ tăng theo số cube và trace.",
      formula: "ux + ux′ = u(x+x′) = u",
      pseudo:
        "group cubes by ones → combine pairs → deduplicate → collect uncombined",
      example: "010 + 011 → 01−",
    },
    {
      id: "T3",
      title: "Petrick và Branch and Bound",
      def: "Bài toán phủ: chọn tập các PI phủ mọi minterm xác định với chi phí nhỏ nhất.",
      proof:
        "Minterm chỉ được phủ bởi một PI buộc PI đó có mặt trong mọi nghiệm. Petrick tạo tích các tổng lựa chọn phủ, khai triển rồi áp dụng hấp thụ A + AB = A. B&B có thể bỏ nhánh nếu cận dưới hợp lệ không tốt hơn nghiệm đã có; cận phải không lớn hơn chi phí tốt nhất của nhánh.",
      formula: "P = ∏ₘ (∑ᵢ₍ᵢₚₕủₘ₎ pᵢ)",
      pseudo:
        "select essentials → choose uncovered point → branch on candidate covers → prune by valid bound",
      example: "(p₁+p₂)(p₁+p₃)=p₁+p₂p₃",
    },
    {
      id: "T4",
      title: "NAND, NOR và ánh xạ công nghệ",
      def: "Một hệ cổng đầy đủ khi biểu diễn được mọi hàm Boolean. Chỉ cần biểu diễn NOT, AND, OR.",
      proof:
        "NAND(x,x)=¬x; NAND(NAND(x,y),NAND(x,y))=x∧y; NAND(NAND(x,x),NAND(y,y))=x∨y. NOR có phép đối ngẫu. Với SOP, phủ định mỗi tích bằng NAND rồi NAND các đầu ra; định luật De Morgan cho đúng tổng tích. Tương tự POS sang NOR–NOR.",
      formula: "¬(¬A ∧ ¬B)=A∨B",
      pseudo:
        "map each primitive into NAND-only (or NOR-only) network; validate all assignments",
      example: "NAND(A,A) = A′",
    },
  ];
  return (
    <>
      <div className="lab-intro">
        <BookOpen size={28} />
        <div>
          <h2>Phòng thuật toán</h2>
          <p>Đề tài 35 · T1–T4 · Các chứng minh nền tảng phục vụ vấn đáp.</p>
        </div>
      </div>
      {notes.map((n) => (
        <section className="surface lab-card" key={n.id}>
          <div className="section-head">
            <div>
              <div className="eyebrow">{n.id}</div>
              <h2>{n.title}</h2>
            </div>
          </div>
          <h4>Định nghĩa</h4>
          <p>{n.def}</p>
          <div className="formula-block">{n.formula}</div>
          <h4>Chứng minh và ý tưởng</h4>
          <p>{n.proof}</p>
          <h4>Ví dụ chạy tay</h4>
          <code className="example-code">{n.example}</code>
          <h4>Mã giả</h4>
          <pre>{n.pseudo}</pre>
        </section>
      ))}
    </>
  );
}
createRoot(document.getElementById("root")!).render(<App />);
