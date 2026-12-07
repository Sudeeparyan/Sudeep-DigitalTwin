// 2D /portfolio parity route powered by the exact same biography.json and repos.json bundles (SDT-UI-002).
import { useMemo, useState } from "react";
import {
  defaultPortfolioModel,
  filterPortfolioRepos,
  type FlagshipProject,
  type OdysseyStage,
  type PortfolioModel,
  type PortfolioRepo,
} from "./model";
import "./portfolio2d.css";

export interface PortfolioPageProps {
  readonly model?: PortfolioModel;
}

export const PORTFOLIO_IN_PAGE_ANCHORS: ReadonlySet<string> = new Set([
  "portfolio-main",
  "odyssey",
  "flagships",
  "catalog",
  "skills",
  "links",
]);

export function handlePortfolioAnchorClick(
  event: { preventDefault(): void },
  targetId: string,
  doc: Pick<Document, "getElementById"> | undefined = typeof document !== "undefined" ? document : undefined,
): boolean {
  if (!PORTFOLIO_IN_PAGE_ANCHORS.has(targetId)) return false;
  event.preventDefault();
  const target = doc?.getElementById(targetId);
  if (target) {
    target.scrollIntoView?.({ behavior: "smooth" });
    if (targetId === "portfolio-main") {
      target.focus?.();
    }
  }
  return true;
}

const SECTION_LINKS = [
  { id: "odyssey", label: "Odyssey" },
  { id: "flagships", label: "Flagships" },
  { id: "catalog", label: "Repos" },
  { id: "skills", label: "Skills" },
  { id: "links", label: "Links" },
] as const;

