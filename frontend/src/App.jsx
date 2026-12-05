import React, { useEffect, useMemo, useState } from 'react';
import {
  BarChart,
  Bar,
  XAxis,
  YAxis,
  Tooltip,
  ResponsiveContainer,
  PieChart,
  Pie,
  Cell,
  AreaChart,
  Area,
  CartesianGrid,
} from 'recharts';
import {
  LayoutDashboard,
  PlusCircle,
  ListOrdered,
  Sparkles,
  FileText,
  Settings,
  Sun,
  Moon,
  Trash2,
  Pencil,
  Download,
  Check,
  X,
  Search,
  Plus,
  Home,
} from 'lucide-react';

const COLORS = ['#111111', '#facc15', '#10b981', '#2563eb', '#6b7280', '#f59e0b', '#ec4899', '#8b5cf6', '#ef4444'];

const NAV_ITEMS = [
  { id: 'landing', label: 'Home', icon: Home },
  { id: 'dashboard', label: 'Dashboard', icon: LayoutDashboard },
  { id: 'add', label: 'Add Expense', icon: PlusCircle },
  { id: 'transactions', label: 'Expenses', icon: ListOrdered },
  { id: 'insights', label: 'AI Insights', icon: Sparkles },
  { id: 'reports', label: 'Reporting', icon: FileText },
  { id: 'settings', label: 'Budgets', icon: Settings },
];

const getTodayISO = () => new Date().toISOString().slice(0, 10);
const API_BASE = (import.meta.env.VITE_API_URL || '').replace(/\/$/, '');

