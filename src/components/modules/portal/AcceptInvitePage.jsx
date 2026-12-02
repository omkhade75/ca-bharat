import React, { useEffect, useState } from 'react'
import { useParams, useNavigate, Link } from 'react-router-dom'
import { ShieldCheck, AlertCircle, Loader2, CheckCircle2 } from 'lucide-react'
import { useApp } from '../../../context/AppContext'
import apiClient from '../../../services/apiClient'
import Logo from '../../common/Logo'
import ThemeSwitcher from '../../common/ThemeSwitcher'

export default function AcceptInvitePage() {
  const { token } = useParams()
  const navigate = useNavigate()
  const { acceptClientInvite } = useApp()

  const [preview, setPreview] = useState(null)
  const [loadingPreview, setLoadingPreview] = useState(true)
  const [previewError, setPreviewError] = useState(null)

  const [fullName, setFullName] = useState('')
  const [password, setPassword] = useState('')
  const [confirmPassword, setConfirmPassword] = useState('')
  const [submitError, setSubmitError] = useState(null)
  const [isSubmitting, setIsSubmitting] = useState(false)

  useEffect(() => {
    let active = true
    async function load() {
      setLoadingPreview(true)
      setPreviewError(null)
      try {
        const data = await apiClient.previewInvitation(token)
        if (active) {
          setPreview(data)
          setFullName(data?.client_name || '')
        }
      } catch (err) {
        if (active) {
          setPreviewError(err?.message || 'Invitation link is invalid or expired.')
        }
      } finally {
        if (active) setLoadingPreview(false)
      }
    }
    if (token) load()
    return () => {
      active = false
    }
  }, [token])

  const handleAccept = async (e) => {
    e.preventDefault()
    setSubmitError(null)
    if (password.length < 8) {
      setSubmitError('Please choose a password with at least 8 characters.')
      return
    }
    if (password !== confirmPassword) {
      setSubmitError('Passwords do not match.')
      return
    }
    setIsSubmitting(true)
    try {
      await acceptClientInvite({ token, password, fullName })
      navigate('/portal', { replace: true })
    } catch (err) {
      setSubmitError(err?.message || 'Failed to activate Client Portal access.')
    } finally {
      setIsSubmitting(false)
    }
  }

  return (
    <div className="min-h-screen bg-[var(--cb-bg)] text-[var(--cb-text)] flex flex-col justify-center items-center p-4">
      <div className="mb-6 w-full max-w-md flex items-center justify-between gap-3">
        <Link to="/">
          <Logo size="md" theme="auto" />
        </Link>
        <ThemeSwitcher variant="segmented" size="xs" testId="invite-theme-switcher" />
      </div>

      <div className="bg-white rounded-2xl border border-slate-200 max-w-md w-full p-6 sm:p-8 shadow-sm space-y-5">
        {loadingPreview ? (
          <div className="py-8 text-center text-xs text-slate-500 flex flex-col items-center gap-2">
            <Loader2 className="w-6 h-6 animate-spin text-slate-400" />
            <span>Verifying invitation link...</span>
          </div>
        ) : previewError ? (
          <div className="space-y-4 text-xs">
            <div className="p-4 rounded-xl bg-rose-50 border border-rose-200 text-rose-800 flex items-start gap-2.5">
              <AlertCircle className="w-4 h-4 text-rose-600 shrink-0 mt-0.5" />
              <div>
                <p className="font-bold">Invitation Unavailable</p>
                <p className="mt-1">{previewError}</p>
              </div>
            </div>
            <Link
              to="/portal"
              className="block text-center py-2.5 rounded-lg bg-slate-900 text-white font-semibold"
            >
              Go to Client Portal Login
            </Link>
          </div>
        ) : (
          <>
            <div className="space-y-1.5">
              <span className="inline-flex items-center gap-1.5 text-[11px] font-bold px-2.5 py-0.5 rounded-full bg-emerald-50 text-emerald-700 border border-emerald-200">
                <CheckCircle2 className="w-3.5 h-3.5" />
                <span>Verified CA Firm Invitation</span>
              </span>
              <h1 className="text-lg font-bold text-slate-900 mt-1">
                Activate Your Client Portal
              </h1>
              <p className="text-xs text-slate-600 leading-relaxed">
                <strong>{preview.firm_name}</strong> invited you ({preview.client_name} • PAN{' '}
                <span className="font-mono font-semibold">{preview.masked_pan}</span>) to share tax documents and review your ITR safely.
              </p>
            </div>

            {submitError && (
              <div role="alert" className="p-3 rounded-lg bg-rose-50 border border-rose-200 text-xs text-rose-800">
                {submitError}
              </div>
            )}

            <form onSubmit={handleAccept} className="space-y-3 text-xs">
              <div>
                <label htmlFor="invite-email" className="block font-semibold text-slate-700 mb-1">Email</label>
                <input
                  id="invite-email"
                  type="email"
                  disabled
                  value={preview.invited_email}
                  className="w-full px-3 py-2 rounded-lg border border-slate-200 bg-slate-100 text-slate-600"
                />
              </div>
              <div>
                <label htmlFor="invite-full-name" className="block font-semibold text-slate-700 mb-1">Full Legal Name</label>
                <input
                  id="invite-full-name"
                  type="text"
                  required
                  value={fullName}
                  onChange={(e) => setFullName(e.target.value)}
                  className="w-full px-3 py-2 rounded-lg border border-slate-200 bg-slate-50 focus:bg-white focus:outline-hidden"
                />
              </div>
              <div>
                <label htmlFor="invite-password" className="block font-semibold text-slate-700 mb-1">Create Portal Password (min 8 chars)</label>
                <input
                  id="invite-password"
                  type="password"
                  required
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                  className="w-full px-3 py-2 rounded-lg border border-slate-200 bg-slate-50 focus:bg-white focus:outline-hidden"
                />
              </div>
              <div>
                <label htmlFor="invite-confirm-password" className="block font-semibold text-slate-700 mb-1">Confirm Password</label>
                <input
                  id="invite-confirm-password"
                  type="password"
                  required
                  value={confirmPassword}
                  onChange={(e) => setConfirmPassword(e.target.value)}
                  className="w-full px-3 py-2 rounded-lg border border-slate-200 bg-slate-50 focus:bg-white focus:outline-hidden"
                />
              </div>
              <button
                type="submit"
                disabled={isSubmitting}
                className="w-full py-2.5 rounded-lg bg-slate-900 hover:bg-slate-800 text-white font-semibold cursor-pointer inline-flex items-center justify-center gap-1.5"
              >
                <ShieldCheck className="w-4 h-4" />
                <span>{isSubmitting ? 'Activating Account...' : 'Activate & Open My Portal'}</span>
              </button>
            </form>
          </>
        )}
      </div>
    </div>
  )
}