export default function PortfolioPage({ model = defaultPortfolioModel }: PortfolioPageProps) {
  const [query, setQuery] = useState("");
  const [kind, setKind] = useState<"all" | "original" | "fork">("all");
  const [group, setGroup] = useState<string>("");
  const [language, setLanguage] = useState<string>("");
  const [flagshipOnly, setFlagshipOnly] = useState(false);

  const worldHref = import.meta.env.BASE_URL || "/";

  const filteredRepos = useMemo(
    () =>
      filterPortfolioRepos(model.repos, {
        query,
        kind,
        group: group || null,
        language: language || null,
        flagshipOnly,
      }),
    [model.repos, query, kind, group, language, flagshipOnly],
  );

  const hasActiveFilters = Boolean(query.trim() || kind !== "all" || group || language || flagshipOnly);

  const clearFilters = () => {
    setQuery("");
    setKind("all");
    setGroup("");
    setLanguage("");
    setFlagshipOnly(false);
  };

  return (
    <div className="p2d-shell">
      <a
        className="p2d-skip"
        href="#portfolio-main"
        onClick={(e) => handlePortfolioAnchorClick(e, "portfolio-main")}
      >
        Skip to main content
      </a>

      <header className="p2d-header">
        <div className="p2d-header-inner">
          <div className="p2d-brand">
            <span className="p2d-brand-title">{model.hero.name}</span>
            <span className="p2d-brand-sub">2D Parity Portfolio</span>
          </div>

          <nav className="p2d-nav" aria-label="Portfolio navigation">
            <div className="p2d-nav-routes">
              <a className="p2d-btn p2d-btn-primary" href={worldHref}>
                Enter 3D World
              </a>
              <a className="p2d-btn p2d-btn-secondary" href="#hub">
                Agent Hub
              </a>
            </div>
            <ul className="p2d-nav-anchors">
              {SECTION_LINKS.map((item) => (
                <li key={item.id}>
                  <a
                    href={`#${item.id}`}
                    onClick={(e) => handlePortfolioAnchorClick(e, item.id)}
                  >
                    {item.label}
                  </a>
                </li>
              ))}
            </ul>
          </nav>
        </div>
      </header>

      <main id="portfolio-main" tabIndex={-1} className="p2d-main">
        {/* Hero & Roles */}
        <section className="p2d-hero" aria-labelledby="hero-heading">
          <div className="p2d-hero-eyebrow">
            <span>{model.hero.headline}</span>
            {model.hero.location && <span aria-label="Location">{model.hero.location}</span>}
          </div>
          <h1 id="hero-heading">{model.hero.name}</h1>
          <p className="p2d-hero-summary">{model.hero.summary}</p>

          <ul className="p2d-roles" aria-label="Roles and affiliations">
            {model.hero.roles.map((role) => (
              <li key={role}>{role}</li>
            ))}
          </ul>

          <dl className="p2d-stats" aria-label="Public engineering metrics">
            <div>
              <dt>Public Repos</dt>
              <dd>{model.hero.stats.totalRepos}</dd>
            </div>
            <div>
              <dt>Originals</dt>
              <dd>{model.hero.stats.originalRepos}</dd>
            </div>
            <div>
              <dt>Curated Forks</dt>
              <dd>{model.hero.stats.forkedRepos}</dd>
            </div>
            <div>
              <dt>Flagships</dt>
              <dd>{model.hero.stats.flagshipCount}</dd>
            </div>
            <div>
              <dt>Core Skills</dt>
              <dd>{model.hero.stats.skillCount}</dd>
            </div>
            <div>
              <dt>Certifications</dt>
              <dd>{model.hero.stats.certificationCount}</dd>
            </div>
          </dl>

          <div className="p2d-hero-actions">
            <a className="p2d-btn p2d-btn-primary" href={worldHref}>
              Enter 3D World
            </a>
            <a
              className="p2d-btn p2d-btn-secondary"
              href="#flagships"
              onClick={(e) => handlePortfolioAnchorClick(e, "flagships")}
            >
              Explore {model.flagships.length} Flagships
            </a>
            <a
              className="p2d-btn p2d-btn-secondary"
              href="#catalog"
              onClick={(e) => handlePortfolioAnchorClick(e, "catalog")}
            >
              Search {model.catalog.total} Repos
            </a>
          </div>
        </section>

        {/* Career Odyssey Timeline */}
        <section id="odyssey" className="p2d-section" aria-labelledby="odyssey-heading">
          <div className="p2d-section-head">
            <h2 id="odyssey-heading">Career Odyssey</h2>
            <p>
              Chronological progression from Vijayawada foundations to Coimbatore engineering, Soliton AI R&amp;D, NCI
              Dublin MSc research, and Forward-Deployed AI Labs.
            </p>
          </div>
          <ol className="p2d-timeline">
            {model.odysseyStages.map((stage) => (
              <OdysseyCard key={stage.id} stage={stage} />
            ))}
          </ol>
        </section>

        {/* 12 Flagship Projects */}
        <section id="flagships" className="p2d-section" aria-labelledby="flagships-heading">
          <div className="p2d-section-head">
            <h2 id="flagships-heading">Flagship Projects ({model.flagships.length})</h2>
            <p>
              Curated original repositories with architecture highlights, primary stacks, and repository structure from
              the synced public index.
            </p>
          </div>
          <ul className="p2d-flagship-grid">
            {model.flagships.map((project) => (
              <FlagshipCard key={project.name} project={project} />
            ))}
          </ul>
        </section>

        {/* Filterable & Searchable 232-Repo Catalog */}
        <section id="catalog" className="p2d-section" aria-labelledby="catalog-heading">
          <div className="p2d-section-head">
            <h2 id="catalog-heading">Full Repository Catalog ({model.catalog.total})</h2>
            <p>
              All {model.catalog.original} public originals and {model.catalog.fork} curated reference forks synced into
              the Digital Twin, filterable by group, language, and type.
            </p>
          </div>

          <div className="p2d-controls" role="search" aria-label="Filter repositories">
            <div className="p2d-search-row">
              <label className="p2d-sr-only" htmlFor="p2d-repo-search">
                Search repositories
              </label>
              <input
                id="p2d-repo-search"
                type="search"
                value={query}
                onChange={(e) => setQuery(e.target.value)}
                placeholder="Search 232 repos by name, stack, topic, or group..."
                autoComplete="off"
              />
            </div>

            <div className="p2d-filter-row">
              <div className="p2d-kind-group" role="group" aria-label="Filter by repository kind">
                <button
                  type="button"
                  aria-pressed={kind === "all"}
                  onClick={() => setKind("all")}
                >
                  All ({model.catalog.total})
                </button>
                <button
                  type="button"
                  aria-pressed={kind === "original"}
                  onClick={() => setKind("original")}
                >
                  Originals ({model.catalog.original})
                </button>
                <button
                  type="button"
                  aria-pressed={kind === "fork"}
                  onClick={() => setKind("fork")}
                >
                  Forks ({model.catalog.fork})
                </button>
                <button
                  type="button"
                  aria-pressed={flagshipOnly}
                  onClick={() => setFlagshipOnly((v) => !v)}
                >
                  Flagships ({model.flagships.length})
                </button>
              </div>

              <div className="p2d-selects">
                <label className="p2d-select-field">
                  <span>Group</span>
                  <select value={group} onChange={(e) => setGroup(e.target.value)} aria-label="Filter by group">
                    <option value="">All groups ({model.catalog.groups.length})</option>
                    {model.catalog.groups.map((g) => (
                      <option key={g.id} value={g.id}>
                        {g.id} · {g.label} ({g.count})
                      </option>
                    ))}
                  </select>
                </label>

                <label className="p2d-select-field">
                  <span>Language</span>
                  <select
                    value={language}
                    onChange={(e) => setLanguage(e.target.value)}
                    aria-label="Filter by primary language"
                  >
                    <option value="">All languages ({model.catalog.languages.length})</option>
                    {model.catalog.languages.map((l) => (
                      <option key={l.language} value={l.language}>
                        {l.language} ({l.count})
                      </option>
                    ))}
                  </select>
                </label>
              </div>
            </div>

            <div className="p2d-status-bar">
              <p className="p2d-count" role="status" aria-live="polite">
                Showing {filteredRepos.length} of {model.catalog.total} public repositories
              </p>
              {hasActiveFilters && (
                <button type="button" className="p2d-clear-btn" onClick={clearFilters}>
                  Clear filters
                </button>
              )}
            </div>
          </div>

          {filteredRepos.length === 0 ? (
            <p className="p2d-empty">
              No repositories match the current search and filters. Try fewer keywords or clear the active filters.
            </p>
          ) : (
            <ul className="p2d-repo-grid">
              {filteredRepos.map((repo) => (
                <RepoCard key={repo.name} repo={repo} />
              ))}
            </ul>
          )}
        </section>

        {/* Core Skills Matrix & Certifications */}
        <section id="skills" className="p2d-section" aria-labelledby="skills-heading">
          <div className="p2d-section-head">
            <h2 id="skills-heading">Core Skills &amp; Certifications</h2>
            <p>
              Technical stack across AI engineering, agent protocols, full-stack web systems, cloud platforms, and
              DevOps, backed by verified credentials.
            </p>
          </div>

          <div className="p2d-skill-grid">
            {model.skillGroups.map((groupItem) => (
              <article key={groupItem.group} className="p2d-card p2d-skill-card">
                <h3>{groupItem.group}</h3>
                <ul className="p2d-chip-list">
                  {groupItem.items.map((skill) => (
                    <li key={skill}>{skill}</li>
                  ))}
                </ul>
              </article>
            ))}
          </div>

          <div className="p2d-subsection">
            <h3 className="p2d-subhead">Certifications ({model.certifications.length})</h3>
            <ul className="p2d-cert-grid">
              {model.certifications.map((cert) => (
                <li key={cert.id} className="p2d-card p2d-cert-card">
                  <div className="p2d-cert-body">
                    <strong>{cert.name}</strong>
                    <span className="p2d-muted">{cert.issuer}</span>
                  </div>
                  {cert.url && (
                    <a
                      className="p2d-inline-link"
                      href={cert.url}
                      target="_blank"
                      rel="noopener noreferrer"
                    >
                      Verify credential
                    </a>
                  )}
                </li>
              ))}
            </ul>
          </div>

          <div className="p2d-subsection">
            <h3 className="p2d-subhead">Portfolio Showcase Builds ({model.biographyProjects.length})</h3>
            <ul className="p2d-showcase-grid">
              {model.biographyProjects.map((proj) => (
                <li key={proj.id} className="p2d-card p2d-showcase-card">
                  <div className="p2d-card-top">
                    <strong>{proj.title}</strong>
                    {proj.url && (
                      <a
                        className="p2d-inline-link"
                        href={proj.url}
                        target="_blank"
                        rel="noopener noreferrer"
                      >
                        Live / Link
                      </a>
                    )}
                  </div>
                  <p className="p2d-body-text">{proj.summary}</p>
                  {proj.tech.length > 0 && (
                    <ul className="p2d-chip-list p2d-chip-compact">
                      {proj.tech.map((t) => (
                        <li key={t}>{t}</li>
                      ))}
                    </ul>
                  )}
                </li>
              ))}
            </ul>
          </div>
        </section>

        {/* External Links */}
        <section id="links" className="p2d-section" aria-labelledby="links-heading">
          <div className="p2d-section-head">
            <h2 id="links-heading">External Links &amp; World Routes</h2>
            <p>Verified public profiles and direct portals into the interactive 3D world and Agent Hub.</p>
          </div>
          <ul className="p2d-links-grid">
            {model.externalLinks.map((link) => (
              <li key={link.url}>
                <a
                  className="p2d-link-card"
                  href={link.url}
                  target="_blank"
                  rel="noopener noreferrer"
                >
                  <strong>{link.label}</strong>
                  <span>{link.url}</span>
                </a>
              </li>
            ))}
            <li>
              <a className="p2d-link-card" href={worldHref}>
                <strong>Enter 3D World</strong>
                <span>Explore the WebGL Sky-Archipelago and Career Odyssey in 3D</span>
              </a>
            </li>
            <li>
              <a className="p2d-link-card" href="#hub">
                <strong>Agent Hub</strong>
                <span>Inspect the Digital Twin robot roster and stored skill library</span>
              </a>
            </li>
          </ul>
        </section>
      </main>

      <footer className="p2d-footer">
        <div className="p2d-footer-inner">
          <p>
            <strong>{model.hero.name}</strong> · Public 2D Parity Route powered by{" "}
            <code>biography.json</code> and <code>repos.json</code> ({model.catalog.total} public repositories).
          </p>
          <p className="p2d-muted">
            Public data only: zero personal contact details, peer identifiers, or private workspace records are
            included on this route.
          </p>
        </div>
      </footer>
    </div>
  );
}

