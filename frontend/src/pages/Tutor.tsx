import React, { useCallback, useEffect, useRef, useState } from 'react'
import { useNavigate, useSearchParams } from 'react-router-dom'
import { AnimatePresence, motion } from 'motion/react'
import {
  ArrowUp, ArrowUpRight, BookOpen, Check, FileText, Globe, GraduationCap, Lightbulb, Loader2, MessageCircle,
  Plus, Settings, Sparkles, Trash2, WifiOff,
} from 'lucide-react'
import { del, get, post } from '../api'
import { useToast } from '../components/toast'
import { Markdown } from '../components/ui'
import { cls, formatWhen } from '../utils'
import type { ChatMessage, Source } from '../types'

function citedSources(message: ChatMessage) {
  return message.sources?.filter(source => message.content.includes(`[${source.id}]`)) ?? []
}

const SUGGESTED_FALLBACK: Record<string, string[]> = {
  all: ['Teach me how to write a Distinction PID step by step', 'Walk me through BCS flowcharts and quiz me one step at a time', 'Break down how to write a 6/6 Unit 4 test plan'],
  unit4: ['Break down how to write a 6/6 Unit 4 test plan', 'Teach me validation retry loops in Python with examples'],
  unit3: ['Teach me how to write a Distinction PID step by step', 'How do I write lessons learned that aren’t an evaluation?'],
}

