import { useState } from "react"
import type { Table } from "./main"

type Answer = { question: string; answer: string }
type Option = { id: string; label: string; expression: string }
type Question = { title: string; options: Option[]; default_option_id: string }
type Result = { status: string; message: string; sql: string | null; questions: Question[] }

export default function Assistant({ tables }: { tables: Table[] }) {
  const [text, setText] = useState("")
  const [confirmed, setConfirmed] = useState<Answer[]>([])
  const [choices, setChoices] = useState<Record<number, string>>({})
  const [custom, setCustom] = useState<Record<number, string>>({})
  const [result, setResult] = useState<Result>()
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState("")
  const [copied, setCopied] = useState(false)
  const questions = result?.questions ?? []

  function reset() {
    setResult(undefined)
    setConfirmed([])
    setChoices({})
    setCustom({})
    setError("")
    setCopied(false)
  }

  function selectedAnswer(q: Question, index: number) {
    if (choices[index] === "custom") return custom[index]?.trim() || ""
    const option = q.options.find(o => o.id === choices[index])
    return option ? option.label + " (" + option.expression + ")" : ""
  }

  async function ask() {
    const answers = [...confirmed, ...questions.map((q, i) => ({
      question: q.title, answer: selectedAnswer(q, i),
    }))]
    setBusy(true)
    setError("")
    setCopied(false)
    try {
      const response = await fetch("/api/ask", {
        method: "POST", headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ tables, text: text.trim(), answers, consent: true }),
      })
      const data = await response.json()
      if (!response.ok) throw new Error(data.detail || "Please try again.")
      setResult(data)
      setConfirmed(answers)
      setChoices({})
      setCustom({})
    } catch (err) {
      setError(err instanceof Error ? err.message : "Check the backend connection.")
    } finally {
      setBusy(false)
    }
  }

  return <article className="assistant">
    <form onSubmit={e => { e.preventDefault(); ask() }}>
      <label htmlFor="question">Ask about these tables</label>
      <textarea id="question" rows={2} maxLength={2000} value={text} disabled={busy}
        placeholder={"Try: How many rows are in " + tables[0].name + "?"}
        onChange={e => { setText(e.target.value); reset() }} />
      {confirmed.length > 0 && <section className="confirmed">
        <strong>Confirmed choices</strong>
        {confirmed.map((a, i) => <div key={i}>{a.question} <b>{a.answer}</b></div>)}
      </section>}
      {questions.map((q, i) => <fieldset key={i} disabled={busy}>
        <legend>{q.title}</legend>
        {q.options.map(option => <label className="option" key={option.id}>
          <input type="radio" name={"choice" + i} checked={choices[i] === option.id}
            onChange={() => setChoices({ ...choices, [i]: option.id })} />
          <span>{option.label} {q.default_option_id === option.id && <em>Suggested</em>}
            <code>{option.expression}</code>
          </span>
        </label>)}
        <input type="text" placeholder="Or enter your own definition" maxLength={900}
          aria-label={"Custom answer for " + q.title}
          value={choices[i] === "custom" ? custom[i] ?? "" : ""}
          onChange={e => {
            setChoices({ ...choices, [i]: "custom" })
            setCustom({ ...custom, [i]: e.target.value })
          }} />
      </fieldset>)}
      <p>Sending shares your question, answers, table and column names, types and keys with Gemini.
        Use non-sensitive schemas only. No database rows or connection credentials are sent.</p>
      <div className="actions">
        <button disabled={busy || !text.trim() || questions.some((q, i) => !selectedAnswer(q, i))}>
          {busy ? "Checking schema…" : questions.length ? "Confirm and send" : "Ask Gemini"}
        </button>
        {(result || error) && <button type="button" className="secondary" disabled={busy}
          onClick={() => { reset(); setText("") }}>New question</button>}
      </div>
    </form>
    {error && <p role="alert">{error}</p>}
    {result && !questions.length && <section aria-live="polite" className="response">
      <strong>{result.sql ? "SQL preview" : result.status.replaceAll("_", " ")}</strong>
      <p>{result.message}</p>
      {result.sql && <>
        <pre>{result.sql}</pre>
        <div className="actions">
          <button className="secondary" onClick={async () => {
            try {
              await navigator.clipboard.writeText(result.sql!)
              setCopied(true)
            } catch { setError("Select the SQL text and copy it manually.") }
          }}>{copied ? "Copied" : "Copy SQL"}</button>
          <span>Not executed · Review before running</span>
        </div>
      </>}
    </section>}
  </article>
}
