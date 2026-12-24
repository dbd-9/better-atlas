import { useEffect, useRef, useState, type FormEvent } from 'react'
import { Check, CircleAlert, Eye, EyeOff, Loader2, RefreshCw, Terminal, Trash2, Wifi, WifiOff } from 'lucide-react'
import { get, post, put } from '../api'
import './provider.css'

type ModelOption = { id: string; label: string; group?: string }
type Provider = {
  id: string
  label: string
  group: string
  method: string
  efforts: string[]
  url: string
  protocol: string
  models: string[]
  key_optional?: boolean
  cli?: boolean
  cli_status?: {
    installed: boolean
    path: string
    enabled: boolean
    install: string
    login: string
    account: string
    binary: string
  }
}
export type AIInfo = {
  mode: 'offline' | 'online'
  provider: string
  provider_label: string
  providers: Provider[]
  groups: { id: string; label: string }[]
  protocol: string
  template: object | null
  template_example: object
  base_url: string
  endpoint_presets: { id: string; short: string; url: string }[]
  model: string
  model_label: string
  effort: string
  key_source: string
  key_hint: string
  has_key: boolean
  configured: boolean
}
declare global {
  interface WindowEventMap {
    'atlas:ai-updated': CustomEvent<AIInfo>
  }
}
type Props = {
  initial: AIInfo
  onSaved?: (ai: AIInfo) => void
  onNext?: () => void
  onBusy?: (busy: boolean) => void
}
type Field = 'key' | 'model' | 'url' | 'json' | null

const EFFORT_LABELS: Record<string, string> = {
  default: 'Model default', low: 'Low', medium: 'Medium', high: 'High', xhigh: 'Extra high', max: 'Max',
}
const staticModels = (p: Provider): ModelOption[] =>
  p.models.map(id => ({ id, label: id === 'default' ? 'Plan default' : id }))

function draft(info: AIInfo) {
  return {
    mode: info.mode, provider: info.provider, base: info.base_url, model: info.model,
    protocol: info.protocol, key: '', effort: info.effort,
    customModel: !info.providers.find(p => p.id === info.provider)?.models.includes(info.model),
    template: JSON.stringify(info.template || info.template_example, null, 2),
  }
}

const savedFields = ({ provider, base, model, protocol, key, effort, template }: ReturnType<typeof draft>) =>
  JSON.stringify([provider, base, model, protocol, key, effort, template])

function scrollBehavior(): ScrollBehavior {
  return window.matchMedia?.('(prefers-reduced-motion: reduce)').matches ? 'auto' : 'smooth'
}

