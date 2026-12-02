import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";
import { createElement, isValidElement, type ReactElement, type ReactNode } from "react";
import { renderToStaticMarkup } from "react-dom/server";
import { describe, expect, it, vi } from "vitest";
import { CORE, SPAWN } from "../src/domain/layout";
import { Minimap, MinimapView } from "../src/hud/Minimap";
import { WorldMapModal, WorldMapModalView } from "../src/hud/WorldMapModal";
import {
  CANONICAL_ZONE_WAYPOINTS,
  MINIMAP_VIEWPORT,
  WORLD_MAP_BOUNDS,
  WORLD_MAP_VIEWPORT,
  activateMapWaypoint,
  applyWaypointTeleport,
  auditWorldMapWaypoints,
  buildZoneWaypoints,
  computeCardinalHeading,
  computeHeadingArrowDegrees,
  computeNearestZone,
  containsMapPrivateLeak,
  createWorldMapKeydownHandler,
  isEditableKeyboardTarget,
  projectWorldToMap,
  redactMapSensitiveText,
  resolveWorldMapShortcut,
  type ZoneWaypoint,
} from "../src/hud/map/model";
import { analyzeFiles } from "../src/hud/theme/antiSlop";
import { LITE_LAB_STAGING_PAD } from "../src/world/zones/archipelago/model";
import { CHRONO_ANCHOR } from "../src/world/zones/chrono/model";
import { FUTURE_HORIZON_ANCHOR, SKILL_FORGE_ANCHOR } from "../src/world/zones/forge/model";
import { ODYSSEY_ANCHOR } from "../src/world/zones/odyssey/model";
import { OFFICE_ANCHOR } from "../src/world/zones/office/model";
import { VAULT_ANCHOR } from "../src/world/zones/vault/model";

const TEST_DIR = path.dirname(fileURLToPath(import.meta.url));
const HUD_DIR = path.resolve(TEST_DIR, "../src/hud");

type ElementWithProps = ReactElement<{
  children?: ReactNode;
  onClick?: () => void;
  "data-testid"?: string;
  "aria-label"?: string;
}>;

/** Depth-first React element finder for pure view components (zero DOM dependency). */
function findElementsByTestId(node: ReactNode, testId: string): ElementWithProps[] {
  const found: ElementWithProps[] = [];
  const visit = (cur: ReactNode): void => {
    if (cur == null || typeof cur === "boolean" || typeof cur === "string" || typeof cur === "number") {
      return;
    }
    if (Array.isArray(cur)) {
      for (const item of cur) visit(item);
      return;
    }
    if (isValidElement(cur)) {
      const el = cur as ElementWithProps;
      if (el.props["data-testid"] === testId) {
        found.push(el);
      }
      visit(el.props.children);
    }
  };
  visit(node);
  return found;
}

