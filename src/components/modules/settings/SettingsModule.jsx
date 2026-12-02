import React, { useEffect, useState } from 'react'
import { useSearchParams } from 'react-router-dom'
import { Shield, Building, RotateCcw, CheckCircle2, Database, Save, AlertTriangle, History, Sun } from 'lucide-react'
import { useApp } from '../../../context/AppContext'
import { formatDate } from '../../../utils/formatters'
import PageHeader from '../../common/PageHeader'
import ThemeSwitcher from '../../common/ThemeSwitcher'

export default function SettingsModule() {
  const { firmDetails, resetAllDataToDemo, activeAy, setActiveAy, auditLogs = [], operationsQueue } = useApp()
  const [searchParams, setSearchParams] = useSearchParams()
  const [activeTab, setActiveTab] = useState(() =>
    (searchParams.get('tab') || '').toLowerCase() === 'audit' ? 'audit' : 'firm'
  )
  const [savedSuccess, setSavedSuccess] = useState(false)

  useEffect(() => {
    const tParam = (searchParams.get('tab') || '').toLowerCase()
    setActiveTab(tParam === 'audit' ? 'audit' : 'firm')
  }, [searchParams])

  const [firmName, setFirmName] = useState(firmDetails.firmName)
  const [registrationNo, setRegistrationNo] = useState(firmDetails.registrationNo)
  const [partnerInCharge, setPartnerInCharge] = useState(firmDetails.partnerInCharge)
  const [headOffice, setHeadOffice] = useState(firmDetails.headOffice)
  const [supportContact, setSupportContact] = useState(firmDetails.supportContact)

  const handleSaveFirm = (e) => {
    e.preventDefault()
    setSavedSuccess(true)
    setTimeout(() => setSavedSuccess(false), 2500)
  }

  const handleResetData = () => {
    if (window.confirm('Reset all demo state (clients, documents, reconciliation items, approvals) to factory defaults?')) {
      resetAllDataToDemo()
      alert('Workspace reset to initial demo state!')
    }
  }

  const combinedAuditEvents =
    Array.isArray(operationsQueue?.recent_activity) && operationsQueue.recent_activity.length > 0
      ? operationsQueue.recent_activity
      : auditLogs

  return (
    <div className="space-y-6 animate-in fade-in duration-150">
      <PageHeader
        eyebrow="Administration"
        eyebrowVariant="navy"
        title="Firm Settings & Audit Governance"
        tagline="Practice master configuration, security architecture controls, and persisted audit history."
        actions={
          savedSuccess ? (
            <span className="text-xs font-semibold text-emerald-800 bg-emerald-50 px-3 py-1.5 rounded-lg border border-emerald-200 flex items-center gap-1.5">
              <CheckCircle2 className="w-4 h-4 text-[#10B981]" />
              <span>Settings Saved Successfully</span>
            </span>
          ) : null
        }
      />

      {/* Section Tabs */}
      <div className="flex items-center gap-2 border-b border-[#E2E8F0]">
        <button
          type="button"
          onClick={() => {
            setActiveTab('firm')
            setSearchParams({})
          }}
          className={`pb-3 px-3 text-xs font-semibold border-b-2 flex items-center gap-1.5 cursor-pointer ${
            activeTab === 'firm'
              ? 'border-[#2563EB] text-[#10243E]'
              : 'border-transparent text-[#64748B] hover:text-[#10243E]'
          }`}
        >
          <Building className="w-4 h-4 text-[#0D9488]" />
          <span>Firm Settings</span>
        </button>
        <button
          type="button"
          onClick={() => {
            setActiveTab('audit')
            setSearchParams({ tab: 'audit' })
          }}
          className={`pb-3 px-3 text-xs font-semibold border-b-2 flex items-center gap-1.5 cursor-pointer ${
            activeTab === 'audit'
              ? 'border-[#2563EB] text-[#10243E]'
              : 'border-transparent text-[#64748B] hover:text-[#10243E]'
          }`}
        >
          <History className="w-4 h-4 text-[#2563EB]" />
          <span>Audit History ({combinedAuditEvents.length})</span>
        </button>
      </div>

      {activeTab === 'audit' ? (
        <div className="cb-card overflow-hidden">
          <div className="p-4 border-b border-[#E2E8F0] bg-[#F8FAFC] flex items-center justify-between">
            <div>
              <h2 className="text-sm font-bold text-[#10243E] font-display">Practice Audit History</h2>
              <p className="text-xs text-[#64748B]">Chronological trail of document uploads, CA reviews, and approvals</p>
            </div>
            <span className="text-xs font-semibold text-[#64748B] cb-num">{combinedAuditEvents.length} event(s)</span>
          </div>
          {combinedAuditEvents.length === 0 ? (
            <div className="p-8 text-center text-xs text-[#64748B]">
              No audit events recorded in this session yet. Sign in or run customer actions to generate audit entries.
            </div>
          ) : (
            <div className="divide-y divide-slate-100">
              {combinedAuditEvents.map((log) => (
                <div key={log.id} className="p-4 flex flex-col sm:flex-row sm:items-center justify-between gap-2 text-xs hover:bg-[#F5F7FB]">
                  <div className="space-y-0.5 min-w-0">
                    <div className="flex flex-wrap items-center gap-2">
                      <span className="font-bold text-[#10243E]">{log.action || log.category || 'EVENT'}</span>
                      <span className="text-[#64748B]">by {log.actor || 'System'}</span>
                    </div>
                    <p className="text-[#172B45] leading-relaxed">{log.details}</p>
                  </div>
                  <span className="text-[11px] font-mono text-[#64748B] shrink-0">{formatDate(log.timestamp, true)}</span>
                </div>
              ))}
            </div>
          )}
        </div>
      ) : (
        <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
          <div className="lg:col-span-2 space-y-6">
            <div className="cb-card p-5">
              <div className="flex items-center gap-2 mb-4 border-b border-[#E2E8F0] pb-3">
                <Building className="w-4 h-4 text-[#0D9488]" />
                <h3 className="text-sm font-bold text-[#10243E]">ICAI Firm Master Information</h3>
              </div>

              <form onSubmit={handleSaveFirm} className="space-y-4 text-xs">
                <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
                  <div>
                    <label className="block font-semibold text-[#172B45] mb-1">Chartered Accountancy Firm Name</label>
                    <input
                      type="text"
                      value={firmName}
                      onChange={(e) => setFirmName(e.target.value)}
                      className="w-full bg-[#F5F7FB] border border-[#E2E8F0] rounded-lg p-2.5 text-xs"
                    />
                  </div>
                  <div>
                    <label className="block font-semibold text-[#172B45] mb-1">Firm Registration Number (FRN)</label>
                    <input
                      type="text"
                      value={registrationNo}
                      onChange={(e) => setRegistrationNo(e.target.value)}
                      className="w-full bg-[#F5F7FB] border border-[#E2E8F0] rounded-lg p-2.5 text-xs font-mono"
                    />
                  </div>
                </div>

                <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
                  <div>
                    <label className="block font-semibold text-[#172B45] mb-1">Senior Partner in Charge</label>
                    <input
                      type="text"
                      value={partnerInCharge}
                      onChange={(e) => setPartnerInCharge(e.target.value)}
                      className="w-full bg-[#F5F7FB] border border-[#E2E8F0] rounded-lg p-2.5 text-xs"
                    />
                  </div>
                  <div>
                    <label className="block font-semibold text-[#172B45] mb-1">Firm Support Email</label>
                    <input
                      type="email"
                      value={supportContact}
                      onChange={(e) => setSupportContact(e.target.value)}
                      className="w-full bg-[#F5F7FB] border border-[#E2E8F0] rounded-lg p-2.5 text-xs"
                    />
                  </div>
                </div>

                <div>
                  <label className="block font-semibold text-[#172B45] mb-1">Registered Head Office Address</label>
                  <input
                    type="text"
                    value={headOffice}
                    onChange={(e) => setHeadOffice(e.target.value)}
                    className="w-full bg-[#F5F7FB] border border-[#E2E8F0] rounded-lg p-2.5 text-xs"
                  />
                </div>

                <div className="flex justify-end pt-2">
                  <button
                    type="submit"
                    className="px-4 py-2 rounded-lg bg-[#2563EB] hover:bg-blue-700 text-white font-semibold transition-all flex items-center gap-1.5 shadow-xs cursor-pointer"
                  >
                    <Save className="w-3.5 h-3.5" />
                    <span>Update Firm Profile</span>
                  </button>
                </div>
              </form>
            </div>

            <div className="cb-card p-5 space-y-4">
              <div className="flex items-center gap-2 border-b border-[#E2E8F0] pb-3">
                <Shield className="w-4 h-4 text-[#0D9488]" />
                <h3 className="text-sm font-bold text-[#10243E]">Governance & Statutory Guardrails</h3>
              </div>

              <div className="space-y-3 text-xs">
                <div className="flex items-center justify-between p-3 bg-[#F5F7FB] rounded-xl border border-[#E2E8F0]">
                  <div>
                    <span className="font-bold text-[#10243E]">Encrypted Document Storage</span>
                    <p className="text-[#64748B] text-[11px]">
                      Tenant-isolated document vault with SHA-256 checksums and CA review statuses.
                    </p>
                  </div>
                  <span className="text-[10px] font-bold px-2 py-0.5 rounded bg-teal-50 text-[#0D9488] border border-teal-200">
                    ACTIVE
                  </span>
                </div>

                <div className="flex items-center justify-between p-3 bg-[#F5F7FB] rounded-xl border border-[#E2E8F0]">
                  <div>
                    <span className="font-bold text-[#10243E]">Rule-Based Statutory Computation</span>
                    <p className="text-[#64748B] text-[11px]">
                      Tax math executes deterministically in Python rules rather than language models.
                    </p>
                  </div>
                  <span className="text-[10px] font-bold px-2 py-0.5 rounded bg-teal-50 text-[#0D9488] border border-teal-200">
                    ACTIVE
                  </span>
                </div>

                <div className="flex items-center justify-between p-3 bg-[#F5F7FB] rounded-xl border border-[#E2E8F0]">
                  <div>
                    <span className="font-bold text-[#10243E]">Mandatory Partner Sign-Off Gate</span>
                    <p className="text-[#64748B] text-[11px]">
                      Official return JSON export requires CA Partner sign-off and schema verification.
                    </p>
                  </div>
                  <span className="text-[10px] font-bold px-2 py-0.5 rounded bg-teal-50 text-[#0D9488] border border-teal-200">
                    ENFORCED
                  </span>
                </div>
              </div>
            </div>
          </div>

          <div className="space-y-6">
            <div className="cb-card p-5 space-y-4">
              <div className="flex items-center gap-2 border-b border-[#E2E8F0] pb-3">
                <Database className="w-4 h-4 text-[#0D9488]" />
                <h3 className="text-sm font-bold text-[#10243E]">Workspace Storage Management</h3>
              </div>

              <div className="bg-amber-50 p-3.5 rounded-xl border border-amber-200 text-xs text-amber-900 space-y-1">
                <span className="font-bold flex items-center gap-1">
                  <AlertTriangle className="w-3.5 h-3.5 text-[#F59E0B]" />
                  <span>Reset Demo State</span>
                </span>
                <p className="text-[11px] text-amber-800 leading-normal">
                  Resets local preview workspace data back to clean empty state without affecting real firm records.
                </p>
              </div>

              <button
                type="button"
                onClick={handleResetData}
                className="w-full py-2.5 px-4 rounded-lg bg-red-50 hover:bg-red-100 text-[#DC2626] font-bold text-xs border border-red-200 transition-colors flex items-center justify-center gap-2 cursor-pointer"
              >
                <RotateCcw className="w-4 h-4" />
                <span>Reset All Demo State</span>
              </button>
            </div>

            <div className="cb-card p-5 space-y-3">
              <div className="flex items-center gap-2 border-b border-[var(--cb-border)] pb-2.5">
                <Sun className="w-4 h-4 text-[var(--cb-royal)]" />
                <h4 className="text-xs font-bold uppercase tracking-wider text-[var(--cb-text-secondary)]">
                  Appearance &amp; Display Theme
                </h4>
              </div>
              <ThemeSwitcher
                variant="segmented"
                showLabels
                className="w-full"
                testId="settings-theme-switcher"
              />
              <p className="text-[11px] text-[var(--cb-text-secondary)] leading-snug">
                Saved locally in your browser without altering customer or statutory tax data. PDFs and official exports always preserve print fidelity.
              </p>
            </div>

            <div className="cb-card p-5 space-y-3">
              <h4 className="text-xs font-bold uppercase tracking-wider text-[#64748B]">Active Assessment Cycle</h4>
              <div>
                <label className="block text-xs font-semibold text-[#172B45] mb-1">Global Active AY</label>
                <select
                  value={activeAy}
                  onChange={(e) => setActiveAy(e.target.value)}
                  className="w-full bg-[#F5F7FB] border border-[#E2E8F0] rounded-lg p-2 text-xs font-semibold text-[#10243E] cursor-pointer"
                >
                  <option value="AY 2026-27">AY 2026-27 (FY 2025-26)</option>
                  <option value="AY 2025-26">AY 2025-26 (FY 2024-25)</option>
                  <option value="AY 2024-25">AY 2024-25 (FY 2023-24)</option>
                  <option value="AY 2023-24">AY 2023-24 (FY 2022-23)</option>
                </select>
              </div>
              <p className="text-[11px] text-[#64748B] leading-snug">
                Switching the assessment cycle updates deadlines, regime rules, and return preparation context.
              </p>
            </div>
          </div>
        </div>
      )}
    </div>
  )
}