export default function ProviderForm({ initial, onSaved, onNext, onBusy }: Props) {
  const [form, setForm] = useState(() => draft(initial))
  const [show, setShow] = useState(false)
  const [busy, setBusy] = useState('')
  const [notice, setNotice] = useState<{ error?: boolean; text: string } | null>(null)
  const [fieldError, setFieldError] = useState<Field>(null)
  const [keyNotice, setKeyNotice] = useState('')
  const keyRef = useRef<HTMLInputElement>(null)
  const modelRef = useRef<HTMLInputElement>(null)
  const urlRef = useRef<HTMLInputElement>(null)
  const jsonRef = useRef<HTMLTextAreaElement>(null)
  const noticeRef = useRef<HTMLParagraphElement>(null)
  const provider = initial.providers.find(p => p.id === form.provider)!
  const methods = initial.providers.filter(p => p.group === provider.group)
  const [models, setModels] = useState<ModelOption[]>(() => staticModels(provider))
  const online = form.mode === 'online'
  const custom = form.provider === 'custom'
  const cli = !!provider.cli
  const cliStatus = provider.cli_status
  const openCode = form.provider === 'opencode'
  const endpoints = initial.endpoint_presets
  const official = (url: string) => url.startsWith('https://opencode.ai/') && endpoints.some(e => e.url === url)
  const scopeOf = (providerId: string, baseUrl: string) => {
    const url = baseUrl.trim().replace(/\/+$/, '')
    return providerId === 'opencode' && official(url) ? 'opencode.ai' : providerId + '|' + url
  }
  const sameAccount = initial.provider === form.provider && (
    form.base.trim().replace(/\/+$/, '') === initial.base_url ||
    (openCode && official(form.base) && official(initial.base_url))
  )
  const hasKey = sameAccount && initial.has_key
  const activeEndpoint = endpoints.find(e => e.url === form.base)

  // Subscription tools list the models your plan offers; API providers use the built-in list.
  useEffect(() => {
    const current = initial.providers.find(p => p.id === form.provider)!
    setModels(staticModels(current))
    let live = true
    get<{ models: ModelOption[] }>('/settings/ai/models?provider=' + encodeURIComponent(form.provider))
      .then(res => {
        if (!live || !res.models?.length) return
        setModels(res.models)
        // A saved model that the live list knows is a normal choice, not "Other model…".
        setForm(f => f.provider === current.id && f.customModel && res.models.some(m => m.id === f.model) ? { ...f, customModel: false } : f)
      })
      .catch(() => {})
    return () => { live = false }
  }, [form.provider])

  // Settings opens from a cached copy. When the server's answer differs, show it unless the form was edited.
  const shown = useRef(initial)
  useEffect(() => {
    const before = savedFields(draft(shown.current))
    shown.current = initial
    setForm(current => savedFields(current) === before ? draft(initial) : current)
  }, [savedFields(draft(initial))])

  // The top bar can switch mode while the learner is editing this form.
  useEffect(() => {
    if (form.mode === initial.mode) return
    setForm(current => ({ ...current, mode: initial.mode }))
    setShow(false)
    setNotice(null)
    setFieldError(null)
  }, [initial.mode])

  useEffect(() => {
    if (!notice) return
    const target = fieldError === 'key' ? keyRef : fieldError === 'model' ? modelRef
      : fieldError === 'url' ? urlRef : fieldError === 'json' ? jsonRef : null
    if (notice.error && fieldError && target?.current) {
      target.current.scrollIntoView({ block: 'center', behavior: scrollBehavior() })
      target.current.focus({ preventScroll: true })
    } else {
      noticeRef.current?.scrollIntoView({ block: 'nearest', behavior: scrollBehavior() })
    }
  }, [notice, fieldError])

  const update = (values: Partial<typeof form>) => {
    const next = { ...form, ...values }
    const key = form.key.trim()
    if (key && 'base' in values && typeof values.base === 'string' &&
        scopeOf(form.provider, values.base) !== scopeOf(form.provider, form.base)) {
      // Changing to a different endpoint must not carry a typed secret along with it.
      next.key = ''
      setKeyNotice('Endpoint changed, so the typed key was cleared. Paste the key for this endpoint if it needs one.')
    } else if ('key' in values || 'provider' in values) {
      setKeyNotice('')
    }
    setForm(next)
    setFieldError(null)
    setNotice(null)
  }
  const choose = (id: string) => {
    setShow(false)
    setKeyNotice('')
    const next = initial.providers.find(p => p.id === id)!
    if (id === initial.provider) return update({ ...draft(initial), mode: 'online' })
    update({
      provider: id, base: next.url, protocol: next.protocol, model: next.models[0] || '',
      customModel: !next.models.length, key: '', effort: 'default',
      template: JSON.stringify(initial.template_example, null, 2),
    })
  }
  const chooseGroup = (group: string) => {
    const first = initial.providers.find(p => p.group === group)
    if (first) choose(first.id)
  }
  const fail = (text: string, field: Field) => {
    setFieldError(field)
    setNotice({ error: true, text })
  }
  const applySaved = (ai: AIInfo) => {
    setForm(draft(ai))
    setShow(false)
    setKeyNotice('')
    onSaved?.(ai)
    window.dispatchEvent(new CustomEvent('atlas:ai-updated', { detail: ai }))
  }
  const save = async (action: 'save' | 'test' | 'remove') => {
    if (busy) return
    setNotice(null)
    setFieldError(null)
    setBusy(action)
    onBusy?.(true)
    try {
      let body: Record<string, unknown> = { mode: form.mode }
      if (action === 'remove') {
        body = { clear_key: true }
      } else if (online) {
        if (!form.model.trim()) { fail('Enter the model ID your provider uses.', 'model'); return }
        if (!cli && !form.base.trim()) { fail('Enter an endpoint URL.', 'url'); return }
        if ((onNext || action === 'test') && !provider.key_optional && !hasKey && !form.key.trim()) {
          fail('Add an API key or choose Offline to continue without AI.', 'key')
          return
        }
        body = {
          mode: 'online', provider: form.provider, model: form.model.trim(), base_url: form.base.trim(),
          effort: form.effort, protocol: form.protocol, api_key: form.key.trim(),
        }
        if (custom && form.protocol === 'json') {
          try { body.template = JSON.parse(form.template) }
          catch { fail('Check the JSON syntax before saving.', 'json'); return }
        }
      }
      const { ai } = await put<{ ai: AIInfo }>('/settings/ai', body)
      applySaved(ai)
      if (action === 'test') {
        const result = await post('/settings/ai/test')
        if (!result.ok) throw new Error(result.error || 'Connection failed.')
        if (result.ai) applySaved(result.ai)
        setNotice({ text: ['Connected to ' + result.model_label + '.', result.note].filter(Boolean).join(' ') })
      } else if (action === 'remove') setNotice({ text: 'Saved key removed.' })
      else if (onNext) onNext()
      else setNotice({ text: 'AI settings saved.' })
    } catch (e) {
      setNotice({ error: true, text: e instanceof Error ? e.message : 'Could not save settings.' })
    } finally {
      setBusy('')
      onBusy?.(false)
    }
  }
  const submit = (e: FormEvent) => { e.preventDefault(); void save('save') }
  const inlineError = (field: Exclude<Field, null>) => fieldError === field && notice?.error
    ? <span id={'provider-' + field + '-error'} className="provider-field-error" role="alert">{notice.text}</span> : null
  const efforts = provider.efforts?.length ? provider.efforts : ['default']
  const effortSelect = (
    <label>Reasoning effort
      <select value={efforts.includes(form.effort) ? form.effort : 'default'} onChange={e => update({ effort: e.target.value })}>
        {efforts.map(e => <option value={e} key={e}>{EFFORT_LABELS[e] || e}</option>)}
      </select>
    </label>
  )
  const modelGroups = Array.from(new Set(models.map(m => m.group).filter(Boolean))) as string[]
  const modelOption = (m: ModelOption) => <option value={m.id} key={m.id}>{m.label}</option>
  const effortInModelRow = efforts.length > 1 && !openCode && !custom
  return (
    <form id="atlas-provider" className="provider-form" onSubmit={submit}>
      <fieldset disabled={!!busy}>
        <div className="provider-modes" role="group" aria-label="Connection mode">
          <button type="button" aria-pressed={!online} onClick={() => update({ mode: 'offline' })}><WifiOff size={17} /> Offline</button>
          <button type="button" aria-pressed={online} onClick={() => update({ mode: 'online' })}><Wifi size={17} /> Online</button>
        </div>
        {!online ? (
          <p className="provider-note">Use lessons, practice, and local file sorting without an API key. Atlas won’t contact an AI provider or search the web.</p>
        ) : <>
          <div className="provider-pair">
            <label>Provider
              <select value={provider.group} onChange={e => chooseGroup(e.target.value)}>
                {(initial.groups || []).map(g => <option value={g.id} key={g.id}>{g.label}</option>)}
              </select>
            </label>
            <label>Connect with
              <select value={form.provider} onChange={e => choose(e.target.value)} disabled={methods.length < 2}>
                {methods.map(p => <option value={p.id} key={p.id}>{p.method}</option>)}
              </select>
            </label>
          </div>
          <div className="provider-pair">
            {models.length > 0 && <label>Model
              <select value={form.customModel ? '' : form.model} onChange={e => {
                const model = e.target.value
                const billing = openCode && model.startsWith('gpt-') ? endpoints.find(e => e.id === 'api') : null
                update({ model, customModel: !model, ...(billing ? { base: billing.url } : {}) })
              }}>
                {models.filter(m => !m.group).map(modelOption)}
                {modelGroups.map(g => <optgroup label={g} key={g}>{models.filter(m => m.group === g).map(modelOption)}</optgroup>)}
                <option value="">Other model…</option>
              </select>
            </label>}
            {effortInModelRow && effortSelect}
            {form.customModel && <label>Model ID
              <input ref={modelRef} value={form.model} autoComplete="off" autoCapitalize="none" spellCheck={false}
                placeholder="Model name or ID" aria-invalid={fieldError === 'model' || undefined}
                aria-describedby={fieldError === 'model' ? 'provider-model-error' : undefined}
                onChange={e => update({ model: e.target.value })} />
            </label>}
          </div>
          {inlineError('model')}
          {openCode && <>
            <div className="provider-pair">
              <label>OpenCode plan
                <select value={form.base} onChange={e => update({ base: e.target.value })}>
                  {endpoints.map(e => <option value={e.url} key={e.id}>{e.short}</option>)}
                  {!endpoints.some(e => e.url === form.base) && <option value={form.base}>{form.base}</option>}
                </select>
              </label>
              {effortSelect}
            </div>
            <p className="provider-note">{activeEndpoint?.id === 'api' ? 'API balance uses pay-as-you-go credits.' : activeEndpoint ? 'Go uses your subscription allowance.' : 'Using the saved OpenCode-compatible endpoint.'} Atlas can switch between plans on a billing mismatch.</p>
          </>}
          {custom && <div className="provider-pair">
            <label>API format
              <select value={form.protocol} onChange={e => update({ protocol: e.target.value })}>
                <option value="chat">OpenAI Chat Completions</option>
                <option value="responses">OpenAI Responses</option>
                <option value="json">Custom JSON</option>
              </select>
            </label>
            {form.protocol !== 'json' && effortSelect}
          </div>}
          {(custom || form.provider === 'ollama') && <label>{form.protocol === 'json' ? 'Exact endpoint URL' : 'Base URL'}
            <input ref={urlRef} type="url" value={form.base} placeholder="https://example.com/v1" spellCheck={false} autoCapitalize="none"
              aria-invalid={fieldError === 'url' || undefined}
              aria-describedby={fieldError === 'url' ? 'provider-url-error' : undefined}
              onChange={e => update({ base: e.target.value })} />
          </label>}
          {inlineError('url')}
          {custom && form.protocol === 'json' && <>
            <label>Request and response JSON
              <textarea ref={jsonRef} value={form.template} spellCheck={false} rows={9}
                aria-invalid={fieldError === 'json' || undefined}
                aria-describedby={fieldError === 'json' ? 'provider-json-error' : undefined}
                onChange={e => update({ template: e.target.value })} />
            </label>
            {inlineError('json')}
            <p className="provider-note">Use $messages for chat or $prompt for plain text. Set response_path to the reply field. This template is visible in Settings. Keep secrets in the API key field.</p>
          </>}
          {custom && form.protocol !== 'json' && <p className="provider-note">Atlas adds {form.protocol === 'chat' ? '/chat/completions' : '/responses'} if missing.</p>}
          {cli && cliStatus && <div className={'provider-cli' + (cliStatus.installed && cliStatus.enabled ? ' ready' : '')} role="status">
            <Terminal size={16} />
            <div>
              {!cliStatus.enabled ? <p>Subscription tools are off because Atlas is reachable from other devices. Set <code>ATLAS_ALLOW_LOCAL_CLI=1</code> if every device on this network is yours.</p>
                : cliStatus.installed ? <p>Uses your {cliStatus.account} sign-in through <code>{cliStatus.binary}</code> on this computer — no API key needed. Not signed in yet? Run <code>{cliStatus.login}</code> in a terminal, then press Save and test.</p>
                : <p><code>{cliStatus.binary}</code> isn’t installed. In a terminal run <code>{cliStatus.install}</code>, then <code>{cliStatus.login}</code>, and press Save and test.</p>}
              <p className="provider-cli-note">Atlas runs it with its tools switched off, in an empty folder. Your prompts and document excerpts go to {cliStatus.account}.</p>
            </div>
          </div>}
          {!cli && <>
          <label>API key{provider.key_optional ? ' (optional)' : ''}
            <span className="provider-secret">
              <input ref={keyRef} type={show ? 'text' : 'password'} autoComplete="new-password" autoCapitalize="none" spellCheck={false}
                value={form.key} onChange={e => update({ key: e.target.value })}
                aria-invalid={fieldError === 'key' || undefined}
                aria-describedby={fieldError === 'key' ? 'provider-key-error' : undefined}
                placeholder={hasKey ? initial.key_hint + (initial.key_source === 'env' ? ' · from environment' : ' · saved') : 'Paste your key'} />
              <button type="button" aria-label={show ? 'Hide API key' : 'Show API key'} onClick={() => setShow(!show)}>
                {show ? <EyeOff size={17} /> : <Eye size={17} />}
              </button>
            </span>
          </label>
          {inlineError('key')}
          {keyNotice && <p className="provider-note" role="status">{keyNotice}</p>}
          {!sameAccount && initial.key_source === 'settings' && <p className="provider-note">Saving this endpoint replaces the previous saved key.</p>}
          <p className="provider-note">Keys are stored in the local Atlas database. Your provider receives prompts and the document excerpts used by AI features.</p>
          </>}
        </>}
        <div className="provider-actions">
          {!onNext && <button className="btn btn-primary" type="submit">Save AI settings</button>}
          {online && <button className="btn btn-secondary" type="button" onClick={() => save('test')}>
            {busy === 'test' ? <Loader2 className="spin" /> : <RefreshCw />} Save and test
          </button>}
          {initial.key_source === 'settings' && !onNext && <button type="button" className="btn btn-ghost" onClick={() => {
            if (window.confirm('Remove the saved API key from Atlas?')) void save('remove')
          }}><Trash2 /> Remove saved key</button>}
        </div>
        {notice && !(notice.error && fieldError) && <p ref={noticeRef} role={notice.error ? 'alert' : 'status'} className="provider-result">
          {notice.error ? <CircleAlert size={16} /> : <Check size={16} />}{notice.text}
        </p>}
      </fieldset>
    </form>
  )
}