describe("SDT-UI-004 canonical 8-zone waypoints, projection & nearest-zone math (R13)", () => {
  it("matches all 8 mounted 3D zone anchors exactly and projects every waypoint cleanly", () => {
    expect(CANONICAL_ZONE_WAYPOINTS).toHaveLength(8);

    const byId = new Map(CANONICAL_ZONE_WAYPOINTS.map((wp) => [wp.id, wp]));
    expect(byId.get("z1-nexus")?.anchor).toEqual({ x: CORE.x, y: 0, z: CORE.z });
    expect(byId.get("z2-odyssey")?.anchor).toEqual({
      x: ODYSSEY_ANCHOR.x,
      y: ODYSSEY_ANCHOR.y,
      z: ODYSSEY_ANCHOR.z,
    });
    expect(byId.get("z3-archipelago")?.anchor).toEqual({
      x: LITE_LAB_STAGING_PAD.x,
      y: LITE_LAB_STAGING_PAD.y,
      z: LITE_LAB_STAGING_PAD.z,
    });
    expect(byId.get("z4-forge")?.anchor).toEqual({
      x: SKILL_FORGE_ANCHOR[0],
      y: SKILL_FORGE_ANCHOR[1],
      z: SKILL_FORGE_ANCHOR[2],
    });
    expect(byId.get("z5-horizon")?.anchor).toEqual({
      x: FUTURE_HORIZON_ANCHOR[0],
      y: FUTURE_HORIZON_ANCHOR[1],
      z: FUTURE_HORIZON_ANCHOR[2],
    });
    expect(byId.get("z6-chrono-mirror")?.anchor).toEqual({
      x: CHRONO_ANCHOR[0],
      y: CHRONO_ANCHOR[1],
      z: CHRONO_ANCHOR[2],
    });
    expect(byId.get("z6-privacy")?.anchor).toEqual({
      x: VAULT_ANCHOR[0],
      y: VAULT_ANCHOR[1],
      z: VAULT_ANCHOR[2],
    });
    expect(byId.get("z7-agent-office")?.anchor).toEqual({
      x: OFFICE_ANCHOR[0],
      y: OFFICE_ANCHOR[1],
      z: OFFICE_ANCHOR[2],
    });

    // Every canonical waypoint projects inside both Minimap & WorldMap viewports without clamping
    for (const wp of CANONICAL_ZONE_WAYPOINTS) {
      for (const vp of [MINIMAP_VIEWPORT, WORLD_MAP_VIEWPORT]) {
        const pad = vp.padding ?? 0;
        const pt = projectWorldToMap(wp.anchor, WORLD_MAP_BOUNDS, vp);
        expect(pt.clamped).toBe(false);
        expect(pt.x).toBeGreaterThanOrEqual(pad);
        expect(pt.x).toBeLessThanOrEqual(vp.width - pad);
        expect(pt.y).toBeGreaterThanOrEqual(pad);
        expect(pt.y).toBeLessThanOrEqual(vp.height - pad);
      }
    }

    // Center & North-up cardinal orientation invariants
    const nexusPt = projectWorldToMap({ x: 0, z: 0 }, WORLD_MAP_BOUNDS, WORLD_MAP_VIEWPORT);
    const northPt = projectWorldToMap(byId.get("z5-horizon")!.anchor, WORLD_MAP_BOUNDS, WORLD_MAP_VIEWPORT);
    const eastPt = projectWorldToMap(byId.get("z4-forge")!.anchor, WORLD_MAP_BOUNDS, WORLD_MAP_VIEWPORT);
    const westPt = projectWorldToMap(byId.get("z6-privacy")!.anchor, WORLD_MAP_BOUNDS, WORLD_MAP_VIEWPORT);
    const southEastPt = projectWorldToMap(byId.get("z7-agent-office")!.anchor, WORLD_MAP_BOUNDS, WORLD_MAP_VIEWPORT);

    expect(nexusPt.x).toBe(WORLD_MAP_VIEWPORT.width / 2);
    expect(nexusPt.y).toBe(WORLD_MAP_VIEWPORT.height / 2);
    expect(northPt.y).toBeLessThan(nexusPt.y);
    expect(southEastPt.y).toBeGreaterThan(nexusPt.y);
    expect(eastPt.x).toBeGreaterThan(nexusPt.x);
    expect(westPt.x).toBeLessThan(nexusPt.x);

    // Out-of-bounds world points clamp safely inside the padded viewport
    const farPoint = projectWorldToMap({ x: 250, z: -250 }, WORLD_MAP_BOUNDS, MINIMAP_VIEWPORT);
    expect(farPoint.clamped).toBe(true);
    expect(farPoint.x).toBe(MINIMAP_VIEWPORT.width - (MINIMAP_VIEWPORT.padding ?? 0));
    expect(farPoint.y).toBe(MINIMAP_VIEWPORT.padding ?? 0);
  });

  it("matches every zone anchor and teleport landing via computeNearestZone", () => {
    for (const wp of CANONICAL_ZONE_WAYPOINTS) {
      const atAnchor = computeNearestZone(wp.anchor, CANONICAL_ZONE_WAYPOINTS);
      expect(atAnchor.waypoint.id).toBe(wp.id);
      expect(atAnchor.distance).toBe(0);
      expect(atAnchor.withinRadius).toBe(true);

      const atTeleport = computeNearestZone(wp.teleportPosition, CANONICAL_ZONE_WAYPOINTS);
      expect(atTeleport.waypoint.id).toBe(wp.id);
      expect(atTeleport.withinRadius).toBe(true);
    }

    // Player spawn inside Command Nexus resolves to Command Nexus
    const atSpawn = computeNearestZone({ x: SPAWN.x, z: SPAWN.z });
    expect(atSpawn.waypoint.id).toBe("z1-nexus");
    expect(atSpawn.withinRadius).toBe(true);
  });

  it("computes clockwise SVG heading arrow rotation matching physics.ts orientation", () => {
    // physics.ts: 0 faces +Z (South), Math.PI faces -Z (North), +PI/2 faces +X (East), -PI/2 faces -X (West)
    expect(computeHeadingArrowDegrees(Math.PI)).toBe(0);
    expect(computeCardinalHeading(Math.PI)).toBe("N");

    expect(computeHeadingArrowDegrees(Math.PI / 2)).toBe(90);
    expect(computeCardinalHeading(Math.PI / 2)).toBe("E");

    expect(computeHeadingArrowDegrees(0)).toBe(180);
    expect(computeCardinalHeading(0)).toBe("S");

    expect(computeHeadingArrowDegrees(-Math.PI / 2)).toBe(270);
    expect(computeCardinalHeading(-Math.PI / 2)).toBe("W");

    expect(computeHeadingArrowDegrees((3 * Math.PI) / 4)).toBe(45);
    expect(computeCardinalHeading((3 * Math.PI) / 4)).toBe("NE");

    expect(computeHeadingArrowDegrees((-3 * Math.PI) / 4)).toBe(315);
    expect(computeCardinalHeading((-3 * Math.PI) / 4)).toBe("NW");
  });
});

