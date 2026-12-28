import { useState } from "react"

type Key = "metric" | "period"
type Answers = Partial<Record<Key, string>>
type Question = {
  id: Key
  title: string
  default_option_id: string
  options: { id: string; label: string }[]
}
type Result = { questions?: Question[]; sql?: string; assumptions_used?: string[] }

export default function RankingDemo() {
  const [result, setResult] = useState<Result>({})
  const [answers, setAnswers] = useState<Answers>({})
  const [error, setError] = useState("")
  const [busy, setBusy] = useState(false)
  const [text, setText] = useState("")

  async function ask(next: Answers, question?: string) {
    setError("")
    setBusy(true)
    try {
      const response = await fetch(question ? "/api/sample/ask" : "/api/sample/ranking", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(question ? { text: question, consent: true } : next),
      })
      const data = await response.json()
      if (!response.ok) throw new Error(data.detail)
      if (data.status === "unsupported_request") {
        throw new Error("Try ranking the top 5 customers by order count or total spend.")
      }
      setAnswers(data.answers ?? next)
      setResult(data)
    } catch (err) {
      setResult({})
      setError(err instanceof Error ? err.message : "Could not reach the example.")
    } finally {
      setBusy(false)
    }
  }

  return <article className="demo">
    <small>SHOP EXAMPLE</small>
    <h2>Who are my top 5 customers?</h2>
    <form onSubmit={event => {
      event.preventDefault()
      if (text.trim()) ask({}, text.trim())
    }}>
      <label style={{textTransform: 'none'}} htmlFor="question">Ask about the top five customers in this shop</label>
      <input id="question" required maxLength={500} value={text} disabled={busy}
        placeholder="Show the top 5 customers by order count this year"
        onChange={event => {
          setText(event.target.value)
          setResult({})
          setError("")
        }} />
      <p>Only your question and the example schema go to Gemini. Avoid private information.</p>
      <button disabled={busy || !text.trim()}>Send to Gemini</button>
    </form>
    {busy && <p role="status">Checking your question…</p>}
    {result.questions?.map(q => <fieldset key={q.id} disabled={busy}>
      <legend>{q.title}</legend>
      {q.options.map(option => <button key={option.id} className="secondary"
        onClick={() => ask({ ...answers, [q.id]: option.id })}>
        {option.label}{option.id === q.default_option_id ? " (suggested)" : ""}
      </button>)}
    </fieldset>)}
    {result.sql && <>
      <p>{result.assumptions_used?.join(" · ")} · Preview only</p>
      <pre>{result.sql}</pre>
    </>}
    {error && <p role="alert">{error}</p>}
    <button className="link" disabled={busy} onClick={() => { setText(""); ask({}) }}>
      {result.questions || result.sql ? "Start over" : "Try the clarification demo →"}
    </button>
  </article>
}

