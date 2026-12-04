import React, { useEffect, useState } from 'react'
import { useParams, Link } from 'react-router-dom'
import {
  Upload,
  CheckCircle2,
  AlertCircle,
  Loader2,
  ShieldCheck,
  FileText,
  Lock,
} from 'lucide-react'
import apiClient from '../../../services/apiClient'
import ThemeSwitcher from '../../common/ThemeSwitcher'

const UPLOAD_SLOTS = [
  { key: 'FORM_16', label: 'Form 16 (Part A & Part B / Form 16A)', hint: 'Salary or TDS certificate PDF' },
  { key: 'FORM_26AS', label: 'Form 26AS (TRACES Tax Credit)', hint: 'Annual tax credit statement PDF' },
  { key: 'AIS', label: 'AIS / TIS (Annual Information Statement)', hint: 'Income Tax Portal AIS / TIS PDF' },
  { key: 'BANK_STATEMENT', label: 'Bank Statement / Home Loan Certificate', hint: 'Savings, FD interest or loan certificate' },
  { key: 'CAPITAL_GAINS_STATEMENT', label: 'Broker P&L / Capital Gains Summary', hint: 'Zerodha / Groww / CAMS statement' },
  { key: 'INVESTMENT_PROOF', label: 'Tax-Saving Proofs (80C / 80D / NPS)', hint: 'LIC, Mediclaim, Tuition fee or PPF' },
]