describe("SDT-UI-004 keyboard shortcuts (M toggle, Escape close, ignore inputs) & waypoint clicks", () => {
  it("toggles modal on M, closes on Escape, and ignores M while typing inside editable inputs", () => {
    expect(isEditableKeyboardTarget({ tagName: "INPUT" })).toBe(true);
    expect(isEditableKeyboardTarget({ tagName: "textarea" })).toBe(true);
    expect(isEditableKeyboardTarget({ tagName: "SELECT" })).toBe(true);
    expect(isEditableKeyboardTarget({ tagName: "DIV", isContentEditable: true })).toBe(true);
    expect(isEditableKeyboardTarget({ tagName: "DIV", contentEditable: "true" })).toBe(true);
    expect(isEditableKeyboardTarget({ tagName: "BODY", isContentEditable: false })).toBe(false);

    // Modifier keys and key repeat must not hijack shortcuts
    expect(resolveWorldMapShortcut({ key: "m", ctrlKey: true }, false)).toBe("none");
    expect(resolveWorldMapShortcut({ key: "m", metaKey: true }, false)).toBe("none");
    expect(resolveWorldMapShortcut({ key: "m", altKey: true }, false)).toBe("none");
    expect(resolveWorldMapShortcut({ key: "m", repeat: true }, false)).toBe("none");

    // Typing inside input / textarea / select / contentEditable ignores M
    expect(resolveWorldMapShortcut({ key: "m", target: { tagName: "INPUT" } }, false)).toBe("none");
    expect(resolveWorldMapShortcut({ key: "M", target: { tagName: "TEXTAREA" } }, true)).toBe("none");
    expect(resolveWorldMapShortcut({ key: "m", target: { tagName: "DIV", isContentEditable: true } }, false)).toBe(
      "none",
    );

    // Stateful toggle flow using the exact handler mounted by WorldMapModal
    let open = false;
    const onEscapeClose = vi.fn();
    const handler = createWorldMapKeydownHandler({
      getIsOpen: () => open,
      setOpen: (next) => {
        open = next;
      },
      onEscapeClose,
    });

    const prevent1 = vi.fn();
    expect(handler({ key: "m", target: { tagName: "BODY" }, preventDefault: prevent1 })).toBe("toggle");
    expect(open).toBe(true);
    expect(prevent1).toHaveBeenCalledTimes(1);

    // Pressing M inside an input while open does NOT close the modal
    const preventIgnored = vi.fn();
    expect(handler({ key: "M", target: { tagName: "INPUT" }, preventDefault: preventIgnored })).toBe("none");
    expect(open).toBe(true);
    expect(preventIgnored).not.toHaveBeenCalled();

    // Pressing M outside input toggles closed
    const prevent2 = vi.fn();
    expect(handler({ key: "M", target: { tagName: "CANVAS" }, preventDefault: prevent2 })).toBe("toggle");
    expect(open).toBe(false);
    expect(prevent2).toHaveBeenCalledTimes(1);

    // Re-open with M, then close with Escape
    expect(handler({ key: "m", target: { tagName: "BODY" } })).toBe("toggle");
    expect(open).toBe(true);

    const preventEsc = vi.fn();
    expect(handler({ key: "Escape", preventDefault: preventEsc })).toBe("close");
    expect(open).toBe(false);
    expect(preventEsc).toHaveBeenCalledTimes(1);
    expect(onEscapeClose).toHaveBeenCalledTimes(1);

    // Escape when already closed is a no-op
    expect(handler({ key: "Escape" })).toBe("none");
  });

  it("invokes onTeleport and closes cleanly when clicking a zone card or SVG map pin, and opens on Minimap tap", () => {
    const onOpenMap = vi.fn();
    const minimapTree = MinimapView({
      playerPos: { x: SPAWN.x, z: SPAWN.z },
      playerHeading: SPAWN.heading,
      waypoints: CANONICAL_ZONE_WAYPOINTS,
      mapOpen: false,
      onOpenMap,
    });
    const minimapButtons = findElementsByTestId(minimapTree, "minimap-button");
    expect(minimapButtons).toHaveLength(1);
    minimapButtons[0].props.onClick?.();
    expect(onOpenMap).toHaveBeenCalledTimes(1);

    // Clicking a zone directory card invokes onTeleport(waypoint) + closes modal
    let modalOpen = true;
    const teleported: ZoneWaypoint[] = [];
    const onTeleport = vi.fn((wp: ZoneWaypoint) => {
      teleported.push(wp);
    });
    const setOpen = (next: boolean) => {
      modalOpen = next;
    };

    const modalTree = WorldMapModalView({
      isOpen: modalOpen,
      titleId: "wm-test-title",
      playerPos: { x: 0, z: 12 },
      playerHeading: Math.PI,
      waypoints: CANONICAL_ZONE_WAYPOINTS,
      callerMode: "visitor",
      highlightedZoneId: null,
      onSelectWaypoint: (wp) => activateMapWaypoint(wp, { onTeleport, setOpen }),
      onClose: () => setOpen(false),
    });

    const forgeCards = findElementsByTestId(modalTree, "map-waypoint-z4-forge");
    expect(forgeCards).toHaveLength(1);
    forgeCards[0].props.onClick?.();

    expect(onTeleport).toHaveBeenCalledTimes(1);
    expect(teleported[0].id).toBe("z4-forge");
    expect(modalOpen).toBe(false);

    // Clicking a map pin invokes onTeleport(waypoint) + closes modal
    modalOpen = true;
    const chronoPins = findElementsByTestId(modalTree, "map-pin-z6-chrono-mirror");
    expect(chronoPins).toHaveLength(1);
    chronoPins[0].props.onClick?.();

    expect(onTeleport).toHaveBeenCalledTimes(2);
    expect(teleported[1].id).toBe("z6-chrono-mirror");
    expect(modalOpen).toBe(false);

    // applyWaypointTeleport updates player body coordinates & heading cleanly
    const body = { x: 0, y: 0, z: 12, vy: 2, heading: 0, speed: 5 };
    applyWaypointTeleport(body, teleported[1]);
    expect(body.x).toBe(teleported[1].teleportPosition.x);
    expect(body.y).toBe(teleported[1].teleportPosition.y);
    expect(body.z).toBe(teleported[1].teleportPosition.z);
    expect(body.heading).toBe(teleported[1].teleportHeading);
    expect(body.vy).toBe(0);
    expect(body.speed).toBe(0);
  });
});

