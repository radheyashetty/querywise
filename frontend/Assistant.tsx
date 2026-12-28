import Glossary, { useGlossary, type Definition, type Workspace } from "./Glossary"
import { useState } from "react"
import type { Table } from "./main"

type Answer = { question: string; answer: string; expression?: string }
type Option = { id: string; label: string; expression: string }
type Question = { title: string; options: Option[]; default_option_id: string }
type Result = { status: string; message: string; sql: string | null; questions: Question[]; definitions_used: Definition[] }

type Turn = { text: string; sql: string; answers: Answer[]; definitions: Definition[]; message: string }

function serialize(answers: Answer[]) {
  return answers.map(({question, answer, expression}) => ({
    question, answer: expression ? answer + " (" + expression + ")" : answer,
  }))
}

export default function Assistant({ tables, workspace }: { tables: Table[]; workspace: Workspace }) {
  const book = useGlossary(workspace)
  const [turns, setTurns] = useState<Turn[]>([])
  const last = turns.at(-1)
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
    return option?.label ?? ""
  }

  async function ask(overview = false) {
    const answers = [...confirmed, ...questions.map((q, i) => ({
      question: q.title, answer: selectedAnswer(q, i),
      expression: q.options.find(o => o.id === choices[i])?.expression,
    }))]
    const history = turns.slice(-6).map(turn => ({
      text: turn.text, sql: turn.sql,
      answers: serialize([...turn.answers, ...turn.definitions.map(d => ({
        question: d.term, answer: d.meaning,
      }))]).slice(-50),
    }))
    setBusy(true)
    setError("")
    setCopied(false)
    try {
      const response = await fetch("/api/ask", {
        method: "POST", headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ tables, text: overview ? "Explain this file" : text.trim(), answers: overview ? [] : serialize(answers),
          history: overview ? [] : history, glossary: overview ? [] : book.active, consent: !overview }),
      })
      const data = await response.json()
      if (!response.ok) throw new Error(data.detail || "Please try again.")
      if (data.status === "success" && data.sql) {
        setTurns([...turns, { text: text.trim(), answers, sql: data.sql,
          definitions: data.definitions_used, message: data.message }])
        reset()
        setText("")
        return
      }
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

  function renderAnswers(answers: Answer[]) {
    return answers.map((a, i) => <div key={i} className="choice-summary">
      {a.question} <strong>{a.answer}</strong>
      <button type="button" className="link" disabled={busy || book.entries.length >= 50}
        onClick={() => {
          book.edit(undefined, a.answer, a.expression)
          document.querySelector(".book")?.scrollIntoView({block: "start"})
        }}>Save as term</button>
    </div>)
  }

  return <article className="assistant">
    <div className="chat-title">
      <strong>{turns.length ? "Conversation · " + turns.length : "Ask about these tables"}</strong>
      <button className="secondary" disabled={busy} onClick={() => {
        setTurns([]); reset(); setText(""); book.newChat()
      }}>New chat</button>
    </div>
    <Glossary book={book} tables={tables} busy={busy} />
    {turns.slice(0, -1).map((turn, i) => <details key={i} className="past">
      <summary>{turn.text}</summary>
      {renderAnswers(turn.answers)}
      {turn.definitions.map(d => <div key={d.term}><b>{d.term}</b> · {d.meaning}</div>)}
      <pre>{turn.sql}</pre>
    </details>)}
    {last && <section className="response" aria-live="polite">
      <strong>{last.text}</strong>
      {renderAnswers(last.answers)}
      {last.definitions.map(d => <div className="applied" key={d.term}>
        Used <b>{d.term}</b> · {d.meaning}
      </div>)}
      <p><b>SQL preview</b> &middot; Not executed</p>
      <p>{last.message}</p>
      <pre>{last.sql}</pre>
      <div className="actions">
        <button className="secondary" onClick={async () => {
          try {
            await navigator.clipboard.writeText(last.sql)
            setCopied(true)
          } catch { setError("Select the SQL text and copy it manually.") }
        }}>{copied ? "Copied" : "Copy SQL"}</button>
      </div>
    </section>}
    <form className="composer" onSubmit={e => { e.preventDefault(); ask() }}>
      <label htmlFor="question">{last ? "Ask a follow-up" : "Your question"}</label>
      <textarea id="question" rows={2} maxLength={2000} value={text} disabled={busy}
        placeholder={last ? "Now show only the first 5" : "Try: How many rows are in " + tables[0].name + "?"}
        onChange={e => { setText(e.target.value); reset() }} />
      {confirmed.length > 0 && <section className="confirmed">
        <strong>Confirmed choices</strong>
        {renderAnswers(confirmed)}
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
      <p>Explain schema runs locally. Gemini queries share schema metadata, the question, matching definitions and up to six previous
        turns with SQL and choices. Use non-sensitive data only.</p>
      <div className="actions">
        <button disabled={busy || !text.trim() || questions.some((q, i) => !selectedAnswer(q, i))}>
          {busy ? "Checking schema…" : questions.length ? "Confirm and send" : "Ask Gemini"}
        </button>
        {!questions.length && <button type="button" className="secondary" disabled={busy}
          onClick={() => ask(true)}>Explain schema</button>}
        {(result || error) && <button type="button" className="secondary" disabled={busy}
          onClick={() => { reset(); setText("") }}>Clear draft</button>}
      </div>
    </form>
    {error && <p role="alert">{error}</p>}
    {result && !questions.length && <section aria-live="polite" className="response">
      <strong>{result.status === "schema_overview" ? "Schema overview" : result.status.replaceAll("_", " ")}</strong>
      {result.message.split("\n").filter(Boolean).map((line, index) => <p key={index}>{line}</p>)}
    </section>}
  </article>
}