function OdysseyCard({ stage }: { readonly stage: OdysseyStage }) {
  return (
    <li className="p2d-timeline-item" data-stage={stage.id}>
      <div className="p2d-stage-badge" aria-hidden="true">
        {stage.order}
      </div>
      <article className="p2d-card p2d-stage-card">
        <div className="p2d-stage-meta">
          <span className="p2d-period">{stage.period}</span>
          <span className="p2d-muted">{stage.location}</span>
          {stage.relatedRepoCount > 0 && (
            <span className="p2d-pill">{stage.relatedRepoCount} repos</span>
          )}
        </div>
        <h3>{stage.label}</h3>
        <p className="p2d-stage-sub">{stage.subtitle}</p>

        {stage.highlights.length > 0 && (
          <ul className="p2d-highlights">
            {stage.highlights.map((h) => (
              <li key={h}>{h}</li>
            ))}
          </ul>
        )}

        {stage.entries.length > 1 && (
          <ul className="p2d-subentries" aria-label={`${stage.label} milestones`}>
            {stage.entries.map((entry) => (
              <li key={entry.id}>
                <strong>{entry.organisation}</strong> — {entry.title} ({entry.start}
                {entry.end ? `–${entry.end}` : "–Present"})
              </li>
            ))}
          </ul>
        )}
      </article>
    </li>
  );
}

