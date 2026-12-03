import React, { useEffect, useState } from 'react'
import {
  FileText,
  FileSpreadsheet,
  ZoomIn,
  ZoomOut,
  ChevronLeft,
  ChevronRight,
  Eye,
  AlertCircle,
} from 'lucide-react'
import apiClient from '../../../services/apiClient'
import { formatINR } from '../../../utils/formatters'

/**
 * Left Panel for the 3-Panel ITR Preparation Workbench.
 * Renders authenticated PDF page images (with bounding-box highlights) and XLSX/CSV table previews,
 * synchronized whenever the CA clicks any extracted or mapped ITR field.
 */
export default function WorkbenchSourceViewer({
  documents = [],
  selectedField = null,
  onClosePanel = null,
}) {
  const [activeDocId, setActiveDocId] = useState(null)
  const [pageNum, setPageNum] = useState(1)
  const [zoom, setZoom] = useState(100)
  const [previewMeta, setPreviewMeta] = useState(null)
  const [pageImgUrl, setPageImgUrl] = useState(null)
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState(null)

  useEffect(() => {
    if (selectedField?.source_document_id) {
      setActiveDocId(selectedField.source_document_id)
      setPageNum(selectedField.source_page_number || selectedField.source_citation?.page_number || 1)
    } else if (selectedField?.source_document_name && documents.length > 0) {
      const byName = documents.find(
        (d) => (d.name || d.filename) === selectedField.source_document_name
      )
      if (byName) {
        setActiveDocId(byName.id)
        setPageNum(selectedField.source_page_number || 1)
      }
    } else if (!activeDocId && documents.length > 0) {
      setActiveDocId(documents[0].id)
      setPageNum(1)
    }
  }, [selectedField, documents]) // eslint-disable-line react-hooks/exhaustive-deps

  const activeDoc =
    documents.find((d) => d.id === activeDocId) ||
    documents.find((d) => (d.name || d.filename) === selectedField?.source_document_name) ||
    documents[0] ||
    null

  const isSpreadsheet = Boolean(
    activeDoc && /\.(csv|xlsx|xls|json)$/i.test(activeDoc.name || activeDoc.filename || '')
  )

  useEffect(() => {
    if (!activeDoc?.id) {
      setPreviewMeta(null)
      return
    }
    let cancelled = false
    setLoading(true)
    setError(null)
    apiClient
      .getDocumentPreview(activeDoc.id)
      .then((res) => {
        if (!cancelled) setPreviewMeta(res)
      })
      .catch((err) => {
        if (!cancelled) setError(err?.message || 'Unable to load source preview.')
      })
      .finally(() => {
        if (!cancelled) setLoading(false)
      })
    return () => {
      cancelled = true
    }
  }, [activeDoc?.id])

  useEffect(() => {
    if (!activeDoc?.id || isSpreadsheet) {
      setPageImgUrl((prev) => {
        if (prev) URL.revokeObjectURL(prev)
        return null
      })
      return
    }
    let cancelled = false
    let objectUrl = null
    apiClient
      .getDocumentPageImageBlob(activeDoc.id, pageNum)
      .then((blob) => {
        if (cancelled) return
        objectUrl = URL.createObjectURL(blob)
        setPageImgUrl((prev) => {
          if (prev) URL.revokeObjectURL(prev)
          return objectUrl
        })
      })
      .catch(() => {
        if (!cancelled) {
          setPageImgUrl((prev) => {
            if (prev) URL.revokeObjectURL(prev)
            return null
          })
        }
      })
    return () => {
      cancelled = true
      if (objectUrl) URL.revokeObjectURL(objectUrl)
    }
  }, [activeDoc?.id, pageNum, isSpreadsheet])

  const bbox = selectedField?.source_citation?.bounding_box || null
  const citRowNum = selectedField?.source_citation?.row_number || null
  const totalPages = Math.max(1, Number(previewMeta?.page_count || activeDoc?.pageCount || 1))
  const lineItems = Array.isArray(previewMeta?.line_items)
    ? previewMeta.line_items
    : activeDoc?.lineItems || []

  const fieldKeywords = React.useMemo(() => {
    if (!selectedField) return []
    const raw = `${selectedField.field_label || ''} ${selectedField.field_path || ''}`.toLowerCase()
    return raw
      .replace(/[._/()]/g, ' ')
      .split(/\s+/)
      .filter((w) => w.length >= 4 && !['total', 'gross', 'income', 'from', 'under', 'details'].includes(w))
  }, [selectedField])

  const rowMatchesSelected = (li) => {
    if (!selectedField) return false
    if (citRowNum && String(li.location || '').includes(`row ${citRowNum}`)) return true
    if (selectedField.effective_value !== null && selectedField.effective_value !== undefined && typeof selectedField.effective_value === 'number' && Number(li.amount) === Number(selectedField.effective_value)) {
      return true
    }
    const text = `${li.label || ''} ${li.description || ''} ${li.category || ''}`.toLowerCase()
    return fieldKeywords.some((kw) => text.includes(kw))
  }

  return (
    <div
      className="bg-white rounded-2xl border border-[#E2E8F0] shadow-xs overflow-hidden flex flex-col h-full"
      data-testid="workbench-source-viewer"
    >
      <div className="px-3.5 py-2.5 border-b border-[#E2E8F0] bg-[#10243E] text-white flex items-center justify-between gap-2">
        <div className="flex items-center gap-1.5 min-w-0">
          <Eye className="w-3.5 h-3.5 text-[#2DD4BF] shrink-0" />
          <span className="text-xs font-bold truncate">Left Panel · Source Document Proof</span>
        </div>
        {onClosePanel && (
          <button
            type="button"
            onClick={onClosePanel}
            className="text-[11px] text-slate-300 hover:text-white font-medium cursor-pointer"
          >
            Hide
          </button>
        )}
      </div>

      {/* Document Selector Strip */}
      <div className="p-2.5 border-b border-slate-100 bg-slate-50/40 space-y-2">
        <select
          aria-label="Select source document to inspect"
          value={activeDoc?.id || ''}
          onChange={(e) => {
            setActiveDocId(e.target.value)
            setPageNum(1)
          }}
          className="w-full bg-white border border-slate-200 rounded-lg px-2.5 py-1.5 text-[11px] font-semibold text-slate-800"
        >
          {documents.length === 0 ? (
            <option value="">No source documents uploaded yet</option>
          ) : (
            documents.map((d) => (
              <option key={d.id} value={d.id}>
                {d.name || d.filename} ({d.category})
              </option>
            ))
          )}
        </select>

        {selectedField && (
          <div className="p-2 rounded-lg bg-amber-50 border border-amber-200 text-[11px] text-amber-950 space-y-0.5">
            <div className="font-bold truncate">{selectedField.field_label}</div>
            <div className="text-[10px] text-amber-800 flex flex-wrap gap-x-2">
              {selectedField.source_page_number && <span>Page {selectedField.source_page_number}</span>}
              {citRowNum && <span>Row #{citRowNum}</span>}
              {Array.isArray(bbox) && <span>BBox [{bbox.map((n) => Math.round(n)).join(', ')}]</span>}
              {!selectedField.source_document_name && <span>Engine / Derived Calculation</span>}
            </div>
          </div>
        )}
      </div>

      {/* Viewer Controls & Canvas */}
      {!activeDoc ? (
        <div className="p-6 text-center text-xs text-slate-500">
          Upload PDF, Excel, or CSV records in Document Vault to inspect original evidence here.
        </div>
      ) : (
        <div className="flex-1 flex flex-col min-h-0">
          <div className="px-3 py-1.5 border-b border-slate-100 flex items-center justify-between text-[11px] bg-white">
            {!isSpreadsheet ? (
              <div className="flex items-center gap-1">
                <button
                  type="button"
                  disabled={pageNum <= 1}
                  onClick={() => setPageNum((p) => Math.max(1, p - 1))}
                  className="p-1 rounded border border-slate-200 hover:bg-slate-50 disabled:opacity-40 cursor-pointer"
                  aria-label="Previous PDF Page"
                >
                  <ChevronLeft className="w-3.5 h-3.5" />
                </button>
                <span className="font-mono text-slate-700 px-1.5">
                  Pg {pageNum}/{totalPages}
                </span>
                <button
                  type="button"
                  disabled={pageNum >= totalPages}
                  onClick={() => setPageNum((p) => Math.min(totalPages, p + 1))}
                  className="p-1 rounded border border-slate-200 hover:bg-slate-50 disabled:opacity-40 cursor-pointer"
                  aria-label="Next PDF Page"
                >
                  <ChevronRight className="w-3.5 h-3.5" />
                </button>
              </div>
            ) : (
              <span className="text-[10.5px] font-semibold text-slate-600 flex items-center gap-1">
                <FileSpreadsheet className="w-3.5 h-3.5 text-emerald-700" />
                <span>Rows: {lineItems.length}</span>
              </span>
            )}
            <div className="flex items-center gap-1">
              <button
                type="button"
                onClick={() => setZoom((z) => Math.max(70, z - 15))}
                className="p-1 rounded border border-slate-200 hover:bg-slate-50 cursor-pointer"
                aria-label="Zoom out"
                data-testid="source-zoom-out-btn"
              >
                <ZoomOut className="w-3.5 h-3.5" />
              </button>
              <button
                type="button"
                onClick={() => setZoom(100)}
                data-testid="source-zoom-reset-btn"
                title="Reset zoom to 100%"
                className="font-mono text-[10px] px-1.5 py-0.5 rounded border border-slate-200 hover:bg-slate-50 text-slate-700 cursor-pointer"
              >
                {zoom}%
              </button>
              <button
                type="button"
                onClick={() => setZoom((z) => Math.min(180, z + 15))}
                className="p-1 rounded border border-slate-200 hover:bg-slate-50 cursor-pointer"
                aria-label="Zoom in"
                data-testid="source-zoom-in-btn"
              >
                <ZoomIn className="w-3.5 h-3.5" />
              </button>
            </div>
          </div>

          <div className="flex-1 overflow-auto p-3 bg-slate-100/70 max-h-[620px]">
            {loading && (
              <p className="text-xs text-slate-500 text-center py-6">Loading source preview...</p>
            )}
            {error && (
              <div className="p-3 bg-rose-50 border border-rose-200 rounded-lg text-[11px] text-rose-800 flex items-start gap-1.5">
                <AlertCircle className="w-3.5 h-3.5 shrink-0 mt-0.5" />
                <span>{error}</span>
              </div>
            )}

            {/* Spreadsheet / CSV Table View */}
            {isSpreadsheet && !loading && (
              <div className="space-y-2">
                <div className="flex items-center gap-1.5 text-[11px] font-bold text-slate-700">
                  <FileSpreadsheet className="w-3.5 h-3.5 text-emerald-700" />
                  <span>Structured Ledger Rows ({lineItems.length})</span>
                </div>
                {lineItems.length === 0 ? (
                  <div className="bg-white p-3 rounded-lg border border-slate-200 divide-y divide-slate-100 text-[11px]">
                    {Object.entries(activeDoc.extractedData || {}).length === 0 ? (
                      <p className="text-slate-500 text-center py-2">No summary entries extracted yet.</p>
                    ) : (
                      Object.entries(activeDoc.extractedData || {})
                        .filter(([, v]) => v !== null && v !== undefined && typeof v !== 'object')
                        .slice(0, 12)
                        .map(([k, v]) => (
                          <div key={k} className="py-1.5 flex items-center justify-between gap-2">
                            <span className="text-slate-600 capitalize">{k.replace(/_/g, ' ')}</span>
                            <span className="font-mono font-semibold text-slate-900">{String(v)}</span>
                          </div>
                        ))
                    )}
                  </div>
                ) : (
                  <div className="bg-white border border-slate-200 rounded-lg overflow-hidden">
                    <table className="w-full text-left border-collapse" style={{ fontSize: `${Math.max(9.5, Math.round(11 * (zoom / 100)))}px` }}>
                      <thead>
                        <tr className="bg-slate-50 border-b border-slate-200 text-slate-500 font-semibold">
                          <th className="py-1.5 px-2">Row</th>
                          <th className="py-1.5 px-2">Label / Desc</th>
                          <th className="py-1.5 px-2 text-right">Amount</th>
                        </tr>
                      </thead>
                      <tbody className="divide-y divide-slate-100">
                        {lineItems.slice(0, 60).map((li, idx) => {
                          const rowHighlighted = rowMatchesSelected(li)
                          return (
                            <tr
                              key={idx}
                              className={rowHighlighted ? 'bg-amber-100/80 font-semibold ring-1 ring-inset ring-amber-300' : 'hover:bg-slate-50'}
                            >
                              <td className="py-1 px-2 font-mono text-[10px] text-slate-500">
                                {li.location || idx + 1}
                              </td>
                              <td className="py-1 px-2 text-slate-800 truncate max-w-[140px]">
                                {li.description || li.label || li.category || 'Entry'}
                              </td>
                              <td className="py-1 px-2 text-right font-mono text-slate-900">
                                {li.amount !== null && li.amount !== undefined
                                  ? formatINR(li.amount)
                                  : li.text_value || '—'}
                              </td>
                            </tr>
                          )
                        })}
                      </tbody>
                    </table>
                  </div>
                )}
              </div>
            )}

            {/* PDF Page PNG Render + Bounding Box Overlay (strictly preserved original light appearance) */}
            {!isSpreadsheet && pageImgUrl && (
              <div
                data-testid="pdf-document-canvas"
                className="cb-preserve-light relative inline-block bg-white shadow-sm border border-slate-200 rounded overflow-hidden"
              >
                <img
                  src={pageImgUrl}
                  alt={`${activeDoc.name || 'Document'} page ${pageNum}`}
                  style={{ width: `${zoom}%`, maxWidth: 'none' }}
                  className="block h-auto"
                />
                {Array.isArray(bbox) && bbox.length === 4 && (
                  <div
                    title="Extracted Source Coordinate Highlight"
                    className="absolute border-2 border-amber-500 bg-amber-400/20 pointer-events-none rounded-xs"
                    style={{
                      left: `${(bbox[0] / 595) * 100}%`,
                      top: `${(bbox[1] / 842) * 100}%`,
                      width: `${Math.max(4, ((bbox[2] - bbox[0]) / 595) * 100)}%`,
                      height: `${Math.max(2, ((bbox[3] - bbox[1]) / 842) * 100)}%`,
                    }}
                  />
                )}
              </div>
            )}

            {/* Structured Lines Fallback Below Image / Raw Text */}
            {!isSpreadsheet && lineItems.length > 0 && (
              <div className="mt-3 bg-white border border-slate-200 rounded-lg p-2.5 space-y-1">
                <p className="text-[10px] font-bold uppercase tracking-wider text-slate-500 flex items-center gap-1">
                  <FileText className="w-3 h-3" /> Extracted Evidence Lines ({lineItems.length})
                </p>
                <div className="space-y-1 max-h-40 overflow-y-auto text-[11px]">
                  {lineItems.slice(0, 20).map((li, idx) => (
                    <div key={idx} className="flex justify-between gap-2 border-b border-slate-50 pb-0.5">
                      <span className="text-slate-600 truncate">
                        {li.label || li.description || li.category}
                      </span>
                      <span className="font-mono font-semibold text-slate-900 shrink-0">
                        {li.amount !== null && li.amount !== undefined ? formatINR(li.amount) : li.text_value || '—'}
                      </span>
                    </div>
                  ))}
                </div>
              </div>
            )}
          </div>
        </div>
      )}
    </div>
  )
}
