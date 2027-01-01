# MetroBloom brand: the Bloom Line

Metro plus bloom. Every page balances on one centre line, like a flower or a station sign.

## Signature parts
- **The headline:** one huge white line on orange, home page only, never covered by anything. The plant group stands below it.
- **The flower:** eight white petals that open on orange while the page loads, once per visit.
- **Real plants:** photographs for everything on sale, no drawings. Whole plant, camera level, soft light.
- **True height:** on the plant page, the plant is shown to scale under a line at 165 cm, a person's height.
- **Metro line:** one station per step, for order tracking and the manager's order stages.
- **One corner:** 8px on every button, field and choice. Pictures and panels are square.

## Photos
The 13 photos in `photos/pexels/` are stand-ins under the Pexels licence, which does not allow their use in a trademark or logo. File names are Pexels photo numbers. Replace every one with a photo of the plant the shop really sends. `tools/crops.py` makes the site's sizes.

The home page group is AI-made (ChatGPT, original in `photos/hero/`, site sizes from `tools/hero.py`). Never use it, or any AI picture, as the photo of a plant for sale.

## Colour
| Name | Value | Use | Contrast on white |
|---|---|---|---|
| Orange | `#FF5500` | Home page top, main button, metro line, things needing attention | 3.21 (never as text) |
| Ink | `#14110F` | Text | 18.8 |
| Ink 2 | `#4D4845` | Secondary text | 9.02 |
| Ink 3 | `#6B6561` | Hints, disabled text | 5.74 |
| Track | `#8A8580` | Steps not reached, ordinary chart bars | 3.65 |
| Rule | `#DDDFDF` | Divider lines | decorative |
| Ground | `#F4F5F5` | Panels | decorative |
| Alarm | `#A3123F` | Errors, reject | 7.73 |

- White text on orange only at 20px bold or larger (3.21 passes the large-text rule, which needs 3). Smaller text goes on white. Every other colour comes from the photos.
- Red and green are hard to tell apart for some people (measured difference 4.6; under 8 is easy to confuse), so there is no green status and every status has a word.
- `#F97316` was dropped: it is a stock framework orange, and white on it is only 2.80.

## Type
Anek Latin (Ek Type, India; SIL Open Font License), one variable font. Kannada and Malayalam versions exist for later.
Headlines are weight 800 at 75% width. Everything else is normal width.
Sizes and line heights: 12/16, 14/24, 16/24, 20/24, 24/32, 32/40, 40/48, 56/64. Staff screens use 12 to 32, plus one headline figure.

## Layout
- Spacing in multiples of 8. 4 is allowed only inside a component.
- Controls are at least 48px high. One main (orange) button per screen.
- Tables become two-column cards below 1024px.

## Words
Say the real thing: times, prices, places. No slogans, badges, invented reviews or numbers.