export default function ClientUploadLinkPage() {
  const { token } = useParams()
  const [info, setInfo] = useState(null)
  const [loading, setLoading] = useState(true)
  const [loadError, setLoadError] = useState(null)

  const [consentAccepted, setConsentAccepted] = useState(false)
  const [selectedCategory, setSelectedCategory] = useState('FORM_16')
  const [uploading, setUploading] = useState(false)
  const [uploadError, setUploadError] = useState(null)
  const [uploadSuccess, setUploadSuccess] = useState(null)

  const fetchLinkInfo = async () => {
    setLoading(true)
    setLoadError(null)
    try {
      const data = await apiClient.previewClientUploadLink(token)
      setInfo(data)
      if (data?.consent_granted) {
        setConsentAccepted(true)
      }
    } catch (err) {
      setLoadError(err?.message || 'This upload link is invalid or expired.')
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    if (token) fetchLinkInfo()
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [token])

  const handleFileUpload = async (e) => {
    const files = Array.from(e.target.files || [])
    e.target.value = ''
    if (!files.length) return
    if (!consentAccepted) {
      setUploadError('Please confirm the DPDP Act data authorization checkbox above before uploading.')
      return
    }
    setUploading(true)
    setUploadError(null)
    setUploadSuccess(null)
    try {
      let uploadedCount = 0
      for (const file of files) {
        await apiClient.uploadViaClientLink(token, {
          file,
          category: selectedCategory,
          consentAccepted,
        })
        uploadedCount += 1
      }
      setUploadSuccess(`${uploadedCount} document(s) securely saved into your CA's isolated local vault and processed.`)
      await fetchLinkInfo()
    } catch (err) {
      setUploadError(err?.message || 'Document upload failed.')
    } finally {
      setUploading(false)
    }
  }

  return (
    <div className="min-h-screen bg-[var(--cb-bg)] text-[var(--cb-text)] flex flex-col">
      {/* Header with reserved empty logo slots */}
      <header className="h-16 bg-[var(--cb-card)] border-b border-[var(--cb-border)] px-4 sm:px-8 flex items-center justify-between gap-3">
        <div className="flex items-center gap-2.5">
          <div
            className="h-9 px-3 rounded-lg border border-dashed border-slate-300 dark:border-[#4D3744] flex items-center justify-center text-[10px] font-semibold text-slate-400"
            title="Reserved for Official CA Firm Logo"
          >
            CA Firm Logo
          </div>
          <div
            className="hidden sm:flex h-9 px-3 rounded-lg border border-dashed border-slate-300 dark:border-[#4D3744] items-center justify-center text-[10px] font-semibold text-slate-400"
            title="Reserved for Company Logo"
          >
            Company Logo
          </div>
        </div>
        <div className="flex items-center gap-2">
          <span className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full bg-emerald-50 text-emerald-700 border border-emerald-200 text-[11px] font-semibold">
            <Lock className="w-3 h-3" />
            <span>Isolated Client Upload Vault</span>
          </span>
          <ThemeSwitcher variant="segmented" size="xs" />
        </div>
      </header>

      <main className="flex-1 max-w-3xl w-full mx-auto px-4 py-8 space-y-5">
        {loading ? (
          <div className="bg-[var(--cb-card)] rounded-2xl border border-[var(--cb-border)] p-10 text-center text-xs text-[var(--cb-text-secondary)] flex flex-col items-center gap-2">
            <Loader2 className="w-6 h-6 animate-spin text-blue-600" />
            <span>Verifying secure client upload link...</span>
          </div>
        ) : loadError ? (
          <div className="bg-[var(--cb-card)] rounded-2xl border border-rose-200 p-8 text-center space-y-4">
            <AlertCircle className="w-8 h-8 text-rose-600 mx-auto" />
            <div>
              <h1 className="text-base font-bold text-[var(--cb-text)]">Upload Link Unavailable</h1>
              <p className="text-xs text-[var(--cb-text-secondary)] mt-1">{loadError}</p>
            </div>
            <Link to="/" className="inline-block px-4 py-2 rounded-lg bg-slate-900 text-white text-xs font-semibold">
              Return Home
            </Link>
          </div>
        ) : (
          <>
            {/* Client Context Banner */}
            <div className="bg-[var(--cb-card)] rounded-2xl border border-[var(--cb-border)] p-6 shadow-xs space-y-3">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div>
                  <span className="text-[11px] font-bold uppercase tracking-wider text-blue-700 bg-blue-50 px-2.5 py-0.5 rounded border border-blue-200">
                    {info.firm_name}
                  </span>
                  <h1 className="text-lg sm:text-xl font-bold text-[var(--cb-text)] mt-2">
                    Secure Tax Document Upload — {info.client_name}
                  </h1>
                  <p className="text-xs text-[var(--cb-text-secondary)] mt-0.5">
                    PAN: <span className="font-mono font-semibold">{info.masked_pan}</span> • {info.assessment_year}
                  </p>
                </div>
                <div className="text-[11px] text-[var(--cb-text-secondary)] bg-[var(--cb-bg-subtle)] px-3 py-2 rounded-xl border border-[var(--cb-border)]">
                  Files are saved strictly in your personal isolated folder on the CA&apos;s local vault.
                </div>
              </div>

              {/* DPDP Consent */}
              <label className="flex items-start gap-2.5 p-3.5 rounded-xl bg-emerald-50/70 dark:bg-emerald-500/10 border border-emerald-200 dark:border-emerald-500/30 cursor-pointer text-xs">
                <input
                  type="checkbox"
                  checked={consentAccepted}
                  onChange={(e) => setConsentAccepted(e.target.checked)}
                  className="mt-0.5 w-4 h-4 rounded accent-emerald-600 cursor-pointer"
                />
                <span className="text-emerald-950 dark:text-emerald-200 leading-relaxed">
                  <strong>DPDP Act 2023 Authorization:</strong> I authorize <strong>{info.firm_name}</strong> to receive, decrypt in-memory, and extract my tax documents for {info.assessment_year} ITR preparation and financial insights.
                </span>
              </label>
            </div>

            {uploadError && (
              <div role="alert" className="p-3.5 rounded-xl bg-rose-50 border border-rose-200 text-xs text-rose-800 flex items-center gap-2">
                <AlertCircle className="w-4 h-4 shrink-0 text-rose-600" />
                <span>{uploadError}</span>
              </div>
            )}

            {uploadSuccess && (
              <div className="p-3.5 rounded-xl bg-emerald-50 border border-emerald-200 text-xs text-emerald-800 flex items-center gap-2">
                <CheckCircle2 className="w-4 h-4 shrink-0 text-emerald-600" />
                <span>{uploadSuccess}</span>
              </div>
            )}

            {/* Category & File Picker */}
            <div className="bg-[var(--cb-card)] rounded-2xl border border-[var(--cb-border)] p-6 shadow-xs space-y-4">
              <h2 className="text-sm font-bold text-[var(--cb-text)]">1. Select Document Type &amp; Upload</h2>
              <div className="grid grid-cols-1 sm:grid-cols-2 gap-2.5">
                {UPLOAD_SLOTS.map((slot) => (
                  <button
                    key={slot.key}
                    type="button"
                    onClick={() => setSelectedCategory(slot.key)}
                    className={`text-left p-3 rounded-xl border transition-colors cursor-pointer ${
                      selectedCategory === slot.key
                        ? 'border-blue-600 bg-blue-50/70 dark:bg-blue-500/15'
                        : 'border-[var(--cb-border)] hover:bg-[var(--cb-bg-subtle)]'
                    }`}
                  >
                    <p className="text-xs font-bold text-[var(--cb-text)]">{slot.label}</p>
                    <p className="text-[11px] text-[var(--cb-text-secondary)] mt-0.5">{slot.hint}</p>
                  </button>
                ))}
              </div>

              <label className="block border-2 border-dashed border-slate-300 dark:border-[#4D3744] hover:border-blue-500 rounded-xl p-6 text-center cursor-pointer bg-[var(--cb-bg-subtle)]/50 transition-colors">
                <input
                  type="file"
                  multiple
                  accept=".pdf,.xlsx,.csv,.png,.jpg,.jpeg"
                  onChange={handleFileUpload}
                  disabled={uploading}
                  className="hidden"
                />
                <Upload className="w-6 h-6 text-blue-600 mx-auto mb-2" />
                <p className="text-xs font-bold text-[var(--cb-text)]">
                  {uploading ? 'Encrypting & Extracting Documents...' : `Click to Upload ${UPLOAD_SLOTS.find((s) => s.key === selectedCategory)?.label}`}
                </p>
                <p className="text-[11px] text-[var(--cb-text-secondary)] mt-1">
                  Supports PDF, Excel (.xlsx), CSV, or clear photos up to 25 MB
                </p>
              </label>
            </div>

            {/* Uploaded List */}
            <div className="bg-[var(--cb-card)] rounded-2xl border border-[var(--cb-border)] p-6 shadow-xs space-y-3">
              <div className="flex items-center justify-between">
                <h2 className="text-sm font-bold text-[var(--cb-text)]">
                  2. Received Documents ({info.uploaded_documents?.length || 0})
                </h2>
                <span className="inline-flex items-center gap-1 text-[11px] text-emerald-700 font-semibold">
                  <ShieldCheck className="w-3.5 h-3.5" />
                  <span>Stored in Local Vault</span>
                </span>
              </div>
              {(info.uploaded_documents || []).length === 0 ? (
                <p className="text-xs text-[var(--cb-text-secondary)] py-3">
                  No documents uploaded yet. Select a category above to send your files.
                </p>
              ) : (
                <div className="divide-y divide-[var(--cb-border)] text-xs">
                  {info.uploaded_documents.map((doc) => (
                    <div key={doc.id} className="py-2.5 flex items-center justify-between gap-3">
                      <div className="flex items-center gap-2 min-w-0">
                        <FileText className="w-4 h-4 text-blue-600 shrink-0" />
                        <div className="min-w-0">
                          <p className="font-semibold text-[var(--cb-text)] truncate">{doc.filename}</p>
                          <p className="text-[11px] text-[var(--cb-text-secondary)]">{doc.category}</p>
                        </div>
                      </div>
                      <span className="px-2 py-0.5 rounded-full bg-emerald-50 text-emerald-700 border border-emerald-200 text-[10px] font-bold shrink-0">
                        {doc.processing_status === 'PARSED' ? 'Extracted ✓' : 'Received ✓'}
                      </span>
                    </div>
                  ))}
                </div>
              )}
            </div>
          </>
        )}
      </main>
    </div>
  )
}
