import { useState, useRef, useEffect } from 'react'
import { uploadPDF, askQuestion } from './api'
import './App.css'

export default function App() {
  const [session, setSession] = useState(null)
  const [messages, setMessages] = useState([])
  const [question, setQuestion] = useState('')
  const [isUploading, setIsUploading] = useState(false)
  const [isStreaming, setIsStreaming] = useState(false)
  const [uploadError, setUploadError] = useState(null)
  const messagesEndRef = useRef(null)
  const fileInputRef = useRef(null)

  useEffect(() => {
    messagesEndRef.current?.scrollIntoView({ behavior: 'smooth' })
  }, [messages])

  async function handleFileUpload(e) {
    const file = e.target.files?.[0]
    if (!file) return
    setIsUploading(true)
    setUploadError(null)
    setMessages([])
    setSession(null)
    try {
      const result = await uploadPDF(file)
      setSession(result)
      setMessages([{ role: 'system', text: `Ready! Indexed ${result.chunk_count} chunks from ${result.page_count} pages of "${result.filename}". Ask anything.` }])
    } catch (err) {
      setUploadError(err.message)
    } finally {
      setIsUploading(false)
      e.target.value = ''
    }
  }

  async function handleAsk(e) {
    e.preventDefault()
    if (!question.trim() || !session || isStreaming) return
    const userQuestion = question.trim()
    setQuestion('')
    setIsStreaming(true)
    setMessages(prev => [...prev, { role: 'user', text: userQuestion }])
    const assistantMsgId = Date.now()
    setMessages(prev => [...prev, { role: 'assistant', text: '', sources: [], id: assistantMsgId, streaming: true }])
    askQuestion(session.session_id, userQuestion, {
      onSources: (pages) => setMessages(prev => prev.map(m => m.id === assistantMsgId ? { ...m, sources: pages } : m)),
      onToken: (token) => setMessages(prev => prev.map(m => m.id === assistantMsgId ? { ...m, text: m.text + token } : m)),
      onDone: () => { setMessages(prev => prev.map(m => m.id === assistantMsgId ? { ...m, streaming: false } : m)); setIsStreaming(false) },
      onError: (err) => { setMessages(prev => prev.map(m => m.id === assistantMsgId ? { ...m, text: `Error: ${err.message}`, streaming: false, error: true } : m)); setIsStreaming(false) },
    })
  }

  return (
    <div className="app">
      <header className="header">
        <div className="header-inner">
          <div className="logo"><span className="logo-icon">📄</span><span className="logo-text">PDF QA Bot</span></div>
          <button className="upload-btn" onClick={() => fileInputRef.current?.click()} disabled={isUploading}>
            {isUploading ? 'Processing...' : session ? '↑ New PDF' : '↑ Upload PDF'}
          </button>
          <input ref={fileInputRef} type="file" accept=".pdf" onChange={handleFileUpload} style={{ display: 'none' }} />
        </div>
      </header>
      <main className="main">
        {!session && !isUploading && (
          <div className="empty-state">
            <div className="empty-icon">📄</div>
            <h2>Upload a PDF to get started</h2>
            <p>Ask questions about any PDF — resumes, contracts, textbooks, research papers.</p>
            <button className="upload-cta" onClick={() => fileInputRef.current?.click()}>Choose a PDF</button>
            {uploadError && <p className="error-msg">{uploadError}</p>}
          </div>
        )}
        {isUploading && (
          <div className="empty-state">
            <div className="spinner" />
            <p>Extracting and indexing PDF...</p>
          </div>
        )}
        {session && !isUploading && (
          <div className="chat">
            <div className="pdf-bar">
              <span className="pdf-name">📄 {session.filename}</span>
              <span className="pdf-meta">{session.page_count} pages · {session.chunk_count} chunks indexed</span>
            </div>
            <div className="messages">
              {messages.map((msg, i) => <Message key={msg.id || i} msg={msg} />)}
              <div ref={messagesEndRef} />
            </div>
            <form className="input-form" onSubmit={handleAsk}>
              <input className="question-input" type="text" placeholder="Ask a question about the PDF..." value={question} onChange={e => setQuestion(e.target.value)} disabled={isStreaming} autoFocus />
              <button className="send-btn" type="submit" disabled={!question.trim() || isStreaming}>{isStreaming ? '⋯' : '→'}</button>
            </form>
          </div>
        )}
      </main>
    </div>
  )
}

function Message({ msg }) {
  if (msg.role === 'system') return <div className="msg msg-system">{msg.text}</div>
  if (msg.role === 'user') return <div className="msg msg-user"><div className="msg-bubble">{msg.text}</div></div>
  return (
    <div className="msg msg-assistant">
      <div className="msg-bubble">
        {msg.text || (msg.streaming && <span className="cursor">▊</span>)}
        {msg.streaming && msg.text && <span className="cursor">▊</span>}
        {msg.sources?.length > 0 && (
          <div className="sources">
            <span className="sources-label">Sources: </span>
            {msg.sources.map(page => <span key={page} className="source-badge">p.{page}</span>)}
          </div>
        )}
      </div>
    </div>
  )
}