export default function App() {
  const [page, setPage] = useState('dashboard');
  const [darkMode, setDarkMode] = useState(false);
  const [expenses, setExpenses] = useState([]);
  const [analytics, setAnalytics] = useState(null);
  const [categories, setCategories] = useState([
    'Food', 'Transport', 'Shopping', 'Education', 'Entertainment', 'Healthcare', 'Bills', 'Housing', 'Others',
  ]);
  const [settingsData, setSettingsData] = useState({ budgets: {}, sheets: {}, gemini_env_configured: false });

  // Search & Filters
  const [globalSearch, setGlobalSearch] = useState('');
  const [journalCat, setJournalCat] = useState('All');
  const [filterCat, setFilterCat] = useState('All');
  const [startDate, setStartDate] = useState('');
  const [endDate, setEndDate] = useState('');

  // Quick User Budget Input
  const [totalBudgetInput, setTotalBudgetInput] = useState('18500');

  // Add Expense form + AI classification
  const [form, setForm] = useState({
    date: getTodayISO(),
    amount: '',
    category: 'Food',
    description: '',
    payment_method: 'UPI',
    prompt_version: 'v3',
  });
  const [aiSuggestion, setAiSuggestion] = useState(null);
  const [feedback, setFeedback] = useState({ text: '', isError: false });

  // Inline edit state
  const [editingId, setEditingId] = useState(null);
  const [editRow, setEditRow] = useState({});

  // AI Insights & Monthly Reports review states
  const [insights, setInsights] = useState(null);
  const [analyzing, setAnalyzing] = useState(false);
  const [analysisError, setAnalysisError] = useState('');
  const [insightsDecision, setInsightsDecision] = useState('');
  const [editingSummary, setEditingSummary] = useState(false);
  const [reportsInfo, setReportsInfo] = useState({ is_end_of_month: false, reports: [] });
  const [reportPreview, setReportPreview] = useState(null);
  const [allowOverwrite, setAllowOverwrite] = useState(true);
  const [backendStatus, setBackendStatus] = useState('loading');

  async function fetchExpenses() {
    try {
      const params = new URLSearchParams();
      if (filterCat !== 'All') params.set('category', filterCat);
      if (startDate) params.set('start_date', startDate);
      if (endDate) params.set('end_date', endDate);
      const res = await fetch(`${API_BASE}/api/expenses?${params.toString()}`);
      if (!res.ok) throw new Error('Backend error');
      const data = await res.json();
      setExpenses(data.expenses || []);
      setAnalytics(data.analytics || null);
      if (data.categories) setCategories(data.categories);
      setBackendStatus('ready');
      return true;
    } catch {
      setBackendStatus('error');
      return false;
    }
  }

  async function fetchSettings() {
    try {
      const res = await fetch(`${API_BASE}/api/settings`);
      if (!res.ok) return;
      const data = await res.json();
      setSettingsData(data);
      const sumBudget = Object.values(data.budgets || {}).reduce((acc, v) => acc + Number(v || 0), 0);
      if (sumBudget > 0) setTotalBudgetInput(String(Math.round(sumBudget)));
    } catch {
      // handled by fetchExpenses status
    }
  }

  async function fetchReports() {
    try {
      const res = await fetch(`${API_BASE}/api/reports`);
      if (!res.ok) return;
      const data = await res.json();
      setReportsInfo(data);
    } catch {
      // handled by fetchExpenses status
    }
  }

  async function fetchAutoInsights() {
    try {
      const res = await fetch(`${API_BASE}/api/reports/insights`);
      if (res.ok) {
        const data = await res.json();
        setInsights(data.insights);
      }
    } catch {
      // ignore if offline
    }
  }

  async function loadAllData() {
    setBackendStatus('loading');
    const ok = await fetchExpenses();
    if (ok) {
      fetchSettings();
      fetchReports();
      fetchAutoInsights();
    }
  }

  useEffect(() => {
    let timer;
    loadAllData().then(() => {
      // Retry once after 6s if backend is waking from Render free-tier cold start
      timer = setTimeout(async () => {
        setBackendStatus((curr) => {
          if (curr === 'error') {
            loadAllData();
          }
          return curr;
        });
      }, 6000);
    });
    return () => clearTimeout(timer);
  }, []);

  useEffect(() => {
    fetchExpenses();
  }, [filterCat, startDate, endDate]);

  const journalRows = useMemo(() => {
    return expenses
      .filter((tx) => {
        const matchCat = journalCat === 'All' || tx.category === journalCat;
        const q = globalSearch.trim().toLowerCase();
        const matchQ =
          !q ||
          tx.description.toLowerCase().includes(q) ||
          tx.category.toLowerCase().includes(q);
        return matchCat && matchQ;
      })
      .slice(0, 5);
  }, [expenses, journalCat, globalSearch]);

  const totalBudget = useMemo(() => {
    return Object.values(settingsData.budgets || {}).reduce((acc, v) => acc + Number(v || 0), 0);
  }, [settingsData.budgets]);

  const budgetUsedPct = useMemo(() => {
    if (!analytics || totalBudget <= 0) return 0;
    return Math.min(100, Math.round((analytics.monthly_expenses / totalBudget) * 100));
  }, [analytics, totalBudget]);

  async function handleQuickTotalBudget(e) {
    e.preventDefault();
    const total = Number(totalBudgetInput);
    if (!total || total <= 0) return;
    const weights = {
      Food: 0.22, Transport: 0.12, Shopping: 0.14, Education: 0.10,
      Entertainment: 0.06, Healthcare: 0.06, Bills: 0.12, Housing: 0.14, Others: 0.04,
    };
    const nextBudgets = {};
    for (const cat of categories) {
      nextBudgets[cat] = Math.round(total * (weights[cat] || 0.05));
    }
    setSettingsData((prev) => ({ ...prev, budgets: nextBudgets }));
    await fetch(`${API_BASE}/api/settings/budgets`, {
      method: 'PUT',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ budgets: nextBudgets }),
    });
    setFeedback({ text: `Monthly budget updated to ₹${total.toLocaleString('en-IN')}.`, isError: false });
    await fetchExpenses();
  }

  async function handleClassify() {
    setFeedback({ text: '', isError: false });
    setAiSuggestion(null);
    const res = await fetch(`${API_BASE}/api/expenses/classify`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        date: form.date,
        amount: form.amount,
        description: form.description,
        payment_method: form.payment_method,
        user_category: form.category,
        prompt_version: form.prompt_version,
      }),
    });
    const data = await res.json();
    if (!res.ok) {
      setFeedback({ text: data.detail || 'Classification failed', isError: true });
      return;
    }
    setAiSuggestion(data);
  }

  async function handleAddExpense(e) {
    e.preventDefault();
    setFeedback({ text: '', isError: false });
    const res = await fetch(`${API_BASE}/api/expenses`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(form),
    });
    const data = await res.json();
    if (!res.ok) {
      setFeedback({ text: data.detail || 'Failed to save expense', isError: true });
      return;
    }
    if (data.sync_error) {
      setFeedback({
        text: `Saved expense #${data.expense.id} (${data.expense.category}) to CSV, but Google Sheets sync failed: ${data.sync_error}`,
        isError: true,
      });
    } else {
      setFeedback({ text: `Saved expense #${data.expense.id} (${data.expense.category}).`, isError: false });
    }
    setForm({ date: getTodayISO(), amount: '', category: 'Food', description: '', payment_method: 'UPI', prompt_version: form.prompt_version });
    setAiSuggestion(null);
    await fetchExpenses();
    await fetchAutoInsights();
  }

  async function handleSaveEdit(id) {
    const res = await fetch(`${API_BASE}/api/expenses/${id}`, {
      method: 'PUT',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(editRow),
    });
    const data = await res.json();
    if (!res.ok) {
      setFeedback({ text: data.detail || 'Update failed', isError: true });
      return;
    }
    setEditingId(null);
    if (data.sync_error) {
      setFeedback({ text: `Updated expense #${id} in CSV, but Google Sheets sync failed: ${data.sync_error}`, isError: true });
    } else {
      setFeedback({ text: `Updated expense #${id}.`, isError: false });
    }
    await fetchExpenses();
    await fetchAutoInsights();
  }

  async function handleDelete(id) {
    const res = await fetch(`${API_BASE}/api/expenses/${id}`, { method: 'DELETE' });
    const data = await res.json();
    if (!res.ok) {
      setFeedback({ text: data.detail || 'Delete failed', isError: true });
      return;
    }
    if (data.sync_error) {
      setFeedback({ text: `Deleted expense #${id} from CSV, but Google Sheets sync failed: ${data.sync_error}`, isError: true });
    } else {
      setFeedback({ text: `Deleted expense #${id}.`, isError: false });
    }
    await fetchExpenses();
    await fetchAutoInsights();
  }

  async function handleGenerateInsights() {
    setInsightsDecision('');
    setEditingSummary(false);
    setAnalyzing(true);
    setAnalysisError('');
    try {
      await fetchExpenses();
      const res = await fetch(`${API_BASE}/api/reports/insights`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({}),
      });
      const data = await res.json();
      if (!res.ok) {
        throw new Error(data.detail || 'Failed to run AI analysis.');
      }
      if (data.summary) setAnalytics(data.summary);
      setInsights(data.insights);
    } catch (err) {
      setAnalysisError(err.message || 'Unable to connect to the analysis service.');
    } finally {
      setAnalyzing(false);
    }
  }

  async function handleGenerateMonthlyPreview() {
    setFeedback({ text: '', isError: false });
    setReportPreview(null);
    const res = await fetch(`${API_BASE}/api/reports/generate`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ force_manual: true, allow_overwrite: allowOverwrite }),
    });
    const data = await res.json();
    if (data.status === 'PENDING_REVIEW') {
      setReportPreview(data);
    } else {
      setFeedback({ text: data.message || `Status: ${data.status}`, isError: data.status !== 'GENERATED' });
    }
  }

  async function handleAcceptInsights() {
    if (!insights || !analytics) return;
    setEditingSummary(false);
    setInsightsDecision('ACCEPTED');
    const month = analytics.active_month || new Date().toISOString().slice(0, 7);
    try {
      const res = await fetch(`${API_BASE}/api/reports/accept`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          month,
          insights,
          mode: 'On-Demand',
          allow_overwrite: true,
        }),
      });
      const data = await res.json();
      if (res.ok && data.status === 'GENERATED') {
        setFeedback({
          text: `AI observations accepted & Monthly PDF report compiled for ${data.month} (${data.pdf_filename}).`,
          isError: false,
        });
        await fetchReports();
      }
    } catch {
      // ignore
    }
  }

  async function handleAcceptMonthlyReport() {
    if (!reportPreview) return;
    try {
      const res = await fetch(`${API_BASE}/api/reports/accept`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          month: reportPreview.month,
          insights: reportPreview.insights,
          mode: reportPreview.mode,
          allow_overwrite: allowOverwrite,
        }),
      });
      const data = await res.json();
      if (!res.ok || data.status !== 'GENERATED') {
        setFeedback({ text: data.detail || data.message || `Report error: ${data.status}`, isError: true });
        return;
      }
      setReportPreview(null);
      setFeedback({ text: `Monthly PDF report compiled for ${data.month} (${data.pdf_filename}).`, isError: false });
      await fetchReports();
    } catch (err) {
      setFeedback({ text: `Failed to save PDF report: ${err.message}`, isError: true });
    }
  }

  async function handleSaveBudgets() {
    await fetch(`${API_BASE}/api/settings/budgets`, {
      method: 'PUT',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ budgets: settingsData.budgets }),
    });
    setFeedback({ text: 'Monthly budgets updated.', isError: false });
    await fetchExpenses();
  }

  // Standalone RELife-style Landing Page
  if (page === 'landing') {
    return (
      <div className={darkMode ? 'dark' : ''}>
        <div className="min-h-screen bg-[#fafafa] text-[#111827] dark:bg-slate-950 dark:text-slate-100">
          <header className="sticky top-0 z-50 bg-[#fafafae6] dark:bg-slate-950/90 backdrop-blur-lg border-b border-[#f0f0f0] dark:border-slate-800">
            <div className="max-w-[1240px] mx-auto px-6 py-4 flex items-center justify-between">
              <div className="flex items-center gap-2.5">
                <div className="w-7 h-7 rounded-lg bg-[#111111] grid grid-cols-2 gap-1 p-1.5">
                  <span className="w-1.5 h-1.5 rounded-full bg-white" />
                  <span className="w-1.5 h-1.5 rounded-full bg-white" />
                  <span className="w-1.5 h-1.5 rounded-full bg-white" />
                  <span className="w-1.5 h-1.5 rounded-full bg-[#facc15]" />
                </div>
                <span className="font-extrabold text-base tracking-tight">FinAI</span>
              </div>
              <nav className="hidden md:flex items-center gap-8 text-sm font-medium text-[#4b5563] dark:text-slate-400">
                <button onClick={() => setPage('dashboard')} className="hover:text-[#111827]">Dashboard</button>
                <button onClick={() => setPage('add')} className="hover:text-[#111827]">Add Expense</button>
                <button onClick={() => setPage('insights')} className="hover:text-[#111827]">AI Insights</button>
                <button onClick={() => setPage('reports')} className="hover:text-[#111827]">Reporting</button>
              </nav>
              <button
                onClick={() => setPage('dashboard')}
                className="rounded-full bg-[#111111] text-white px-5 py-2 text-sm font-semibold hover:opacity-90"
              >
                Open App
              </button>
            </div>
          </header>

          <section className="relative max-w-[1240px] mx-auto px-6 pt-20 pb-24 min-h-[580px] flex flex-col items-center justify-center text-center">
            <div className="hidden lg:block absolute left-8 top-14 -rotate-3 w-48 p-4 rounded-xl bg-[#fef08a] text-[#713f12] text-left shadow-md">
              <div className="w-2 h-2 rounded-full bg-[#111827] mx-auto mb-2" />
              <div className="text-xs font-bold mb-1">Daily Note</div>
              <p className="text-[11px]">Track food, transport, shopping &amp; monthly budgets with Gemini AI.</p>
            </div>

            <div className="hidden lg:block absolute right-8 top-16 w-56 p-4 rounded-2xl bg-white border border-[#ededf0] text-left shadow-md">
              <div className="text-[11px] font-bold text-[#6b7280] uppercase mb-1">Budget Alert</div>
              <div className="text-xs font-bold">Monthly Limit Check</div>
              <span className="inline-block mt-2 px-2.5 py-0.5 rounded-full bg-[#fbf3db] text-[#8a5b00] text-[11px] font-semibold">
                Active Tracking
              </span>
            </div>

            <h1 className="text-4xl sm:text-6xl font-extrabold leading-[1.12] tracking-[-0.035em] max-w-3xl">
              Track, classify, and save
              <span className="block text-[#6b7280] font-bold">all in one place</span>
            </h1>
            <p className="mt-5 text-base sm:text-lg text-[#4b5563] dark:text-slate-400 max-w-[540px]">
              Built for students and working professionals. Enter your monthly budget below to launch your personal finance workspace.
            </p>
            <form
              onSubmit={async (e) => {
                await handleQuickTotalBudget(e);
                setPage('dashboard');
              }}
              className="mt-8 flex flex-col sm:flex-row items-center gap-3 w-full max-w-md"
            >
              <input
                type="number"
                min="100"
                value={totalBudgetInput}
                onChange={(e) => setTotalBudgetInput(e.target.value)}
                placeholder="Your Monthly Budget (₹)"
                className="w-full sm:flex-1 px-4 py-3.5 rounded-xl border border-[#e5e7eb] bg-white dark:bg-slate-900 text-sm font-mono"
                required
              />
              <button
                type="submit"
                className="w-full sm:w-auto px-7 py-3.5 rounded-xl bg-[#111111] text-white text-sm font-bold whitespace-nowrap"
              >
                Set Budget &amp; Start
              </button>
            </form>
          </section>
        </div>
      </div>
    );
  }

  return (
    <div className={darkMode ? 'dark' : ''}>
      <div className="min-h-screen flex bg-[#fafafa] text-[#111827] dark:bg-slate-950 dark:text-slate-100">
        {/* Exact RELife Sidebar (No Top Header Bar) */}
        <aside className="w-60 shrink-0 border-r border-[#ededf0] dark:border-slate-800 bg-white dark:bg-slate-900 p-4 flex flex-col justify-between">
          <div>
            {/* RELife Logo */}
            <button onClick={() => setPage('landing')} className="flex items-center gap-2.5 px-2 mb-5 text-left">
              <div className="w-7 h-7 rounded-lg bg-[#111111] grid grid-cols-2 gap-1 p-1.5 shrink-0">
                <span className="w-1.5 h-1.5 rounded-full bg-white" />
                <span className="w-1.5 h-1.5 rounded-full bg-white" />
                <span className="w-1.5 h-1.5 rounded-full bg-white" />
                <span className="w-1.5 h-1.5 rounded-full bg-[#facc15]" />
              </div>
              <span className="font-extrabold text-base tracking-tight">FinAI</span>
            </button>

            {/* Sidebar Search */}
            <div className="relative mb-5">
              <Search size={14} className="absolute left-3 top-2.5 text-[#9ca3af]" />
              <input
                type="text"
                value={globalSearch}
                onChange={(e) => setGlobalSearch(e.target.value)}
                placeholder="Search"
                className="w-full pl-8 pr-3 py-2 rounded-xl border border-[#ededf0] dark:border-slate-700 bg-[#fafafa] dark:bg-slate-800 text-xs"
              />
            </div>

            {/* Full-Pill Nav Items */}
            <nav className="space-y-1">
              {NAV_ITEMS.map((item) => {
                const Icon = item.icon;
                const active = page === item.id;
                return (
                  <button
                    key={item.id}
                    onClick={() => {
                      setFeedback({ text: '', isError: false });
                      setPage(item.id);
                    }}
                    className={`w-full flex items-center gap-3 px-4 py-2.5 rounded-full text-sm font-medium transition ${
                      active
                        ? 'bg-[#111111] text-white dark:bg-white dark:text-slate-900'
                        : 'text-[#4b5563] dark:text-slate-400 hover:bg-[#f6f7f9] dark:hover:bg-slate-800'
                    }`}
                  >
                    <Icon size={16} className="shrink-0" />
                    <span>{item.label}</span>
                  </button>
                );
              })}
            </nav>
          </div>

          <div className="space-y-3 pt-4 border-t border-[#ededf0] dark:border-slate-800">
            <button
              onClick={() => setDarkMode(!darkMode)}
              className="w-full flex items-center gap-2 px-3 py-2 rounded-xl text-xs font-medium text-[#4b5563] dark:text-slate-300 hover:bg-[#f6f7f9] dark:hover:bg-slate-800"
            >
              {darkMode ? <Sun size={14} /> : <Moon size={14} />}
              <span>{darkMode ? 'Light Theme' : 'Dark Theme'}</span>
            </button>
            <div className="flex items-center gap-2.5 px-2">
              <div className="w-8 h-8 rounded-full bg-[#374151] text-white text-xs font-bold flex items-center justify-center">
                A
              </div>
              <div className="leading-tight">
                <div className="text-xs font-bold">Ankitraj</div>
                <div className="text-[11px] text-[#9ca3af]">Personal Finance</div>
              </div>
            </div>
          </div>
        </aside>

        {/* Main RELife Canvas */}
        <main className="flex-1 p-8 overflow-y-auto">
          {feedback.text && (
            <div
              className={`mb-5 px-4 py-2.5 rounded-xl border text-sm ${
                feedback.isError
                  ? 'bg-rose-50 dark:bg-rose-950 border-rose-200 text-rose-700'
                  : 'bg-[#edf3ec] border-[#cde0cb] text-[#2d5e34]'
              }`}
            >
              {feedback.text}
            </div>
          )}

          {/* PAGE: DASHBOARD (Exact RELife 2-Column Home Layout + AI Financial Analysis) */}
          {page === 'dashboard' && !analytics && (
            <div className="p-6 rounded-2xl bg-white dark:bg-slate-900 border border-[#ededf0] dark:border-slate-800 space-y-3">
              <div className="font-bold text-base">
                {backendStatus === 'loading' ? 'Connecting to backend...' : 'Backend server is waking up or unreachable'}
              </div>
              <p className="text-xs text-[#6b7280]">
                {backendStatus === 'loading'
                  ? 'Loading your verified expense records and AI financial analysis.'
                  : 'If deployed on Render Free Tier, the server may take 30–50 seconds to wake up on the first request.'}
              </p>
              <button
                onClick={loadAllData}
                className="px-4 py-2 rounded-full bg-[#111111] text-white text-xs font-bold"
              >
                Retry Connection
              </button>
            </div>
          )}
          {page === 'dashboard' && analytics && (
            <div className="space-y-8">
            <div className="grid grid-cols-1 lg:grid-cols-12 gap-8">
              {/* Left 7 Columns */}
              <div className="lg:col-span-7 space-y-6">
                <div>
                  <div className="text-sm text-[#9ca3af] font-medium">Hello, Ankitraj!</div>
                  <h1 className="text-3xl font-extrabold tracking-tight mt-0.5">
                    You&apos;ve spent ₹{analytics.monthly_expenses.toLocaleString('en-IN')} this month
                  </h1>
                </div>

                <div className="relative">
                  <Search size={15} className="absolute left-3.5 top-3 text-[#9ca3af]" />
                  <input
                    type="text"
                    value={globalSearch}
                    onChange={(e) => setGlobalSearch(e.target.value)}
                    placeholder="Search expenses..."
                    className="w-full pl-10 pr-4 py-2.5 rounded-2xl bg-[#f3f4f6] dark:bg-slate-900 text-sm outline-none"
                  />
                </div>

                <div>
                  <div className="font-bold text-base mb-2">Recent expenses</div>
                  <div className="flex gap-5 text-xs font-semibold mb-4">
                    {['All', 'Food', 'Transport', 'Shopping', 'Bills'].map((c) => (
                      <button
                        key={c}
                        onClick={() => setJournalCat(c)}
                        className={journalCat === c ? 'text-[#eab308]' : 'text-[#9ca3af] hover:text-[#111827]'}
                      >
                        {c}
                      </button>
                    ))}
                  </div>

                  {/* Signature RELife Gold Hero Card */}
                  <div className="p-6 rounded-2xl bg-[#f6c324] text-[#111827] space-y-4">
                    <div className="flex items-start gap-3">
                      <div className="w-6 h-6 rounded-full bg-[#111111] text-white flex items-center justify-center shrink-0 mt-0.5">
                        <Check size={14} />
                      </div>
                      <div>
                        <div className="font-extrabold text-base">
                          {analytics.monthly_transaction_count} expenses tracked in {analytics.active_month}
                        </div>
                        <p className="text-xs text-[#422006] mt-1">
                          {insights?.monthly_summary || `Top category is ${analytics.top_category} (${analytics.top_category_pct}%).`}
                        </p>
                      </div>
                    </div>
                    <div className="flex flex-wrap gap-3">
                      <button
                        onClick={() => setPage('add')}
                        className="px-4 py-2 rounded-full bg-[#111111] text-white text-xs font-bold inline-flex items-center gap-1.5"
                      >
                        <Plus size={14} /> Add Expense
                      </button>
                      <button
                        onClick={() => setPage('transactions')}
                        className="px-4 py-2 rounded-full bg-[#e5b31a] text-[#111827] text-xs font-bold"
                      >
                        View All Expenses
                      </button>
                    </div>
                  </div>

                  {/* Clean Expense Rows */}
                  <div className="mt-4 space-y-2.5">
                    {journalRows.map((tx) => (
                      <div key={tx.id} className="p-4 rounded-2xl bg-white dark:bg-slate-900 border border-[#ededf0] dark:border-slate-800 flex items-center justify-between">
                        <div>
                          <div className="font-semibold text-sm">{tx.description}</div>
                          <div className="text-xs text-[#9ca3af]">{tx.date} · {tx.category} · {tx.payment_method}</div>
                        </div>
                        <div className="font-mono font-bold text-sm">₹{Number(tx.amount).toLocaleString('en-IN')}</div>
                      </div>
                    ))}
                  </div>
                </div>
              </div>

              {/* Right 5 Columns */}
              <div className="lg:col-span-5 space-y-5">
                {/* Quick Budget Card */}
                <form onSubmit={handleQuickTotalBudget} className="p-5 rounded-2xl bg-white dark:bg-slate-900 border border-[#ededf0] dark:border-slate-800 flex items-center justify-between gap-3">
                  <div className="flex-1">
                    <div className="font-bold text-sm">Monthly Budget ({budgetUsedPct}% used)</div>
                    <div className="text-xs text-[#9ca3af]">Target: ₹{totalBudget.toLocaleString('en-IN')}</div>
                    <input
                      type="number"
                      min="100"
                      value={totalBudgetInput}
                      onChange={(e) => setTotalBudgetInput(e.target.value)}
                      className="mt-2 w-full px-3 py-1.5 rounded-xl border border-[#ededf0] dark:border-slate-700 bg-[#fafafa] dark:bg-slate-800 text-xs font-mono"
                    />
                  </div>
                  <button type="submit" className="w-10 h-10 rounded-xl bg-[#f6c324] text-[#111827] font-bold flex items-center justify-center shrink-0">
                    <Check size={16} />
                  </button>
                </form>

                {/* Gold Highlight Card */}
                <div className="p-5 rounded-2xl bg-[#f6c324] text-[#111827] flex items-center justify-between">
                  <div>
                    <div className="font-bold text-sm">AI Savings Insight</div>
                    <div className="text-xs text-[#422006] mt-0.5">
                      {insights?.saving_suggestions?.[0]?.action || 'Review AI savings suggestions'}
                    </div>
                  </div>
                  <button
                    onClick={() => setPage('insights')}
                    className="w-8 h-8 rounded-full bg-[#111111] text-white flex items-center justify-center shrink-0"
                  >
                    <Plus size={14} />
                  </button>
                </div>

                {/* White Summary Card */}
                <div className="p-5 rounded-2xl bg-white dark:bg-slate-900 border border-[#ededf0] dark:border-slate-800 flex items-center justify-between">
                  <div>
                    <div className="font-bold text-sm">Monthly Report</div>
                    <div className="text-xs text-[#9ca3af]">Compile &amp; download PDF digest</div>
                  </div>
                  <button
                    onClick={() => setPage('reports')}
                    className="px-3.5 py-1.5 rounded-full bg-[#111111] text-white text-xs font-bold"
                  >
                    Report
                  </button>
                </div>

                {/* Mini Recharts Spending Chart */}
                <div className="p-5 rounded-2xl bg-white dark:bg-slate-900 border border-[#ededf0] dark:border-slate-800">
                  <div className="font-bold text-sm mb-3">Budget vs Actual</div>
                  <div className="h-44">
                    <ResponsiveContainer>
                      <BarChart data={analytics.budget_comparison.slice(0, 5)}>
                        <XAxis dataKey="category" fontSize={11} />
                        <Tooltip formatter={(v) => `₹${v}`} />
                        <Bar dataKey="budget" fill="#e5e7eb" radius={[4, 4, 0, 0]} />
                        <Bar dataKey="actual" fill="#111111" radius={[4, 4, 0, 0]} />
                      </BarChart>
                    </ResponsiveContainer>
                  </div>
                </div>
              </div>
            </div>

            {/* Clearly Visible AI Financial Analysis Section on Dashboard */}
            <section className="p-6 rounded-2xl bg-white dark:bg-slate-900 border border-[#ededf0] dark:border-slate-800 space-y-5">
              <div className="flex flex-wrap items-center justify-between gap-3">
                <div>
                  <div className="flex flex-wrap items-center gap-2">
                    <h2 className="text-xl font-extrabold tracking-tight">AI Financial Analysis</h2>
                    {insights && (
                      <span
                        className={`px-2.5 py-0.5 rounded-full text-[11px] font-bold ${
                          insights.is_gemini
                            ? 'bg-[#edf3ec] text-[#2d5e34]'
                            : 'bg-[#f3f4f6] dark:bg-slate-800 text-[#4b5563] dark:text-slate-300'
                        }`}
                      >
                        {insights.ai_source || 'Rule-Based Analysis'}
                      </span>
                    )}
                  </div>
                  <p className="text-xs text-[#6b7280] mt-1">
                    Pandas computes verified totals &amp; ratios; Gemini interprets your actual expense records.
                  </p>
                </div>
                <div className="flex items-center gap-2">
                  <button
                    onClick={handleGenerateInsights}
                    disabled={analyzing}
                    className="px-4 py-2 rounded-full bg-[#111111] text-white text-xs font-bold inline-flex items-center gap-1.5 disabled:opacity-60"
                  >
                    <Sparkles size={14} /> {analyzing ? 'Analysing...' : 'Analyse My Expenses'}
                  </button>
                  <button
                    onClick={() => setPage('insights')}
                    className="px-4 py-2 rounded-full border border-[#ededf0] dark:border-slate-700 text-xs font-semibold"
                  >
                    Full AI Insights
                  </button>
                </div>
              </div>

              {analysisError && (
                <div className="px-4 py-2.5 rounded-xl bg-rose-50 dark:bg-rose-950 border border-rose-200 text-rose-700 text-xs">
                  {analysisError}
                </div>
              )}

              {insights && !insights.is_gemini && insights.ai_notice && (
                <div className="px-4 py-2.5 rounded-xl bg-amber-50 dark:bg-amber-950/40 border border-amber-200 dark:border-amber-800 text-amber-800 dark:text-amber-200 text-xs">
                  {insights.ai_notice}
                </div>
              )}

              {analytics.monthly_transaction_count === 0 ? (
                <div className="p-4 rounded-xl bg-[#fafafa] dark:bg-slate-800 text-xs text-[#6b7280]">
                  No expenses recorded for {analytics.active_month || 'this month'} yet. Add expenses to generate AI financial analysis.
                </div>
              ) : (
                <div className="space-y-4">
                  {/* AI Monthly Spending Summary */}
                  <div className="p-4 rounded-xl bg-[#fafafa] dark:bg-slate-800 border border-[#ededf0] dark:border-slate-700">
                    <div className="text-xs font-bold uppercase text-[#9ca3af]">AI Monthly Spending Summary</div>
                    <p className="text-sm mt-1 text-[#111827] dark:text-slate-100">
                      {insights?.monthly_summary || 'Click "Analyse My Expenses" to generate your AI summary.'}
                    </p>
                  </div>

                  {/* Key Metrics Row */}
                  <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
                    <div className="p-4 rounded-xl border border-[#ededf0] dark:border-slate-800">
                      <div className="text-xs font-bold uppercase text-[#9ca3af]">Total &amp; Monthly Spend</div>
                      <div className="text-lg font-extrabold font-mono mt-1">
                        ₹{analytics.monthly_expenses.toLocaleString('en-IN')}
                      </div>
                      <div className="text-xs text-[#6b7280] mt-0.5">
                        All-time: ₹{analytics.total_expenses.toLocaleString('en-IN')} ({analytics.monthly_transaction_count} tx this month)
                      </div>
                    </div>

                    <div className="p-4 rounded-xl border border-[#ededf0] dark:border-slate-800">
                      <div className="text-xs font-bold uppercase text-[#9ca3af]">Highest Spending Category</div>
                      <div className="text-lg font-extrabold mt-1">{analytics.top_category}</div>
                      <div className="text-xs text-[#6b7280] mt-0.5">
                        ₹{analytics.top_category_amount.toLocaleString('en-IN')} ({analytics.top_category_pct}% of monthly spend)
                      </div>
                    </div>

                    <div className="p-4 rounded-xl border border-[#ededf0] dark:border-slate-800">
                      <div className="text-xs font-bold uppercase text-[#9ca3af]">Major Categories</div>
                      <div className="text-xs mt-1.5 space-y-1">
                        {(analytics.category_breakdown || []).slice(0, 3).map((c) => (
                          <div key={c.category} className="flex justify-between">
                            <span className="font-semibold">{c.category}</span>
                            <span className="font-mono">₹{c.amount.toLocaleString('en-IN')} ({c.percentage}%)</span>
                          </div>
                        ))}
                      </div>
                    </div>
                  </div>

                  {/* Patterns & Unusual Expenses */}
                  <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                    <div className="p-4 rounded-xl bg-[#fafafa] dark:bg-slate-800 border border-[#ededf0] dark:border-slate-700">
                      <div className="text-xs font-bold uppercase text-[#9ca3af] mb-2">Spending Patterns &amp; Observations</div>
                      <ul className="space-y-1.5 text-xs text-[#374151] dark:text-slate-300 list-disc pl-4">
                        {(insights?.spending_patterns || []).map((p, idx) => (
                          <li key={idx}>{p}</li>
                        ))}
                      </ul>
                    </div>

                    <div className="p-4 rounded-xl bg-[#fafafa] dark:bg-slate-800 border border-[#ededf0] dark:border-slate-700">
                      <div className="text-xs font-bold uppercase text-[#9ca3af] mb-2">Unusual or High Expenses</div>
                      <ul className="space-y-1.5 text-xs text-[#374151] dark:text-slate-300 list-disc pl-4">
                        {(insights?.unusual_spending || ['None detected']).map((u, idx) => (
                          <li key={idx}>{u}</li>
                        ))}
                      </ul>
                    </div>
                  </div>

                  {/* Personalised Saving Recommendations */}
                  <div>
                    <div className="text-xs font-bold uppercase text-[#9ca3af] mb-2">Personalised Saving Recommendations</div>
                    <div className="grid grid-cols-1 md:grid-cols-3 gap-3">
                      {(insights?.saving_suggestions || []).map((s, i) => (
                        <div key={i} className="p-4 rounded-xl bg-[#f6c324]/15 border border-[#f6c324]/40 text-xs">
                          <div className="font-bold text-sm">{s.target_category}</div>
                          <p className="text-[#4b5563] dark:text-slate-300 mt-1">{s.action}</p>
                          <div className="mt-2 font-mono font-bold">Est. Save: ₹{s.estimated_monthly_saving}/mo</div>
                        </div>
                      ))}
                    </div>
                  </div>
                </div>
              )}
            </section>
            </div>
          )}

          {/* PAGE: ADD EXPENSE (RELife Sprint-Board Style) */}
          {page === 'add' && (
            <div className="space-y-6">
              <div className="flex justify-between items-center">
                <div>
                  <div className="text-xs text-[#9ca3af]">Expense Intake</div>
                  <h2 className="text-2xl font-extrabold tracking-tight">Add Expense</h2>
                </div>
              </div>

              <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
                <form onSubmit={handleAddExpense} className="lg:col-span-7 p-6 rounded-2xl bg-white dark:bg-slate-900 border border-[#ededf0] dark:border-slate-800 space-y-4">
                  <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
                    <div>
                      <label className="block text-xs font-semibold mb-1">Date</label>
                      <input type="date" value={form.date} onChange={(e) => setForm({ ...form, date: e.target.value })} className="w-full px-3 py-2 rounded-xl border border-[#ededf0] dark:border-slate-700 bg-[#fafafa] dark:bg-slate-800 text-sm" required />
                    </div>
                    <div>
                      <label className="block text-xs font-semibold mb-1">Amount (₹)</label>
                      <input type="number" step="0.01" placeholder="250" value={form.amount} onChange={(e) => setForm({ ...form, amount: e.target.value })} className="w-full px-3 py-2 rounded-xl border border-[#ededf0] dark:border-slate-700 bg-[#fafafa] dark:bg-slate-800 text-sm font-mono" required />
                    </div>
                  </div>
                  <div>
                    <label className="block text-xs font-semibold mb-1">Description</label>
                    <input type="text" placeholder="e.g. Uber Auto to Campus Gate 2" value={form.description} onChange={(e) => setForm({ ...form, description: e.target.value })} className="w-full px-3 py-2 rounded-xl border border-[#ededf0] dark:border-slate-700 bg-[#fafafa] dark:bg-slate-800 text-sm" required />
                  </div>
                  <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
                    <div>
                      <label className="block text-xs font-semibold mb-1">Category</label>
                      <select value={form.category} onChange={(e) => setForm({ ...form, category: e.target.value })} className="w-full px-3 py-2 rounded-xl border border-[#ededf0] dark:border-slate-700 bg-white dark:bg-slate-900 text-sm">
                        {categories.map((c) => <option key={c} value={c}>{c}</option>)}
                      </select>
                    </div>
                    <div>
                      <label className="block text-xs font-semibold mb-1">Payment</label>
                      <select value={form.payment_method} onChange={(e) => setForm({ ...form, payment_method: e.target.value })} className="w-full px-3 py-2 rounded-xl border border-[#ededf0] dark:border-slate-700 bg-white dark:bg-slate-900 text-sm">
                        {['UPI', 'Credit Card', 'Debit Card', 'Cash', 'Net Banking'].map((p) => <option key={p} value={p}>{p}</option>)}
                      </select>
                    </div>
                    <div>
                      <label className="block text-xs font-semibold mb-1">Prompt</label>
                      <select value={form.prompt_version} onChange={(e) => setForm({ ...form, prompt_version: e.target.value })} className="w-full px-3 py-2 rounded-xl border border-[#ededf0] dark:border-slate-700 bg-white dark:bg-slate-900 text-sm">
                        <option value="v1">v1 (Basic)</option>
                        <option value="v2">v2 (Few-Shot)</option>
                        <option value="v3">v3 (Structured)</option>
                      </select>
                    </div>
                  </div>
                  <div className="flex gap-3 pt-2">
                    <button type="button" onClick={handleClassify} className="px-4 py-2.5 rounded-full bg-[#f6c324] text-[#111827] text-xs font-bold inline-flex items-center gap-1.5">
                      <Sparkles size={14} /> Suggest Category
                    </button>
                    <button type="submit" className="px-5 py-2.5 rounded-full bg-[#111111] text-white text-xs font-bold inline-flex items-center gap-1.5">
                      <Plus size={14} /> Save Expense
                    </button>
                  </div>
                </form>

                <div className="lg:col-span-5 space-y-4">
                  <div className="p-6 rounded-2xl bg-[#111111] text-white">
                    <div className="text-xs font-bold text-[#facc15] uppercase tracking-wider">+ AI Classification</div>
                    <div className="text-base font-bold mt-2">
                      {aiSuggestion ? `Suggested: ${aiSuggestion.suggested_category}` : 'Ready to classify'}
                    </div>
                    <p className="text-xs text-[#9ca3af] mt-1">
                      {aiSuggestion ? aiSuggestion.reason : 'Click "Suggest Category" to classify with Gemini before saving.'}
                    </p>
                    {aiSuggestion && (
                      <div className="mt-4 flex gap-2">
                        <button type="button" onClick={() => setForm((prev) => ({ ...prev, category: aiSuggestion.suggested_category }))} className="px-3.5 py-1.5 rounded-full bg-[#f6c324] text-[#111827] text-xs font-bold">
                          Accept ({aiSuggestion.suggested_category})
                        </button>
                        <button type="button" onClick={() => setAiSuggestion(null)} className="px-3.5 py-1.5 rounded-full bg-white/10 text-white text-xs font-semibold">
                          Keep ({form.category})
                        </button>
                      </div>
                    )}
                  </div>
                </div>
              </div>
            </div>
          )}

          {/* PAGE: TRANSACTIONS */}
          {page === 'transactions' && (
            <div className="space-y-5">
              <div className="flex flex-wrap justify-between items-center gap-3">
                <div>
                  <div className="text-xs text-[#9ca3af]">Spreadsheet Sync</div>
                  <h2 className="text-2xl font-extrabold tracking-tight">Expenses</h2>
                </div>
                <div className="flex flex-wrap gap-2">
                  <input type="date" value={startDate} onChange={(e) => setStartDate(e.target.value)} className="px-3 py-1.5 rounded-xl border border-[#ededf0] bg-white dark:bg-slate-900 text-xs" />
                  <input type="date" value={endDate} onChange={(e) => setEndDate(e.target.value)} className="px-3 py-1.5 rounded-xl border border-[#ededf0] bg-white dark:bg-slate-900 text-xs" />
                  <select value={filterCat} onChange={(e) => setFilterCat(e.target.value)} className="px-3 py-1.5 rounded-xl border border-[#ededf0] bg-white dark:bg-slate-900 text-xs">
                    <option value="All">All Categories</option>
                    {categories.map((c) => <option key={c} value={c}>{c}</option>)}
                  </select>
                </div>
              </div>

              <div className="p-5 rounded-2xl bg-white dark:bg-slate-900 border border-[#ededf0] dark:border-slate-800 overflow-x-auto">
                <table className="w-full text-sm">
                  <thead>
                    <tr className="text-left border-b border-[#ededf0] dark:border-slate-800 text-[#9ca3af] text-xs uppercase">
                      <th className="py-2">Date</th><th>Amount</th><th>Category</th><th>Description</th><th>Payment</th><th>Actions</th>
                    </tr>
                  </thead>
                  <tbody>
                    {expenses.map((tx) => (
                      <tr key={tx.id} className="border-b border-[#f3f4f6] dark:border-slate-800/60">
                        {editingId === tx.id ? (
                          <>
                            <td className="py-2"><input type="date" value={editRow.date} onChange={(e) => setEditRow({ ...editRow, date: e.target.value })} className="px-2 py-1 border rounded bg-transparent" /></td>
                            <td><input type="number" value={editRow.amount} onChange={(e) => setEditRow({ ...editRow, amount: e.target.value })} className="w-24 px-2 py-1 border rounded bg-transparent" /></td>
                            <td>
                              <select value={editRow.category} onChange={(e) => setEditRow({ ...editRow, category: e.target.value })} className="px-2 py-1 border rounded bg-white dark:bg-slate-900">
                                {categories.map((c) => <option key={c} value={c}>{c}</option>)}
                              </select>
                            </td>
                            <td><input type="text" value={editRow.description} onChange={(e) => setEditRow({ ...editRow, description: e.target.value })} className="px-2 py-1 border rounded bg-transparent" /></td>
                            <td>
                              <select value={editRow.payment_method} onChange={(e) => setEditRow({ ...editRow, payment_method: e.target.value })} className="px-2 py-1 border rounded bg-white dark:bg-slate-900">
                                {['UPI', 'Credit Card', 'Debit Card', 'Cash', 'Net Banking'].map((p) => <option key={p} value={p}>{p}</option>)}
                              </select>
                            </td>
                            <td className="flex gap-2 py-2">
                              <button onClick={() => handleSaveEdit(tx.id)} className="text-emerald-600"><Check size={16} /></button>
                              <button onClick={() => setEditingId(null)} className="text-[#9ca3af]"><X size={16} /></button>
                            </td>
                          </>
                        ) : (
                          <>
                            <td className="py-3">{tx.date}</td>
                            <td className="font-mono font-bold">₹{Number(tx.amount).toLocaleString('en-IN')}</td>
                            <td>{tx.category}</td>
                            <td>{tx.description}</td>
                            <td>{tx.payment_method}</td>
                            <td className="flex gap-3 py-3">
                              <button onClick={() => { setEditingId(tx.id); setEditRow(tx); }}><Pencil size={15} /></button>
                              <button onClick={() => handleDelete(tx.id)} className="text-rose-600"><Trash2 size={15} /></button>
                            </td>
                          </>
                        )}
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>
          )}

          {/* PAGE: AI INSIGHTS (A. Spending Analysis, B. AI Observations, C. Smart Saving Recommendations) */}
          {page === 'insights' && (
            <div className="space-y-6">
              <div className="flex flex-wrap justify-between items-center gap-3">
                <div>
                  <div className="flex flex-wrap items-center gap-2">
                    <div className="text-xs text-[#9ca3af]">Spending Intelligence</div>
                    {insights && (
                      <span
                        className={`px-2.5 py-0.5 rounded-full text-[11px] font-bold ${
                          insights.is_gemini
                            ? 'bg-[#edf3ec] text-[#2d5e34]'
                            : 'bg-[#f3f4f6] dark:bg-slate-800 text-[#4b5563] dark:text-slate-300'
                        }`}
                      >
                        {insights.ai_source || 'Rule-Based Analysis'}
                      </span>
                    )}
                  </div>
                  <h2 className="text-2xl font-extrabold tracking-tight">AI Insights</h2>
                </div>
                <button
                  onClick={handleGenerateInsights}
                  disabled={analyzing}
                  className="px-4 py-2 rounded-full bg-[#111111] text-white text-xs font-bold inline-flex items-center gap-1.5 disabled:opacity-60"
                >
                  <Sparkles size={14} /> {analyzing ? 'Analysing...' : 'Analyse My Expenses'}
                </button>
              </div>

              {analysisError && (
                <div className="px-4 py-2.5 rounded-xl bg-rose-50 dark:bg-rose-950 border border-rose-200 text-rose-700 text-xs">
                  {analysisError}
                </div>
              )}

              {insights && !insights.is_gemini && insights.ai_notice && (
                <div className="px-4 py-2.5 rounded-xl bg-amber-50 dark:bg-amber-950/40 border border-amber-200 dark:border-amber-800 text-amber-800 dark:text-amber-200 text-xs">
                  {insights.ai_notice}
                </div>
              )}

              {/* RELife 3-Card Bento Row: White / Black / Gold */}
              <div className="grid grid-cols-1 md:grid-cols-3 gap-5">
                <div className="p-6 rounded-2xl bg-white dark:bg-slate-900 border border-[#ededf0] dark:border-slate-800">
                  <div className="text-xs font-bold uppercase text-[#9ca3af]">Budget Used</div>
                  <div className="text-3xl font-extrabold mt-2">{budgetUsedPct}%</div>
                  <div className="text-xs text-[#6b7280] mt-1">{insights?.ai_source || 'Rule-Based Analysis'}</div>
                </div>
                <div className="p-6 rounded-2xl bg-[#111111] text-white">
                  <div className="text-xs font-bold uppercase text-[#9ca3af]">Monthly Spend</div>
                  <div className="text-3xl font-extrabold mt-2">
                    ₹{analytics ? analytics.monthly_expenses.toLocaleString('en-IN') : 0}
                  </div>
                  <div className="text-xs text-[#9ca3af] mt-1">Top: {analytics?.top_category || 'None'}</div>
                </div>
                <div className="p-6 rounded-2xl bg-[#f6c324] text-[#111827]">
                  <div className="text-xs font-bold uppercase text-[#422006]">Top Saving Action</div>
                  <div className="text-base font-extrabold mt-2">
                    {insights?.saving_suggestions?.[0]?.target_category || 'Budget'}
                  </div>
                  <div className="text-xs text-[#422006] mt-1">
                    Save ~₹{insights?.saving_suggestions?.[0]?.estimated_monthly_saving || 0}/mo
                  </div>
                </div>
              </div>

              {!analytics || analytics.monthly_transaction_count === 0 ? (
                <div className="p-6 rounded-2xl bg-white dark:bg-slate-900 border border-[#ededf0] dark:border-slate-800 text-sm text-[#6b7280]">
                  No expenses recorded yet. Add expenses and click &quot;Analyse My Expenses&quot; to view Spending Analysis, AI Observations, and Smart Saving Recommendations.
                </div>
              ) : (
                <>
                  {/* A. Spending Analysis */}
                  <div className="p-6 rounded-2xl bg-white dark:bg-slate-900 border border-[#ededf0] dark:border-slate-800 space-y-5">
                    <h3 className="font-bold text-base">A. Spending Analysis</h3>
                    <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
                      <div>
                        <div className="text-xs font-bold uppercase text-[#9ca3af] mb-3">
                          Category Breakdown ({analytics.active_month})
                        </div>
                        <div className="space-y-2.5">
                          {(analytics.category_breakdown || []).map((c) => (
                            <div key={c.category} className="text-xs">
                              <div className="flex justify-between mb-1">
                                <span className="font-semibold">{c.category}</span>
                                <span className="font-mono">₹{c.amount.toLocaleString('en-IN')} ({c.percentage}%)</span>
                              </div>
                              <div className="w-full h-2 rounded-full bg-[#f3f4f6] dark:bg-slate-800 overflow-hidden">
                                <div className="h-full bg-[#111111] dark:bg-[#f6c324]" style={{ width: `${Math.min(100, c.percentage)}%` }} />
                              </div>
                            </div>
                          ))}
                        </div>
                      </div>

                      <div>
                        <div className="text-xs font-bold uppercase text-[#9ca3af] mb-3">
                          Month-over-Month Comparison
                        </div>
                        <div className="h-44">
                          <ResponsiveContainer>
                            <BarChart data={analytics.monthly_trends || []}>
                              <XAxis dataKey="month" fontSize={11} />
                              <YAxis fontSize={11} />
                              <Tooltip formatter={(v) => `₹${Number(v).toLocaleString('en-IN')}`} />
                              <Bar dataKey="amount" fill="#111111" radius={[4, 4, 0, 0]} />
                            </BarChart>
                          </ResponsiveContainer>
                        </div>
                      </div>
                    </div>

                    <div className="pt-2 border-t border-[#ededf0] dark:border-slate-800">
                      <div className="text-xs font-bold uppercase text-[#9ca3af] mb-2">Identified Spending Patterns</div>
                      <ul className="space-y-1.5 text-sm text-[#4b5563] dark:text-slate-300 list-disc pl-5">
                        {(insights?.spending_patterns || []).map((p, idx) => (
                          <li key={idx}>{p}</li>
                        ))}
                      </ul>
                    </div>
                  </div>

                  {/* B. AI Observations */}
                  {insights && (
                    <div className="p-6 rounded-2xl bg-white dark:bg-slate-900 border border-[#ededf0] dark:border-slate-800 space-y-4">
                      <h3 className="font-bold text-base">B. AI Observations</h3>
                      {editingSummary ? (
                        <textarea rows={3} value={insights.monthly_summary} onChange={(e) => setInsights({ ...insights, monthly_summary: e.target.value })} className="w-full p-3 rounded-xl border border-[#ededf0] text-sm" />
                      ) : (
                        <p className="text-sm text-[#4b5563] dark:text-slate-300">{insights.monthly_summary}</p>
                      )}

                      <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                        <div className="p-4 rounded-xl bg-[#fafafa] dark:bg-slate-800 border border-[#ededf0] dark:border-slate-700">
                          <div className="text-xs font-bold uppercase text-[#9ca3af] mb-1.5">Highest Spending Categories</div>
                          <ul className="space-y-1 text-xs text-[#374151] dark:text-slate-300 list-disc pl-4">
                            {(insights.high_spending_categories?.length
                              ? insights.high_spending_categories
                              : [`${analytics.top_category} (₹${analytics.top_category_amount.toLocaleString('en-IN')}, ${analytics.top_category_pct}%)`]
                            ).map((item, idx) => (
                              <li key={idx}>{item}</li>
                            ))}
                          </ul>
                        </div>

                        <div className="p-4 rounded-xl bg-[#fafafa] dark:bg-slate-800 border border-[#ededf0] dark:border-slate-700">
                          <div className="text-xs font-bold uppercase text-[#9ca3af] mb-1.5">Unusual Spending</div>
                          <ul className="space-y-1 text-xs text-[#374151] dark:text-slate-300 list-disc pl-4">
                            {(insights.unusual_spending || ['None detected']).map((u, idx) => (
                              <li key={idx}>{u}</li>
                            ))}
                          </ul>
                        </div>
                      </div>

                      <div className="flex flex-wrap gap-3 pt-2">
                        <button onClick={handleAcceptInsights} className="px-4 py-2 rounded-full bg-[#111111] text-white text-xs font-bold">
                          Accept Observations &amp; Create PDF Report
                        </button>
                        <button onClick={() => setEditingSummary(!editingSummary)} className="px-4 py-2 rounded-full border border-[#ededf0] text-xs font-semibold">
                          {editingSummary ? 'Done Editing' : 'Edit Summary'}
                        </button>
                        <button onClick={() => { setInsights(null); setInsightsDecision('REJECTED'); }} className="px-4 py-2 rounded-full bg-rose-600 text-white text-xs font-bold">
                          Reject
                        </button>
                      </div>
                      {insightsDecision === 'ACCEPTED' && analytics && (
                        <div className="flex items-center gap-3 pt-1">
                          <span className="text-xs font-semibold text-[#2d5e34]">Observations accepted &amp; report ready:</span>
                          <a
                            href={`${API_BASE}/api/reports/download/${analytics.active_month}`}
                            target="_blank"
                            rel="noreferrer"
                            className="px-3.5 py-1.5 rounded-full bg-[#f6c324] text-[#111827] text-xs font-bold inline-flex items-center gap-1"
                          >
                            <Download size={13} /> Download {analytics.active_month} PDF
                          </a>
                        </div>
                      )}
                    </div>
                  )}

                  {/* C. Smart Saving Recommendations */}
                  {insights && (
                    <div className="p-6 rounded-2xl bg-white dark:bg-slate-900 border border-[#ededf0] dark:border-slate-800 space-y-4">
                      <h3 className="font-bold text-base">C. Smart Saving Recommendations</h3>
                      <div className="grid grid-cols-1 md:grid-cols-3 gap-3">
                        {(insights.saving_suggestions || []).map((s, i) => (
                          <div key={i} className="p-4 rounded-xl bg-[#fafafa] dark:bg-slate-800 border border-[#ededf0] dark:border-slate-700 text-sm">
                            <div className="font-bold">{s.target_category}</div>
                            <p className="text-xs text-[#6b7280] mt-1">{s.action}</p>
                            <div className="mt-2 font-mono font-bold text-xs">Est. Save: ₹{s.estimated_monthly_saving}/mo</div>
                          </div>
                        ))}
                      </div>
                      <p className="text-[11px] text-[#9ca3af]">{insights.disclaimer}</p>
                    </div>
                  )}
                </>
              )}
            </div>
          )}

          {/* PAGE: REPORTING (Exact RELife Weekly/Monthly Digest Style) */}
          {page === 'reports' && (
            <div className="space-y-6">
              <div className="flex flex-wrap justify-between items-center gap-3">
                <div>
                  <span className="inline-block px-3 py-1 rounded-full bg-[#f3f4f6] text-[11px] font-bold text-[#4b5563] mb-2">
                    MONTHLY EXECUTIVE DIGEST
                  </span>
                  <h2 className="text-2xl font-extrabold tracking-tight">Monthly Summary Report</h2>
                </div>
                <div className="flex items-center gap-3">
                  <label className="flex items-center gap-1.5 text-xs">
                    <input type="checkbox" checked={allowOverwrite} onChange={(e) => setAllowOverwrite(e.target.checked)} />
                    Allow Overwrite
                  </label>
                  <button onClick={handleGenerateMonthlyPreview} className="px-5 py-2.5 rounded-full bg-[#111111] text-white text-xs font-bold inline-flex items-center gap-1.5">
                    <FileText size={14} /> Generate Monthly Report
                  </button>
                </div>
              </div>

              {reportPreview && (
                <div className="p-6 rounded-2xl bg-[#f6c324] text-[#111827] space-y-3 text-sm">
                  <h3 className="font-extrabold text-base">Review Before Saving ({reportPreview.month})</h3>
                  <p><strong>Monthly Spend:</strong> ₹{reportPreview.summary.monthly_expenses.toLocaleString('en-IN')} ({reportPreview.summary.monthly_transaction_count} tx)</p>
                  <p className="text-xs">{reportPreview.insights.monthly_summary}</p>
                  <div className="flex gap-3">
                    <button onClick={handleAcceptMonthlyReport} className="px-4 py-2 rounded-full bg-[#111111] text-white text-xs font-bold">
                      Accept &amp; Save PDF Report
                    </button>
                    <button onClick={() => setReportPreview(null)} className="px-4 py-2 rounded-full bg-white text-[#111827] text-xs font-bold">
                      Reject
                    </button>
                  </div>
                </div>
              )}

              <div className="p-6 rounded-2xl bg-white dark:bg-slate-900 border border-[#ededf0] dark:border-slate-800">
                <table className="w-full text-sm">
                  <thead>
                    <tr className="text-left border-b border-[#ededf0] text-[#9ca3af] text-xs uppercase">
                      <th className="py-2">Month</th><th>Monthly Spend</th><th>Transactions</th><th>Mode</th><th>PDF</th>
                    </tr>
                  </thead>
                  <tbody>
                    {(reportsInfo.reports || []).map((r) => (
                      <tr key={r.month} className="border-b border-[#f3f4f6]">
                        <td className="py-3 font-bold">{r.month}</td>
                        <td className="font-mono">₹{Number(r.total_expenses).toLocaleString('en-IN')}</td>
                        <td>{r.transaction_count}</td>
                        <td><span className="px-2.5 py-0.5 rounded-full bg-[#f6c324] text-[#111827] text-xs font-bold">{r.mode}</span></td>
                        <td>
                          <a href={`${API_BASE}/api/reports/download/${r.month}`} target="_blank" rel="noreferrer" className="inline-flex items-center gap-1 font-bold underline">
                            <Download size={14} /> Download PDF
                          </a>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>
          )}

          {/* PAGE: BUDGET SETTINGS (White + Black + Gold 3-Card Style) */}
          {page === 'settings' && (
            <div className="space-y-6">
              <div>
                <div className="text-xs text-[#9ca3af]">Configuration</div>
                <h2 className="text-2xl font-extrabold tracking-tight">Monthly Budgets</h2>
              </div>

              <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
                <div className="lg:col-span-8 p-6 rounded-2xl bg-white dark:bg-slate-900 border border-[#ededf0] dark:border-slate-800 space-y-4">
                  <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
                    {categories.map((cat) => (
                      <div key={cat}>
                        <label className="block text-xs font-semibold mb-1">{cat}</label>
                        <input
                          type="number"
                          value={settingsData.budgets?.[cat] ?? 0}
                          onChange={(e) =>
                            setSettingsData((prev) => ({
                              ...prev,
                              budgets: { ...prev.budgets, [cat]: Number(e.target.value) },
                            }))
                          }
                          className="w-full px-3 py-2 rounded-xl border border-[#ededf0] dark:border-slate-700 bg-[#fafafa] dark:bg-slate-800 text-sm font-mono"
                        />
                      </div>
                    ))}
                  </div>
                  <button onClick={handleSaveBudgets} className="px-5 py-2.5 rounded-full bg-[#111111] text-white text-xs font-bold">
                    Save Budgets
                  </button>
                </div>

                <div className="lg:col-span-4 space-y-4">
                  <div className="p-6 rounded-2xl bg-[#111111] text-white">
                    <div className="text-xs font-bold uppercase text-[#9ca3af]">Total Monthly Budget</div>
                    <div className="text-3xl font-extrabold font-mono mt-2">₹{totalBudget.toLocaleString('en-IN')}</div>
                  </div>
                  <div className="p-6 rounded-2xl bg-[#f6c324] text-[#111827]">
                    <div className="text-xs font-bold uppercase text-[#422006]">Active Sync</div>
                    <div className="text-sm font-bold mt-1">{settingsData.sheets?.storage_mode || 'Spreadsheet Ready'}</div>
                  </div>
                </div>
              </div>
            </div>
          )}
        </main>
      </div>
    </div>
  );
}
