# Building CAD training tasks from open datasets

Status, 2026-12-20: Step 1 is done for a first set of 100 parts. Steps 2 to 6 have not started. No training code has changed and no GCP credit has been spent.

## Recommendation

Build the training tasks from **CADmium**, the DeepCAD parts stored as sketch and extrude steps. Convert each part to a FreeCAD PartDesign model, then write the task text and the drawing from that model. Use **CADQuarry** as a second source for held-out tests.

Do not start from a dataset that has only images. An image gives the grader nothing to compare against. The reverse direction works: given a solid, we can draw the image.

## How cad-bench tasks are built

Each of the 100 tasks starts from a finished PartDesign model. The model is the hidden answer, and everything the agent sees is derived from it.

| Type | Tasks | The agent sees | The agent submits |
|---|---:|---|---|
| Create | 30 | A description and a parameter list | One `.FCStd` file |
| Create and edit | 30 | A base part, its parameters, and an edit | A base file and an edited file |
| Image to CAD | 40 | One engineering drawing with labelled dimensions | One `.FCStd` file |

- The 40 image tasks use dimensioned three-view drawings, not photos or shaded renders. Every size needed to rebuild the part is printed on the sheet.
- The 130 reference models use mostly pockets (352), pads (261), and revolutions (48). The median part has 38 faces and the largest has 266.
- The median task lists 22 to 30 parameters, depending on the type.

## How the gNucleus verifier scores a part

The reward is the harmonic mean of a geometry score and a spec score. If either is 0, the reward is 0. For create-and-edit tasks, the base and edited files are scored separately and combined the same way.

**Checks that set the geometry score to 0:**

- The file does not have exactly one PartDesign body with exactly one solid.
- The solid comes from imported or baked geometry instead of PartDesign features. This check also applies to the reference file.
- A side of the bounding box is off by 10% or more.
- The face count or the vertex count differs from the reference by more than 50%.

**Geometry score, when those checks pass:**

| Signal | Share of the property score | Full marks | Zero |
|---|---:|---:|---:|
| Volume | 35% | 0.1% error | 1% error |
| Surface area | 35% | 1% error | 10% error |
| Principal moments | 20% | 1% error | 10% error |
| Area per surface type | 10% | 1% error | 10% error |

The property score is then multiplied by a position factor between 0.5 and 1. That factor compares the centers of the faces and falls quickly: a worst-case offset of 0.1 mm scores 0.9, and 1 mm scores 0.35. The distance is in millimetres, so large parts are punished more than small ones for the same percentage error.

**Spec score.** Each listed parameter must match a measurement within 1%. Each miss costs one tenth when a task has 10 or more parameters. About 86% of cad-bench parameters use the older check, which looks for the closest plausible value anywhere in the model. It can pass a wrong part that happens to contain the right number.

### The verifier gives little partial credit

I damaged 56 converted multi-feature parts and scored them with the verifier's geometry score and with IoU, the shared volume divided by the combined volume.

| Mistake | Verifier geometry score | IoU |
|---|---:|---:|
| Last feature missing | 0.19 (exactly 0 for 32 of 56 parts) | 0.81 |
| 1% too big | 0.43 | 0.94 |
| 3% too big | 0.20 | 0.83 |
| 8% too big | 0.11 | 0.68 |

