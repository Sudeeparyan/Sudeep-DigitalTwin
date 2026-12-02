/**
 * Zone 7 — Agent Office Floor React Three Fiber Component (SDT-WLD-007, F-05, F-32).
 *
 * Renders the two-tier Agent Office anchored SE at (36, 0, 32):
 * - Builder Deck (elevated mezzanine: Claude/Opus, Gemini, Sonnet, Librarian desks)
 * - Operator Floor (ground tier: Sentinel, Pulse, Scout, Curator, Scribe, Steward desks)
 * - Approval Desk (front-center pending tray beacon + owner approval indicator)
 * - 3D Skill Wall driven by wallTiles() from apps/world/src/hub/data.ts
 * - Gliding Work Packets traversing cubic Bezier splines between desks, Approval Desk & Command Nexus
 * - Stylized non-human robot markers driven by Robot Factory recipes (AGENTS.md R15)
 *
 * Strictly <= 6 draw calls (1 merged static mesh + 5 InstancedMesh batches, AGENTS.md R14).
 * All layout, privacy sanitization, spline math & budget checks live in `./model.ts` (AGENTS.md R13).
 */
import { useFrame, type ThreeEvent } from "@react-three/fiber";
import { useEffect, useLayoutEffect, useMemo, useRef } from "react";
import * as THREE from "three";
import { mergeGeometries } from "three/examples/jsm/utils/BufferGeometryUtils.js";
import type { AgentHub } from "../../../../../../packages/world-data/generated/ts/agent-hub";
import type { AgentTelemetry } from "../../../../../../packages/world-data/generated/ts/agent-telemetry";
import type { Skill } from "../../../hub/data";
import type { RawTelemetryEvent, VisibilityModeInput } from "../../agents/telemetry";
import { worldState } from "../../worldState";
import {
  APPROVAL_DESK_LOCAL,
  BUILDER_DECK_ELEVATION,
  buildAgentOfficeModel,
  evaluateWorkPacketPosition,
  OFFICE_ANCHOR,
  SKILL_WALL_FRAME,
  type AgentOfficeModel,
  type ApprovalDeskModel,
  type ApprovalItemFixture,
  type BoardTaskFixture,
  type OfficeDeskId,
  type OfficeDeskModel,
  type OfficeDrawCallBudgetReport,
  type OfficeSkillWallTile,
  type Vec3,
} from "./model";

export interface AgentOfficeSnapshot {
  readonly model: AgentOfficeModel;
  readonly hoveredDesk: OfficeDeskModel | null;
  readonly selectedDesk: OfficeDeskModel | null;
  readonly selectedSkillTile: OfficeSkillWallTile | null;
  readonly approvalDeskSelected: boolean;
}

/**
 * Lightweight non-React HUD bridge for Agent Office selections & workforce telemetry
 * (zero React re-renders inside useFrame; mirrors CommandNexus.tsx store pattern).
 */
export const agentOfficeStore = {
  snapshot: null as AgentOfficeSnapshot | null,
  listeners: new Set<() => void>(),
  subscribe(listener: () => void): () => void {
    agentOfficeStore.listeners.add(listener);
    return () => {
      agentOfficeStore.listeners.delete(listener);
    };
  },
  publish(snapshot: AgentOfficeSnapshot): void {
    agentOfficeStore.snapshot = snapshot;
    agentOfficeStore.listeners.forEach((fn) => fn());
  },
};

export interface AgentOfficeProps {
  /** Visibility mode ("public" / "visitor" fail-closed by default; "owner" unlocks full titles). */
  readonly visibilityMode?: VisibilityModeInput;
  /** Optional live or fixture agent telemetry feed. */
  readonly telemetry?: AgentTelemetry | readonly RawTelemetryEvent[] | null;
  /** Optional board task fixtures driving desks, intention cards & spline handoffs. */
  readonly boardTasks?: readonly BoardTaskFixture[] | null;
  /** Optional owner approval tray fixtures driving the Approval Desk beacon. */
  readonly approvalItems?: readonly ApprovalItemFixture[] | null;
  /** Optional Agent Hub catalog override (defaults to packages/world-data/agent-hub/catalog.json). */
  readonly catalog?: AgentHub | null;
  /** Optional explicit skill list override for the 3D Skill Wall. */
  readonly skills?: readonly Skill[] | null;
  /** World-space origin offset (defaults to SE anchor [36, 0, 32]). */
  readonly position?: Vec3;
  /** Optional Y-axis orientation override in radians. */
  readonly rotationY?: number;
  /** Controlled active desk ID for loadout highlighting on the Skill Wall. */
  readonly selectedDeskId?: OfficeDeskId | null;
  /** Controlled active skill tile name for Skill Wall highlight. */
  readonly selectedSkillName?: string | null;
  /** Animate robots, intention cards, approval beacon & gliding work packets (default true). */
  readonly animate?: boolean;
  /** Fired when a visitor/owner clicks a desk, robot marker, monitor or intention card. */
  readonly onSelectDesk?: (desk: OfficeDeskModel) => void;
  /** Fired when a visitor/owner clicks the Approval Desk console or pending tray beacon. */
  readonly onSelectApprovalDesk?: (approvalDesk: ApprovalDeskModel) => void;
  /** Fired when a visitor/owner clicks any tile on the 3D Skill Wall. */
  readonly onSelectSkillTile?: (tile: OfficeSkillWallTile) => void;
  /** Optional callback reporting the exact <= 6 draw-call budget on mount/model change. */
  readonly onBudgetReport?: (report: OfficeDrawCallBudgetReport) => void;
  /** Optional callback exposing the pure computed AgentOfficeModel. */
  readonly onModelReady?: (model: AgentOfficeModel) => void;
}

