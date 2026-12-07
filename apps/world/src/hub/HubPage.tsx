// The 2D Agent Hub (/hub or #hub): robots, search, pack filters and every stored skill (docs/plans/15 §8).
import { useMemo, useState } from "react";
import { catalog, filterSkills, packsOf, sourceUrl, useCommand, type Skill } from "./data";
import "./hub.css";

export default function HubPage() {
  const [query, setQuery] = useState("");
  const [robot, setRobot] = useState<string | null>(null);
  const [pack, setPack] = useState<string | null>(null);
  const packs = useMemo(() => packsOf(catalog.skills), []);
  const results = useMemo(() => filterSkills(catalog.skills, catalog.agents, { query, robot, pack }), [query, robot, pack]);
  const robotNames = useMemo(() => new Map(catalog.agents.map((a) => [a.id, a.robot])), []);
  const selected = catalog.agents.find((a) => a.id === robot) ?? null;

  return (
    <main className="hubpage">
      <header>
        <nav
          aria-label="Hub navigation"
          style={{ display: "flex", flexWrap: "wrap", gap: "12px", alignItems: "center" }}
        >
          <a
            className="back"
            href={import.meta.env.BASE_URL}
            style={{ display: "inline-flex", alignItems: "center", minHeight: "44px" }}
          >
            ← Back to the world
          </a>
          <a
            className="back"
            href={`${import.meta.env.BASE_URL}#portfolio`}
            style={{ display: "inline-flex", alignItems: "center", minHeight: "44px" }}
          >
            2D Portfolio
          </a>
        </nav>
        <h1>Agent Hub</h1>
        <p>{catalog.skills.length} skills · {catalog.agents.length} robots, all stored in this project and checked on every change.</p>
      </header>

      <section aria-labelledby="robots-h">
        <h2 id="robots-h">Robots</h2>
        <ul className="robots">
          {catalog.agents.map((a) => (
            <li key={a.id}>
              <button type="button" aria-pressed={robot === a.id} onClick={() => setRobot(robot === a.id ? null : a.id)}>
                <strong>{a.robot}</strong>
                <span className={`status ${a.status}`}>{a.status}</span>
                <small>{a.skills.length} skill{a.skills.length === 1 ? "" : "s"}</small>
              </button>
            </li>
          ))}
        </ul>
        {selected && <p className="robot-role"><strong>{selected.robot}:</strong> {selected.role}</p>}
      </section>

      <section aria-labelledby="skills-h">
        <h2 id="skills-h">Skills</h2>
        <input
          type="search" value={query} onChange={(e) => setQuery(e.target.value)}
          placeholder="Search skills, areas or robots…" aria-label="Search skills"
        />
        <div className="packs" role="group" aria-label="Filter by pack">
          {packs.map((p) => (
            <button key={p.pack} type="button" aria-pressed={pack === p.pack} onClick={() => setPack(pack === p.pack ? null : p.pack)}>
              {p.pack} <span>{p.count}</span>
            </button>
          ))}
        </div>
        <p className="count" role="status">{results.length} of {catalog.skills.length} skills</p>
        <ul className="skills">
          {results.map((s) => <SkillCard key={s.name} skill={s} robotNames={robotNames} />)}
        </ul>
        {results.length === 0 && <p>No skill matches. Try fewer words or clear the filters.</p>}
      </section>
    </main>
  );
}

function SkillCard({ skill, robotNames }: { skill: Skill; robotNames: Map<string, string> }) {
  const [copied, setCopied] = useState(false);
  const notes = [
    skill.internal ? "repo only" : null,
    skill.portable ? null : "needs sibling files",
    skill.scripts ? `${skill.scripts} script${skill.scripts === 1 ? "" : "s"}` : null,
  ].filter(Boolean);
  const copy = () => {
    navigator.clipboard?.writeText(useCommand(skill)).then(() => {
      setCopied(true);
      window.setTimeout(() => setCopied(false), 1500);
    }, () => undefined);
  };
  return (
    <li data-skill={skill.name}>
      <div className="row">
        <h3><a href={sourceUrl(skill)} target="_blank" rel="noreferrer">{skill.name}</a></h3>
        <button type="button" onClick={copy} aria-label={`Copy the command that hands ${skill.name} to an agent`}>
          {copied ? "Copied" : "Copy use command"}
        </button>
      </div>
      <p>{skill.description}</p>
      <p className="meta">
        <span>{skill.pack}</span>
        <span>{skill.upstream ? `${skill.upstream}${skill.licence ? ` · ${skill.licence}` : ""}` : "written for this repo"}</span>
        {skill.robots.length > 0 && <span className="carriers">Robots: {skill.robots.map((id) => robotNames.get(id) ?? id).join(", ")}</span>}
        {notes.map((n) => <span key={n} className="note">{n}</span>)}
      </p>
    </li>
  );
}