GRPO learns from differences between attempts at the same task. Under the verifier, many half-right attempts tie at 0. Published image-to-CAD work, such as [Ortho2CAD](https://arxiv.org/pdf/2607.08891) and [ConCAD](https://arxiv.org/pdf/2609.34494), trains on IoU instead.

IoU alone is easy to exploit, because a plain block already overlaps most plates. The training reward below corrects for that.

## Can we use a dataset of only CAD images?

No, for three reasons:

1. **There is no answer to grade against.** The verifier needs a reference solid. Rebuilding that solid from the image is the task itself.
2. **Most images have no scale.** A render without dimensions cannot tell the model whether a plate is 50 mm or 500 mm long. The verifier returns 0 at 10% error.
3. **We do not need them.** FreeCAD's `TechDraw` module projected front, top, and right views of one of our parts without a display. We can add dimension labels from the known parameters.

An image dataset is usable only when each image comes with its solid or its construction steps.

## Open datasets compared

| Dataset | Size | What each part has | License | Use |
|---|---:|---|---|---|
| [CADmium](https://huggingface.co/datasets/chandar-lab/CADmium-ds) | 135,270 | Sketch and extrude steps, generated text | Paper says MIT. The dataset card has no license | **Main training source** |
| [CADQuarry](https://huggingface.co/datasets/jacobjennings/cadquarry) | Up to 100,000 | CadQuery code, STEP, 8 renders, real mm sizes, parameter ranges | CC0 data, Apache 2.0 code | **Held-out test, later edits** |
| [CADEvolve](https://huggingface.co/datasets/kulibinai/cadevolve) | About 8,000 generators, 1.3M scripts | CadQuery code | Apache 2.0 | Later, for harder shapes |
| [CAD-Coder](https://huggingface.co/datasets/gudo7208/CAD-Coder) | 250,031 rows | Text and CadQuery code | Apache 2.0 | Skip. The rows I saw use the same normalized DeepCAD-style shapes |
| [Text2CAD](https://huggingface.co/datasets/SadilKhan/Text2CAD) | Not checked | DeepCAD text, sequences, images | CC BY-NC-SA 4.0, gated | Skip. CADmium covers it |
| [Fusion 360 Gallery](https://github.com/AutodeskAILab/Fusion360GalleryDataset) | About 8,600 | Human sketch and extrude steps | Non-commercial research only | Skip for now |
| [ABC](https://deep-geometry.github.io/abc-dataset/) | About 1M | STEP and mesh, no steps | Copyright stays with each creator | Skip |

**License risk.** DeepCAD's repository is MIT, but its parts come from public Onshape documents. The ABC dataset, which uses the same source, says that the creators keep the copyright. Private research use is lower risk. Check the terms before you publish the tasks or a trained model. CADQuarry has no such problem.

**Keep out of training.** gNucleus also publishes `cad-gen-freecad-bench`, `-v2`, and `-v3`. Those are the benchmark. Third-party cad-bench agent runs on Hugging Face are excluded for the same reason.

## What the prototype showed

I sampled 200 CADmium parts and rebuilt them as PartDesign models at 100 mm per unit.

- **160 of 200 (80%) became one valid solid.** Each took about 0.04 seconds.
- **30 of the 40 failures have sketches with separate faces.** Those often produce several solids, which cad-bench does not allow. Drop them.
- **The grader behaves correctly on the results.** All 60 parts I scored got 1.0 against themselves and 0 against a different part.
- **The parts are simple.** 117 of 200 use a single extrusion, and the median converted part has 8 faces. cad-bench's median is 38.
- **The rotation order is settled.** CADmium stores the angles as z, y, x of the world-to-sketch rotation. This rule matched all 36,322 parts compared with the original DeepCAD files. The more obvious x, y, z reading matched only 14,658.

CADQuarry needs a different route, because its CadQuery programs do not map directly to PartDesign:

- 59 of 60 STEP files loaded as one solid with the published volume.
- The stock verifier rejects any STEP reference. Skipping the PartDesign check for the reference only fixes that. A correct submission then scored 1.0, a baked one was still rejected, and a wrong part scored 0.
- Its text can leave out positions. One bracket's text gives the hole size but not the hole location, so we must add the missing dimensions.

## Plan

### Step 1. Convert and filter (done for 100 parts)

`scripts/cad_import.py` reads CADmium rows and writes one folder per part to `datasets/cad-import/`: `answer.py` (the gold script), `reference.FCStd`, `part.json`, and `iso.svg`. Open `index.html` there to review every part. Each part gets a random size from 20 to 200 mm, rounded to 0.01 mm.

The script keeps a part only if it meets every condition:

- Every step leaves one valid solid and changes the volume.
- A second construction from plain solids, without PartDesign, has the same volume and area.
- The smallest side is at least 2 mm, and no edge, face width, or step is under 0.5 mm.
- It has no hidden cavity.
- It is not a resized copy of a kept part or of any of the 130 cad-bench references.

The 0.5 mm rule matters. In the first run, rounding left 0.01 mm slivers in some parts.

Results for the 100 parts:

| Check | Result |
|---|---|
| Gold script, run again and graded | 1.0 for all 100 |
| A different part | 0 for all 100 |
| Extrusion depths 3% too big | Mean 0.33, maximum 0.86 |
| Last step missing (60 multi-step parts) | Mean 0.11, maximum 0.48 |
| Same solid as the original DeepCAD part | 91 of 100 |

These are geometry scores from the cad-bench verifier. Of the other nine parts, one could not be rebuilt from the original file. Most of the rest differ because CADmium changed the data. For example, it drops the second depth of a two-sided extrusion. This does not make a task unfair, because the reference and the text come from the same steps.

### Step 2. Write the task text

Generate the text from the construction steps with a template. State every sketch coordinate, depth, and plane in millimetres. Do not use CADmium's own text as the spec, because a language model wrote it and an error there would make the task unfair.

Use CADmium's text for style only. A model may reword the template later, but a task is kept only if every number survives.

Sort tasks into three levels: one extrusion, two or three steps, and four or more steps.

### Step 3. Add drawing tasks

Render three-view drawings with `TechDraw` and print the dimensions from the construction steps. Qwen3.5 has a vision encoder, so it can take these images. Do this after the text tasks work, because small models may fail at reading the drawing and hide what they know about FreeCAD.

### Step 4. Change the training reward only

- **Evaluation** keeps the unmodified cad-bench verifier.
- **Training** uses `0.5 × verifier + 0.5 × adjusted IoU`. The adjustment subtracts what a plain bounding box would score: `max(0, (IoU − box IoU) / (1 − box IoU))`.
- The one-body, one-solid, and PartDesign checks still set the training reward to 0.

The equal weights are a starting guess. Test them on the baseline rollouts before any training.

### Step 5. Check the tasks before using them

| Check | Pass condition |
|---|---|
| Gold script | Scores at least 0.95 on every task |
| Second construction of the same part, on 50 tasks | At least 0.95 |
| Bounding box, 3% too big | At least 0.2 below gold in the training reward |
| Last feature missing | Below gold in the training reward |
| Text completeness, 20 tasks | A strong model rebuilds the part from the text alone |
| Overlap with cad-bench | No matches |

### Step 6. Use the sets

| Set | Source | Tasks | Purpose |
|---|---|---:|---|
| Train | CADmium | 1,500 | SFT on gold scripts, then GRPO |
| Development | CADmium, separate parts | 100 | Pick checkpoints |
| Held-out A | The 10 existing families | 100 | Known-good grading |
| Held-out B | CADQuarry, STEP references | 100 | Different source and style |
| External | cad-bench text tasks | 60 | Final report only |

This changes one part of the approved study. The 10 hand-written families move from training to testing, because CADmium has more variety. The rest of the $70 plan stays the same: the baseline comes first, and training starts only if at least 30% of task groups have mixed scores.

## Not checked

- I sampled 200 CADmium parts and 60 CADQuarry parts, not the full sets.
- I did not run the CADQuarry or CADEvolve programs, only read them and loaded STEP files.
- I did not read the Onshape terms.
- Nobody has tested whether the template text is clear enough for a model. Step 5 does that.