// Module-scoped scratch math objects (zero per-frame heap allocations).
const _mat = new THREE.Matrix4();
const _pos = new THREE.Vector3();
const _quat = new THREE.Quaternion();
const _scale = new THREE.Vector3();
const _euler = new THREE.Euler();
const _col = new THREE.Color();
const _tmpCol = new THREE.Color();
const _up = new THREE.Vector3(0, 1, 0);
const _tangent = new THREE.Vector3();
const _highlightWhite = new THREE.Color("#ffffff");
const _dimSlate = new THREE.Color("#334155");

function coloredPart(geo: THREE.BufferGeometry, hex: string): THREE.BufferGeometry {
  const nonIndexed = geo.index ? geo.toNonIndexed() : geo;
  nonIndexed.deleteAttribute("uv");
  if (!nonIndexed.attributes.normal) {
    nonIndexed.computeVertexNormals();
  }
  const c = new THREE.Color(hex);
  const count = nonIndexed.attributes.position.count;
  const colors = new Float32Array(count * 3);
  for (let i = 0; i < count; i += 1) {
    colors[i * 3] = c.r;
    colors[i * 3 + 1] = c.g;
    colors[i * 3 + 2] = c.b;
  }
  nonIndexed.setAttribute("color", new THREE.BufferAttribute(colors, 3));
  return nonIndexed;
}

function normalizeUncolored(geo: THREE.BufferGeometry): THREE.BufferGeometry {
  const nonIndexed = geo.index ? geo.toNonIndexed() : geo;
  nonIndexed.deleteAttribute("uv");
  if (!nonIndexed.attributes.normal) {
    nonIndexed.computeVertexNormals();
  }
  return nonIndexed;
}

function mergeParts(parts: THREE.BufferGeometry[], label: string): THREE.BufferGeometry {
  const merged = mergeGeometries(parts, false);
  for (const part of parts) part.dispose();
  if (!merged) {
    throw new Error(`AgentOffice: failed to merge ${label} geometry`);
  }
  merged.computeBoundingSphere();
  return merged;
}

/**
 * Draw Call 1/6: Merged static two-tier office architecture:
 * - Ground Operator Floor deck + floating underside hull + glowing perimeter strips
 * - Elevated Builder Deck mezzanine (y = 2.8m) + 4 support columns + safety railing
 * - Twin side staircases stepping up to Builder Deck
 * - Approval Desk octagonal dais & Command Nexus gateway approach strip
 * - 3D Skill Wall illuminated backing frame
 */
