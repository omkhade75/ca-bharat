import React, { useEffect, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import {
  Sparkles,
  X,
  CheckCircle2,
  Play,
  ArrowRight,
  RotateCcw,
  FileText,
  Download,
} from 'lucide-react'
import { useApp } from '../../context/AppContext'
import apiClient from '../../services/apiClient'
import { resolveBackendCaseId } from '../../utils/documentMapper'

const CASE_OPTIONS = [
  { key: '01_salary', label: 'Case 01: Salaried (ITR-1)' },
  { key: '02_shopkeeper', label: 'Case 02: Shopkeeper (ITR-3)' },
  { key: '03_company', label: 'Case 03: Company (ITR-6 Preview)' },
  { key: '04_student', label: 'Case 04: Student / Freelancer (ITR-3)' },
]

function inferDemoCategory(rel) {
  const low = String(rel || '').toLowerCase()
  if (low.includes('form16')) return 'FORM_16'
  if (low.includes('26as')) return 'FORM_26AS'
  if (low.includes('ais') || low.includes('tis')) return 'AIS'
  if (low.includes('gst')) return 'GST_RETURN'
  if (low.includes('bank') || low.includes('interest') || low.includes('loan') || low.includes('transfer')) {
    return 'BANK_STATEMENT'
  }
  if (low.includes('rent') || low.includes('municipal')) return 'PROPERTY_DOCUMENT'
  if (['profit', 'expense', 'ledger', 'sales', 'balance', 'invoice'].some((k) => low.includes(k))) {
    return 'BUSINESS_RECORD'
  }
  return 'OTHER_PROOF'
}

export default function GuidedDemoDrawer() {
  const navigate = useNavigate()
  const {
    isGuidedDemoOpen,
    setIsGuidedDemoOpen,
    clients = [],
    activeClient,
    setActiveClientId,
    demoManifest,
    bootstrapInvestorDemo,
    resetInvestorDemo,
    loadDemoSampleFileToCase,
    extractClientDocuments,
    runClientReconciliation,
    computeClientTax,
    authSession,
    refreshOperationsQueue,
  } = useApp() || {}

  const [selectedCaseKey, setSelectedCaseKey] = useState('02_shopkeeper')
  const [currentStep, setCurrentStep] = useState(1)
  const [busyStep, setBusyStep] = useState(false)
  const [stepNote, setStepNote] = useState(null)
  const [stepError, setStepError] = useState(null)

  useEffect(() => {
    if (!isGuidedDemoOpen) return undefined
    try {
      const requestedCase = window.sessionStorage.getItem('ca_bharat_demo_case_key')
      if (requestedCase && CASE_OPTIONS.some((c) => c.key === requestedCase)) {
        setSelectedCaseKey(requestedCase)
        window.sessionStorage.removeItem('ca_bharat_demo_case_key')
      }
    } catch {
      // ignore storage errors
    }
    const handleKeyDown = (event) => {
      if (event.key === 'Escape' && setIsGuidedDemoOpen) {
        setIsGuidedDemoOpen(false)
      }
    }
    window.addEventListener('keydown', handleKeyDown)
    return () => window.removeEventListener('keydown', handleKeyDown)
  }, [isGuidedDemoOpen, setIsGuidedDemoOpen])

  if (!isGuidedDemoOpen) return null

  const findCaseClient = () =>
    clients.find((c) => c.syntheticCaseKey === selectedCaseKey || c.synthetic_case_key === selectedCaseKey) ||
    activeClient

  const matchingManifestFiles = () => {
    const all = demoManifest?.files || []
    return all.filter((f) => {
      const rel = String(f.file || '')
      return rel.startsWith(`${selectedCaseKey}/`) && !f.duplicate_of && !rel.startsWith('qa_expected')
    })
  }

  const runGuidedAction = async (stepNum, fn) => {
    setStepError(null)
    setStepNote(null)
    if (!authSession?.access_token) {
      setStepError('Sign in to Backend API first before running live Guided Demo steps.')
      return
    }
    setBusyStep(true)
    try {
      await fn()
      setCurrentStep(Math.min(11, stepNum + 1))
    } catch (err) {
      setStepError(err?.message || 'Guided demo step encountered an issue.')
    } finally {
      setBusyStep(false)
    }
  }

  const steps = [
    {
      num: 1,
      title: 'Start Fresh Synthetic Case',
      desc: 'Reset ONLY the chosen synthetic case to clean empty state.',
      run: async () => {
    const res = await resetInvestorDemo(selectedCaseKey)
        const target = Array.isArray(res) ? res.find((c) => c.synthetic_case_key === selectedCaseKey) : null
        if (target?.id) setActiveClientId(target.id)
        setStepNote(`Reset & activated fresh empty ${selectedCaseKey} profile.`)
        navigate('/firm-clients?tab=CLIENTS&stage=1')
      },
    },
    {
      num: 2,
      title: 'Inspect Dynamic Checklist',
      desc: 'Open tailored document requirements before any uploads.',
      run: async () => {
        const c = findCaseClient()
        if (c?.id) setActiveClientId(c.id)
        navigate('/document-intelligence?tab=CHECKLIST&stage=2')
        setStepNote('Viewing dynamically generated customer checklist.')
      },
    },
    {
      num: 3,
      title: 'Upload Initial Documents',
      desc: 'Uploads real unparsed initial source files from dataset.',
      run: async () => {
        let c = findCaseClient()
        if (!c) {
          await bootstrapInvestorDemo(selectedCaseKey)
          c = findCaseClient()
        }
        const initials = matchingManifestFiles().filter(
          (f) => f.phase !== 'follow_up' && !String(f.file || '').includes('follow_up')
        )
        for (const item of initials) {
          await loadDemoSampleFileToCase(item.file, inferDemoCategory(item.file), c)
        }
        navigate('/document-intelligence?tab=VAULT&stage=2')
        setStepNote(`Uploaded ${initials.length} initial source document(s) to Vault.`)
      },
    },
    {
      num: 4,
      title: 'Run & Review Extraction',
      desc: 'Parses PDF/CSV/XLSX with page/cell evidence and validation.',
      run: async () => {
        const c = findCaseClient()
        const cid = c?.activeCaseId || resolveBackendCaseId(c?.id, c?.activeAY || 'AY 2026-27')
        await extractClientDocuments(c.id, cid)
        navigate('/document-intelligence?tab=EXTRACTED_REVIEW&stage=3')
        setStepNote('Extraction complete — inspect citations & summary strip.')
      },
    },
    {
      num: 5,
      title: 'Inspect Discrepancies & Missing',
      desc: 'Runs real 3-way reconciliation across primary vs Gov/AIS.',
      run: async () => {
        const c = findCaseClient()
        const cid = c?.activeCaseId || resolveBackendCaseId(c?.id, c?.activeAY || 'AY 2026-27')
        await runClientReconciliation(c.id, cid, '2026-27')
        navigate('/tax-reconciliation?tab=RECONCILIATION&stage=5')
        setStepNote('3-way reconciliation executed — discrepancies highlighted.')
      },
    },
    {
      num: 6,
      title: 'Upload Follow-Up Documents',
      desc: 'Uploads follow-up receipts (municipal tax, GST inv, family note).',
      run: async () => {
        const c = findCaseClient()
        const cid = c?.activeCaseId || resolveBackendCaseId(c?.id, c?.activeAY || 'AY 2026-27')
        const fups = matchingManifestFiles().filter(
          (f) => f.phase === 'follow_up' || String(f.file || '').includes('follow_up')
        )
        for (const item of fups) {
          await loadDemoSampleFileToCase(item.file, inferDemoCategory(item.file), c)
        }
        await extractClientDocuments(c.id, cid)
        await runClientReconciliation(c.id, cid, '2026-27')
        setStepNote(`Uploaded ${fups.length} follow-up proof(s) and refreshed reconciliation.`)
      },
    },
    {
      num: 7,
      title: 'Resolve Reconciliation Items',
      desc: 'Review & resolve open discrepancies with CA audit notes.',
      run: async () => {
        navigate('/tax-reconciliation?tab=RECONCILIATION&stage=5')
        setStepNote('Click "Review & Resolve" on highlighted items to apply CA judgment.')
      },
    },
    {
      num: 8,
      title: 'Inspect Tax & Regime Summary',
      desc: 'Runs statutory computation & compares Old vs New Regime.',
      run: async () => {
        const c = findCaseClient()
        const cid = c?.activeCaseId || resolveBackendCaseId(c?.id, c?.activeAY || 'AY 2026-27')
        await computeClientTax(c.id, cid, '2026-27')
        await refreshOperationsQueue?.()
        navigate('/tax-reconciliation?tab=OPTIMIZER&stage=6')
        setStepNote('Tax computation updated from reconciled canonical ledger.')
      },
    },
    {
      num: 9,
      title: 'Inspect ITR Studio & Complete Form',
      desc: 'Opens 3-panel ITR Workbench & Copy-ready schedule preparation.',
      run: async () => {
        navigate('/itr-workbench?stage=7')
        setStepNote('Inspect complete ITR schedules, missing fields & Copy buttons.')
      },
    },
    {
      num: 10,
      title: 'Download Excel & Filing Worksheet',
      desc: 'Generates Filing Worksheet PDF and Multi-sheet Excel workpaper.',
      run: async () => {
        const c = findCaseClient()
        const cid = c?.activeCaseId || resolveBackendCaseId(c?.id, c?.activeAY || 'AY 2026-27')
        const fw = await apiClient.downloadFilingWorksheetPdf(cid)
        const u1 = URL.createObjectURL(fw.blob)
        const l1 = document.createElement('a')
        l1.href = u1
        l1.download = fw.filename
        l1.click()
        URL.revokeObjectURL(u1)

        const xl = await apiClient.downloadExcelWorkpaperBundle(c.pan, cid)
        const u2 = URL.createObjectURL(xl.blob)
        const l2 = document.createElement('a')
        l2.href = u2
        l2.download = xl.filename
        l2.click()
        URL.revokeObjectURL(u2)
        setStepNote(`Downloaded ${fw.filename} and ${xl.filename}.`)
      },
    },
    {
      num: 11,
      title: 'Inspect Engine 2 Financial Insights',
      desc: 'Reviews customer-tailored Book vs Taxable Profit scorecard.',
      run: async () => {
        navigate('/insights-delivery?stage=10')
        setStepNote('Completed full 11-step investor walkthrough cleanly.')
      },
    },
  ]

  const activeStepObj = steps.find((s) => s.num === currentStep) || steps[0]

  return (
    <aside
      data-testid="guided-demo-drawer"
      className="fixed bottom-4 right-4 z-40 w-[380px] max-w-[94vw] bg-[var(--cb-card)] text-[var(--cb-text)] border border-[var(--cb-border)] rounded-2xl shadow-2xl overflow-hidden flex flex-col max-h-[82vh]"
    >
      <div className="bg-[#10243E] dark:bg-gradient-to-b dark:from-[#211F1B] dark:to-[#151412] text-white px-4 py-3 flex items-center justify-between gap-2 border-b border-transparent dark:border-[#302D27]">
        <div className="flex items-center gap-2">
          <Sparkles className="w-4 h-4 text-[#2DD4BF]" />
          <div>
            <h3 className="text-xs font-bold font-display">Guided Investor Demo Walkthrough</h3>
            <p className="text-[10px] text-slate-300">Executes real backend extraction, review &amp; reports</p>
          </div>
        </div>
        <button
          type="button"
          onClick={() => setIsGuidedDemoOpen(false)}
          aria-label="Close Guided Demo"
          className="p-1.5 rounded-lg hover:bg-[#17375B] text-slate-200 cursor-pointer"
        >
          <X className="w-4 h-4" />
        </button>
      </div>

      <div className="p-3 bg-[var(--cb-bg-subtle)] border-b border-[var(--cb-border)] space-y-2">
        <div className="flex items-center justify-between gap-2">
          <label className="text-[11px] font-bold text-[var(--cb-text)] shrink-0">Scenario:</label>
          <select
            value={selectedCaseKey}
            onChange={(e) => {
              setSelectedCaseKey(e.target.value)
              setCurrentStep(1)
              setStepNote(null)
              setStepError(null)
            }}
            className="flex-1 bg-[var(--cb-input-bg)] border border-[var(--cb-input-border)] rounded-lg px-2 py-1 text-xs font-semibold text-[var(--cb-input-text)] cursor-pointer"
          >
            {CASE_OPTIONS.map((opt) => (
              <option key={opt.key} value={opt.key}>
                {opt.label}
              </option>
            ))}
          </select>
        </div>
        {stepError && <p className="text-[11px] text-[var(--cb-error-text)] font-medium">{stepError}</p>}
        {stepNote && <p className="text-[11px] text-[var(--cb-success-text)] font-semibold">{stepNote}</p>}
      </div>

      <div className="p-3 overflow-y-auto space-y-1.5 flex-1">
        {steps.map((st) => {
          const isCurr = st.num === currentStep
          const isPast = st.num < currentStep
          return (
            <button
              key={st.num}
              type="button"
              disabled={busyStep}
              onClick={() => setCurrentStep(st.num)}
              className={`w-full text-left px-3 py-2 rounded-xl border text-xs transition-colors cursor-pointer flex items-start gap-2.5 ${
                isCurr
                  ? 'bg-[var(--cb-info-bg)] border-[var(--cb-royal)] text-[var(--cb-text)]'
                  : isPast
                  ? 'bg-[var(--cb-success-bg)] border-[var(--cb-success-border)] text-[var(--cb-text)]'
                  : 'bg-[var(--cb-card)] border-[var(--cb-border)] text-[var(--cb-text-secondary)] hover:bg-[var(--cb-bg-subtle)]'
              }`}
            >
              <span
                className={`w-5 h-5 rounded-full text-[10px] font-bold flex items-center justify-center shrink-0 mt-0.5 ${
                  isCurr
                    ? 'bg-[#2563EB] text-white'
                    : isPast
                    ? 'bg-[#10B981] text-white'
                    : 'bg-[var(--cb-surface-elevated)] text-[var(--cb-text)]'
                }`}
              >
                {isPast ? '✓' : st.num}
              </span>
              <div className="min-w-0 flex-1">
                <p className="font-bold text-[11.5px] leading-tight text-[var(--cb-text)]">{st.title}</p>
                <p className="text-[10.5px] text-[var(--cb-text-secondary)] mt-0.5 leading-snug">{st.desc}</p>
              </div>
            </button>
          )
        })}
      </div>

      <div className="p-3 border-t border-[var(--cb-border)] bg-[var(--cb-surface-elevated)] flex items-center justify-between gap-2">
        <button
          type="button"
          onClick={() => setCurrentStep(1)}
          className="px-2.5 py-1.5 rounded-lg border border-[var(--cb-border-strong)] bg-[var(--cb-card)] text-[var(--cb-text)] text-xs font-semibold hover:bg-[var(--cb-bg-subtle)] inline-flex items-center gap-1 cursor-pointer"
        >
          <RotateCcw className="w-3 h-3" /> Restart
        </button>
        <button
          type="button"
          data-testid="guided-demo-run-step-btn"
          disabled={busyStep}
          onClick={() => runGuidedAction(activeStepObj.num, activeStepObj.run)}
          className="px-3.5 py-1.5 rounded-lg bg-[#2563EB] hover:bg-blue-700 text-white text-xs font-semibold inline-flex items-center gap-1.5 disabled:opacity-60 cursor-pointer"
        >
          <Play className="w-3.5 h-3.5" />
          <span>{busyStep ? 'Running Step...' : `Run Step ${activeStepObj.num}: ${activeStepObj.title}`}</span>
        </button>
      </div>
    </aside>
  )
}
