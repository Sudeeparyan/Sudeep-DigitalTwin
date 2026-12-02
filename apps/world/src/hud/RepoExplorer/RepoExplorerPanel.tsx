/**
 * Repo Explorer HUD Panel (SDT-UI-003; docs/plans/01-3D-WORLD-ZONES-AND-230-REPOS.md, AGENTS.md R13/R16).
 *
 * Accessible modal drawer (`variant="drawer"`) and embedded view (`variant="embedded"`):
 *   - Sub-16 ms pre-indexed fuzzy/token search across 232+ public repositories
 *   - Cluster filter chips (`All`, `Flagships`, plus all distinct clusters)
 *   - Primary language filter, repository kind filter, and 4 sort modes
 *   - Inspector panel with GitHub URL, live demo link, Tree-sitter graph summary,
 *     3D island coordinates, `Teleport to Island`, and `Open Lite Lab Diorama` actions
 *   - Keyboard navigation: `Escape` closes, `/` focuses search, Arrow keys step through results
 */

import {
  useCallback,
  useEffect,
  useId,
  useMemo,
  useReducer,
  useRef,
  type KeyboardEvent,
} from "react";
import type { WorldRepo } from "../../domain/repos";
import {
  createInitialRepoExplorerState,
  createRepoSearchIndex,
  defaultPublicRepos,
  defaultRepoGraphIndex,
  formatShortDate,
  languageSlug,
  REPO_SORT_OPTIONS,
  repoExplorerReducer,
  resolveNextRepoIndex,
  searchRepoIndex,
  type RepoGraphIndexMap,
  type RepoInspectorDetail,
  type RepoKindFilter,
  type RepoSortKey,
} from "./model";
import "./repo-explorer.css";

export interface RepoExplorerPanelProps {
  open?: boolean;
  defaultOpen?: boolean;
  onOpenChange?: (open: boolean) => void;
  variant?: "drawer" | "embedded";
  showLauncher?: boolean;
  repos?: readonly WorldRepo[];
  graphIndex?: RepoGraphIndexMap;
  initialQuery?: string;
  initialCluster?: string;
  initialLanguage?: string;
  initialKind?: RepoKindFilter;
  initialSort?: RepoSortKey;
  initialSelectedRepo?: string | null;
  onTeleportToRepo?: (repo: RepoInspectorDetail) => void;
  onInspectDiorama?: (repo: RepoInspectorDetail) => void;
}

