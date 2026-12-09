# RouterB design

RouterB uses a road-atlas layout with warm paper, forest-green routes, and rust-colored fuel markers.

- **Type.** Space Grotesk for headings and values. Manrope for fields, controls and detail text. Both fonts are bundled locally.
- **Color.** Paper `#f7f5ee`, panel `#fffdf8`, text `#182b25`, muted text `#4e6158`, divider `#d8dfd4`, route green `#135947`, and marker rust `#9c3c23`.
- **Layout.** A narrow trip form sits beside the map. Fuel totals and station rows sit directly below the map. Under 730px, the form and results stack in a single column.
- **Interaction.** Numbered markers and fuel rows share the same selection. Zoom controls remain on the map, scroll-wheel zoom stays off, and status and error messages are visible in context. Changes are immediate with no decorative motion.
