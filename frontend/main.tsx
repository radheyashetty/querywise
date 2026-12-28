import { identify, type Workspace } from "./Glossary"
import Assistant from './Assistant'
import RankingDemo from './RankingDemo'
import { useEffect, useState, type SubmitEvent } from "react"
import { createRoot } from "react-dom/client"
import "./style.css"

type Column = { name: string; type: string; constraints: string[] }
export type Table = { name: string; columns: Column[]; constraints: string[] }

function Explorer({ tables }: { tables: Table[] }) {
  return <section className="cards">
    {tables.map(table => <article key={table.name}>
      <h3><span aria-hidden="true">▦</span> {table.name}</h3>
      {table.columns.map(column => <div className="column" key={column.name}>
        <strong>{column.name}</strong>
        <code>{column.type}</code>
        {column.constraints.length > 0 && <small>{column.constraints.join(" · ")}</small>}
      </div>)}
      {table.constraints.map(rule => <footer key={rule}>{rule}</footer>)}
    </article>)}
  </section>
}

function App() {
  const [workspace, setWorkspace] = useState<Workspace>()
  const [revision, setRevision] = useState(0)
  const [tables, setTables] = useState<Table[]>([])
  const [sample, setSample] = useState(false)
  const [source, setSource] = useState("")
  const [error, setError] = useState("")
  const [busy, setBusy] = useState(false)
  const [connecting, setConnecting] = useState(false)

  async function load(label: string, path: string, options?: RequestInit, identity: unknown = label) {
    setError("")
    setBusy(true)
    try {
      const response = await fetch("/api/" + path, options)
      const data = await response.json()
      if (!response.ok) throw new Error(data.detail)
      setWorkspace(await identify([path, identity], data))
      setSample(path === "sample")
      setRevision(n => n + 1)
      setTables(data)
      const mysql = response.headers.get("X-Schema-Source") === "mysql"
      setSource(mysql ? label + " (MySQL schema only)" : label)
      setConnecting(false)
    } catch (err) {
      const detail = err instanceof Error ? err.message : "Could not load schema."
      setError(label + " failed to load. " + detail + (source ? " Still viewing " + source + "." : ""))
    } finally {
      setBusy(false)
    }
  }

  function connect(event: SubmitEvent<HTMLFormElement>) {
    event.preventDefault()
    const fields = Object.fromEntries(new FormData(event.currentTarget))
    load(String(fields.database), "connect", {
      method: "POST", headers: {"Content-Type": "application/json"},
      body: JSON.stringify(fields),
    }, [fields.host, fields.port, fields.database, fields.namespace, fields.username])
  }

  useEffect(() => { load("shop.sql", "sample") }, [])

  return <>
    <header><b>Q</b> QueryWise <span>PostgreSQL</span></header>
    <main>
      <aside>
        <h2>Data source</h2>
        <button disabled={busy} onClick={() => document.getElementById("file")?.click()}>
          ↑ &nbsp; Upload SQL file
        </button>
        <input hidden id="file" type="file" accept=".sql" onChange={event => {
          const file = event.target.files?.[0]
          if (!file) return
          const body = new FormData()
          body.append("file", file)
          load(file.name, "upload", { method: "POST", body })
          event.target.value = ""
        }} />
        <button className="secondary" disabled={busy} onClick={() => setConnecting(!connecting)}>
          {connecting ? "Cancel" : "Connect PostgreSQL"}
        </button>
        {connecting ? <form onSubmit={connect}>
          <p>Use a read-only account. The connection closes after import.</p>
          {Object.entries({host:"localhost", port:"5432", database:"", namespace:"public",
                           username:"", password:""}).map(([name, value]) =>
            <label key={name}>{name === "namespace" ? "schema" : name}
              <input name={name} defaultValue={value} required
                type={name === "password" ? "password" : name === "port" ? "number" : "text"}/>
            </label>)}
          <button disabled={busy}>Read schema</button>
        </form> : <>
          <p>Upload PostgreSQL definitions or a MySQL dump (UTF-8, up to 5 MB). Only the schema is read. Previews use PostgreSQL.</p>
          <button className="link" disabled={busy} onClick={() => load("shop.sql", "sample")}>
            Load example shop
          </button>
        </>}
      </aside>
      <div className="workspace">
        <h1>Query workspace</h1>
        {error && <p role="alert">{error}</p>}
        <p aria-live="polite">{busy ? "Reading schema…" : source + "  /  " + tables.length + (tables.length === 1 ? " table" : " tables")}</p>
        {workspace && tables.length > 0 && <Assistant workspace={workspace} key={revision} tables={tables} />}
        {sample && <RankingDemo />}
        <h2 className="schema-heading">Schema explorer</h2>
        <Explorer tables={tables} />
      </div>
    </main>
  </>
}

createRoot(document.getElementById("root")!).render(<App />)


