# Credits

This layer is our own code. It ships nothing of the game and no file from another mod. What it owes
to others is knowledge, and that is named here.

**Burden of Command** is by Green Tree Games. Luke Hughes gave written permission for an
accessibility layer.

**NVDA controller client** — the DLL in the folder `nvda` is NV Access's, under the LGPL; its licence
text is next to it.

**OCRia-nano 1.5** — the models in `ocria/ocria-nano` that read the text on the game's pictures
are by LlamaIndex, Inc., from https://huggingface.co/llamaindex/OCRia-nano. Two files that find tables
are left out; nothing else is changed. They are not open source: the licence in that folder comes with
them, and the restrictions of its paragraph 5 and Attachment A bind everyone who uses them, so no use
by a company above two million dollars of revenue or funding except for personal use or research, and
none in a product that competes with LlamaIndex. LlamaIndex does not endorse this layer.

**What runs those models** lies in `ocria`, with the licences beside it in `licences`: LiteParse,
by LlamaIndex, under the Apache License 2.0; ONNX Runtime, by Microsoft, under the MIT License; and
PDFium, by the PDFium Authors.

**How a battlefield can be played without sight** was learned by reading four mods that already do
it. No code was taken.

- The Unseen Banner, for Battle Brothers, by aefren — a hex cursor on one key per neighbour, one
  key that acts on the cursor's hex, and the order of what one hex says.
- Civ V Access, for Civilization V, by Rashad Naqeeb — cursor, surveyor and scanner on a hex map,
  target mode with a preview, and the rule never to compute what the engine already knows.
- Squadsight, for XCOM: Enemy Unknown, by Berenion — reach, cover and exposure spoken on every
  step, and sightings gathered into one line.
- RimWorld Access, by Shane Earley and Aaron Ramirez — the scanner in categories sorted by
  distance, and an invalid target that explains itself.

The list of blind-accessible games kept by ChristendomStrategist on GitHub is where these were
found.

**The workbench bridge** took three ideas from Eluvian MCP, the test bench for Dragon Age: Origins
by Whocares66-Dev: an event log with a cursor, waiting for the event one expects instead of
sleeping, and starting and stopping the game from the client. No code was taken.