function FlagshipCard({ project }: { readonly project: FlagshipProject }) {
  return (
    <li className="p2d-card p2d-flagship-card" data-flagship={project.name}>
      <div className="p2d-card-top">
        <div className="p2d-flagship-badges">
          <span className="p2d-pill p2d-pill-accent">Group {project.group}</span>
          {project.language && <span className="p2d-pill">{project.language}</span>}
        </div>
        <span className="p2d-muted p2d-place">{project.worldPlace}</span>
      </div>

      <h3>
        {project.url ? (
          <a href={project.url} target="_blank" rel="noopener noreferrer">
            {project.displayName}
          </a>
        ) : (
          project.displayName
        )}
      </h3>

      <p className="p2d-arch-highlight">
        <strong>Architecture:</strong> {project.architectureHighlight}
      </p>

      <p className="p2d-body-text">{project.summary}</p>

      {project.languages.length > 0 && (
        <ul className="p2d-chip-list p2d-chip-compact" aria-label="Language composition">
          {project.languages.slice(0, 4).map((l) => (
            <li key={l.name}>
              {l.name} {l.percent}%
            </li>
          ))}
        </ul>
      )}

      {project.keyFiles.length > 0 && (
        <p className="p2d-muted p2d-files">
          Key files: {project.keyFiles.slice(0, 5).join(", ")}
        </p>
      )}
    </li>
  );
}

function RepoCard({ repo }: { readonly repo: PortfolioRepo }) {
  const summary = repo.description ?? repo.readmeExcerpt;
  return (
    <li className="p2d-card p2d-repo-card" data-repo={repo.name}>
      <div className="p2d-card-top">
        <h3>
          {repo.url ? (
            <a href={repo.url} target="_blank" rel="noopener noreferrer">
              {repo.displayName}
            </a>
          ) : (
            <span>{repo.displayName}</span>
          )}
        </h3>
        <div className="p2d-repo-tags">
          {repo.flagship && <span className="p2d-pill p2d-pill-accent">Flagship</span>}
          <span className="p2d-pill">{repo.kind}</span>
          {repo.isPeerCollab && <span className="p2d-pill">Anonymised</span>}
        </div>
      </div>

      {summary && <p className="p2d-body-text p2d-repo-desc">{summary}</p>}

      <p className="p2d-repo-meta">
        <span>{repo.languageBucket}</span>
        <span>
          Group {repo.group} · {repo.groupLabel}
        </span>
        {repo.upstream && <span>Upstream: {repo.upstream}</span>}
        {repo.stars > 0 && <span>★ {repo.stars}</span>}
      </p>
    </li>
  );
}
