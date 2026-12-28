import { useState, type SubmitEvent } from "react"
import type { Table } from "./main"

export type Definition = { term: string; meaning: string; expression: string }
type Entry = Definition & { version: string; session: boolean }
export type Workspace = { key: string; version: string }

async function fingerprint(value: unknown) {
  const bytes = new TextEncoder().encode(JSON.stringify(value))
  const hash = await crypto.subtle.digest("SHA-256", bytes)
  return Array.from(new Uint8Array(hash), n => n.toString(16).padStart(2, "0")).join("")
}

export async function identify(source: unknown, tables: Table[]): Promise<Workspace> {
  return { key: "querywise.terms." + await fingerprint(source), version: await fingerprint(tables) }
}

function readEntries(key: string): Entry[] {
  try {
    const saved = JSON.parse(localStorage.getItem(key) ?? "[]")
    if (Array.isArray(saved)) return saved.filter(entry =>
      entry && ["term", "meaning", "expression", "version"].every(k => typeof entry[k] === "string"))
  } catch {
    // The workspace also works when browser storage is unavailable.
  }
  return []
}

export function useGlossary(workspace: Workspace) {
  const [entries, setEntries] = useState(() => readEntries(workspace.key))
  const [draft, setDraft] = useState<Entry>()
  const [original, setOriginal] = useState("")
  const [open, setOpen] = useState(false)
  const [error, setError] = useState("")

  function edit(entry?: Entry, meaning = "", expression = "") {
    setOriginal(entry?.term ?? "")
    setDraft(entry ?? { term: "", meaning, expression, version: workspace.version, session: false })
    setOpen(true)
    setError("")
  }

  function update(next: Entry[]) {
    try {
      const saved = next.filter(entry => !entry.session)
      if (saved.length) localStorage.setItem(workspace.key, JSON.stringify(saved))
      else localStorage.removeItem(workspace.key)
    } catch {
      if (entries.some(e => !e.session) || next.some(e => !e.session)) {
        setError("Cannot save in this browser. Check storage settings.")
        return
      }
    }
    setEntries(next)
    setDraft(undefined)
    setError("")
  }

  function newChat() {
    setEntries(entries.filter(e => !e.session))
    setDraft(undefined)
    setError("")
  }

  const active = entries.filter(e => e.version === workspace.version)
    .map(({term, meaning, expression}) => ({term, meaning, expression}))
  return { entries, active, edit, update, draft, setDraft, original, newChat,
           open, setOpen, error, setError, version: workspace.version }
}

type Props = { book: ReturnType<typeof useGlossary>; tables: Table[]; busy: boolean }

export default function Glossary({ book, tables, busy }: Props) {
  const { entries, draft, setDraft, error, setError } = book
  const [saving, setSaving] = useState(false)
  const stale = entries.length - book.active.length

  async function save(event: SubmitEvent) {
    event.preventDefault()
    if (!draft) return
    const remaining = entries.filter(e => e.term !== book.original)
    const normalize = (term: string) => term.trim().toLowerCase().replace(/[_\s]+/g, " ")
    if (remaining.some(e => normalize(e.term) === normalize(draft.term))) {
      setError("This term already exists. Edit the existing definition.")
      return
    }
    setSaving(true)
    setError("")
    try {
      const response = await fetch("/api/glossary/validate", {
        method: "POST", headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ tables, definition: draft }),
      })
      const data = await response.json()
      if (!response.ok) throw new Error(data.detail)
      book.update([...remaining, { ...data, version: book.version, session: draft.session }])
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not validate the definition.")
    } finally { setSaving(false) }
  }

  return <details className="book" open={book.open}
    onToggle={e => book.setOpen(e.currentTarget.open)}>
    <summary>Business glossary · {book.active.length} active {stale > 0 && " · " + stale + " need review"}</summary>
    <p>Terms apply to this source. Schema changes pause saved definitions until you review and save them again.</p>
    <fieldset disabled={busy || saving}>
      {entries.map(entry => <section className="entry" key={entry.term}>
        <strong>{entry.term}</strong> · {entry.session ? "This chat" : "This browser"}
        {entry.version !== book.version && <b> · Needs review</b>}
        <div>{entry.meaning}</div>
        {entry.expression && <code>{entry.expression}</code>}
        <div className="actions">
          <button className="link" onClick={() => book.edit(entry)}>Edit</button>
          <button className="link" onClick={() => {
            if (window.confirm("Delete “" + entry.term + "”?"))
              book.update(entries.filter(e => e.term !== entry.term))
          }}>Delete</button>
        </div>
      </section>)}
      {draft ? <form onSubmit={save}>
        <label>Term
          <input required maxLength={80} placeholder="VIP customer" value={draft.term}
            onChange={e => setDraft({...draft, term: e.target.value})}/>
        </label>
        <label>Definition
          <textarea required rows={2} maxLength={1000} placeholder="A customer with lifetime spending above 5000"
            value={draft.meaning} onChange={e => setDraft({...draft, meaning: e.target.value})}/>
        </label>
        <label>SQL expression (optional)
          <input maxLength={500} placeholder="SUM(orders.total_amount) > 5000"
            value={draft.expression} onChange={e => setDraft({...draft, expression: e.target.value})}/>
        </label>
        <label>Remember for
          <select value={draft.session ? "chat" : "source"}
            onChange={e => setDraft({...draft, session: e.target.value === "chat"})}>
            <option value="source">This source in this browser</option>
            <option value="chat">This chat only</option>
          </select>
        </label>
        <div className="actions">
          <button>Save definition</button>
          <button type="button" className="secondary" onClick={() => { setDraft(undefined); setError("") }}>Cancel</button>
        </div>
      </form> : <button className="secondary" disabled={entries.length >= 50}
        onClick={() => book.edit()}>Add term</button>}
    </fieldset>
    {error && <p role="alert">{error}</p>}
  </details>
}