describe("SDT-UI-004 visitor privacy isolation, SSR ARIA render & UI quality gate (R16/R21)", () => {
  it("marks Privacy Vaults Airlock Sealed in visitor mode (fail-closed) and Unlocked only for authenticated owner", () => {
    // Visitor mode default: Sealed
    const visitorWaypoints = buildZoneWaypoints({ callerMode: "visitor" });
    const visitorVault = visitorWaypoints.find((w) => w.id === "z6-privacy");
    expect(visitorVault?.sealed).toBe(true);
    expect(visitorVault?.statusLabel).toBe("Sealed");

    // Fail-closed: even if vaultUnlocked=true is passed in visitor mode, Privacy Vaults remains Sealed
    const visitorSpoof = buildZoneWaypoints({ callerMode: "visitor", vaultUnlocked: true });
    const spoofedVault = visitorSpoof.find((w) => w.id === "z6-privacy");
    expect(spoofedVault?.sealed).toBe(true);
    expect(spoofedVault?.statusLabel).toBe("Sealed");

    // Owner mode before passkey unlock: Sealed
    const ownerLocked = buildZoneWaypoints({ callerMode: "owner", vaultUnlocked: false });
    expect(ownerLocked.find((w) => w.id === "z6-privacy")?.sealed).toBe(true);

    // Owner mode with active passkey session: Unlocked
    const ownerOpen = buildZoneWaypoints({ callerMode: "owner", vaultUnlocked: true });
    const openVault = ownerOpen.find((w) => w.id === "z6-privacy");
    expect(openVault?.sealed).toBe(false);
    expect(openVault?.statusLabel).toBe("Unlocked");
  });

  it("renders accessible Minimap & WorldMapModal markup with WCAG 2.5.3 label-in-name and zero leaks", () => {
    const minimapHtml = renderToStaticMarkup(
      createElement(Minimap, {
        playerPos: { x: SPAWN.x, z: SPAWN.z },
        playerHeading: SPAWN.heading,
        callerMode: "visitor",
      }),
    );

    expect(minimapHtml).toContain('data-testid="minimap-button"');
    expect(minimapHtml).toContain('aria-haspopup="dialog"');
    expect(minimapHtml).toContain('aria-label="Command Nexus World Map');
    expect(minimapHtml).toContain('data-testid="minimap-radar-svg"');
    expect(minimapHtml).toContain('data-testid="minimap-player-marker"');
    expect(minimapHtml).toContain('data-heading-deg="0"');
    expect(minimapHtml).toContain("Command Nexus");
    expect(minimapHtml).toContain("World Map");
    expect(containsMapPrivateLeak(minimapHtml)).toBe(false);

    const modalHtml = renderToStaticMarkup(
      createElement(WorldMapModal, {
        open: true,
        playerPos: { x: SPAWN.x, z: SPAWN.z },
        playerHeading: SPAWN.heading,
        callerMode: "visitor",
      }),
    );

    expect(modalHtml).toContain('role="dialog"');
    expect(modalHtml).toContain('aria-modal="true"');
    expect(modalHtml).toContain("World Fast-Travel Map");
    expect(modalHtml).toContain("Visitor Mode · Vault Sealed");
    expect(modalHtml).toContain('data-testid="map-waypoint-z6-privacy"');
    expect(modalHtml).toContain('data-sealed="true"');
    expect(modalHtml).toContain("Sealed");
    for (const wp of CANONICAL_ZONE_WAYPOINTS) {
      expect(modalHtml).toContain(wp.name);
      expect(modalHtml).toContain(`data-testid="map-pin-${wp.id}"`);
      expect(modalHtml).toContain(`data-testid="map-waypoint-${wp.id}"`);
    }
    expect(containsMapPrivateLeak(modalHtml)).toBe(false);

    // Closed modal renders empty markup
    const closedHtml = renderToStaticMarkup(
      createElement(WorldMapModal, {
        open: false,
        playerPos: { x: 0, z: 0 },
        playerHeading: 0,
      }),
    );
    expect(closedHtml).toBe("");
  });

  it("audits canonical waypoints clean and catches synthetic private vault / PII / canary leaks (R16)", () => {
    const visitorAudit = auditWorldMapWaypoints(buildZoneWaypoints({ callerMode: "visitor" }));
    expect(visitorAudit.clean).toBe(true);
    expect(visitorAudit.violations).toEqual([]);

    const ownerAudit = auditWorldMapWaypoints(buildZoneWaypoints({ callerMode: "owner", vaultUnlocked: true }));
    expect(ownerAudit.clean).toBe(true);
    expect(ownerAudit.violations).toEqual([]);

    const secretVault = ["private", "vault"].join("_") + "/SecondBrain/note.md";
    const secretEmail = ["owner.private", "example.invalid"].join("@");
    const secretCanary = ["SDT", "CANARY", "abcdef0123456789"].join("-");

    expect(containsMapPrivateLeak(secretVault)).toBe(true);
    expect(containsMapPrivateLeak(secretEmail)).toBe(true);
    expect(containsMapPrivateLeak(secretCanary)).toBe(true);

    const redacted = redactMapSensitiveText(`Path ${secretVault} by ${secretEmail} token ${secretCanary}`);
    expect(redacted).not.toContain(secretVault);
    expect(redacted).not.toContain(secretEmail);
    expect(redacted).not.toContain(secretCanary);
  });

  it("passes the SDT-UI-006 static anti-slop gate with 0 errors across all world-map files", () => {
    const files = [
      "map/model.ts",
      "Minimap.tsx",
      "WorldMapModal.tsx",
      "world-map.css",
    ];
    const inputs = files.map((rel) => ({
      file: `apps/world/src/hud/${rel}`,
      content: fs.readFileSync(path.join(HUD_DIR, rel), "utf8"),
    }));
    const report = analyzeFiles(inputs);
    expect(report.findings).toEqual([]);
    expect(report.passed).toBe(true);
    expect(report.errorCount).toBe(0);
  });
});