function buildArchitectureGeometry(frameWidth: number, frameHeight: number): THREE.BufferGeometry {
  const parts: THREE.BufferGeometry[] = [
    // Operator Floor main deck
    coloredPart(new THREE.BoxGeometry(19.6, 0.36, 17.6).translate(0, -0.18, 0.4), "#1e293b"),
    // Floating tech-island underside hull
    coloredPart(
      new THREE.ConeGeometry(11.4, 5.2, 8, 1, true).rotateX(Math.PI).translate(0, -2.96, 0.4),
      "#0f172a",
    ),
    // Operator Floor perimeter trim accents (left, right, front, back)
    coloredPart(new THREE.BoxGeometry(19.8, 0.08, 0.14).translate(0, 0.04, -8.4), "#22d3ee"),
    coloredPart(new THREE.BoxGeometry(19.8, 0.08, 0.14).translate(0, 0.04, 9.2), "#38bdf8"),
    coloredPart(new THREE.BoxGeometry(0.14, 0.08, 17.6).translate(-9.8, 0.04, 0.4), "#38bdf8"),
    coloredPart(new THREE.BoxGeometry(0.14, 0.08, 17.6).translate(9.8, 0.04, 0.4), "#38bdf8"),
    // Central glowing aisle from Command Nexus gateway to Approval Desk
    coloredPart(new THREE.BoxGeometry(1.4, 0.03, 5.2).translate(0, 0.015, -6.2), "#0ea5e9"),
    // Approval Desk elevated dais
    coloredPart(
      new THREE.CylinderGeometry(1.55, 1.75, 0.14, 8).translate(
        APPROVAL_DESK_LOCAL[0],
        0.07,
        APPROVAL_DESK_LOCAL[2],
      ),
      "#334155",
    ),
    coloredPart(
      new THREE.TorusGeometry(1.62, 0.045, 8, 32)
        .rotateX(Math.PI / 2)
        .translate(APPROVAL_DESK_LOCAL[0], 0.15, APPROVAL_DESK_LOCAL[2]),
      "#f59e0b",
    ),
    // Elevated Builder Deck mezzanine platform (y = 2.8m)
    coloredPart(
      new THREE.BoxGeometry(16.8, 0.28, 4.4).translate(0, BUILDER_DECK_ELEVATION - 0.14, 6.4),
      "#273549",
    ),
    // Builder Deck front fascia light bar
    coloredPart(
      new THREE.BoxGeometry(16.8, 0.09, 0.1).translate(0, BUILDER_DECK_ELEVATION - 0.04, 4.18),
      "#fb7185",
    ),
    // Builder Deck front safety railing top rail
    coloredPart(
      new THREE.BoxGeometry(16.6, 0.07, 0.07).translate(0, BUILDER_DECK_ELEVATION + 0.92, 4.24),
      "#94a3b8",
    ),
    // Builder Deck mid safety rail
    coloredPart(
      new THREE.BoxGeometry(16.6, 0.04, 0.04).translate(0, BUILDER_DECK_ELEVATION + 0.48, 4.24),
      "#38bdf8",
    ),
    // 3D Skill Wall structural backdrop frame behind Builder Deck
    coloredPart(
      new THREE.BoxGeometry(frameWidth + 0.4, frameHeight + 0.36, 0.16).translate(
        SKILL_WALL_FRAME.centerX,
        SKILL_WALL_FRAME.baseY + frameHeight * 0.5 - 0.15,
        SKILL_WALL_FRAME.z + 0.18,
      ),
      "#0f172a",
    ),
    // Skill Wall top & bottom illuminated frame rails
    coloredPart(
      new THREE.BoxGeometry(frameWidth + 0.5, 0.09, 0.22).translate(
        SKILL_WALL_FRAME.centerX,
        SKILL_WALL_FRAME.baseY + frameHeight + 0.04,
        SKILL_WALL_FRAME.z + 0.14,
      ),
      "#38bdf8",
    ),
    coloredPart(
      new THREE.BoxGeometry(frameWidth + 0.5, 0.09, 0.22).translate(
        SKILL_WALL_FRAME.centerX,
        SKILL_WALL_FRAME.baseY - 0.34,
        SKILL_WALL_FRAME.z + 0.14,
      ),
      "#22d3ee",
    ),
  ];

  // Four structural support columns under Builder Deck mezzanine.
  for (const colX of [-7.6, -2.6, 2.6, 7.6]) {
    parts.push(
      coloredPart(
        new THREE.CylinderGeometry(0.18, 0.24, BUILDER_DECK_ELEVATION - 0.14, 8).translate(
          colX,
          (BUILDER_DECK_ELEVATION - 0.14) * 0.5,
          4.45,
        ),
        "#475569",
      ),
    );
  }

  // Railing posts along the Builder Deck mezzanine balcony.
  for (const postX of [-8.1, -5.4, -2.7, 0, 2.7, 5.4, 8.1]) {
    parts.push(
      coloredPart(
        new THREE.BoxGeometry(0.07, 0.94, 0.07).translate(
          postX,
          BUILDER_DECK_ELEVATION + 0.47,
          4.24,
        ),
        "#64748b",
      ),
    );
  }

  // Twin side staircases ascending from Operator Floor (y=0) to Builder Deck (y=2.8).
  const stepCount = 7;
  for (const side of [-1, 1]) {
    const stairX = side * 8.95;
    for (let s = 0; s < stepCount; s += 1) {
      const frac = (s + 1) / stepCount;
      const stepY = frac * BUILDER_DECK_ELEVATION;
      const stepZ = 1.6 + frac * 3.0;
      parts.push(
        coloredPart(
          new THREE.BoxGeometry(1.15, 0.14, 0.46).translate(stairX, stepY - 0.07, stepZ),
          s % 2 === 0 ? "#334155" : "#475569",
        ),
      );
    }
  }

  return mergeParts(parts, "office-architecture");
}

/** Draw Call 2/6: Instanced futuristic workstation desk console (pedestal + beveled deck + side struts). */
function buildDeskGeometry(): THREE.BufferGeometry {
  return mergeParts(
    [
      normalizeUncolored(new THREE.BoxGeometry(1.52, 0.1, 0.78).translate(0, 0.78, 0)),
      normalizeUncolored(new THREE.BoxGeometry(0.24, 0.74, 0.56).translate(-0.58, 0.37, 0)),
      normalizeUncolored(new THREE.BoxGeometry(0.24, 0.74, 0.56).translate(0.58, 0.37, 0)),
      normalizeUncolored(new THREE.BoxGeometry(1.12, 0.32, 0.12).translate(0, 0.54, 0.28)),
    ],
    "office-desk",
  );
}

/**
 * Draw Call 3/6: Instanced stylized NON-HUMAN robot silhouette (AGENTS.md R15).
 * Angular hex chassis + robotic visor pod + dorsal twin fins + telemetry antenna + hover base ring.
 */
