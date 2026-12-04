import React, { useEffect, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import {
  Sparkles,
  X,
  Play,
  RotateCcw,
  Database,
  RefreshCw,
} from 'lucide-react'
import { useApp } from '../../context/AppContext'
import apiClient from '../../services/apiClient'
import { resolveBackendCaseId } from '../../utils/documentMapper'
import { CA_BHARAT_DEMO_SCENARIOS, CA_BHARAT_DEMO_MANIFEST_FILES } from '../../data/demoDataset'

const CASE_OPTIONS = [
  { key: '01_salary', label: 'Case 01: Salaried (ITR-1)' },
  { key: '02_shopkeeper', label: 'Case 02: Shopkeeper + GST Bills (ITR-3)' },
  { key: '03_company', label: 'Case 03: Company (ITR-6 Preview)' },
  { key: '04_student', label: 'Case 04: Student / Freelancer (ITR-3)' },
  { key: '05_consultant_property', label: 'Case 05: Consultant + 16A/16B & CG (ITR-3)' },
]

function inferDemoCategory(rel) {
  const low = String(rel || '').toLowerCase()
  if (low.includes('form16')) return 'FORM_16'
  if (low.includes('26as')) return 'FORM_26AS'
  if (low.includes('ais') || low.includes('tis')) return 'AIS'
  if (low.includes('gst')) return 'GST_RETURN'
  if (low.includes('capital') || low.includes('broker')) return 'CAPITAL_GAINS_STATEMENT'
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
    investorDemoMode,
    isBootstrappingDemo,
    toggleInvestorDemoMode,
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
    const all = demoManifest?.files?.length ? demoManifest.files : CA_BHARAT_DEMO_MANIFEST_FILES
    return all.filter((f) => {
      const rel = String(f.file || '')
      return rel.startsWith(`${selectedCaseKey}/`) && !f.duplicate_of && !rel.startsWith('qa_expected')
    })
  }

  const runGuidedAction = async (stepNum, fn) => {
    setStepError(null)
    setStepNote(null)
    setBusyStep(true)
    try {
      await fn()
      setCurrentStep(Math.min(11, stepNum + 1))
    } catch (err) {
      setStepError(err?.message || 'Demo step could not complete.')
    } finally {
      setBusyStep(false)
    }
  }

  const isSignedIn = Boolean(authSession?.access_token)

  const steps = [
    {
      num: 1,
      title: 'Load Sample Client',
      desc: 'Reset and open the selected sample client file.',
      run: async () => {
        const res = await resetInvestorDemo(selectedCaseKey)
        const target = Array.isArray(res)
          ? res.find((c) => c.syntheticCaseKey === selectedCaseKey || c.synthetic_case_key === selectedCaseKey)
          : null
        if (target?.id) setActiveClientId(target.id)
        setStepNote(`Loaded clean sample profile (${selectedCaseKey}).`)
        navigate('/firm-clients?tab=CLIENTS&stage=1')
      },
    },
    {
      num: 2,
      title: 'Check Required Docs',
      desc: 'View tailored document checklist for this client.',
      run: async () => {
        const c = findCaseClient()
        if (c?.id) setActiveClientId(c.id)
        navigate('/document-intelligence?tab=CHECKLIST&stage=2')
        setStepNote('Opened client document checklist.')
      },
    },
    {
      num: 3,
      title: 'Add Sample Files',
      desc: 'Loads initial statements from CA_Bharat_AI_Demo_Data.',
      run: async () => {
        let c = findCaseClient()
        if (!c) {
          const seeded = await bootstrapInvestorDemo(selectedCaseKey)
          c = Array.isArray(seeded)
            ? seeded.find((item) => item.syntheticCaseKey === selectedCaseKey || item.synthetic_case_key === selectedCaseKey) || seeded[0]
            : findCaseClient()
        }
        const initials = matchingManifestFiles().filter(
          (f) => f.phase !== 'follow_up' && !String(f.file || '').includes('follow_up')
        )
        for (const item of initials) {
          await loadDemoSampleFileToCase(item.file, inferDemoCategory(item.file), c)
        }
        navigate('/document-intelligence?tab=VAULT&stage=2')
        setStepNote(`Added ${initials.length} sample document(s).`)
      },
    },
    {
      num: 4,
      title: 'Read Document Figures',
      desc: 'Reads amounts & page proofs from uploaded files.',
      run: async () => {
        const c = findCaseClient()
        if (c?.id) {
          const cid = c.activeCaseId || resolveBackendCaseId(c.id, c.activeAY || 'AY 2026-27')
          await extractClientDocuments(c.id, cid)
        }
        navigate('/document-intelligence?tab=EXTRACTED_REVIEW&stage=3')
        setStepNote('Documents read — inspect extracted figures.')
      },
    },
    {
      num: 5,
      title: 'Check Mismatches',
      desc: 'Compares primary docs with Form 26AS and AIS.',
      run: async () => {
        const c = findCaseClient()
        if (isSignedIn && c?.id) {
          const cid = c.activeCaseId || resolveBackendCaseId(c.id, c.activeAY || 'AY 2026-27')
          await runClientReconciliation(c.id, cid, '2026-27')
        }
        navigate('/tax-reconciliation?tab=RECONCILIATION&stage=5')
        setStepNote('Reconciliation view opened.')
      },
    },
    {
      num: 6,
      title: 'Add Follow-Up Receipts',
      desc: 'Adds missing follow-up proofs (tax receipt, GST, notes).',
      run: async () => {
        const c = findCaseClient()
        const fups = matchingManifestFiles().filter(
          (f) => f.phase === 'follow_up' || String(f.file || '').includes('follow_up')
        )
        for (const item of fups) {
          await loadDemoSampleFileToCase(item.file, inferDemoCategory(item.file), c)
        }
        if (c?.id) {
          const cid = c.activeCaseId || resolveBackendCaseId(c.id, c.activeAY || 'AY 2026-27')
          await extractClientDocuments(c.id, cid)
          if (isSignedIn) {
            await runClientReconciliation(c.id, cid, '2026-27')
          }
        }
        setStepNote(`Added ${fups.length} follow-up document(s).`)
      },
    },
    {
      num: 7,
      title: 'Confirm Mismatches',
      desc: 'Review flagged items and add short CA notes.',
      run: async () => {
        navigate('/tax-reconciliation?tab=RECONCILIATION&stage=5')
        setStepNote('Review any flagged rows and save your CA decision.')
      },
    },
    {
      num: 8,
      title: 'Compare Old vs New Tax',
      desc: 'Calculates tax and recommends the better regime.',
      run: async () => {
        const c = findCaseClient()
        if (isSignedIn && c?.id) {
          const cid = c.activeCaseId || resolveBackendCaseId(c.id, c.activeAY || 'AY 2026-27')
          await computeClientTax(c.id, cid, '2026-27')
          await refreshOperationsQueue?.()
        }
        navigate('/tax-reconciliation?tab=OPTIMIZER&stage=6')
        setStepNote('Old vs New Regime tax summary opened.')
      },
    },
    {
      num: 9,
      title: 'Prepare ITR Forms',
      desc: 'Opens side-by-side ITR schedules & copy buttons.',
      run: async () => {
        navigate('/itr-workbench?stage=7')
        setStepNote('Opened ITR schedules and missing field checks.')
      },
    },
    {
      num: 10,
      title: 'Download Reports',
      desc: 'Downloads Worksheet PDF and Excel computation sheet.',
      run: async () => {
        if (!isSignedIn) {
          navigate('/tax-reconciliation?tab=CA_SIGN_OFF&stage=9')
          setStepNote('Sign in to generate live PDF/Excel report downloads.')
          return
        }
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
      title: 'Client Insights',
      desc: 'View annual summary & client tax-saving tips.',
      run: async () => {
        navigate('/insights-delivery?stage=10')
        setStepNote('Completed guided walkthrough.')
      },
    },
  ]

  const activeStepObj = steps.find((s) => s.num === currentStep) || steps[0]

  return (
    <aside
      data-testid="guided-demo-drawer"
      className="fixed bottom-4 right-4 z-40 w-[400px] max-w-[95vw] bg-[var(--cb-card)] text-[var(--cb-text)] border border-[var(--cb-border)] rounded-2xl shadow-2xl overflow-hidden flex flex-col max-h-[85vh]"
    >
      <div className="bg-[#10243E] dark:bg-gradient-to-b dark:from-[#261821] dark:to-[#160F14] text-white px-4 py-3 flex items-center justify-between gap-2 border-b border-transparent dark:border-[#382831]">
        <div className="flex items-center gap-2">
          <Sparkles className="w-4 h-4 text-[#2DD4BF] dark:text-[#D8A47F]" />
          <div>
            <h3 className="text-xs font-bold font-display">Guided Demo (Sample Cases)</h3>
            <p className="text-[10px] text-slate-300">Practice all 4 sample clients from CA_Bharat_AI_Demo_Data</p>
          </div>
        </div>
        <button
          type="button"
          onClick={() => setIsGuidedDemoOpen(false)}
          aria-label="Close Guided Demo"
          className="p-1.5 rounded-lg hover:bg-[#17375B] dark:hover:bg-[#31212B] text-slate-200 cursor-pointer"
        >
          <X className="w-4 h-4" />
        </button>
      </div>

      {/* Quick Sample Dataset Controls (moved here out of Client Directory) */}
      <div className="p-3 bg-[var(--cb-bg-subtle)] border-b border-[var(--cb-border)] space-y-2.5">
        <div className="flex flex-wrap items-center gap-1.5">
          <button
            type="button"
            data-testid="toggle-investor-demo-btn"
            onClick={() => toggleInvestorDemoMode(!investorDemoMode)}
            className={`px-2.5 py-1 rounded-lg text-[11px] font-semibold border transition-colors cursor-pointer ${
              investorDemoMode
                ? 'bg-indigo-600 dark:bg-[#8B5CF6] text-white border-indigo-600 dark:border-[#A78BFA]'
                : 'bg-[var(--cb-card)] text-[var(--cb-text)] border-[var(--cb-border)] hover:bg-[var(--cb-surface-elevated)]'
            }`}
          >
            {investorDemoMode ? 'Back to My Clients' : 'View Sample Cases'}
          </button>
          <button
            type="button"
            data-testid="bootstrap-investor-demo-btn"
            disabled={isBootstrappingDemo}
            onClick={() => bootstrapInvestorDemo(null)}
            className="px-2.5 py-1 rounded-lg text-[11px] font-semibold bg-[#10243E] dark:bg-gradient-to-r dark:from-[#8B5CF6] dark:to-[#B87D56] text-white hover:opacity-95 disabled:opacity-60 transition-colors cursor-pointer inline-flex items-center gap-1"
          >
            <Database className="w-3 h-3" />
            <span>{isBootstrappingDemo ? 'Loading...' : 'Load Sample Cases'}</span>
          </button>
          {investorDemoMode && (
            <button
              type="button"
              data-testid="reset-investor-demo-btn"
              disabled={isBootstrappingDemo}
              onClick={() => resetInvestorDemo(null)}
              className="px-2 py-1 rounded-lg text-[11px] font-semibold bg-[var(--cb-card)] text-[#DC2626] dark:text-[#FCA5A5] border border-rose-200 dark:border-rose-400/30 hover:bg-rose-50 dark:hover:bg-rose-500/10 disabled:opacity-60 cursor-pointer inline-flex items-center gap-1"
            >
              <RefreshCw className="w-3 h-3" />
              <span>Reset</span>
            </button>
          )}
        </div>

        <div className="flex items-center justify-between gap-2">
          <label className="text-[11px] font-bold text-[var(--cb-text)] shrink-0">Sample Case:</label>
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

        {/* Compact 4 Sample Scenarios Quick Switcher */}
        <div className="grid grid-cols-2 gap-1.5" data-testid="investor-scenario-cards">
          {CA_BHARAT_DEMO_SCENARIOS.map((sc) => {
            const matched = clients.find(
              (c) => c.syntheticCaseKey === sc.key || c.synthetic_case_key === sc.key
            )
            const isSelected = selectedCaseKey === sc.key
            return (
              <div
                key={sc.key}
                data-testid={`scenario-card-${sc.key}`}
                className={`rounded-lg border p-2 flex flex-col justify-between gap-1.5 transition-colors ${
                  isSelected
                    ? 'bg-[var(--cb-card)] border-[#2563EB] dark:border-[#A78BFA]'
                    : 'bg-[var(--cb-card)]/70 border-[var(--cb-border)]'
                }`}
              >
                <div>
                  <p className="text-[10.5px] font-bold text-[var(--cb-text)] leading-tight truncate">{sc.title}</p>
                  <p className="text-[9.5px] text-[var(--cb-text-secondary)] truncate">{sc.sub}</p>
                </div>
                <button
                  type="button"
                  onClick={async () => {
                    setSelectedCaseKey(sc.key)
                    if (matched) {
                      setActiveClientId(matched.id)
                      navigate('/document-intelligence?tab=VAULT&stage=2')
                    } else {
                      const res = await bootstrapInvestorDemo(sc.key)
                      const created = Array.isArray(res)
                        ? res.find((c) => c.syntheticCaseKey === sc.key || c.synthetic_case_key === sc.key)
                        : null
                      if (created?.id) setActiveClientId(created.id)
                      navigate('/document-intelligence?tab=VAULT&stage=2')
                    }
                  }}
                  className="w-full py-1 px-2 rounded bg-[#10243E] dark:bg-[#2F202A] hover:opacity-90 text-white text-[10px] font-semibold cursor-pointer text-center"
                >
                  {matched ? 'Open Case' : 'Load Case'}
                </button>
              </div>
            )
          })}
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
                    ? 'bg-[#2563EB] dark:bg-[#8B5CF6] text-white'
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
          className="px-3.5 py-1.5 rounded-lg bg-[#2563EB] dark:bg-gradient-to-r dark:from-[#8B5CF6] dark:to-[#B87D56] hover:bg-blue-700 text-white text-xs font-semibold inline-flex items-center gap-1.5 disabled:opacity-60 cursor-pointer"
        >
          <Play className="w-3.5 h-3.5" />
          <span>{busyStep ? 'Running Step...' : `Run Step ${activeStepObj.num}: ${activeStepObj.title}`}</span>
        </button>
      </div>
    </aside>
  )
}
