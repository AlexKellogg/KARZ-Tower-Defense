# Map assets and editing

All maps use a 20x12 grid with 48px tiles (960x576). Artwork and gameplay logic are separate:

- `maps/*.png`: artwork used by both gameplay and map previews.
- `maps/*.tmx`: Tiled role layers, routes, and artwork references.
- `maps/*.json`: exported design layouts.
- [`maps/visual_geometry.json`](../maps/visual_geometry.json): approved artwork-aligned route, tunnel, and rectangular build-zone overrides.
- `maps/roles*.png`: Tiled role palettes.

The loader in `karz/map_runtime.py` reads Tiled data, then applies any visual geometry overrides. Placement checks the entire tower footprint and other towers. The B overlay uses the same placement bounds. Caldera uses two routes, sending two cars top then two bottom; its final bosses take one lane each.

Open the relevant TMX file in Tiled to inspect grid roles and routes. Editing a logic layer does not redraw the flattened PNG artwork. If artwork changes, inspect routes, tunnel mouths, build bounds, and map-selection previews together.

## Export tools

From the repository root:

```powershell
python -m tools.export_map
python -m tools.export_canyon_map
python -m tools.export_razorback_map
python -m tools.export_caldera_map
```

These commands regenerate their TMX/JSON layouts from the original approved grids and **overwrite those exported files**. They are not required to play. Do not run them to apply a small manual edit. They preserve artwork and do not overwrite `visual_geometry.json`; active overrides can therefore differ from the original exported grid.

Map layout and design: Reagan Moore.
