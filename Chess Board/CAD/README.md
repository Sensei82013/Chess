# CAD

Every 3D model of the Chess Board that isn't a PCB. **This folder and the Fusion
project "Chess Board" are the same tree**: each `.step` here is a Fusion design in
the same folder with the same name, kept in step by the ChessPieceSync add-in
(`tools/fusion/ChessPieceSync/`). PNG, JSON and README files and `_sync/` stay local.
**STEP only, no STL** (user, 2026-11-22): Bambu Studio makes its own meshes when
printing. The coarse meshes the preview renders need live in `Chess Board/_build/`.

```
CAD/
├── Pieces/          the self-moving pieces, one folder each (Pawn/ so far; see its README.md)
├── Board/           the base under the tiles (carved-wood, PLA test print): 4 quadrants + assemblies
├── Concepts/
│   ├── Pieces - component style (parked)/   the first piece design, with all its requirements (README.md)
│   ├── Pieces - tech/, Pieces - classic-wood/, Pieces - organic/   parked styles (Short, Standard, Tall)
│   ├── Hub link/                    hub link + inner support sketch
│   └── Base 9-piece split (old)/    the base before it was split into 4 quadrants
├── Test Parts/      fit and function test prints
└── _sync/           Fusion sync request, state and log (local only)
```

Everything here is generated: change the generator in `tools/` (folders come from
`tools/paths.py`), not the files. Rebuilds:

- pawn: `tools/make_robot_pawn.py` (FreeCAD) then `tools/render_robot_pawn.py`
- parked pieces: `& "Chess Board\tools\run_make_piece_bodies.ps1"`
- base: `& "Chess Board\tools\run_make_base.ps1"`
- hub sketch: `tools/make_hub_sketch.py` (FreeCAD) then `tools/render_hub_sketch.py`

The two run scripts ask Fusion to sync when they finish (`-NoFusion` skips that).