function buildNonHumanRobotGeometry(): THREE.BufferGeometry {
  return mergeParts(
    [
      // Hover / locomotion emitter ring base
      normalizeUncolored(
        new THREE.TorusGeometry(0.28, 0.055, 8, 20).rotateX(Math.PI / 2).translate(0, 0.08, 0),
      ),
      // Armored hex robotic torso chassis
      normalizeUncolored(new THREE.CylinderGeometry(0.24, 0.3, 0.56, 6).translate(0, 0.44, 0)),
      // Shoulder thruster pods
      normalizeUncolored(new THREE.BoxGeometry(0.14, 0.24, 0.2).translate(-0.32, 0.54, -0.02)),
      normalizeUncolored(new THREE.BoxGeometry(0.14, 0.24, 0.2).translate(0.32, 0.54, -0.02)),
      // Geometric sensor head + horizontal glowing visor bar
      normalizeUncolored(new THREE.BoxGeometry(0.34, 0.22, 0.28).translate(0, 0.88, 0)),
      normalizeUncolored(new THREE.BoxGeometry(0.38, 0.08, 0.08).translate(0, 0.9, 0.14)),
      // Dorsal telemetry antenna mast
      normalizeUncolored(new THREE.CylinderGeometry(0.02, 0.025, 0.34, 6).translate(0, 1.15, -0.06)),
      normalizeUncolored(new THREE.OctahedronGeometry(0.065, 0).translate(0, 1.34, -0.06)),
    ],
    "office-robot",
  );
}

/** Draw Call 4/6: Instanced holographic display pane (monitors, Intention Cards & Approval beacon). */
function buildHoloCardGeometry(): THREE.BufferGeometry {
  return new THREE.BoxGeometry(0.96, 0.46, 0.05);
}

/** Draw Call 5/6: Unit beveled tile geometry scaled per-instance for the 3D Skill Wall. */
function buildSkillTileGeometry(): THREE.BufferGeometry {
  return new THREE.BoxGeometry(1, 1, 0.08);
}

/** Draw Call 6/6: Faceted gliding energy packet geometry. */
function buildWorkPacketGeometry(): THREE.BufferGeometry {
  return new THREE.OctahedronGeometry(0.15, 0);
}

function robotScaleForChassis(chassis: OfficeDeskModel["robotRecipe"]["recipe"]["chassis"]): Vec3 {
  switch (chassis) {
    case "mech":
      return [1.14, 1.15, 1.14];
    case "drone":
      return [1.08, 0.86, 1.08];
    case "hover-sphere":
      return [0.96, 0.94, 0.96];
    case "crawler":
      return [1.12, 0.82, 1.12];
    case "android":
      return [0.98, 1.08, 0.98];
    case "biped":
    default:
      return [0.95, 1.02, 0.95];
  }
}