export function RepoExplorerPanel({
  open: controlledOpen,
  defaultOpen = false,
  onOpenChange,
  variant = "drawer",
  showLauncher = true,
  repos = defaultPublicRepos,
  graphIndex = defaultRepoGraphIndex,
  initialQuery = "",
  initialCluster = "all",
  initialLanguage = "all",
  initialKind = "all",
  initialSort = "flagships-first",
  initialSelectedRepo = null,
  onTeleportToRepo,
  onInspectDiorama,
}: RepoExplorerPanelProps) {
  const uid = useId();
  const launcherRef = useRef<HTMLButtonElement | null>(null);
  const searchInputRef = useRef<HTMLInputElement | null>(null);
  const optionRefs = useRef<Record<string, HTMLDivElement | null>>({});

  const index = useMemo(
    () => createRepoSearchIndex(repos, graphIndex),
    [repos, graphIndex],
  );

  const [state, dispatch] = useReducer(repoExplorerReducer, undefined, () =>
    createInitialRepoExplorerState({
      open: variant === "embedded" ? true : (controlledOpen ?? defaultOpen),
      query: initialQuery,
      cluster: initialCluster,
      language: initialLanguage,
      kind: initialKind,
      sortBy: initialSort,
      selectedRepoId: initialSelectedRepo,
    }),
  );

  const isOpen = variant === "embedded" ? true : (controlledOpen ?? state.open);

  const setOpen = useCallback(
    (next: boolean) => {
      if (controlledOpen === undefined) {
        dispatch({ type: next ? "OPEN" : "CLOSE" });
      }
      onOpenChange?.(next);
    },
    [controlledOpen, onOpenChange],
  );

  const searchResult = useMemo(
    () =>
      searchRepoIndex(index, {
        text: state.query,
        cluster: state.cluster,
        language: state.language,
        kind: state.kind,
        sortBy: state.sortBy,
      }),
    [index, state.query, state.cluster, state.language, state.kind, state.sortBy],
  );

  const selectedIndex = useMemo(() => {
    if (searchResult.items.length === 0) return -1;
    if (state.selectedRepoId) {
      const idx = searchResult.items.findIndex((item) => item.id === state.selectedRepoId);
      if (idx >= 0) return idx;
    }
    return 0;
  }, [searchResult.items, state.selectedRepoId]);

  const selectedRepo: RepoInspectorDetail | null =
    selectedIndex >= 0 ? searchResult.items[selectedIndex] : null;

  const hasActiveFilters =
    state.query.trim().length > 0 ||
    state.cluster !== "all" ||
    state.language !== "all" ||
    state.kind !== "all" ||
    state.sortBy !== "flagships-first";

  const stepSelection = useCallback(
    (key: "ArrowDown" | "ArrowUp" | "Home" | "End") => {
      const nextIdx = resolveNextRepoIndex(selectedIndex, searchResult.items.length, key);
      if (nextIdx < 0) return;
      const nextRepo = searchResult.items[nextIdx];
      if (!nextRepo) return;
      dispatch({ type: "SELECT_REPO", repoId: nextRepo.id });
      const node = optionRefs.current[nextRepo.id];
      if (node && typeof node.scrollIntoView === "function") {
        node.scrollIntoView({ block: "nearest" });
      }
    },
    [selectedIndex, searchResult.items],
  );

  useEffect(() => {
    if (!isOpen) return;
    const onWindowKeyDown = (e: globalThis.KeyboardEvent) => {
      if (e.key === "Escape" && variant === "drawer") {
        e.preventDefault();
        setOpen(false);
        launcherRef.current?.focus();
        return;
      }
      if (e.key === "/" && !e.ctrlKey && !e.metaKey && !e.altKey) {
        const active = document.activeElement;
        const tag = active ? active.tagName.toUpperCase() : "";
        if (tag !== "INPUT" && tag !== "TEXTAREA" && tag !== "SELECT") {
          e.preventDefault();
          searchInputRef.current?.focus();
          searchInputRef.current?.select();
        }
      }
    };
    window.addEventListener("keydown", onWindowKeyDown);
    return () => window.removeEventListener("keydown", onWindowKeyDown);
  }, [isOpen, variant, setOpen]);

  const handlePanelKeyDown = (e: KeyboardEvent<HTMLElement>) => {
    if (e.key === "Escape" && variant === "drawer") {
      e.preventDefault();
      setOpen(false);
      launcherRef.current?.focus();
      return;
    }
    // Keep keyboard shortcuts inside the HUD instead of leaking to 3D WASD controls.
    e.stopPropagation();
  };

  const handleSearchKeyDown = (e: KeyboardEvent<HTMLInputElement>) => {
    if (e.key === "ArrowDown" || e.key === "ArrowUp") {
      e.preventDefault();
      stepSelection(e.key);
    }
  };

  const handleListKeyDown = (e: KeyboardEvent<HTMLDivElement>) => {
    if (
      e.key === "ArrowDown" ||
      e.key === "ArrowUp" ||
      e.key === "Home" ||
      e.key === "End"
    ) {
      e.preventDefault();
      stepSelection(e.key);
    }
  };

  const titleId = `${uid}-repo-explorer-title`;
  const searchInputId = `${uid}-repo-search`;
  const languageSelectId = `${uid}-repo-language`;
  const sortSelectId = `${uid}-repo-sort`;
  const activeOptionId = selectedRepo ? `${uid}-opt-${selectedRepo.id}` : undefined;

  const panelBody = (
    <section
      className={`re-panel ${variant === "embedded" ? "re-embedded" : ""}`}
      role={variant === "drawer" ? "dialog" : "region"}
      aria-modal={variant === "drawer" ? true : undefined}
      aria-labelledby={titleId}
      onKeyDown={handlePanelKeyDown}
      data-testid="repo-explorer-panel"
    >
      <header className="re-header">
        <div className="re-header-row">
          <div className="re-title-group">
            <h2 id={titleId} className="re-title">
              Floating GitHub Archipelago Explorer
            </h2>
            <p className="re-subtitle">
              Public repository search, cluster filters, Tree-sitter graph summaries, and 3D island teleport.
            </p>
          </div>
          <div className="re-header-actions">
            {variant === "drawer" && (
              <button
                type="button"
                className="re-close"
                onClick={() => {
                  setOpen(false);
                  launcherRef.current?.focus();
                }}
                aria-label="Close Repo Explorer"
              >
                ✕
              </button>
            )}
          </div>
        </div>

        <div className="re-badges" aria-label="Catalog summary">
          <span className="re-badge tone-public" data-testid="repo-public-badge">
            Public Catalog Only
          </span>
          <span className="re-badge">{index.totalCount} Public Repos</span>
          <span className="re-badge tone-flagship">{index.flagshipCount} Flagships</span>
          <span className="re-badge tone-graph">{index.graphBackedCount} Code Graphs</span>
        </div>
      </header>

      <div className="re-controls">
        <div className="re-search-row">
          <div className="re-search-field">
            <label htmlFor={searchInputId} className="re-sr-only">
              Search public repositories
            </label>
            <input
              ref={searchInputRef}
              id={searchInputId}
              type="search"
              className="re-search-input"
              value={state.query}
              onChange={(e) => dispatch({ type: "SET_QUERY", query: e.target.value })}
              onKeyDown={handleSearchKeyDown}
              placeholder="Search repos by name, description, cluster, language, or topic (/)"
              autoComplete="off"
              spellCheck={false}
              data-testid="repo-search-input"
            />
          </div>

          <div className="re-select-group">
            <label htmlFor={languageSelectId} className="re-sr-only">
              Filter by primary language
            </label>
            <select
              id={languageSelectId}
              className="re-select"
              value={state.language}
              onChange={(e) => dispatch({ type: "SET_LANGUAGE", language: e.target.value })}
              data-testid="repo-language-select"
            >
              <option value="all">All Languages ({index.languages.length})</option>
              {index.languages.map((lang) => (
                <option key={lang.name} value={lang.name}>
                  {lang.name} ({lang.count})
                </option>
              ))}
            </select>

            <label htmlFor={sortSelectId} className="re-sr-only">
              Sort repositories
            </label>
            <select
              id={sortSelectId}
              className="re-select"
              value={state.sortBy}
              onChange={(e) => dispatch({ type: "SET_SORT", sortBy: e.target.value as RepoSortKey })}
              data-testid="repo-sort-select"
            >
              {REPO_SORT_OPTIONS.map((opt) => (
                <option key={opt.value} value={opt.value}>
                  Sort: {opt.label}
                </option>
              ))}
            </select>

            {hasActiveFilters && (
              <button
                type="button"
                className="re-clear-btn"
                onClick={() => dispatch({ type: "RESET_FILTERS" })}
                data-testid="repo-reset-filters"
              >
                Reset
              </button>
            )}
          </div>
        </div>

        <div
          className="re-chips-wrap"
          role="group"
          aria-label="Filter repositories by cluster"
          data-testid="repo-cluster-chips"
        >
          {index.clusterChips.map((chip) => {
            const pressed = state.cluster === chip.id;
            return (
              <button
                key={chip.id}
                type="button"
                className="re-chip"
                aria-pressed={pressed}
                data-cluster-chip={chip.id}
                onClick={() => dispatch({ type: "SET_CLUSTER", cluster: chip.id })}
              >
                <span>{chip.label}</span>
                <span className="re-chip-count">{chip.count}</span>
              </button>
            );
          })}
        </div>

        <div className="re-status-bar">
          <p
            className="re-status-text"
            role="status"
            aria-live="polite"
            data-testid="repo-explorer-status"
          >
            Showing <strong className="re-mono">{searchResult.totalMatched}</strong> of{" "}
            <strong className="re-mono">{searchResult.totalIndexed}</strong> public repositories ·{" "}
            <span className="re-mono">{searchResult.elapsedMs.toFixed(2)} ms</span>
          </p>
          <p className="re-shortcut-hint">
            Keys: <span className="re-mono">/</span> search · <span className="re-mono">Up/Down</span> select ·{" "}
            <span className="re-mono">Esc</span> close
          </p>
        </div>
      </div>

      <div className="re-workspace">
        <div className="re-list-col">
          {searchResult.items.length === 0 ? (
            <div className="re-list">
              <p className="re-empty" data-testid="repo-empty-state">
                No public repositories match the current search and filters. Clear filters to view all{" "}
                {index.totalCount} archipelago islands.
              </p>
            </div>
          ) : (
            <div
              className="re-list"
              role="listbox"
              aria-label="Public repositories"
              aria-activedescendant={activeOptionId}
              tabIndex={0}
              onKeyDown={handleListKeyDown}
              data-testid="repo-listbox"
            >
              {searchResult.items.map((repo) => {
                const isSelected = selectedRepo?.id === repo.id;
                const optionId = `${uid}-opt-${repo.id}`;
                return (
                  <div
                    key={repo.id}
                    ref={(el) => {
                      optionRefs.current[repo.id] = el;
                    }}
                    id={optionId}
                    role="option"
                    aria-selected={isSelected}
                    className="re-option"
                    data-repo-option={repo.id}
                    onClick={() => dispatch({ type: "SELECT_REPO", repoId: repo.id })}
                  >
                    <div className="re-option-head">
                      <span className="re-option-name">{repo.displayLabel}</span>
                      {repo.flagship && <span className="re-badge tone-flagship">Flagship</span>}
                    </div>
                    <p className="re-option-desc">{repo.description}</p>
                    <div className="re-option-meta">
                      {repo.language && (
                        <span className="re-lang-chip">
                          <span
                            className="re-lang-dot"
                            data-lang={languageSlug(repo.language)}
                            aria-hidden="true"
                          />
                          <span>{repo.language}</span>
                        </span>
                      )}
                      <span>{repo.cluster.label}</span>
                      <span className="re-mono">Ring {repo.cluster.ring}</span>
                      {repo.stars > 0 && <span className="re-mono">{repo.stars} stars</span>}
                      {repo.graphSummary && (
                        <span className="re-mono">{repo.graphSummary.nodes} nodes</span>
                      )}
                    </div>
                  </div>
                );
              })}
            </div>
          )}
        </div>

        <aside
          className="re-inspector"
          aria-label="Repository inspector"
          data-testid="repo-inspector"
        >
          {!selectedRepo ? (
            <p className="re-empty">
              Select a repository island from the list to inspect its architecture metadata, code graph
              summary, and 3D teleport coordinates.
            </p>
          ) : (
            <>
              <div className="re-inspector-head">
                <h3 className="re-inspector-title" data-testid="repo-inspector-title">
                  {selectedRepo.displayLabel}
                </h3>
                <div className="re-badges">
                  {selectedRepo.flagship && (
                    <span className="re-badge tone-flagship">Flagship Island</span>
                  )}
                  <span className="re-badge tone-ring">
                    Ring {selectedRepo.cluster.ring} · {selectedRepo.cluster.label}
                  </span>
                  <span className="re-badge">{selectedRepo.labLabel}</span>
                  <span className="re-badge">
                    {selectedRepo.kind === "original" ? "Original" : "Curated Fork"}
                  </span>
                  {selectedRepo.archived && <span className="re-badge">Archived</span>}
                </div>
                <p className="re-inspector-desc">{selectedRepo.description}</p>
                {selectedRepo.readmeExcerpt && (
                  <p className="re-inspector-excerpt">{selectedRepo.readmeExcerpt}</p>
                )}
              </div>

              <section className="re-card" aria-label="3D Island Coordinates and World Actions">
                <h4 className="re-card-title">3D Island Coordinates &amp; World Actions</h4>
                <div className="re-coord-strip" data-testid="repo-island-coords">
                  <span>X {selectedRepo.islandCoordinates.x}m</span>
                  <span>Y {selectedRepo.islandCoordinates.y}m</span>
                  <span>Z {selectedRepo.islandCoordinates.z}m</span>
                  <span>R {selectedRepo.islandCoordinates.radius}m</span>
                  <span>
                    Landing ({selectedRepo.teleportTarget.x}, {selectedRepo.teleportTarget.y},{" "}
                    {selectedRepo.teleportTarget.z})
                  </span>
                </div>
                <div className="re-actions">
                  <button
                    type="button"
                    className="re-btn primary"
                    onClick={() => onTeleportToRepo?.(selectedRepo)}
                    data-testid="repo-teleport-btn"
                  >
                    Teleport to Island
                  </button>
                  <button
                    type="button"
                    className="re-btn"
                    disabled={!selectedRepo.canOpenDiorama}
                    onClick={() => onInspectDiorama?.(selectedRepo)}
                    data-testid="repo-diorama-btn"
                  >
                    Open Lite Lab Diorama
                  </button>
                </div>
              </section>

              <section className="re-card" aria-label="Repository metrics">
                <h4 className="re-card-title">Repository Telemetry</h4>
                <div className="re-stat-grid">
                  <div className="re-stat-cell">
                    <span className="re-stat-label">Primary Language</span>
                    <span className="re-stat-value">{selectedRepo.language ?? "Mixed"}</span>
                  </div>
                  <div className="re-stat-cell">
                    <span className="re-stat-label">Stars / Forks</span>
                    <span className="re-stat-value">
                      {selectedRepo.stars} / {selectedRepo.forks}
                    </span>
                  </div>
                  <div className="re-stat-cell">
                    <span className="re-stat-label">Updated</span>
                    <span className="re-stat-value">{formatShortDate(selectedRepo.pushedAt)}</span>
                  </div>
                  <div className="re-stat-cell">
                    <span className="re-stat-label">Created</span>
                    <span className="re-stat-value">{formatShortDate(selectedRepo.createdAt)}</span>
                  </div>
                </div>
              </section>

              <section className="re-card" aria-label="Codebase graph summary">
                <h4 className="re-card-title">Codebase Graph Summary</h4>
                {selectedRepo.graphSummary ? (
                  <>
                    <div className="re-stat-grid" data-testid="repo-graph-summary">
                      <div className="re-stat-cell">
                        <span className="re-stat-label">Nodes</span>
                        <span className="re-stat-value">{selectedRepo.graphSummary.nodes}</span>
                      </div>
                      <div className="re-stat-cell">
                        <span className="re-stat-label">Edges / Arcs</span>
                        <span className="re-stat-value">{selectedRepo.graphSummary.edges}</span>
                      </div>
                      <div className="re-stat-cell">
                        <span className="re-stat-label">Districts</span>
                        <span className="re-stat-value">{selectedRepo.graphSummary.districts}</span>
                      </div>
                      <div className="re-stat-cell">
                        <span className="re-stat-label">Graph Source</span>
                        <span className="re-stat-value">
                          {selectedRepo.graphSummary.primaryLanguage}
                        </span>
                      </div>
                    </div>
                    <p className="re-graph-summary">{selectedRepo.graphSummary.summary}</p>
                    {selectedRepo.graphSummary.layers.length > 0 && (
                      <div className="re-tag-list" aria-label="Architecture layers">
                        {selectedRepo.graphSummary.layers.map((layer) => (
                          <span key={layer} className="re-tag re-mono">
                            {layer}
                          </span>
                        ))}
                      </div>
                    )}
                  </>
                ) : (
                  <p className="re-graph-summary" data-testid="repo-graph-fallback">
                    Lightweight tree metadata indexed ({selectedRepo.tree.dirs.length} folder(s),{" "}
                    {selectedRepo.tree.keyFiles.length} key file(s)).
                  </p>
                )}
              </section>

              {(selectedRepo.languages.length > 0 || selectedRepo.topics.length > 0) && (
                <section className="re-card" aria-label="Stack and topics">
                  <h4 className="re-card-title">Stack &amp; Topics</h4>
                  {selectedRepo.languages.length > 0 && (
                    <div className="re-tag-list" aria-label="Language breakdown">
                      {selectedRepo.languages.map((lang) => (
                        <span key={lang.name} className="re-tag">
                          <span
                            className="re-lang-dot"
                            data-lang={languageSlug(lang.name)}
                            aria-hidden="true"
                          />
                          <span>
                            {lang.name} {lang.pct}%
                          </span>
                        </span>
                      ))}
                    </div>
                  )}
                  {selectedRepo.topics.length > 0 && (
                    <div className="re-tag-list" aria-label="Repository topics">
                      {selectedRepo.topics.map((topic) => (
                        <span key={topic} className="re-tag re-mono">
                          #{topic}
                        </span>
                      ))}
                    </div>
                  )}
                </section>
              )}

              {(selectedRepo.githubUrl || selectedRepo.liveDemoUrl) && (
                <section className="re-card" aria-label="Public links">
                  <h4 className="re-card-title">Public Links</h4>
                  <div className="re-actions">
                    {selectedRepo.githubUrl && (
                      <a
                        className="re-link-btn"
                        href={selectedRepo.githubUrl}
                        target="_blank"
                        rel="noopener noreferrer"
                        data-testid="repo-github-link"
                      >
                        View on GitHub
                      </a>
                    )}
                    {selectedRepo.liveDemoUrl && (
                      <a
                        className="re-link-btn"
                        href={selectedRepo.liveDemoUrl}
                        target="_blank"
                        rel="noopener noreferrer"
                        data-testid="repo-demo-link"
                      >
                        Open Live Demo
                      </a>
                    )}
                  </div>
                </section>
              )}
            </>
          )}
        </aside>
      </div>
    </section>
  );

  if (variant === "embedded") {
    return <div className="re-root">{panelBody}</div>;
  }

  return (
    <div className="re-root">
      {showLauncher && !isOpen && (
        <button
          ref={launcherRef}
          type="button"
          className="re-launcher"
          onClick={() => setOpen(true)}
          aria-haspopup="dialog"
          aria-expanded={false}
          data-testid="repo-explorer-launcher"
        >
          <span className="re-launcher-dot" aria-hidden="true" />
          <span>Repo Explorer</span>
          <span className="re-launcher-badge">{index.totalCount}</span>
        </button>
      )}

      {isOpen && (
        <div
          className="re-backdrop"
          onClick={(e) => {
            if (e.target === e.currentTarget) {
              setOpen(false);
              launcherRef.current?.focus();
            }
          }}
        >
          {panelBody}
        </div>
      )}
    </div>
  );
}
