// Shown when the browser cannot draw WebGL 2: the same public repo data as a plain list.
// The full accessible /portfolio route is SDT-UI-002.
import { labelFor, type WorldRepo } from "../domain/repos";

export function Fallback2D({ repos }: { repos: readonly WorldRepo[] }) {
  const sorted = [...repos].sort((a, b) => Number(b.flagship) - Number(a.flagship) || b.stars - a.stars || a.name.localeCompare(b.name));
  return (
    <main className="fallback">
      <h1>Sudeep&rsquo;s Digital World</h1>
      <p>
        This device cannot draw the 3D world (it needs WebGL 2). Open the{" "}
        <a href={`${import.meta.env.BASE_URL}#portfolio`}>full 2D Portfolio</a> or{" "}
        <a href={`${import.meta.env.BASE_URL}#hub`}>Agent Hub</a>, or browse all {repos.length} public repositories below.
      </p>
      <ul>
        {sorted.map((r) => (
          <li key={r.name}>
            {r.url ? <a href={r.url}>{labelFor(r)}</a> : <span>{labelFor(r)}</span>}
            <small>{[r.language, r.kind, r.flagship ? "flagship" : null].filter(Boolean).join(" · ")}</small>
          </li>
        ))}
      </ul>
    </main>
  );
}
