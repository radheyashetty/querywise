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
  const [failed, setFailed] = useState(false)

  async function ask(next: Answers) {
    setFailed(false)
    try {
      const response = await fetch("/api/sample/ranking", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(next),
      })
      if (!response.ok) throw new Error()
      setAnswers(next)
      setResult(await response.json())
    } catch {
      setFailed(true)
    }
  }

  return <article className="demo">
    <small>SHOP EXAMPLE</small>
    <h2>Who are my top 5 customers?</h2>
    {result.questions?.map(q => <fieldset key={q.id}>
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
    {failed && <p role="alert">Could not reach the example. Try again.</p>}
    <button className="link" onClick={() => ask({})}>
      {result.questions || result.sql ? "Start over" : "Try the clarification demo →"}
    </button>
  </article>
}
