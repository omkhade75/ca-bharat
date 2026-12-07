/**
 * Triggers a browser file download from a real backend Blob response.
 */
export function triggerBlobDownload(blob, filename = 'download.bin') {
  if (!blob) return
  const url = URL.createObjectURL(blob)
  const link = document.createElement('a')
  link.href = url
  link.download = filename
  document.body.appendChild(link)
  link.click()
  document.body.removeChild(link)
  setTimeout(() => URL.revokeObjectURL(url), 1000)
}
