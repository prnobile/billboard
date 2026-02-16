---
purpose: Config options for all chart type / location combinations
---

## Shared Config

Available on all chart types unless noted otherwise.

| Option | Type | Terminal Default | Browser Default | Description |
|--------|------|-----------------|-----------------|-------------|
| x_field | string | first column | `"label"` (bar), `"x"` (others) | X-axis / category column |
| y_field | string | second column | `"value"` (bar), `"y"` (others) | Y-axis / value column |
| title | string | `"{y_field} by {x_field}"` | none | Chart title |
| x_label | string | x_field name | x_field name | X-axis label |
| y_label | string | y_field name | y_field name | Y-axis label |
| color | string | `"blue"` | `"#4fc3f7"` | Fill color (terminal: plotext name, browser: hex) |

## Chart-Specific Config

Options unique to specific chart types, in addition to shared config above.

### histogram

| Option | Type | Terminal Default | Browser Default | Description |
|--------|------|-----------------|-----------------|-------------|
| value_field | string | — | `"value"` | Column to bin (browser uses this instead of x/y_field) |
| bins | integer | `15` | `20` | Number of bins |

Histogram ignores x_field. Terminal uses y_field for the value column.

### line

| Option | Type | Location | Default | Description |
|--------|------|----------|---------|-------------|
| marker | string | terminal | `"braille"` | Plotext marker style |
| line_width | number | browser | `2` | Stroke width |

### scatter

| Option | Type | Location | Default | Description |
|--------|------|----------|---------|-------------|
| marker | string | terminal | `"braille"` (string x) / `"hd"` (numeric x) | Plotext marker style |
| point_size | number | browser | `5` | Point size (scaled ×15 internally) |
| tooltip_fields | array | browser | none | Additional columns in tooltip |

### area (browser only)

| Option | Type | Default | Description |
|--------|------|---------|-------------|
| fill_opacity | number | `0.5` | Opacity of filled area (0–1) |

### pie (browser only)

Uses `label_field` instead of x_field (also accepts `name_field` or `x_field`).
Uses `value_field` instead of y_field (also accepts `y_field`).
Defaults: `"label"` and `"value"`. No x_label/y_label.

### icicle (browser only)

| Option | Type | Browser | Description |
|--------|------|---------|-------------|
| hierarchy_levels | array | **required** | Column names defining hierarchy |
| value_field | string | **required** | Column for leaf values |

Icicle does not use shared config (x_field, y_field, etc.).

Note: Terminal support is in development. Only browser rendering is currently available.

### heatmap (browser only)

| Option | Type | Default | Description |
|--------|------|---------|-------------|
| x_field | string | first column | X-axis category column |
| y_field | string | second column | Y-axis category column |
| value_field | string | last numeric column | Cell value column |
| x_label | string | x_field name | X-axis label (tooltip) |
| y_label | string | y_field name | Y-axis label (tooltip) |

Heatmap does not use shared color option. Color scale is fixed: yellow → orange → red.
