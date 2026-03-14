/**
 * api.js — All backend communication in one place
 *
 * BACKEND_URL:
 *   - Local:    empty string → vite proxy forwards /api to localhost:8000
 *   - Deployed: set VITE_BACKEND_URL to your Render.com backend URL
 */
const BACKEND_URL = import.meta.env.VITE_BACKEND_URL || ''

/**
 * Upload a PDF file to the backend.
 * Returns { session_id, filename, page_count, chunk_count, message }
 */
export async function uploadPDF(file) {
  const formData = new FormData()
  formData.append('file', file)

  const res = await fetch(`${BACKEND_URL}/api/upload`, {
    method: 'POST',
    body: formData,
  })

  if (!res.ok) {
    const err = await res.json()
    throw new Error(err.detail || 'Upload failed')
  }

  return res.json()
}

/**
 * Ask a question about the uploaded PDF.
 * Uses EventSource (SSE) to stream tokens as they arrive.
 *
 * onToken(text)   — called for each streamed token
 * onSources(pages) — called with array of page numbers (citations)
 * onDone()        — called when streaming is complete
 * onError(err)    — called on error
 */
export function askQuestion(sessionId, question, { onToken, onSources, onDone, onError }) {
  // EventSource only supports GET, so we use fetch with streaming instead
  const url = `${BACKEND_URL}/api/ask`

  fetch(url, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ session_id: sessionId, question }),
  }).then(async (res) => {
    if (!res.ok) {
      const err = await res.json()
      onError(new Error(err.detail || 'Request failed'))
      return
    }

    // Read the SSE stream manually using the Streams API
    const reader = res.body.getReader()
    const decoder = new TextDecoder()
    let buffer = ''

    while (true) {
      const { done, value } = await reader.read()
      if (done) break

      buffer += decoder.decode(value, { stream: true })
      const lines = buffer.split('\n')
      buffer = lines.pop() // keep incomplete line in buffer

      for (const line of lines) {
        if (!line.startsWith('data: ')) continue
        try {
          const event = JSON.parse(line.slice(6))
          if (event.type === 'token') {
            onToken(event.text.replace(/\\n/g, '\n'))
          } else if (event.type === 'sources') {
            onSources(event.pages)
          } else if (event.type === 'done') {
            onDone()
          }
        } catch {
          // skip malformed lines
        }
      }
    }
  }).catch(onError)
}