export function AgentOffice({
  visibilityMode = "public",
  telemetry,
  boardTasks,
  approvalItems,
  catalog,
  skills,
  position = OFFICE_ANCHOR,
  rotationY = 0,
  selectedDeskId = null,
  selectedSkillName = null,
  animate = true,
  onSelectDesk,
  onSelectApprovalDesk,
  onSelectSkillTile,
  onBudgetReport,
  onModelReady,
}: AgentOfficeProps) {
  const model = useMemo(
    () =>
      buildAgentOfficeModel({
        visibilityMode,
        anchor: position,
        telemetry,
        boardTasks,
        approvalItems,
        catalog,
        skills,
      }),
    [visibilityMode, position, telemetry, boardTasks, approvalItems, catalog, skills],
  );

  // Strictly 5 InstancedMesh refs + 1 merged static mesh = 6 draw calls total (AGENTS.md R14).
  const desksRef = useRef<THREE.InstancedMesh>(null);
  const robotsRef = useRef<THREE.InstancedMesh>(null);
  const cardsRef = useRef<THREE.InstancedMesh>(null);
  const skillWallRef = useRef<THREE.InstancedMesh>(null);
  const packetsRef = useRef<THREE.InstancedMesh>(null);

  const hoveredDeskIdxRef = useRef<number | null>(null);
  const selectedDeskIdxRef = useRef<number | null>(null);
  const selectedSkillIdxRef = useRef<number | null>(null);
  const approvalSelectedRef = useRef(false);
  const localClockRef = useRef(0);

  const publishStore = () => {
    const hoveredDesk =
      hoveredDeskIdxRef.current != null ? model.desks[hoveredDeskIdxRef.current] ?? null : null;
    const selectedDesk =
      selectedDeskIdxRef.current != null ? model.desks[selectedDeskIdxRef.current] ?? null : null;
    const selectedSkillTile =
      selectedSkillIdxRef.current != null
        ? model.skillWall.tiles[selectedSkillIdxRef.current] ?? null
        : null;
    agentOfficeStore.publish({
      model,
      hoveredDesk,
      selectedDesk,
      selectedSkillTile,
      approvalDeskSelected: approvalSelectedRef.current,
    });
  };

  useEffect(() => {
    const deskIdx =
      selectedDeskId != null ? model.desks.findIndex((d) => d.id === selectedDeskId) : -1;
    selectedDeskIdxRef.current = deskIdx >= 0 ? deskIdx : null;
    const skillIdx =
      selectedSkillName != null
        ? model.skillWall.tiles.findIndex((t) => t.skill === selectedSkillName)
        : -1;
    selectedSkillIdxRef.current = skillIdx >= 0 ? skillIdx : null;
    publishStore();
  }, [model, selectedDeskId, selectedSkillName]);

  useEffect(() => {
    onBudgetReport?.(model.drawCallBudget);
    onModelReady?.(model);
  }, [model, onBudgetReport, onModelReady]);

  const geometries = useMemo(
    () => ({
      architecture: buildArchitectureGeometry(
        model.skillWall.frameWidth,
        model.skillWall.frameHeight,
      ),
      desk: buildDeskGeometry(),
      robot: buildNonHumanRobotGeometry(),
      card: buildHoloCardGeometry(),
      skillTile: buildSkillTileGeometry(),
      packet: buildWorkPacketGeometry(),
    }),
    [model.skillWall.frameWidth, model.skillWall.frameHeight],
  );

  useEffect(() => {
    return () => {
      geometries.architecture.dispose();
      geometries.desk.dispose();
      geometries.robot.dispose();
      geometries.card.dispose();
      geometries.skillTile.dispose();
      geometries.packet.dispose();
    };
  }, [geometries]);

  const totalDeskInstances = model.desks.length + 1;
  const totalCardInstances = model.desks.length * 2 + 1;

  // Initialize static matrices & instance colors whenever the office model changes.
  useLayoutEffect(() => {
    const desksMesh = desksRef.current;
    if (desksMesh) {
      model.desks.forEach((desk, i) => {
        _euler.set(0, desk.yaw, 0);
        _quat.setFromEuler(_euler);
        _pos.set(desk.positionLocal[0], desk.positionLocal[1], desk.positionLocal[2]);
        _scale.set(1, 1, 1);
        desksMesh.setMatrixAt(i, _mat.compose(_pos, _quat, _scale));
        _col.set(desk.tier === "builder-deck" ? "#64748b" : "#475569");
        _col.lerp(_tmpCol.set(desk.statusColorHex), 0.25);
        desksMesh.setColorAt(i, _col);
      });
      // Final instance = Approval Desk console.
      const approvalIdx = model.desks.length;
      _euler.set(0, model.approvalDesk.yaw, 0);
      _quat.setFromEuler(_euler);
      _pos.set(
        model.approvalDesk.positionLocal[0],
        model.approvalDesk.positionLocal[1] + 0.14,
        model.approvalDesk.positionLocal[2],
      );
      _scale.set(1.38, 1.08, 1.18);
      desksMesh.setMatrixAt(approvalIdx, _mat.compose(_pos, _quat, _scale));
      _col.set("#334155").lerp(_tmpCol.set(model.approvalDesk.beaconColorHex), 0.45);
      desksMesh.setColorAt(approvalIdx, _col);

      desksMesh.instanceMatrix.needsUpdate = true;
      if (desksMesh.instanceColor) desksMesh.instanceColor.needsUpdate = true;
      desksMesh.computeBoundingSphere();
    }

    const robotsMesh = robotsRef.current;
    if (robotsMesh) {
      model.desks.forEach((desk, i) => {
        const s = robotScaleForChassis(desk.robotRecipe.recipe.chassis);
        _euler.set(0, desk.yaw, 0);
        _quat.setFromEuler(_euler);
        _pos.set(
          desk.robotPositionLocal[0],
          desk.robotPositionLocal[1],
          desk.robotPositionLocal[2],
        );
        _scale.set(s[0], s[1], s[2]);
        robotsMesh.setMatrixAt(i, _mat.compose(_pos, _quat, _scale));
        _col.set(desk.robotColorHex);
        robotsMesh.setColorAt(i, _col);
      });
      robotsMesh.instanceMatrix.needsUpdate = true;
      if (robotsMesh.instanceColor) robotsMesh.instanceColor.needsUpdate = true;
      robotsMesh.computeBoundingSphere();
    }

    const cardsMesh = cardsRef.current;
    if (cardsMesh) {
      model.desks.forEach((desk, i) => {
        // Desk monitor instance
        _euler.set(-0.18, desk.yaw, 0);
        _quat.setFromEuler(_euler);
        _pos.set(
          desk.monitorPositionLocal[0],
          desk.monitorPositionLocal[1],
          desk.monitorPositionLocal[2],
        );
        _scale.set(1.05, 1.05, 1);
        cardsMesh.setMatrixAt(i, _mat.compose(_pos, _quat, _scale));
        _col.set(desk.statusColorHex);
        cardsMesh.setColorAt(i, _col);

        // Floating Intention Card instance
        const cardIdx = model.desks.length + i;
        _euler.set(0, desk.yaw, 0);
        _quat.setFromEuler(_euler);
        _pos.set(
          desk.intentionCard.positionLocal[0],
          desk.intentionCard.positionLocal[1],
          desk.intentionCard.positionLocal[2],
        );
        _scale.set(1.18, 0.85, 1);
        cardsMesh.setMatrixAt(cardIdx, _mat.compose(_pos, _quat, _scale));
        _col.set(desk.intentionCard.accentColor);
        cardsMesh.setColorAt(cardIdx, _col);
      });

      // Approval Desk pending tray beacon crown
      const beaconIdx = model.desks.length * 2;
      _euler.set(0, 0, Math.PI / 4);
      _quat.setFromEuler(_euler);
      _pos.set(
        model.approvalDesk.beaconPositionLocal[0],
        model.approvalDesk.beaconPositionLocal[1],
        model.approvalDesk.beaconPositionLocal[2],
      );
      _scale.set(0.68, 1.35, 3.2);
      cardsMesh.setMatrixAt(beaconIdx, _mat.compose(_pos, _quat, _scale));
      _col.set(model.approvalDesk.beaconColorHex);
      cardsMesh.setColorAt(beaconIdx, _col);

      cardsMesh.instanceMatrix.needsUpdate = true;
      if (cardsMesh.instanceColor) cardsMesh.instanceColor.needsUpdate = true;
      cardsMesh.computeBoundingSphere();
    }

    const wallMesh = skillWallRef.current;
    if (wallMesh && model.skillWall.tiles.length > 0) {
      model.skillWall.tiles.forEach((tile, i) => {
        _euler.set(0, 0, 0);
        _quat.setFromEuler(_euler);
        _pos.set(tile.positionLocal[0], tile.positionLocal[1], tile.positionLocal[2]);
        _scale.set(tile.size[0], tile.size[1], 1);
        wallMesh.setMatrixAt(i, _mat.compose(_pos, _quat, _scale));
        _col.set(tile.colorHex);
        wallMesh.setColorAt(i, _col);
      });
      wallMesh.instanceMatrix.needsUpdate = true;
      if (wallMesh.instanceColor) wallMesh.instanceColor.needsUpdate = true;
      wallMesh.computeBoundingSphere();
    }

    const packetsMesh = packetsRef.current;
    if (packetsMesh && model.packets.length > 0) {
      model.packets.forEach((packet, i) => {
        const pose = evaluateWorkPacketPosition(packet, 0, model.anchor);
        _euler.set(0, 0, 0);
        _quat.setFromEuler(_euler);
        _pos.set(pose.positionLocal[0], pose.positionLocal[1], pose.positionLocal[2]);
        _scale.set(pose.scale, pose.scale, pose.scale);
        packetsMesh.setMatrixAt(i, _mat.compose(_pos, _quat, _scale));
        _col.set(packet.colorHex);
        packetsMesh.setColorAt(i, _col);
      });
      packetsMesh.instanceMatrix.needsUpdate = true;
      if (packetsMesh.instanceColor) packetsMesh.instanceColor.needsUpdate = true;
      packetsMesh.computeBoundingSphere();
    }
  }, [model]);

  // Deterministic frame loop driven by worldState.simTime (repeatable for automated captures).
  useFrame((_, delta) => {
    if (!animate) return;
    const dt = Math.min(0.1, Math.max(0, delta));
    localClockRef.current += dt;
    const t = worldState.simTime > 0 ? worldState.simTime : localClockRef.current;

    const activeDeskIdx = hoveredDeskIdxRef.current ?? selectedDeskIdxRef.current;
    const activeDeskId = activeDeskIdx != null ? model.desks[activeDeskIdx]?.id ?? null : null;

    // 1. Animate stylized non-human robot markers (gentle hover & active pulse).
    const robotsMesh = robotsRef.current;
    if (robotsMesh) {
      for (let i = 0; i < model.desks.length; i += 1) {
        const desk = model.desks[i];
        const s = robotScaleForChassis(desk.robotRecipe.recipe.chassis);
        const isHot = activeDeskIdx === i;
        const bobAmp = desk.robotRecipe.hoverClearanceM > 0 ? 0.09 : 0.03;
        const speed = desk.state === "active" ? 2.4 : desk.state === "review" ? 1.6 : 0.9;
        const bobY = Math.sin(t * speed + i * 0.9) * bobAmp;
        const scaleBoost = isHot ? 1.09 : 1;

        _euler.set(0, desk.yaw + Math.sin(t * 0.6 + i) * 0.08, 0);
        _quat.setFromEuler(_euler);
        _pos.set(
          desk.robotPositionLocal[0],
          desk.robotPositionLocal[1] + bobY,
          desk.robotPositionLocal[2],
        );
        _scale.set(s[0] * scaleBoost, s[1] * scaleBoost, s[2] * scaleBoost);
        robotsMesh.setMatrixAt(i, _mat.compose(_pos, _quat, _scale));
      }
      robotsMesh.instanceMatrix.needsUpdate = true;
    }

    // 2. Animate floating Intention Cards & Approval Desk pending tray beacon.
    const cardsMesh = cardsRef.current;
    if (cardsMesh) {
      for (let i = 0; i < model.desks.length; i += 1) {
        const desk = model.desks[i];
        const cardIdx = model.desks.length + i;
        const isHot = activeDeskIdx === i;
        const lift = Math.sin(t * 1.45 + i * 0.75) * 0.07;
        const sc = isHot ? 1.14 : 1;

        _euler.set(0, desk.yaw, 0);
        _quat.setFromEuler(_euler);
        _pos.set(
          desk.intentionCard.positionLocal[0],
          desk.intentionCard.positionLocal[1] + lift,
          desk.intentionCard.positionLocal[2],
        );
        _scale.set(1.18 * sc, 0.85 * sc, 1);
        cardsMesh.setMatrixAt(cardIdx, _mat.compose(_pos, _quat, _scale));
      }

      // Approval Desk pending tray beacon rotation & urgency pulse
      const beaconIdx = model.desks.length * 2;
      const pulse =
        1 +
        0.18 *
          Math.sin(t * model.approvalDesk.pulseHz * Math.PI * 2) *
          (model.approvalDesk.hasPending ? 1 : 0.35);
      _euler.set(0, t * (model.approvalDesk.hasPending ? 1.4 : 0.45), Math.PI / 4);
      _quat.setFromEuler(_euler);
      _pos.set(
        model.approvalDesk.beaconPositionLocal[0],
        model.approvalDesk.beaconPositionLocal[1] + Math.sin(t * 1.9) * 0.08,
        model.approvalDesk.beaconPositionLocal[2],
      );
      _scale.set(0.68 * pulse, 1.35 * pulse, 3.2 * pulse);
      cardsMesh.setMatrixAt(beaconIdx, _mat.compose(_pos, _quat, _scale));
      cardsMesh.instanceMatrix.needsUpdate = true;
    }

    // 3. Highlight Skill Wall tiles belonging to the selected/hovered robot's loadout.
    const wallMesh = skillWallRef.current;
    if (wallMesh && model.skillWall.tiles.length > 0) {
      const hasDeskFilter = activeDeskId !== null;
      for (let i = 0; i < model.skillWall.tiles.length; i += 1) {
        const tile = model.skillWall.tiles[i];
        const isSelectedTile = selectedSkillIdxRef.current === i;
        const matchesDesk = hasDeskFilter && tile.deskIds.includes(activeDeskId);
        const popZ = isSelectedTile ? -0.22 : matchesDesk ? -0.16 : 0;
        const scaleMult = isSelectedTile ? 1.18 : matchesDesk ? 1.1 : 1;

        _euler.set(0, 0, 0);
        _quat.setFromEuler(_euler);
        _pos.set(tile.positionLocal[0], tile.positionLocal[1], tile.positionLocal[2] + popZ);
        _scale.set(tile.size[0] * scaleMult, tile.size[1] * scaleMult, 1);
        wallMesh.setMatrixAt(i, _mat.compose(_pos, _quat, _scale));

        _col.set(tile.colorHex);
        if (isSelectedTile || matchesDesk) {
          _col.lerp(_highlightWhite, 0.35);
        } else if (hasDeskFilter) {
          _col.lerp(_dimSlate, 0.58);
        }
        wallMesh.setColorAt(i, _col);
      }
      wallMesh.instanceMatrix.needsUpdate = true;
      if (wallMesh.instanceColor) wallMesh.instanceColor.needsUpdate = true;
    }

    // 4. Advance gliding work packets along their deterministic cubic Bezier splines.
    const packetsMesh = packetsRef.current;
    if (packetsMesh && model.packets.length > 0) {
      for (let i = 0; i < model.packets.length; i += 1) {
        const packet = model.packets[i];
        const pose = evaluateWorkPacketPosition(packet, t, model.anchor);
        _pos.set(pose.positionLocal[0], pose.positionLocal[1], pose.positionLocal[2]);
        _tangent.set(pose.tangent[0], pose.tangent[1], pose.tangent[2]).normalize();
        _quat.setFromUnitVectors(_up, _tangent);
        _scale.set(pose.scale, pose.scale * 1.4, pose.scale);
        packetsMesh.setMatrixAt(i, _mat.compose(_pos, _quat, _scale));
      }
      packetsMesh.instanceMatrix.needsUpdate = true;
    }
  });

  const handleDeskOrApprovalClick = (event: ThreeEvent<MouseEvent>) => {
    const idx = event.instanceId;
    if (idx === undefined) return;
    event.stopPropagation();
    if (idx === model.desks.length) {
      approvalSelectedRef.current = true;
      publishStore();
      onSelectApprovalDesk?.(model.approvalDesk);
      return;
    }
    const desk = model.desks[idx];
    if (!desk) return;
    selectedDeskIdxRef.current = idx;
    approvalSelectedRef.current = false;
    publishStore();
    onSelectDesk?.(desk);
  };

  const handleDeskPointerOver = (event: ThreeEvent<PointerEvent>) => {
    const idx = event.instanceId;
    if (idx === undefined || idx >= model.desks.length) return;
    event.stopPropagation();
    hoveredDeskIdxRef.current = idx;
    publishStore();
  };

  const handleDeskPointerOut = () => {
    if (hoveredDeskIdxRef.current === null) return;
    hoveredDeskIdxRef.current = null;
    publishStore();
  };

  const handleRobotClick = (event: ThreeEvent<MouseEvent>) => {
    const idx = event.instanceId;
    if (idx === undefined) return;
    const desk = model.desks[idx];
    if (!desk) return;
    event.stopPropagation();
    selectedDeskIdxRef.current = idx;
    approvalSelectedRef.current = false;
    publishStore();
    onSelectDesk?.(desk);
  };

  const handleCardOrBeaconClick = (event: ThreeEvent<MouseEvent>) => {
    const idx = event.instanceId;
    if (idx === undefined) return;
    event.stopPropagation();
    if (idx === model.desks.length * 2) {
      approvalSelectedRef.current = true;
      publishStore();
      onSelectApprovalDesk?.(model.approvalDesk);
      return;
    }
    const deskIdx = idx >= model.desks.length ? idx - model.desks.length : idx;
    const desk = model.desks[deskIdx];
    if (!desk) return;
    selectedDeskIdxRef.current = deskIdx;
    approvalSelectedRef.current = false;
    publishStore();
    onSelectDesk?.(desk);
  };

  const handleSkillTileClick = (event: ThreeEvent<MouseEvent>) => {
    const idx = event.instanceId;
    if (idx === undefined) return;
    const tile = model.skillWall.tiles[idx];
    if (!tile) return;
    event.stopPropagation();
    selectedSkillIdxRef.current = idx;
    publishStore();
    onSelectSkillTile?.(tile);
  };

  return (
    <group
      name="agent-office-z7"
      position={[position[0], position[1], position[2]]}
      rotation={[0, rotationY, 0]}
      userData={{
        zoneId: model.zoneId,
        zoneSlug: model.zoneSlug,
        zoneName: model.zoneName,
        visibilityMode: model.visibilityMode,
        builderDeskCount: model.builderDesks.length,
        operatorDeskCount: model.operatorDesks.length,
        skillTileCount: model.skillWall.tiles.length,
        packetCount: model.packets.length,
        pendingApprovals: model.approvalDesk.pendingCount,
        drawCalls: model.drawCallBudget.totalDrawCalls,
        maxDrawCalls: model.drawCallBudget.maxDrawCalls,
      }}
    >
      {/* Draw Call 1/6: Merged two-tier architecture (Operator Floor + Builder Deck + stairs + railings + Skill Wall frame) */}
      <mesh name="office-architecture" geometry={geometries.architecture}>
        <meshStandardMaterial vertexColors roughness={0.44} metalness={0.38} />
      </mesh>

      {/* Draw Call 2/6: Instanced Builder Deck, Operator Floor & Approval Desk workstations */}
      <instancedMesh
        ref={desksRef}
        name="office-desks"
        args={[geometries.desk, undefined, totalDeskInstances]}
        onClick={handleDeskOrApprovalClick}
        onPointerOver={handleDeskPointerOver}
        onPointerOut={handleDeskPointerOut}
      >
        <meshStandardMaterial
          color="#e2e8f0"
          emissive="#1e293b"
          emissiveIntensity={0.4}
          roughness={0.36}
          metalness={0.48}
        />
      </instancedMesh>

      {/* Draw Call 3/6: Instanced stylized non-human robot markers (Robot Factory recipes, R15) */}
      <instancedMesh
        ref={robotsRef}
        name="office-robots"
        args={[geometries.robot, undefined, model.desks.length]}
        onClick={handleRobotClick}
        onPointerOver={handleDeskPointerOver}
        onPointerOut={handleDeskPointerOut}
      >
        <meshStandardMaterial
          color="#f8fafc"
          emissive="#1e293b"
          emissiveIntensity={0.62}
          roughness={0.3}
          metalness={0.55}
        />
      </instancedMesh>

      {/* Draw Call 4/6: Instanced monitors, floating Intention Cards & Approval Desk beacon */}
      <instancedMesh
        ref={cardsRef}
        name="office-monitors-and-cards"
        args={[geometries.card, undefined, totalCardInstances]}
        onClick={handleCardOrBeaconClick}
      >
        <meshStandardMaterial
          color="#ffffff"
          emissive="#334155"
          emissiveIntensity={0.95}
          roughness={0.22}
          metalness={0.25}
          transparent
          opacity={0.86}
        />
      </instancedMesh>

      {/* Draw Call 5/6: Instanced 3D Skill Wall tiles projected from wallTiles() */}
      {model.skillWall.tiles.length > 0 && (
        <instancedMesh
          ref={skillWallRef}
          key={`skill-wall-${model.skillWall.tiles.length}`}
          name="office-skill-wall-tiles"
          args={[geometries.skillTile, undefined, model.skillWall.tiles.length]}
          onClick={handleSkillTileClick}
        >
          <meshStandardMaterial
            color="#f8fafc"
            emissive="#1e293b"
            emissiveIntensity={0.78}
            roughness={0.28}
            metalness={0.32}
          />
        </instancedMesh>
      )}

      {/* Draw Call 6/6: Instanced gliding work packets along deterministic spline paths */}
      {model.packets.length > 0 && (
        <instancedMesh
          ref={packetsRef}
          key={`packets-${model.packets.length}`}
          name="office-work-packets"
          args={[geometries.packet, undefined, model.packets.length]}
        >
          <meshStandardMaterial
            color="#ffffff"
            emissive="#38bdf8"
            emissiveIntensity={1.15}
            roughness={0.18}
            metalness={0.2}
          />
        </instancedMesh>
      )}
    </group>
  );
}
