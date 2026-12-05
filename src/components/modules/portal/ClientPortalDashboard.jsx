import React, { useEffect, useState } from 'react'
import { useParams, Link } from 'react-router-dom'
import {
  ShieldCheck,
  FileText,
  CheckCircle2,
  Clock,
  Landmark,
  Lock,
  AlertCircle,
  Loader2,
  ArrowRight,
  MessageSquare,
  Upload,
  Send,
  Download,
  Briefcase,
  CheckSquare,
} from 'lucide-react'
import { useApp } from '../../../context/AppContext'
import apiClient from '../../../services/apiClient'
import { formatINR } from '../../../utils/formatters'

export default function ClientPortalDashboard() {
  const { caseId: routeCaseId } = useParams()
  const { authSession, signInBackendSession, signOutBackendSession } = useApp()

  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [loginError, setLoginError] = useState(null)
  const [isLoggingIn, setIsLoggingIn] = useState(false)
  const [isWakingServer, setIsWakingServer] = useState(false)

  useEffect(() => {
    apiClient.warmUp?.()
  }, [])

  const [portalMe, setPortalMe] = useState(null)
  const [selectedCaseId, setSelectedCaseId] = useState(routeCaseId || '')
  const [caseSummary, setCaseSummary] = useState(null)
  const [isLoading, setIsLoading] = useState(false)
  const [portalError, setPortalError] = useState(null)

  // Consent state
  const [consentChecked, setConsentChecked] = useState(true)
  const [isGrantingConsent, setIsGrantingConsent] = useState(false)
  const [consentSuccess, setConsentSuccess] = useState(null)

  // Personal & Bank form state
  const [profileForm, setProfileForm] = useState({
    email: '',
    mobile: '',
    dob_or_doi: '',
    father_name: '',
    address_line: '',
    city: '',
    state_code: '27',
    pin_code: '',
    bank_name: '',
    bank_ifsc: '',
    bank_account_no: '',
    bank_account_type: 'SB',
  })
  const [isSavingProfile, setIsSavingProfile] = useState(false)
  const [profileSavedMsg, setProfileSavedMsg] = useState(null)
  const [profileError, setProfileError] = useState(null)

  // Phase 4: Occupation & Simple Tax Questionnaire state
  const [questionnaireForm, setQuestionnaireForm] = useState({
    occupation_profile: 'SALARIED',
    gst_registered: false,
    gross_turnover: '',
    digital_upi_receipts: '',
    cash_receipts: '',
    savings_interest: '',
    fd_interest: '',
    dividend_income: '',
    home_loan_interest_24b: '',
    sec_80c: '',
    sec_80d_health: '',
    sec_80ccd_1b_nps: '',
    notes: '',
  })
  const [isSavingQuestionnaire, setIsSavingQuestionnaire] = useState(false)
  const [questionnaireMsg, setQuestionnaireMsg] = useState(null)
  const [questionnaireError, setQuestionnaireError] = useState(null)

  // Phase 2: Clarifications, Income Confirmation & Supporting Doc Upload state
  const [clarDrafts, setClarDrafts] = useState({})
  const [submittingClarId, setSubmittingClarId] = useState(null)
  const [clarMessage, setClarMessage] = useState(null)
  const [clarError, setClarError] = useState(null)

  const [incomeForm, setIncomeForm] = useState({
    savings_interest: '',
    fd_interest: '',
    home_loan_interest_24b: '',
    sec_80c: '',
    sec_80d_health: '',
  })
  const [incomeNote, setIncomeNote] = useState('')
  const [isSavingIncome, setIsSavingIncome] = useState(false)
  const [incomeSuccess, setIncomeSuccess] = useState(null)
  const [incomeError, setIncomeError] = useState(null)

  const [uploadCategory, setUploadCategory] = useState('BANK_STATEMENT')
  const [uploadFile, setUploadFile] = useState(null)
  const [isUploadingDoc, setIsUploadingDoc] = useState(false)
  const [uploadSuccess, setUploadSuccess] = useState(null)
  const [uploadError, setUploadError] = useState(null)

  const isClientAuth = authSession?.access_token && authSession?.role === 'CLIENT'

  const loadPortalData = async (preferredCaseId = routeCaseId) => {
    setIsLoading(true)
    setPortalError(null)
    try {
      const me = await apiClient.getPortalMe()
      setPortalMe(me)
      const targetCaseId = preferredCaseId || selectedCaseId || me?.cases?.[0]?.case_id || ''
      setSelectedCaseId(targetCaseId)
      if (targetCaseId) {
        const summary = await apiClient.getPortalCase(targetCaseId)
        setCaseSummary(summary)
        setProfileForm({
          email: summary.personal_info?.email || '',
          mobile: summary.personal_info?.mobile || '',
          dob_or_doi: summary.personal_info?.dob_or_doi || '',
          father_name: summary.personal_info?.father_name || '',
          address_line: summary.personal_info?.address_line || '',
          city: summary.personal_info?.city || '',
          state_code: summary.personal_info?.state_code || '27',
          pin_code: summary.personal_info?.pin_code || '',
          bank_name: summary.bank_details?.bank_name || '',
          bank_ifsc: summary.bank_details?.ifsc_code || '',
          bank_account_no: summary.bank_details?.account_number || '',
          bank_account_type: summary.bank_details?.account_type || 'SB',
        })
        const disc = summary.tax_questionnaire || {}
        setQuestionnaireForm({
          occupation_profile: summary.occupation_profile || disc.occupation_profile || 'SALARIED',
          gst_registered: Boolean(disc.gst_registered),
          gross_turnover: disc.gross_turnover !== undefined && disc.gross_turnover !== null ? String(disc.gross_turnover) : '',
          digital_upi_receipts: disc.digital_upi_receipts !== undefined && disc.digital_upi_receipts !== null ? String(disc.digital_upi_receipts) : '',
          cash_receipts: disc.cash_receipts !== undefined && disc.cash_receipts !== null ? String(disc.cash_receipts) : '',
          savings_interest: disc.savings_interest !== undefined && disc.savings_interest !== null ? String(disc.savings_interest) : '',
          fd_interest: disc.fd_interest !== undefined && disc.fd_interest !== null ? String(disc.fd_interest) : '',
          dividend_income: disc.dividend_income !== undefined && disc.dividend_income !== null ? String(disc.dividend_income) : '',
          home_loan_interest_24b: disc.home_loan_interest_24b !== undefined && disc.home_loan_interest_24b !== null ? String(disc.home_loan_interest_24b) : '',
          sec_80c: disc.sec_80c !== undefined && disc.sec_80c !== null ? String(disc.sec_80c) : '',
          sec_80d_health: disc.sec_80d_health !== undefined && disc.sec_80d_health !== null ? String(disc.sec_80d_health) : '',
          sec_80ccd_1b_nps: disc.sec_80ccd_1b_nps !== undefined && disc.sec_80ccd_1b_nps !== null ? String(disc.sec_80ccd_1b_nps) : '',
          notes: disc.notes || '',
        })
      }
    } catch (err) {
      setPortalError(err?.message || 'Unable to load your tax portal record.')
    } finally {
      setIsLoading(false)
    }
  }

  useEffect(() => {
    if (isClientAuth) {
      loadPortalData(routeCaseId)
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [isClientAuth, routeCaseId])

  const handleClientLogin = async (e) => {
    e.preventDefault()
    setLoginError(null)
    setIsLoggingIn(true)
    setIsWakingServer(false)
    const wakeTimer = setTimeout(() => setIsWakingServer(true), 2000)
    try {
      const session = await signInBackendSession({ username: email.trim(), credential: password })
      if (session?.role !== 'CLIENT') {
        setLoginError('This login belongs to a CA Partner or Staff account. Use the CA Workspace instead.')
        return
      }
      setPassword('')
    } catch (err) {
      setLoginError(err?.message || 'Invalid portal email or password.')
    } finally {
      clearTimeout(wakeTimer)
      setIsWakingServer(false)
      setIsLoggingIn(false)
    }
  }

  const handleGrantConsent = async () => {
    if (!selectedCaseId || !consentChecked) return
    setIsGrantingConsent(true)
    setConsentSuccess(null)
    try {
      await apiClient.grantPortalConsent(selectedCaseId, { otp_confirmed: true })
      setConsentSuccess('Digital DPDP consent recorded for this tax year.')
      await loadPortalData(selectedCaseId)
    } catch (err) {
      setPortalError(err?.message || 'Failed to record consent.')
    } finally {
      setIsGrantingConsent(false)
    }
  }

  const handleSaveProfile = async (e) => {
    e.preventDefault()
    if (!selectedCaseId) return
    setIsSavingProfile(true)
    setProfileSavedMsg(null)
    setProfileError(null)
    try {
      await apiClient.updatePortalProfile(selectedCaseId, profileForm)
      setProfileSavedMsg('Personal contact and refund bank account confirmed.')
      await loadPortalData(selectedCaseId)
    } catch (err) {
      setProfileError(err?.message || 'Unable to save details. Check IFSC code (11 characters).')
    } finally {
      setIsSavingProfile(false)
    }
  }

  const handleRespondClarification = async (clarId) => {
    if (!selectedCaseId) return
    const draft = clarDrafts[clarId] || {}
    const responseText = (draft.responseText || '').trim()
    if (!responseText) {
      setClarError('Please type a brief explanation before submitting your response.')
      return
    }
    setSubmittingClarId(clarId)
    setClarError(null)
    setClarMessage(null)
    try {
      const rawVal = draft.submittedValue
      const submittedValue =
        rawVal !== undefined && rawVal !== null && String(rawVal).trim() !== ''
          ? Number.isNaN(Number(rawVal))
            ? String(rawVal).trim()
            : Number(rawVal)
          : null
      await apiClient.respondPortalClarification(selectedCaseId, clarId, {
        responseText,
        submittedValue,
      })
      setClarMessage('Your response has been sent securely to your Chartered Accountant.')
      await loadPortalData(selectedCaseId)
    } catch (err) {
      setClarError(err?.message || 'Unable to submit your response.')
    } finally {
      setSubmittingClarId(null)
    }
  }

  const handleConfirmIncome = async (e) => {
    e.preventDefault()
    if (!selectedCaseId) return
    const updates = {}
    if (incomeForm.savings_interest !== '') {
      updates['other_sources.savings_interest'] = Number(incomeForm.savings_interest) || 0
    }
    if (incomeForm.fd_interest !== '') {
      updates['other_sources.fd_interest'] = Number(incomeForm.fd_interest) || 0
    }
    if (incomeForm.home_loan_interest_24b !== '') {
      updates['house_property.home_loan_interest_24b'] = Number(incomeForm.home_loan_interest_24b) || 0
    }
    if (incomeForm.sec_80c !== '') {
      updates['deductions.sec_80c'] = Number(incomeForm.sec_80c) || 0
    }
    if (incomeForm.sec_80d_health !== '') {
      updates['deductions.sec_80d_health'] = Number(incomeForm.sec_80d_health) || 0
    }

    if (Object.keys(updates).length === 0) {
      setIncomeError('Enter at least one income or deduction figure to confirm.')
      return
    }

    setIsSavingIncome(true)
    setIncomeError(null)
    setIncomeSuccess(null)
    try {
      await apiClient.confirmPortalIncome(selectedCaseId, updates, incomeNote.trim() || null)
      setIncomeSuccess('Confirmed figures submitted for your CA review.')
      setIncomeNote('')
      await loadPortalData(selectedCaseId)
    } catch (err) {
      setIncomeError(err?.message || 'Unable to submit income details.')
    } finally {
      setIsSavingIncome(false)
    }
  }

  const handleSaveQuestionnaire = async (e) => {
    e.preventDefault()
    if (!selectedCaseId) return
    setIsSavingQuestionnaire(true)
    setQuestionnaireMsg(null)
    setQuestionnaireError(null)
    try {
      const payload = {
        occupation_profile: questionnaireForm.occupation_profile || 'SALARIED',
        gst_registered: Boolean(questionnaireForm.gst_registered),
      }
      const numericKeys = [
        'gross_turnover',
        'digital_upi_receipts',
        'cash_receipts',
        'savings_interest',
        'fd_interest',
        'dividend_income',
        'home_loan_interest_24b',
        'sec_80c',
        'sec_80d_health',
        'sec_80ccd_1b_nps',
      ]
      for (const k of numericKeys) {
        if (questionnaireForm[k] !== '' && questionnaireForm[k] !== null && questionnaireForm[k] !== undefined) {
          payload[k] = Number(questionnaireForm[k]) || 0
        }
      }
      if (questionnaireForm.notes?.trim()) {
        payload.notes = questionnaireForm.notes.trim()
      }
      const updatedSummary = await apiClient.submitPortalQuestionnaire(selectedCaseId, payload)
      setCaseSummary(updatedSummary)
      setQuestionnaireMsg('Taxpayer income questionnaire & live estimate updated for your CA.')
    } catch (err) {
      setQuestionnaireError(err?.message || 'Unable to save tax questionnaire.')
    } finally {
      setIsSavingQuestionnaire(false)
    }
  }

  const handleDownloadPortalDoc = async (doc) => {
    if (!selectedCaseId || !doc?.id) return
    setUploadError(null)
    try {
      const res = await apiClient.downloadPortalDocument(selectedCaseId, doc.id)
      const url = URL.createObjectURL(res.blob)
      const link = document.createElement('a')
      link.href = url
      link.download = res.filename || doc.filename
      link.click()
      URL.revokeObjectURL(url)
    } catch (err) {
      setUploadError(err?.message || 'Failed to download document securely.')
    }
  }

  const handleUploadPortalDoc = async (e) => {
    e.preventDefault()
    if (!selectedCaseId || !uploadFile) return
    setIsUploadingDoc(true)
    setUploadError(null)
    setUploadSuccess(null)
    try {
      const res = await apiClient.uploadPortalDocument(selectedCaseId, uploadFile, uploadCategory)
      setUploadSuccess(`Uploaded "${res.filename}" (${res.category}) safely to your tax case.`)
      setUploadFile(null)
      await loadPortalData(selectedCaseId)
    } catch (err) {
      setUploadError(err?.message || 'Unable to upload document.')
    } finally {
      setIsUploadingDoc(false)
    }
  }

  if (!isClientAuth) {
    return (
      <div className="max-w-md mx-auto my-8 bg-white rounded-2xl border border-slate-200 p-6 sm:p-8 shadow-xs space-y-5">
        <div className="space-y-1.5">
          <div className="w-10 h-10 rounded-xl bg-slate-900 text-white flex items-center justify-center mb-3">
            <Lock className="w-5 h-5" />
          </div>
          <h1 className="text-lg font-bold text-slate-900">Sign In to Your Taxpayer Portal</h1>
          <p className="text-xs text-slate-600 leading-relaxed">
            Review requested documents, grant DPDP digital consent, confirm your refund bank account, and track your Income Tax Return status safely.
          </p>
        </div>

        {authSession?.access_token && authSession?.role !== 'CLIENT' && (
          <div className="p-3 rounded-xl bg-amber-50 border border-amber-200 text-xs text-amber-900 space-y-2">
            <p className="font-semibold">
              Currently signed in as {authSession.actor_name} ({authSession.role}).
            </p>
            <div className="flex items-center gap-2">
              <Link
                to="/firm-clients"
                className="px-3 py-1.5 rounded-lg bg-slate-900 text-white font-semibold inline-flex items-center gap-1"
              >
                <span>Open CA Workspace</span>
                <ArrowRight className="w-3.5 h-3.5" />
              </Link>
              <button
                type="button"
                onClick={signOutBackendSession}
                className="px-3 py-1.5 rounded-lg border border-amber-300 bg-white text-slate-700 font-semibold cursor-pointer"
              >
                Switch Account
              </button>
            </div>
          </div>
        )}

        {loginError && (
          <div role="alert" className="p-3 rounded-xl bg-rose-50 border border-rose-200 text-xs text-rose-800 flex items-start gap-2">
            <AlertCircle className="w-4 h-4 text-rose-600 shrink-0 mt-0.5" />
            <span>{loginError}</span>
          </div>
        )}

        <form onSubmit={handleClientLogin} className="space-y-3 text-xs">
          <div>
            <label htmlFor="portal-login-email" className="block font-semibold text-slate-700 mb-1">
              Registered Email Address
            </label>
            <input
              id="portal-login-email"
              type="email"
              required
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              placeholder="name@example.com"
              className="w-full px-3 py-2 rounded-lg border border-slate-200 bg-slate-50 focus:bg-white focus:outline-hidden focus:ring-2 focus:ring-slate-300"
            />
          </div>
          <div>
            <label htmlFor="portal-login-password" className="block font-semibold text-slate-700 mb-1">
              Portal Password
            </label>
            <input
              id="portal-login-password"
              type="password"
              required
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              placeholder="Enter your portal password"
              className="w-full px-3 py-2 rounded-lg border border-slate-200 bg-slate-50 focus:bg-white focus:outline-hidden focus:ring-2 focus:ring-slate-300"
            />
          </div>
          <button
            type="submit"
            disabled={isLoggingIn}
            className="w-full py-2.5 rounded-lg bg-slate-900 hover:bg-slate-800 text-white font-semibold transition-colors cursor-pointer disabled:opacity-60"
          >
            {isLoggingIn
              ? isWakingServer
                ? 'Waking server & signing in...'
                : 'Signing In...'
              : 'Access My Tax Return Portal'}
          </button>
          {isLoggingIn && isWakingServer && (
            <p className="text-[11px] text-slate-500 text-center">
              Connecting to backend server — first load after idle may take ~20–40 seconds.
            </p>
          )}
        </form>

        <p className="text-[11px] text-slate-500 pt-2 border-t border-slate-100 leading-relaxed">
          Have an invitation link from your Chartered Accountant? Open your `/invite/...` link directly to set your portal password.
        </p>
      </div>
    )
  }

  if (isLoading && !caseSummary) {
    return (
      <div className="bg-white rounded-2xl border border-slate-200 p-12 text-center text-xs text-slate-500 flex flex-col items-center gap-3">
        <Loader2 className="w-6 h-6 animate-spin text-slate-400" />
        <span>Loading your Income Tax Portal...</span>
      </div>
    )
  }

  if (portalError && !caseSummary) {
    return (
      <div role="alert" className="bg-rose-50 border border-rose-200 rounded-xl p-5 text-xs text-rose-800 flex items-start gap-2.5">
        <AlertCircle className="w-4 h-4 text-rose-600 shrink-0 mt-0.5" />
        <div>
          <p className="font-bold">Could Not Load Tax Portal</p>
          <p className="mt-1">{portalError}</p>
        </div>
      </div>
    )
  }

  return (
    <div className="space-y-6">
      {/* Header Summary Card */}
      <div className="bg-white rounded-2xl border border-slate-200 p-6 shadow-xs flex flex-col md:flex-row md:items-center justify-between gap-4">
        <div>
          <div className="flex items-center gap-2 flex-wrap">
            <span className="text-[11px] font-bold uppercase tracking-wider px-2.5 py-0.5 rounded-md bg-slate-100 text-slate-700 border border-slate-200">
              AY {caseSummary?.assessment_year || '2025-26'}
            </span>
            <span className="text-[11px] font-semibold px-2.5 py-0.5 rounded-md bg-emerald-50 text-emerald-700 border border-emerald-200">
              {caseSummary?.client_status_label || 'In Preparation'}
            </span>
          </div>
          <h1 className="text-xl font-bold text-slate-900 mt-2">
            Welcome, {portalMe?.name || caseSummary?.client_name}
          </h1>
          <p className="text-xs text-slate-500 mt-0.5">
            PAN <span className="font-mono font-semibold text-slate-700">{caseSummary?.pan}</span> • Managed by{' '}
            <span className="font-semibold text-slate-700">{caseSummary?.firm_name}</span>
          </p>
        </div>

        {portalMe?.cases?.length > 1 && (
          <div className="shrink-0">
            <label className="block text-[10px] font-semibold uppercase tracking-wider text-slate-400 mb-1">
              Select Tax Year Case
            </label>
            <select
              value={selectedCaseId}
              onChange={(e) => {
                setSelectedCaseId(e.target.value)
                loadPortalData(e.target.value)
              }}
              className="px-3 py-2 rounded-lg border border-slate-200 bg-slate-50 text-xs font-semibold text-slate-800"
            >
              {portalMe.cases.map((c) => (
                <option key={c.case_id} value={c.case_id}>
                  AY {c.assessment_year} ({c.selected_itr_form})
                </option>
              ))}
            </select>
          </div>
        )}
      </div>

      {/* Pending Action Checklist */}
      {caseSummary?.pending_actions?.length > 0 && (
        <div className="bg-amber-50/80 border border-amber-200 rounded-2xl p-5 space-y-2.5">
          <div className="flex items-center gap-2 text-amber-900 font-bold text-xs uppercase tracking-wider">
            <Clock className="w-4 h-4 text-amber-600" />
            <span>Action Items From Your CA Team</span>
          </div>
          <ul className="space-y-1.5 text-xs text-amber-900 pl-6 list-disc">
            {caseSummary.pending_actions.map((item, idx) => (
              <li key={idx}>{item}</li>
            ))}
          </ul>
        </div>
      )}

      {/* Two-Column Core Cards: Consent + Bank/Personal Info */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        {/* DPDP Consent Card */}
        <div className="bg-white rounded-2xl border border-slate-200 p-6 shadow-xs flex flex-col justify-between space-y-4">
          <div className="space-y-2">
            <div className="flex items-center justify-between">
              <span className="inline-flex items-center gap-1.5 text-xs font-bold text-slate-900">
                <ShieldCheck className="w-4 h-4 text-emerald-600" />
                <span>DPDP Digital Consent</span>
              </span>
              <span
                className={`text-[10px] font-bold px-2 py-0.5 rounded-full border ${
                  caseSummary?.consent_status === 'ACTIVE'
                    ? 'bg-emerald-50 text-emerald-700 border-emerald-200'
                    : 'bg-amber-50 text-amber-700 border-amber-200'
                }`}
              >
                {caseSummary?.consent_status === 'ACTIVE' ? 'ACTIVE ✓' : 'PENDING'}
              </span>
            </div>
            <p className="text-xs text-slate-600 leading-relaxed">
              Under the Digital Personal Data Protection Act, 2023, your explicit consent authorizes{' '}
              <strong>{caseSummary?.firm_name}</strong> to inspect your Form 16, Form 26AS, AIS/TIS, and prepare your statutory Income Tax Return for AY {caseSummary?.assessment_year}.
            </p>
            {consentSuccess && (
              <p className="text-xs font-semibold text-emerald-700 bg-emerald-50 border border-emerald-200 rounded-lg px-3 py-2">
                {consentSuccess}
              </p>
            )}
          </div>

          {caseSummary?.consent_status !== 'ACTIVE' ? (
            <div className="space-y-3 pt-2 border-t border-slate-100">
              <label className="flex items-start gap-2 text-xs text-slate-700 cursor-pointer">
                <input
                  type="checkbox"
                  checked={consentChecked}
                  onChange={(e) => setConsentChecked(e.target.checked)}
                  className="mt-0.5 rounded border-slate-300"
                />
                <span>
                  I authorize {caseSummary?.firm_name} to process my tax documents and compute my ITR for AY {caseSummary?.assessment_year}.
                </span>
              </label>
              <button
                type="button"
                onClick={handleGrantConsent}
                disabled={isGrantingConsent || !consentChecked}
                className="px-4 py-2 rounded-lg bg-slate-900 hover:bg-slate-800 text-white text-xs font-semibold cursor-pointer disabled:opacity-50"
              >
                {isGrantingConsent ? 'Recording Consent...' : 'Confirm & Grant Digital Consent'}
              </button>
            </div>
          ) : (
            <div className="pt-3 border-t border-slate-100 text-[11px] text-slate-500 flex items-center gap-1.5">
              <CheckCircle2 className="w-3.5 h-3.5 text-emerald-600" />
              <span>Authorization recorded and active for this return.</span>
            </div>
          )}
        </div>

        {/* Confirm Personal & Bank Details Card */}
        <div className="bg-white rounded-2xl border border-slate-200 p-6 shadow-xs space-y-4">
          <div className="flex items-center gap-2 text-xs font-bold text-slate-900">
            <Landmark className="w-4 h-4 text-slate-700" />
            <span>Personal & Refund Bank Confirmation</span>
          </div>

          {profileError && (
            <div role="alert" className="text-xs text-rose-700 bg-rose-50 border border-rose-200 rounded-lg px-3 py-2">
              {profileError}
            </div>
          )}
          {profileSavedMsg && (
            <div className="text-xs text-emerald-700 bg-emerald-50 border border-emerald-200 rounded-lg px-3 py-2">
              {profileSavedMsg}
            </div>
          )}

          <form onSubmit={handleSaveProfile} className="grid grid-cols-1 sm:grid-cols-2 gap-3 text-xs">
            <div>
              <label className="block font-semibold text-slate-700 mb-1">Email Address</label>
              <input
                type="email"
                value={profileForm.email}
                onChange={(e) => setProfileForm({ ...profileForm, email: e.target.value })}
                className="w-full px-3 py-2 rounded-lg border border-slate-200 bg-slate-50 focus:bg-white focus:outline-hidden"
              />
            </div>
            <div>
              <label className="block font-semibold text-slate-700 mb-1">Mobile Number</label>
              <input
                type="text"
                value={profileForm.mobile}
                onChange={(e) => setProfileForm({ ...profileForm, mobile: e.target.value })}
                className="w-full px-3 py-2 rounded-lg border border-slate-200 bg-slate-50 focus:bg-white focus:outline-hidden"
              />
            </div>
            <div>
              <label className="block font-semibold text-slate-700 mb-1">Date of Birth (YYYY-MM-DD)</label>
              <input
                type="text"
                value={profileForm.dob_or_doi}
                onChange={(e) => setProfileForm({ ...profileForm, dob_or_doi: e.target.value })}
                placeholder="1990-05-14"
                className="w-full px-3 py-2 rounded-lg border border-slate-200 bg-slate-50 focus:bg-white focus:outline-hidden"
              />
            </div>
            <div>
              <label className="block font-semibold text-slate-700 mb-1">Father&apos;s Name (Verification)</label>
              <input
                type="text"
                data-testid="portal-father-name-input"
                value={profileForm.father_name}
                onChange={(e) => setProfileForm({ ...profileForm, father_name: e.target.value })}
                placeholder="Full name as per PAN"
                className="w-full px-3 py-2 rounded-lg border border-slate-200 bg-slate-50 focus:bg-white focus:outline-hidden"
              />
            </div>
            <div className="sm:col-span-2">
              <label className="block font-semibold text-slate-700 mb-1">Residential Address</label>
              <input
                type="text"
                data-testid="portal-address-line-input"
                value={profileForm.address_line}
                onChange={(e) => setProfileForm({ ...profileForm, address_line: e.target.value })}
                placeholder="Flat / House No., Building, Locality"
                className="w-full px-3 py-2 rounded-lg border border-slate-200 bg-slate-50 focus:bg-white focus:outline-hidden"
              />
            </div>
            <div>
              <label className="block font-semibold text-slate-700 mb-1">City / Town</label>
              <input
                type="text"
                data-testid="portal-city-input"
                value={profileForm.city}
                onChange={(e) => setProfileForm({ ...profileForm, city: e.target.value })}
                placeholder="e.g. Pune"
                className="w-full px-3 py-2 rounded-lg border border-slate-200 bg-slate-50 focus:bg-white focus:outline-hidden"
              />
            </div>
            <div>
              <label className="block font-semibold text-slate-700 mb-1">PIN Code (6 digits)</label>
              <input
                type="text"
                maxLength={6}
                data-testid="portal-pin-code-input"
                value={profileForm.pin_code}
                onChange={(e) => setProfileForm({ ...profileForm, pin_code: e.target.value.replace(/\D/g, '') })}
                placeholder="e.g. 411001"
                className="w-full font-mono px-3 py-2 rounded-lg border border-slate-200 bg-slate-50 focus:bg-white focus:outline-hidden"
              />
            </div>
            <div>
              <label className="block font-semibold text-slate-700 mb-1">Bank Name</label>
              <input
                type="text"
                value={profileForm.bank_name}
                onChange={(e) => setProfileForm({ ...profileForm, bank_name: e.target.value })}
                placeholder="e.g. HDFC Bank Ltd"
                className="w-full px-3 py-2 rounded-lg border border-slate-200 bg-slate-50 focus:bg-white focus:outline-hidden"
              />
            </div>
            <div>
              <label className="block font-semibold text-slate-700 mb-1">IFSC Code (11 chars)</label>
              <input
                type="text"
                maxLength={11}
                value={profileForm.bank_ifsc}
                onChange={(e) => setProfileForm({ ...profileForm, bank_ifsc: e.target.value.toUpperCase() })}
                placeholder="e.g. HDFC0000060"
                className="w-full font-mono uppercase px-3 py-2 rounded-lg border border-slate-200 bg-slate-50 focus:bg-white focus:outline-hidden"
              />
            </div>
            <div className="sm:col-span-2">
              <label className="block font-semibold text-slate-700 mb-1">Bank Account Number (For Direct Tax Refund)</label>
              <input
                type="text"
                value={profileForm.bank_account_no}
                onChange={(e) => setProfileForm({ ...profileForm, bank_account_no: e.target.value })}
                placeholder="Enter refund account number"
                className="w-full font-mono px-3 py-2 rounded-lg border border-slate-200 bg-slate-50 focus:bg-white focus:outline-hidden"
              />
            </div>
            <div className="sm:col-span-2 flex justify-end pt-1">
              <button
                type="submit"
                disabled={isSavingProfile}
                data-testid="portal-save-profile-btn"
                className="px-4 py-2 rounded-lg bg-slate-900 hover:bg-slate-800 text-white font-semibold cursor-pointer disabled:opacity-60"
              >
                {isSavingProfile ? 'Saving...' : 'Confirm Personal & Bank Details'}
              </button>
            </div>
          </form>
        </div>
      </div>

      {/* Simple Income Profile & Kirana / Salaried Questionnaire */}
      <div
        className="bg-white rounded-2xl border border-slate-200 p-6 shadow-xs space-y-4"
        data-testid="portal-questionnaire-card"
      >
        <div className="flex items-center justify-between flex-wrap gap-2">
          <div className="flex items-center gap-2">
            <Briefcase className="w-4 h-4 text-slate-700" />
            <div>
              <h2 className="text-sm font-bold text-slate-900">Your Income Source &amp; Simple Tax Questions</h2>
              <p className="text-xs text-slate-500">
                Tell us how you earned during the year so your CA prepares the right ITR checklist and computes your tax accurately.
              </p>
            </div>
          </div>
          <span className="text-[11px] font-semibold px-2.5 py-1 rounded-full bg-slate-100 text-slate-700 border border-slate-200">
            {questionnaireForm.occupation_profile === 'SHOPKEEPER_RETAIL'
              ? 'Retail / Kirana (Sec 44AD ITR-4)'
              : questionnaireForm.occupation_profile === 'FREELANCER_PROFESSIONAL'
              ? 'Professional / Freelancer (Sec 44ADA)'
              : 'Salaried / Individual'}
          </span>
        </div>

        {questionnaireMsg && (
          <div className="p-2.5 rounded-lg bg-emerald-50 border border-emerald-200 text-xs text-emerald-800">
            {questionnaireMsg}
          </div>
        )}
        {questionnaireError && (
          <div role="alert" className="p-2.5 rounded-lg bg-rose-50 border border-rose-200 text-xs text-rose-800">
            {questionnaireError}
          </div>
        )}

        <form onSubmit={handleSaveQuestionnaire} className="space-y-4 text-xs">
          <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
            <div>
              <label className="block font-semibold text-slate-700 mb-1">Primary Income Type</label>
              <select
                data-testid="portal-occupation-select"
                value={questionnaireForm.occupation_profile}
                onChange={(e) => setQuestionnaireForm({ ...questionnaireForm, occupation_profile: e.target.value })}
                className="w-full px-3 py-2 rounded-lg border border-slate-200 bg-slate-50 focus:bg-white focus:outline-hidden font-medium"
              >
                <option value="SALARIED">Salaried Employee (Form 16)</option>
                <option value="SHOPKEEPER_RETAIL">Kirana / Retail Shopkeeper (Sec 44AD)</option>
                <option value="FREELANCER_PROFESSIONAL">Doctor / Consultant / Freelancer (Sec 44ADA)</option>
                <option value="INVESTOR_CAPITAL_GAINS">Salaried + Shares / Mutual Funds</option>
                <option value="RETIRED_SENIOR">Pension / Fixed Deposit Interest</option>
              </select>
            </div>

            {questionnaireForm.occupation_profile === 'SHOPKEEPER_RETAIL' ||
            questionnaireForm.occupation_profile === 'FREELANCER_PROFESSIONAL' ? (
              <>
                <div>
                  <label className="block font-semibold text-slate-700 mb-1">Digital / UPI / Bank Sales (INR)</label>
                  <input
                    type="number"
                    min="0"
                    data-testid="portal-q-digital-receipts"
                    value={questionnaireForm.digital_upi_receipts}
                    onChange={(e) => setQuestionnaireForm({ ...questionnaireForm, digital_upi_receipts: e.target.value })}
                    placeholder="e.g. 2500000"
                    className="w-full font-mono px-3 py-2 rounded-lg border border-slate-200 bg-slate-50 focus:bg-white focus:outline-hidden"
                  />
                </div>
                <div>
                  <label className="block font-semibold text-slate-700 mb-1">Cash Sales / Counter Receipts (INR)</label>
                  <input
                    type="number"
                    min="0"
                    data-testid="portal-q-cash-receipts"
                    value={questionnaireForm.cash_receipts}
                    onChange={(e) => setQuestionnaireForm({ ...questionnaireForm, cash_receipts: e.target.value })}
                    placeholder="e.g. 1700000"
                    className="w-full font-mono px-3 py-2 rounded-lg border border-slate-200 bg-slate-50 focus:bg-white focus:outline-hidden"
                  />
                </div>
              </>
            ) : (
              <>
                <div>
                  <label className="block font-semibold text-slate-700 mb-1">Annual Savings Interest (INR)</label>
                  <input
                    type="number"
                    min="0"
                    data-testid="portal-q-savings-interest"
                    value={questionnaireForm.savings_interest}
                    onChange={(e) => setQuestionnaireForm({ ...questionnaireForm, savings_interest: e.target.value })}
                    placeholder="e.g. 14000"
                    className="w-full font-mono px-3 py-2 rounded-lg border border-slate-200 bg-slate-50 focus:bg-white focus:outline-hidden"
                  />
                </div>
                <div>
                  <label className="block font-semibold text-slate-700 mb-1">Section 80C Investments (INR)</label>
                  <input
                    type="number"
                    min="0"
                    data-testid="portal-q-sec80c"
                    value={questionnaireForm.sec_80c}
                    onChange={(e) => setQuestionnaireForm({ ...questionnaireForm, sec_80c: e.target.value })}
                    placeholder="e.g. 150000"
                    className="w-full font-mono px-3 py-2 rounded-lg border border-slate-200 bg-slate-50 focus:bg-white focus:outline-hidden"
                  />
                </div>
              </>
            )}
          </div>

          <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3 pt-1">
            {questionnaireForm.occupation_profile === 'SHOPKEEPER_RETAIL' ? (
              <label className="inline-flex items-center gap-2 text-xs text-slate-700 cursor-pointer">
                <input
                  type="checkbox"
                  checked={questionnaireForm.gst_registered}
                  onChange={(e) => setQuestionnaireForm({ ...questionnaireForm, gst_registered: e.target.checked })}
                  className="rounded border-slate-300"
                />
                <span>My shop/business has GST registration (add GSTR-3B to my checklist)</span>
              </label>
            ) : (
              <span className="text-[11px] text-slate-500">
                Your CA will match these numbers against TRACES Form 26AS &amp; AIS before filing.
              </span>
            )}
            <button
              type="submit"
              disabled={isSavingQuestionnaire}
              data-testid="portal-save-questionnaire-btn"
              className="px-4 py-2 rounded-lg bg-slate-900 hover:bg-slate-800 text-white font-semibold cursor-pointer disabled:opacity-60 shrink-0"
            >
              {isSavingQuestionnaire ? 'Updating...' : 'Save Income Questionnaire'}
            </button>
          </div>
        </form>
      </div>

      {/* Questions & Clarification Requests From CA (Internal CA Notes Never Exposed) */}
      <div
        className="bg-white rounded-2xl border border-slate-200 p-6 shadow-xs space-y-4"
        data-testid="portal-clarifications-card"
      >
        <div className="flex items-center justify-between flex-wrap gap-2">
          <div className="flex items-center gap-2">
            <MessageSquare className="w-4 h-4 text-slate-700" />
            <div>
              <h2 className="text-sm font-bold text-slate-900">Questions From Your Chartered Accountant</h2>
              <p className="text-xs text-slate-500">
                Respond to clarification requests below so your CA can finalize your return accurately.
              </p>
            </div>
          </div>
          <span className="text-xs font-medium text-slate-500">
            {caseSummary?.clarifications?.length || 0} request(s)
          </span>
        </div>

        {clarMessage && (
          <div className="p-2.5 rounded-lg bg-emerald-50 border border-emerald-200 text-xs text-emerald-800">
            {clarMessage}
          </div>
        )}
        {clarError && (
          <div className="p-2.5 rounded-lg bg-rose-50 border border-rose-200 text-xs text-rose-800">
            {clarError}
          </div>
        )}

        {!caseSummary?.clarifications?.length ? (
          <p className="text-xs text-slate-500">
            No pending clarification questions from your CA right now.
          </p>
        ) : (
          <div className="space-y-3">
            {caseSummary.clarifications.map((clr) => {
              const draft = clarDrafts[clr.id] || {
                responseText: clr.client_response_text || '',
                submittedValue:
                  clr.client_submitted_value !== null && clr.client_submitted_value !== undefined
                    ? String(clr.client_submitted_value)
                    : '',
              }
              return (
                <div
                  key={clr.id}
                  data-testid={`portal-clarification-${clr.id}`}
                  className="p-4 rounded-xl border border-slate-200 bg-slate-50 space-y-2.5 text-xs"
                >
                  <div className="flex items-center justify-between gap-2">
                    <span className="font-bold text-slate-900">{clr.question_title}</span>
                    <span
                      className={`text-[11px] font-semibold px-2.5 py-0.5 rounded-full border ${
                        clr.status === 'CA_ACCEPTED'
                          ? 'bg-emerald-50 text-emerald-700 border-emerald-200'
                          : clr.status === 'CLIENT_ANSWERED'
                          ? 'bg-sky-50 text-sky-700 border-sky-200'
                          : 'bg-amber-50 text-amber-800 border-amber-200'
                      }`}
                    >
                      {clr.status === 'CA_ACCEPTED'
                        ? 'Accepted by CA'
                        : clr.status === 'CLIENT_ANSWERED'
                        ? 'Submitted for CA Review'
                        : 'Action Needed'}
                    </span>
                  </div>
                  <p className="text-slate-700">{clr.question_prompt}</p>

                  {clr.status === 'CA_ACCEPTED' ? (
                    <div className="p-2.5 rounded-lg bg-white border border-slate-200 text-slate-800">
                      <span className="font-semibold">Your confirmed answer: </span>
                      {clr.client_response_text}
                      {clr.client_submitted_value !== null && clr.client_submitted_value !== undefined && (
                        <span className="ml-2 font-mono font-bold">
                          ({String(clr.client_submitted_value)})
                        </span>
                      )}
                    </div>
                  ) : (
                    <div className="grid grid-cols-1 sm:grid-cols-12 gap-2.5 items-end pt-1">
                      <div className="sm:col-span-7">
                        <label className="block font-medium text-slate-700 mb-1">
                          Your Explanation / Response
                        </label>
                        <input
                          type="text"
                          value={draft.responseText}
                          onChange={(e) =>
                            setClarDrafts((prev) => ({
                              ...prev,
                              [clr.id]: { ...draft, responseText: e.target.value },
                            }))
                          }
                          placeholder="Type your response..."
                          className="w-full px-3 py-2 rounded-lg border border-slate-200 bg-white focus:outline-hidden"
                        />
                      </div>
                      <div className="sm:col-span-3">
                        <label className="block font-medium text-slate-700 mb-1">
                          Amount / Value (Optional)
                        </label>
                        <input
                          type="text"
                          value={draft.submittedValue}
                          onChange={(e) =>
                            setClarDrafts((prev) => ({
                              ...prev,
                              [clr.id]: { ...draft, submittedValue: e.target.value },
                            }))
                          }
                          placeholder="e.g. 15000"
                          className="w-full font-mono px-3 py-2 rounded-lg border border-slate-200 bg-white focus:outline-hidden"
                        />
                      </div>
                      <div className="sm:col-span-2">
                        <button
                          type="button"
                          onClick={() => handleRespondClarification(clr.id)}
                          disabled={submittingClarId === clr.id}
                          data-testid={`portal-submit-clarification-${clr.id}`}
                          className="w-full px-3 py-2 rounded-lg bg-slate-900 hover:bg-slate-800 text-white font-semibold inline-flex items-center justify-center gap-1 cursor-pointer disabled:opacity-50"
                        >
                          <Send className="w-3.5 h-3.5" />
                          <span>{submittingClarId === clr.id ? 'Sending...' : 'Reply'}</span>
                        </button>
                      </div>
                    </div>
                  )}
                </div>
              )
            })}
          </div>
        )}
      </div>

      {/* Confirm Additional Income & Deductions */}
      <div
        className="bg-white rounded-2xl border border-slate-200 p-6 shadow-xs space-y-4"
        data-testid="portal-income-confirm-card"
      >
        <div>
          <h2 className="text-sm font-bold text-slate-900">Confirm Interest &amp; Deduction Details</h2>
          <p className="text-xs text-slate-500">
            Share savings interest, fixed deposit interest, or Chapter VI-A deductions not yet listed on your Form 16. Your CA will verify before filing.
          </p>
        </div>

        {incomeSuccess && (
          <div className="p-2.5 rounded-lg bg-emerald-50 border border-emerald-200 text-xs text-emerald-800">
            {incomeSuccess}
          </div>
        )}
        {incomeError && (
          <div className="p-2.5 rounded-lg bg-rose-50 border border-rose-200 text-xs text-rose-800">
            {incomeError}
          </div>
        )}

        <form onSubmit={handleConfirmIncome} className="grid grid-cols-1 sm:grid-cols-3 gap-3 text-xs">
          <div>
            <label className="block font-semibold text-slate-700 mb-1">Savings Interest (INR)</label>
            <input
              type="number"
              min="0"
              value={incomeForm.savings_interest}
              onChange={(e) => setIncomeForm({ ...incomeForm, savings_interest: e.target.value })}
              placeholder="e.g. 12500"
              className="w-full font-mono px-3 py-2 rounded-lg border border-slate-200 bg-slate-50 focus:bg-white focus:outline-hidden"
            />
          </div>
          <div>
            <label className="block font-semibold text-slate-700 mb-1">Fixed Deposit Interest (INR)</label>
            <input
              type="number"
              min="0"
              value={incomeForm.fd_interest}
              onChange={(e) => setIncomeForm({ ...incomeForm, fd_interest: e.target.value })}
              placeholder="e.g. 24000"
              className="w-full font-mono px-3 py-2 rounded-lg border border-slate-200 bg-slate-50 focus:bg-white focus:outline-hidden"
            />
          </div>
          <div>
            <label className="block font-semibold text-slate-700 mb-1">Home Loan Interest u/s 24(b)</label>
            <input
              type="number"
              min="0"
              value={incomeForm.home_loan_interest_24b}
              onChange={(e) => setIncomeForm({ ...incomeForm, home_loan_interest_24b: e.target.value })}
              placeholder="e.g. 0"
              className="w-full font-mono px-3 py-2 rounded-lg border border-slate-200 bg-slate-50 focus:bg-white focus:outline-hidden"
            />
          </div>
          <div>
            <label className="block font-semibold text-slate-700 mb-1">Section 80C Investments (PPF/ELSS)</label>
            <input
              type="number"
              min="0"
              value={incomeForm.sec_80c}
              onChange={(e) => setIncomeForm({ ...incomeForm, sec_80c: e.target.value })}
              placeholder="e.g. 150000"
              className="w-full font-mono px-3 py-2 rounded-lg border border-slate-200 bg-slate-50 focus:bg-white focus:outline-hidden"
            />
          </div>
          <div>
            <label className="block font-semibold text-slate-700 mb-1">Section 80D Health Insurance</label>
            <input
              type="number"
              min="0"
              value={incomeForm.sec_80d_health}
              onChange={(e) => setIncomeForm({ ...incomeForm, sec_80d_health: e.target.value })}
              placeholder="e.g. 25000"
              className="w-full font-mono px-3 py-2 rounded-lg border border-slate-200 bg-slate-50 focus:bg-white focus:outline-hidden"
            />
          </div>
          <div>
            <label className="block font-semibold text-slate-700 mb-1">Note for Your CA (Optional)</label>
            <input
              type="text"
              value={incomeNote}
              onChange={(e) => setIncomeNote(e.target.value)}
              placeholder="e.g. Per HDFC & SBI statements"
              className="w-full px-3 py-2 rounded-lg border border-slate-200 bg-slate-50 focus:bg-white focus:outline-hidden"
            />
          </div>
          <div className="sm:col-span-3 flex justify-end pt-1">
            <button
              type="submit"
              disabled={isSavingIncome}
              data-testid="portal-confirm-income-btn"
              className="px-4 py-2 rounded-lg bg-slate-900 hover:bg-slate-800 text-white font-semibold cursor-pointer disabled:opacity-60"
            >
              {isSavingIncome ? 'Submitting...' : 'Submit Confirmed Details'}
            </button>
          </div>
        </form>
      </div>

      {/* Client-Facing Tax Summary */}
      {caseSummary?.tax_summary && (
        <div className="bg-white rounded-2xl border border-slate-200 p-6 shadow-xs space-y-4">
          <div className="flex items-center justify-between flex-wrap gap-2">
            <div>
              <h2 className="text-sm font-bold text-slate-900">Your Income Tax Summary</h2>
              <p className="text-xs text-slate-500">
                Prepared under {caseSummary.tax_summary.recommended_itr_form} ({caseSummary.tax_summary.recommended_regime})
              </p>
            </div>
            <span
              className={`text-xs font-bold px-3 py-1 rounded-full border ${
                caseSummary.tax_summary.filing_ready
                  ? 'bg-emerald-50 text-emerald-700 border-emerald-200'
                  : 'bg-slate-100 text-slate-700 border-slate-200'
              }`}
            >
              {caseSummary.tax_summary.filing_ready ? 'CA Partner Approved ✓' : 'Draft Under CA Review'}
            </span>
          </div>

          <div className="grid grid-cols-2 sm:grid-cols-4 gap-3 text-xs">
            <div className="p-3.5 rounded-xl bg-slate-50 border border-slate-200/80">
              <span className="text-slate-500 block">Gross Total Income</span>
              <span className="text-base font-bold text-slate-900 mt-1 block">
                {formatINR(caseSummary.tax_summary.gross_total_income)}
              </span>
            </div>
            <div className="p-3.5 rounded-xl bg-slate-50 border border-slate-200/80">
              <span className="text-slate-500 block">TDS / Tax Credits</span>
              <span className="text-base font-bold text-slate-900 mt-1 block">
                {formatINR(caseSummary.tax_summary.tds_credits)}
              </span>
            </div>
            <div className="p-3.5 rounded-xl bg-slate-50 border border-slate-200/80">
              <span className="text-slate-500 block">Recommended Tax</span>
              <span className="text-base font-bold text-slate-900 mt-1 block">
                {formatINR(
                  String(caseSummary.tax_summary.recommended_regime).toLowerCase().includes('new')
                    ? caseSummary.tax_summary.new_regime_tax
                    : caseSummary.tax_summary.old_regime_tax
                )}
              </span>
            </div>
            <div className="p-3.5 rounded-xl bg-emerald-50/70 border border-emerald-200">
              <span className="text-emerald-800 block">
                {caseSummary.tax_summary.refund_due > 0 ? 'Expected Refund' : 'Net Tax Payable'}
              </span>
              <span className="text-base font-bold text-emerald-900 mt-1 block">
                {formatINR(
                  caseSummary.tax_summary.refund_due > 0
                    ? caseSummary.tax_summary.refund_due
                    : caseSummary.tax_summary.balance_payable
                )}
              </span>
            </div>
          </div>
        </div>
      )}

      {/* Client-Facing Filing Lifecycle & Acknowledgement Status */}
      {caseSummary?.filing_lifecycle && (
        <div
          data-testid="portal-filing-lifecycle-card"
          className="bg-white rounded-2xl border border-slate-200 p-6 shadow-xs space-y-4"
        >
          <div className="flex items-center justify-between flex-wrap gap-2">
            <div>
              <h2 className="text-sm font-bold text-slate-900">
                Return Filing &amp; Acknowledgement Status
              </h2>
              <p className="text-xs text-slate-500">
                Current statutory progress for {caseSummary.filing_lifecycle.selected_itr_form} (AY{' '}
                {caseSummary.filing_lifecycle.tax_year})
              </p>
            </div>
              <span
              data-testid="portal-filing-status-badge"
              className={`text-xs font-bold px-3 py-1 rounded-full border ${
                caseSummary.filing_lifecycle.filing_status === 'VERIFIED_ON_TIME'
                  ? 'bg-emerald-50 text-emerald-700 border-emerald-200'
                  : caseSummary.filing_lifecycle.filing_status === 'VERIFIED_LATE'
                  ? 'bg-amber-50 text-amber-800 border-amber-300'
                  : [
                      'REJECTED',
                      'VALIDATION_FAILED',
                      'DEFECTIVE_RETURN',
                      'VERIFICATION_OVERDUE',
                      'INVALID_UNVERIFIED',
                    ].includes(caseSummary.filing_lifecycle.filing_status)
                  ? 'bg-rose-50 text-rose-700 border-rose-200'
                  : 'bg-sky-50 text-sky-700 border-sky-200'
              }`}
            >
              {caseSummary.filing_lifecycle.client_status_label ||
                caseSummary.filing_lifecycle.filing_status}
            </span>
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-3 text-xs">
            <div className="p-3.5 rounded-xl bg-slate-50 border border-slate-200/80">
              <span className="text-slate-500 block">CBDT Official Schema Check</span>
              <span className="font-bold text-slate-900 mt-1 inline-flex items-center gap-1.5">
                {caseSummary.filing_lifecycle.official_schema_verified ? (
                  <>
                    <CheckCircle2 className="w-3.5 h-3.5 text-emerald-600" />
                    <span>Passed ✓</span>
                  </>
                ) : (
                  <>
                    <Clock className="w-3.5 h-3.5 text-amber-600" />
                    <span>Pending Final Check</span>
                  </>
                )}
              </span>
            </div>

            <div className="p-3.5 rounded-xl bg-slate-50 border border-slate-200/80">
              <span className="text-slate-500 block">15-Digit Acknowledgement No</span>
              <span className="font-mono font-bold text-slate-900 mt-1 block">
                {caseSummary.filing_lifecycle.acknowledgement_number || 'Awaiting Portal Filing'}
              </span>
              {caseSummary.filing_lifecycle.transaction_id && (
                <span className="text-[10px] font-mono text-slate-500 mt-0.5 block">
                  Txn ID: {caseSummary.filing_lifecycle.transaction_id}
                </span>
              )}
            </div>

            <div className="p-3.5 rounded-xl bg-slate-50 border border-slate-200/80">
              <span className="text-slate-500 block">Submission &amp; 30-Day e-Verify Deadline</span>
              <span className="font-semibold text-slate-900 mt-1 block">
                {caseSummary.filing_lifecycle.submission_date || 'Not submitted yet'}
              </span>
              {caseSummary.filing_lifecycle.verification_deadline_date && (
                <span
                  className={`text-[10px] font-medium block mt-0.5 ${
                    caseSummary.filing_lifecycle.is_verification_overdue ? 'text-rose-600 font-bold' : 'text-slate-500'
                  }`}
                >
                  Due by: {caseSummary.filing_lifecycle.verification_deadline_date}
                  {caseSummary.filing_lifecycle.is_verification_overdue ? ' (Overdue)' : ''}
                </span>
              )}
            </div>

            <div className="p-3.5 rounded-xl bg-slate-50 border border-slate-200/80">
              <span className="text-slate-500 block">ITR-V / e-Verification (CA Reviewed)</span>
              <span className="font-bold text-slate-900 mt-1 block">
                {caseSummary.filing_lifecycle.verification_status
                  ? `${caseSummary.filing_lifecycle.verification_status}${
                      caseSummary.filing_lifecycle.itrv_attached ? ' • ITR-V Attached' : ''
                    }`
                  : caseSummary.filing_lifecycle.itrv_attached
                  ? 'ITR-V Attached'
                  : 'Pending Verification'}
              </span>
              {caseSummary.filing_lifecycle.late_filing_consequences && (
                <span className="text-[10px] text-amber-800 block mt-0.5">
                  Late consequences: {caseSummary.filing_lifecycle.late_filing_consequences}
                </span>
              )}
              {caseSummary.filing_lifecycle.condonation_decision && (
                <span className="text-[10px] text-slate-600 block mt-0.5">
                  Condonation u/s 119(2)(b): {caseSummary.filing_lifecycle.condonation_decision}
                  {caseSummary.filing_lifecycle.condonation_decision_date
                    ? ` (${caseSummary.filing_lifecycle.condonation_decision_date})`
                    : ''}
                </span>
              )}
            </div>
          </div>
        </div>
      )}

      {/* Client Submitted Documents & Profile-Tailored Checklist */}
      <div className="bg-white rounded-2xl border border-slate-200 shadow-xs overflow-hidden">
        <div className="px-6 py-4 border-b border-slate-100 flex items-center justify-between">
          <div className="flex items-center gap-2">
            <FileText className="w-4 h-4 text-slate-700" />
            <h2 className="text-sm font-bold text-slate-900">Your Document Checklist &amp; Secure Uploads</h2>
          </div>
          <span className="text-xs text-slate-500">{caseSummary?.documents?.length || 0} file(s)</span>
        </div>

        {caseSummary?.document_checklist?.length > 0 && (
          <div
            data-testid="portal-document-checklist"
            className="px-6 py-4 bg-white border-b border-slate-100 grid grid-cols-1 md:grid-cols-2 gap-3"
          >
            {caseSummary.document_checklist.map((item) => (
              <div
                key={item.category}
                className="p-3 rounded-xl border border-slate-200 bg-slate-50/70 flex items-start justify-between gap-2.5 text-xs"
              >
                <div className="min-w-0">
                  <p className="font-semibold text-slate-900 flex items-center gap-1.5">
                    <CheckSquare className="w-3.5 h-3.5 text-slate-500 shrink-0" />
                    <span>{item.title}</span>
                  </p>
                  <p className="text-[11px] text-slate-500 mt-0.5 leading-snug">{item.description}</p>
                </div>
                <span
                  className={`text-[10px] font-bold px-2 py-0.5 rounded-full border shrink-0 ${
                    item.status === 'VERIFIED'
                      ? 'bg-emerald-50 text-emerald-700 border-emerald-200'
                      : item.status === 'UPLOADED'
                      ? 'bg-sky-50 text-sky-700 border-sky-200'
                      : item.required
                      ? 'bg-amber-50 text-amber-800 border-amber-200'
                      : 'bg-slate-100 text-slate-600 border-slate-200'
                  }`}
                >
                  {item.status}
                </span>
              </div>
            ))}
          </div>
        )}

        {/* Supporting Document Upload Form */}
        <div className="px-6 py-4 bg-slate-50 border-b border-slate-100 space-y-2.5 text-xs">
          <form
            onSubmit={handleUploadPortalDoc}
            data-testid="portal-upload-form"
            className="flex flex-col sm:flex-row sm:items-center gap-2.5"
          >
            <select
              aria-label="Document Category"
              value={uploadCategory}
              onChange={(e) => setUploadCategory(e.target.value)}
              className="px-3 py-2 rounded-lg border border-slate-200 bg-white font-medium text-slate-800 focus:outline-hidden"
            >
              <option value="FORM_16">Employer Form 16 (Part A &amp; B)</option>
              <option value="FORM_26AS">TRACES Form 26AS</option>
              <option value="AIS">Income Tax AIS / TIS Statement</option>
              <option value="BUSINESS_RECORD">Shop Sales Tally / Register (Sec 44AD)</option>
              <option value="GST_RETURN">GST Return / GSTR-3B Summary</option>
              <option value="BANK_STATEMENT">Bank Interest / Statement</option>
              <option value="INVESTMENT_PROOF">80C / 80D Investment Proof</option>
              <option value="CAPITAL_GAINS_STATEMENT">Broker P&amp;L / Capital Gains</option>
              <option value="PROPERTY_DOCUMENT">Home Loan / Rent Proof</option>
              <option value="OTHER_PROOF">Other Supporting Proof</option>
            </select>

            <input
              type="file"
              accept=".pdf,.png,.jpg,.jpeg,.json,.csv"
              onChange={(e) => setUploadFile(e.target.files?.[0] || null)}
              className="flex-1 text-xs text-slate-700 file:mr-3 file:py-1.5 file:px-3 file:rounded-lg file:border file:border-slate-200 file:bg-white file:text-xs file:font-semibold file:text-slate-800 hover:file:bg-slate-100 cursor-pointer"
            />

            <button
              type="submit"
              disabled={isUploadingDoc || !uploadFile}
              data-testid="portal-upload-submit-btn"
              className="px-4 py-2 rounded-lg bg-slate-900 hover:bg-slate-800 text-white font-semibold inline-flex items-center justify-center gap-1.5 cursor-pointer disabled:opacity-50 shrink-0"
            >
              <Upload className="w-3.5 h-3.5" />
              <span>{isUploadingDoc ? 'Uploading...' : 'Upload Document'}</span>
            </button>
          </form>

          {uploadSuccess && (
            <div className="p-2 rounded-lg bg-emerald-50 border border-emerald-200 text-emerald-800">
              {uploadSuccess}
            </div>
          )}
          {uploadError && (
            <div className="p-2 rounded-lg bg-rose-50 border border-rose-200 text-rose-800">
              {uploadError}
            </div>
          )}
        </div>

        {!caseSummary?.documents?.length ? (
          <div className="p-8 text-center text-xs text-slate-500">
            No documents uploaded yet for this tax year. Follow your checklist above and upload PDFs directly into encrypted private storage.
          </div>
        ) : (
          <div className="divide-y divide-slate-100">
            {caseSummary.documents.map((doc) => (
              <div key={doc.id} className="px-6 py-3.5 flex items-center justify-between gap-3 text-xs">
                <div className="min-w-0">
                  <p className="font-semibold text-slate-900 truncate">{doc.filename}</p>
                  <p className="text-[11px] text-slate-500">
                    {doc.category} • {doc.page_count} page(s)
                  </p>
                </div>
                <div className="flex items-center gap-2 shrink-0">
                  <span className="px-2.5 py-1 rounded-full bg-slate-100 text-slate-700 font-semibold text-[11px]">
                    {doc.verification_badge}
                  </span>
                  <button
                    type="button"
                    data-testid={`portal-download-doc-${doc.id}`}
                    onClick={() => handleDownloadPortalDoc(doc)}
                    className="px-2.5 py-1 rounded-lg border border-slate-200 bg-white hover:bg-slate-50 text-slate-700 font-semibold text-[11px] inline-flex items-center gap-1 cursor-pointer"
                  >
                    <Download className="w-3 h-3" />
                    <span>Download</span>
                  </button>
                </div>
              </div>
            ))}
          </div>
        )}
      </div>
    </div>
  )
}