export default function Tutor() {
  const navigate = useNavigate()
  const { toast } = useToast()
  const [searchParams] = useSearchParams()
  const [conversations, setConversations] = useState<any[]>([])
  const [activeId, setActiveId] = useState<number | null>(null)
  const [messages, setMessages] = useState<ChatMessage[]>([])
  const [input, setInput] = useState(searchParams.get('q') || '')
  const [unitFilter, setUnitFilter] = useState<'all' | 'unit4' | 'unit3'>(() => {
    const u = searchParams.get('unit')
    return u === 'unit3' || u === 'unit4' ? u : 'all'
  })
  const [useWeb, setUseWeb] = useState(true)
  const [sending, setSending] = useState(false)
  const [aiInfo, setAiInfo] = useState<any | null>(null)
  const [suggestions, setSuggestions] = useState<Record<string, string[]>>(SUGGESTED_FALLBACK)
  const [loadingConv, setLoadingConv] = useState(false)
  const scrollRef = useRef<HTMLDivElement>(null)
  const inputRef = useRef<HTMLTextAreaElement>(null)

  const scrollBottom = () => {
    window.setTimeout(() => { if (scrollRef.current) scrollRef.current.scrollTop = scrollRef.current.scrollHeight }, 60)
  }

  const loadConversations = useCallback(() => {
    get('/tutor/conversations').then((d) => setConversations(d.conversations || [])).catch(() => {})
  }, [])

  useEffect(() => {
    loadConversations()
    const loadAi = () => {
      get('/tutor/suggestions').then((d) => {
        setAiInfo(d.ai)
        if (d.suggestions) setSuggestions({ all: d.suggestions.general || [], unit4: d.suggestions.unit4 || [], unit3: d.suggestions.unit3 || [] })
      }).catch(() => {})
    }
    loadAi()
    window.addEventListener('atlas:ai-updated', loadAi)
    return () => window.removeEventListener('atlas:ai-updated', loadAi)
  }, [loadConversations])

  useEffect(() => {
    const q = searchParams.get('q')
    if (q) {
      setInput(q)
      window.setTimeout(() => inputRef.current?.focus(), 120)
    }
    const u = searchParams.get('unit')
    if (u === 'unit3' || u === 'unit4' || u === 'all') {
      setUnitFilter(u)
    }
  }, [searchParams])

  // auto-resize composer
  useEffect(() => {
    const el = inputRef.current
    if (!el) return
    el.style.height = 'auto'
    el.style.height = `${Math.min(160, el.scrollHeight)}px`
  }, [input])

  const openConversation = async (id: number) => {
    if (sending) return
    setActiveId(id)
    setLoadingConv(true)
    try {
      const d = await get(`/tutor/conversations/${id}`)
      const msgs: ChatMessage[] = (d.messages || []).map((m: any) => ({
        id: m.id, role: m.role, content: m.content, sources: citedSources(m), created_at: m.created_at, refused: m.refused,
      }))
      setMessages(msgs)
      scrollBottom()
    } catch (e: any) {
      toast(e.message || 'Could not load conversation', 'error')
    } finally {
      setLoadingConv(false)
    }
  }

  const newChat = () => {
    if (sending) return
    setActiveId(null)
    setMessages([])
    setInput('')
    window.setTimeout(() => inputRef.current?.focus(), 60)
  }

  const removeConversation = async (e: React.MouseEvent, id: number) => {
    e.stopPropagation()
    try {
      await del(`/tutor/conversations/${id}`)
      setConversations((prev) => prev.filter((c) => c.id !== id))
      if (activeId === id) { setActiveId(null); setMessages([]) }
    } catch {}
  }

  const send = async (textOverride?: string) => {
    const text = (textOverride ?? input).trim()
    if (!text || sending) return
    setSending(true)
    setInput('')
    const userMsg: ChatMessage = { id: Date.now(), role: 'user', content: text }
    const pendingId = Date.now() + 1
    const pendingMsg: ChatMessage = { id: pendingId, role: 'assistant', content: '', pending: true }
    setMessages((prev) => [...prev, userMsg, pendingMsg])
    scrollBottom()
    try {
      const res = await post('/tutor/chat', { message: text, conversation_id: activeId, use_web: useWeb && aiInfo?.mode !== 'offline', unit_filter: unitFilter })
      setActiveId(res.conversation_id)
      setMessages((prev) => prev.map((m) => m.id === pendingId ? {
        id: res.message.id, role: 'assistant', content: res.message.content, sources: citedSources(res.message), refused: res.message.refused,
        created_at: res.message.created_at, used_ai: res.used_ai, web_used: res.web_used, online: res.online, mode: res.mode,
        ai_configured: res.ai_configured, ai_error: res.ai_error,
      } : m))
      if (res.ai_configured === false) setAiInfo((prev: any) => ({ ...(prev || {}), configured: false }))
      loadConversations()
    } catch (e: any) {
      setMessages((prev) => prev.map((m) => m.id === pendingId ? { ...m, pending: false, content: `I couldn’t complete that request: ${e.message || 'server error'}. Check that the Atlas server is running, then try again.` } : m))
    } finally {
      setSending(false)
      scrollBottom()
      window.setTimeout(() => inputRef.current?.focus(), 60)
    }
  }

  const goSource = (s: Source) => {
    if (s.kind === 'web' && s.url) { window.open(s.url, '_blank', 'noopener,noreferrer'); return }
    if (s.route) navigate(s.route)
  }

  const activeConv = conversations.find((c) => c.id === activeId)
  const showEmpty = messages.length === 0 && !loadingConv
  const currentSuggestions = suggestions[unitFilter]?.length ? suggestions[unitFilter] : SUGGESTED_FALLBACK[unitFilter] || SUGGESTED_FALLBACK.all
  const offlineMode = aiInfo?.mode === 'offline'
  const aiStatusText = offlineMode ? 'Offline mode · units only' : aiInfo?.configured ? `Online · ${aiInfo.model_label || aiInfo.model}` : 'Online · API key needed'
  const aiHeadline = offlineMode ? 'Offline mode · local revision guide' : aiInfo?.configured ? `BTEC Level 3 Computing${useWeb ? ' · web fallback on' : ''}` : 'Local revision guide'

  return (
    <div className="page wide tutor-page">
      <div className="tutor-layout">
        <aside className="card tutor-side">
          <button className="btn btn-secondary btn-block" onClick={newChat} disabled={sending}><Plus /> New chat</button>
          <div className="tutor-side-label">Conversations</div>
          <div className="conv-list">
            {conversations.length === 0 && <p className="card-sub" style={{ padding: '4px 8px' }}>No chats yet. Ask your first question →</p>}
            {conversations.map((c) => (
              <div key={c.id} className={cls('conv-item', activeId === c.id && 'active')} onClick={() => openConversation(c.id)} role="button" tabIndex={0} onKeyDown={(e) => { if (e.key === 'Enter') openConversation(c.id) }}>
                <MessageCircle size={15} />
                <div className="conv-item-body">
                  <div className="conv-title">{c.title}</div>
                  <div className="conv-meta">{formatWhen(c.updated_at)}</div>
                </div>
                <button className="icon-btn conv-del" onClick={(e) => removeConversation(e, c.id)} title="Delete chat"><Trash2 /></button>
              </div>
            ))}
          </div>
          <div className="tutor-side-foot">
            <div className={cls('ai-status', aiInfo?.configured ? 'online' : 'offline')}>
              <span className="dot" style={{ background: aiInfo?.configured ? 'var(--green)' : aiInfo?.mode === 'offline' ? 'var(--text-3)' : 'var(--orange)' }} />
              <span>{aiStatusText}</span>
            </div>
            <button className="btn btn-ghost btn-sm btn-block" onClick={() => navigate('/settings#ai')}><Settings /> AI settings</button>
          </div>
        </aside>

        <section className="card tutor-main">
          <div className="tutor-head">
            <div className="tutor-head-title">
              <div className="tutor-avatar"><Sparkles /></div>
              <div>
                <h2>{activeConv ? activeConv.title : 'Atlas Tutor'}</h2>
                <p>{aiHeadline}</p>
              </div>
            </div>
            <div className="tutor-controls">
              <div className="seg seg-sm">
                {(['all', 'unit4', 'unit3'] as const).map((u) => (
                  <button key={u} className={cls(unitFilter === u && 'active')} onClick={() => setUnitFilter(u)}>{u === 'all' ? 'All units' : u === 'unit4' ? 'Unit 4' : 'Unit 3'}</button>
                ))}
              </div>
              <button className={cls('web-toggle', useWeb && !offlineMode && 'on')} onClick={() => setUseWeb((v) => !v)} disabled={offlineMode} title={offlineMode ? 'Offline mode is on — switch to Online in the top bar to allow web search.' : 'Allow web search when online. Offline always falls back to your units.'}>
                <Globe size={14} /> Web {useWeb && !offlineMode ? 'on' : 'off'}
              </button>
            </div>
          </div>

          {aiInfo && !aiInfo.configured && (
            <div className="tutor-offline-note">
              <WifiOff size={14} />
              <span>
                {offlineMode
                  ? 'Practise with your Unit 3 and 4 materials and built-in lessons. AI and web search are off.'
                  : 'Practise with built-in lessons or connect an AI provider for personalised feedback.'}
              </span>
              <button className="btn btn-ghost btn-sm" onClick={() => navigate('/settings#ai')}>AI settings <ArrowUpRight /></button>
            </div>
          )}

          <div className="tutor-messages" ref={scrollRef}>
            {loadingConv && <div className="empty-state"><Loader2 className="spin" size={22} /><p>Loading conversation…</p></div>}
            {showEmpty && !loadingConv && (
              <div className="tutor-empty">
                <div className="tutor-orb"><Sparkles /></div>
                <h2>Your BTEC revision guide &amp; tutor</h2>
                <p>Atlas teaches directly from your PDFs, textbooks, lessons and examiner reports — with worked examples, step-by-step write-up guides and one-question-at-a-time mastery checks.</p>
                <div className="tutor-suggestions">
                  {currentSuggestions.slice(0, 4).map((s) => (
                    <button key={s} className="tutor-suggestion" onClick={() => send(s)}>
                      <span>{s}</span><ArrowUpRight size={15} />
                    </button>
                  ))}
                </div>
              </div>
            )}

            {messages.map((m, i) => (
              m.role === 'user' ? (
                <div key={m.id ?? i} className="msg-user-wrap">
                  <div className="msg-user">{m.content}</div>
                </div>
              ) : (
                <div key={m.id ?? i} className="msg-assistant-wrap">
                  <div className="msg-assistant-avatar"><Sparkles size={15} /></div>
                  <div className="msg-assistant-body">
                    {m.pending ? (
                      <div className="msg-typing">
                        <span className="typing-dots"><i /><i /><i /></span>
                        Preparing your answer…
                      </div>
                    ) : m.refused ? (
                      <p>{m.content}</p>
                    ) : (
                      <>
                        <Markdown>{m.content}</Markdown>
                        {m.sources && m.sources.length > 0 && (
                          <details className="msg-references">
                            <summary>{m.sources.length === 1 ? '1 source' : `${m.sources.length} sources`}</summary>
                            <div className="msg-sources">
                              {m.sources.map((s) => s.kind === 'web' ? (
                                <a key={s.id} className="source-chip web" href={s.url} target="_blank" rel="noreferrer" title={`${s.title} (${s.locator})${s.snippet ? ' — ' + s.snippet : ''}`}>
                                  <Globe size={12} /> <b>{s.id}</b> {s.title ? (s.title.length > 44 ? s.title.slice(0, 43) + '…' : s.title) : s.locator}
                                </a>
                              ) : (
                                <button key={s.id} className="source-chip" onClick={() => goSource(s)} title={s.locator}>
                                  {s.kind === 'file' ? <FileText size={12} /> : s.kind === 'lesson' ? <GraduationCap size={12} /> : <Lightbulb size={12} />}
                                  <b>{s.id}</b> {s.title}
                                  {s.scope === 'general' && <span className="badge" style={{ marginLeft: 4, fontSize: 10, padding: '1px 5px', background: 'rgba(15,118,110,0.14)', color: 'inherit' }}>General</span>}
                                </button>
                              ))}
                            </div>
                          </details>
                        )}
                        <div className="msg-meta">
                          {m.used_ai === false && <span className="badge outline">Revision guide</span>}
                          {m.web_used && <span className="badge unit4"><Globe size={11} /> Web used</span>}
                          {m.mode === 'offline' && <span className="badge outline">Offline mode — units only</span>}
                          {m.mode !== 'offline' && m.online === false && <span className="badge orange">Offline — units only</span>}
                          {m.ai_error && <span className="badge orange" title={m.ai_error}>AI unavailable</span>}
                          {m.created_at && <span>{formatWhen(m.created_at)}</span>}
                        </div>
                      </>
                    )}
                  </div>
                </div>
              )
            ))}
          </div>

          <div className="tutor-composer-wrap">
            <div className="tutor-composer">
              <textarea
                ref={inputRef}
                value={input}
                onChange={(e) => setInput(e.target.value)}
                placeholder={activeId ? 'Ask a follow-up…' : 'Ask about flowcharts, test plans, SMART objectives, your uploaded files…'}
                rows={1}
                onKeyDown={(e) => {
                  if (e.key === 'Enter' && !e.shiftKey) { e.preventDefault(); send() }
                }}
                disabled={sending}
              />
              <button className="send-btn" onClick={() => send()} disabled={!input.trim() || sending} title="Send (Enter)">
                {sending ? <Loader2 className="spin" /> : <ArrowUp />}
              </button>
            </div>
            <div className="tutor-composer-foot">
              <span>Enter to send · Shift+Enter for a new line · {useWeb && !offlineMode ? 'web fallback allowed' : 'your units only'}</span>
              <span>Check citations — AI can make mistakes.</span>
            </div>
          </div>
        </section>
      </div>
    </div>
  )
}
