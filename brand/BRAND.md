# Marmalade brand assets

Logos, colours and descriptions for anyone writing about Marmalade, linking to it or listing it in a
directory. Marmalade is an open source tool that shows which brands AI assistants recommend to your buyers.

## Name

Write it as Marmalade, with a capital M, in running text. The wordmark in the logo is lower case.

## Logo

The mark is a jar with its label showing, because the tool keeps every answer in a file you can open. The
three lines on the label are also the ranked list the tool gives you. The wordmark is drawn as shapes, so
there is no font to load. In the full logo the jar is as tall as the small letters and stands on their
baseline, so it reads as one more letter.

| File | Use |
| - | - |
| `logo.svg` | Mark and wordmark in Marmalade orange. Works on light and dark. |
| `logo-mono.svg` | The same in `currentColor`, for one-colour print or a tinted surface. |
| `logo-mark.svg`, `logo-mark-mono.svg` | The jar alone. |
| `banner-light.svg`, `banner-dark.svg` | README header, 1280 by 320. Under 560 px wide it swaps to a larger layout. |
| `social-preview.png` | 1280 by 640 share image: ink on a field of orange. Source in `social-preview.svg`. |
| `favicon.svg`, `favicon-32.png` | Tab icon. |

- Keep the mark and the wordmark in one colour: orange, ink or paper.
- Leave clear space of half the jar's width on every side.
- The smallest sizes are 16 px for the jar and 20 px tall for the full logo.
- Do not rotate it, outline it, add a shadow or a gradient, or retype the wordmark in a font.

Use the logo to link to Marmalade or to write about it, not in a way that suggests Marmalade made or
endorses your product.

## Colour

One brand colour, with ink and paper.

| Name | Hex | Use |
| - | - | - |
| Marmalade | `#E26F00` | The logo, fills, rules, large type |
| Peel | `#A84A00` | Small orange text on a light page |
| Ink | `#1C1410` | Text on light, and everything on an orange field |
| Paper | `#FFF8EB` | Text on dark, warm surfaces |

Measured contrast (WCAG 2):

| Pair | Colours | Ratio | Good for |
| - | - | - | - |
| Marmalade on white | `#E26F00` on `#FFFFFF` | 3.23:1 | logo and large type only |
| Marmalade on night | `#E26F00` on `#0D1117` | 5.86:1 | any size |
| Ink on marmalade | `#1C1410` on `#E26F00` | 5.62:1 | any size |
| Ink on white | `#1C1410` on `#FFFFFF` | 18.15:1 | body text |
| Paper on night | `#FFF8EB` on `#0D1117` | 17.91:1 | body text |
| Peel on white | `#A84A00` on `#FFFFFF` | 5.76:1 | small orange text on light |
| Muted on white | `#6A5A49` on `#FFFFFF` | 6.62:1 | secondary text |
| Muted on night | `#B9AD9C` on `#0D1117` | 8.58:1 | secondary text |

Marmalade on white is below 4.5:1, so on a light page use it for the logo and large type, and Peel for
small orange text. The report's chart colours are separate from the brand colours.

## Type

System fonts only: `-apple-system, BlinkMacSystemFont, 'Segoe UI', Helvetica, Arial, sans-serif`, and
`ui-monospace, SFMono-Regular, Menlo, Consolas, monospace` for commands and numbers. Weight 800 for
display, 600 to 700 for headings, 400 for body. The values are in `tokens.css` and `tokens.json`.

## Descriptions

| Length | Text |
| - | - |
| Tagline | Find out which brands AI recommends to your buyers. |
| One line | An open source tracker that runs on your machine for under $5 a month. |
| Paragraph | Marmalade is an AI visibility tracker. It puts your buyers' questions to ChatGPT, Gemini, Perplexity, Google AI Mode, AI Overviews, Copilot and Claude, shows who gets named, and gives you a ranked plan for what to fix. It runs on your machine and keeps every answer. |

The figure of under $5 a month is the API cost of 50 questions on six engines every week. The
[cost comparison](../docs/compare.md) has the detail.
