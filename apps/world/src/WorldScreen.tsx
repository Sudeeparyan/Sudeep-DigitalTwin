// The 3D world screen (or the 2D repo list without WebGL 2).
import { useState } from "react";
import { repoList } from "./domain/repos";
import { Fallback2D } from "./hud/Fallback2D";
import { Hud } from "./hud/Hud";
import { hasWebGL2 } from "./webgl";
import { World } from "./world/World";

const LOOK_KEY = "sdt.look";

export default function WorldScreen() {
  const [webgl] = useState(() => hasWebGL2());
  const [look, setLook] = useState<"a" | "b">(() => (readLook() === "b" ? "b" : "a"));
  if (!webgl) return <Fallback2D repos={repoList.repos} />;
  const toggle = () => {
    const next = look === "a" ? "b" : "a";
    setLook(next);
    writeLook(next);
  };
  return (
    <>
      <World repos={repoList.repos} avatarUrl={`${import.meta.env.BASE_URL}avatars/look-${look}.vrm`} />
      <Hud repoCount={repoList.repos.length} look={look} onToggleLook={toggle} />
    </>
  );
}

// Private-mode browsers can throw on storage access; the choice is just not remembered then.
function readLook(): string | null {
  try { return window.localStorage.getItem(LOOK_KEY); } catch { return null; }
}
function writeLook(value: string) {
  try { window.localStorage.setItem(LOOK_KEY, value); } catch { /* not remembered */ }
}
