# Visual styles

How the picture is made. **Tell** is what must be visible, or the style is only claimed.

## Print

| Style | Tell | Build it with |
| --- | --- | --- |
| Risograph | two or three spot inks, overlap mixes, slight misfit, grain | multiply layers, 1-3 px offset |
| Screen print | flat inks, hard edges, thick colour | 3-5 flat shapes, no gradient |
| Halftone | tone made of dots in a turned grid | dot size from brightness |
| Linocut | white cuts in black, angular, tool marks | dark ground, cut lines |
| Woodcut | rough contour, grain runs through black | SVG with uneven edges |
| Engraving | tone from parallel swelling lines | line width from brightness |
| Etching | fine free lines, plate edge, warm paper | thin strokes, cross-hatching |
| Lithograph | crayon grain, soft tone, few colours | textured brush |
| Letterpress | pressed type, uneven ink | inner shadow, slight noise |
| Cyanotype | white shape on Prussian blue | silhouette, one blue |
| Photocopy | black and white, dirt, burnt contrast | threshold, noise |
| Newsprint | grey paper, coarse dots, thin columns | halftone, warm grey |
| Overprint | transparent inks make a third colour | `mix-blend-mode: multiply` |
| Duotone | shadows one ink, lights another | gradient map |

## Drawing and painting

| Style | Tell | Build it with |
| --- | --- | --- |
| Ink wash | one black in many dilutions, empty paper | real brush scans |
| Watercolour | pigment edge, bleeding, paper white | photo or painted source |
| Gouache | matt opaque shapes, soft edge | flat shapes, slight texture |
| Oil impasto | visible strokes with relief | painted source or render |
| Pastel | dusty edge, paper tooth | grainy brush |
| Charcoal | smudged blacks, wiped lights | grain, soft edge |
| Pencil sketch | construction lines left in | thin strokes, varying weight |
| Ballpoint | blue hatching, pressure marks | one blue, dense lines |
| Marker | streaks, overlap darkens | multiply strokes |
| Pointillism | pure dots mix in the eye | coloured dots, no line |
| Cross-hatching | crossed lines make the tone | layers by brightness |
| Ligne claire | even outline, flat colour, no hatching | one stroke width |
| Botanical plate | one specimen, white ground, labels | line drawing, small captions |
| Fresco | matt, chalky, cracks | muted colour, texture |
| Illumination | gold, initials, dense margins | ornament frame |
| Airbrush | seamless gradient, chrome, star glints | smooth gradients, hard masks |

## Comic and animation

| Style | Tell | Build it with |
| --- | --- | --- |
| Cel shading | two or three flat tones, outline | posterise plus edge |
| Screentone manga | black, white, dot tones, speed lines | dot pattern, no colour |
| Underground comic | wobbly hatching, crowded panels | hand-drawn source |
| Rubber hose | tube limbs, pie eyes, bouncing | simple original figures |
| Limited animation | few poses, graphic backdrops | flat shapes, held frames |
| Rotoscope | drawn over real motion, trembling line | redraw every second frame |
| Cut-out animation | flat paper parts with joints | layered shapes, small shadow |
| Claymation | fingerprints, soft lumps, stepped motion | 3D or photo, 12 frames a second |
| Stop motion | small jumps, real objects | photo sequence |
| Motion comic | still panels that slide and zoom | parallax layers |

## Digital and 3D

| Style | Tell | Build it with |
| --- | --- | --- |
| Pixel art | visible grid, small palette, no blur | low resolution, `image-rendering: pixelated` |
| 1-bit dither | only black and white, ordered pattern | Bayer matrix |
| ASCII | picture made of characters | monospace grid |
| Low poly | visible facets, flat shading | few triangles |
| Early console 3D | wobbling textures, fog, blocky | low-res textures, no filter |
| Voxel | cubes as building blocks | cube grid |
| Wireframe | only edges, no surface | lines on dark ground |
| Early CGI | plastic spheres, checker floor, hard mirror | simple ray tracing |
| Isometric | parallel edges, small worlds | SVG at 30° |
| Flat design | plain shapes, no light | solid fills |
| Skeuomorphism | copies real material and light | photo textures, highlights |
| Neumorphism | shapes pressed from one surface | paired shadows; weak contrast, check it |
| Glassmorphism | frosted panel over a picture | backdrop blur over real content |
| Claymorphism | puffy rounded volumes | inner and outer shadow |
| Vector ornament | tendrils, rings, bright flat layers | SVG paths |
| Generative | rule visible, never twice the same | code with a seed |
| Glitch | broken blocks, channel shift | rare and short; never over text |
| Datamosh | motion smears the wrong pixels | video only |
| Point cloud | object made of scan points | points with depth fade |

## Photo and film

| Style | Tell | Build it with |
| --- | --- | --- |
| Black-and-white film | grain, deep blacks, light bleeding | contrast curve, grain |
| Instant film | square, white border, milky blacks | faded curve, border |
| Disposable camera | flash, date stamp, tilted | hard flash, warm cast |
| Super 8 | jitter, dust, warm, rounded gate | grain, slight shake |
| VHS | colour smears sideways, lines, tracking noise | channel offset, scanlines |
| Early digicam | hard flash, noise, blown whites | low resolution, blue cast |
| Webcam | low light noise, blocky, screen glow | compression, low frame rate |
| Security camera | high corner, time code, grey | wide angle, low contrast |
| Infrared | white leaves, dark sky | channel swap |
| Thermal | heat as false colour | gradient map |
| X-ray | inverted, transparent layers | negative, blue tint |
| Double exposure | two pictures in one outline | screen blend, silhouette mask |
| Long exposure | light trails, smooth water | real photo |
| Tilt-shift | narrow sharp strip, toy world | blur top and bottom |
| Photogram | white shadows of objects | silhouettes on black |
| Solarisation | partly reversed tones, dark edge | reversed curve |
| Light painting | drawn lines of light in the dark | long exposure |

## Material and craft

| Style | Tell | Build it with |
| --- | --- | --- |
| Paper cut | layered paper, small shadows | stacked shapes |
| Origami | folds, facets, one sheet | triangles, two tones |
| Embroidery | thread direction, stitches | short strokes on weave |
| Cross-stitch | crosses on a grid | grid of small x |
| Mosaic | tiles with joints | cells, varied tone |
| Stained glass | black leads, glowing colour | thick outline, bright fills |
| Neon tube | bent glass, dark mounts, wall glow | line with core and halo |
| Blueprint | white lines on blue, dimensions | one stroke, grid |
| Technical drawing | sections, arrows, exact weights | SVG, three weights |
| Marbling | swirled inks on water | flow field |
| Graffiti | outline, fill, drips, wall | hand-lettered source |
| Stencil | bridges in letters, overspray | mask, soft edge |
| Knit | V-shaped stitches | tile pattern |
| Enamel sign | thick glossy colour, chips, screws | bevel, small highlights |
| Chrome | dark horizon band, hard contrast | banded gradient or render |
| Inflatable | tight seams, highlights | 3D render |
