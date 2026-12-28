import { useState } from "react"

export default function RankingDemo() {
  const [sql, setSql] = useState("")
  const [error, setError] = useState(false)

  return <details className="demo">
    <summary>Offline example · Who are my top 5 customers?</summary>
    <form onChange={() => setSql("")} onSubmit={async event => {
      event.preventDefault()
      setError(false)
      try {
        const response = await fetch("/api/sample/ranking", {
          method: "POST", headers: { "Content-Type": "application/json" },
          body: JSON.stringify(Object.fromEntries(new FormData(event.currentTarget))),
        })
        if (!response.ok) throw new Error()
        setSql((await response.json()).sql)
      } catch { setError(true) }
    }}>
      <select required name="metric" aria-label="Rank by" defaultValue="">
        <option value="" disabled>Rank by…</option>
        <option value="value">Total order value</option>
        <option value="orders">Number of orders</option>
      </select>
      <select required name="period" aria-label="Time period" defaultValue="">
        <option value="" disabled>Time period…</option>
        <option value="all">All time</option>
        <option value="month">Last 30 days</option>
        <option value="year">Current year</option>
      </select>
      <button>Preview SQL</button>
    </form>
    {error && <p role="alert">Could not load the offline example.</p>}
    {sql && <pre>{sql}</pre>}
  </details>
}
