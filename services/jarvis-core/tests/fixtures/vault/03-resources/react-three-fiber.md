---
title: React Three Fiber performance
type: resource
status: active
tags: [3d, webgl]
created: 2026-08-30
updated: 2026-08-30
visibility: public
---
# React Three Fiber performance

- Keep draw calls under about 100 on phones: merge static meshes and use instancing for repeated objects.
- Never call setState inside useFrame; mutate refs instead.
- Use `drei`'s `<PerformanceMonitor>` to lower the pixel ratio when frames drop.
- Bake lighting into textures for static scenes.
