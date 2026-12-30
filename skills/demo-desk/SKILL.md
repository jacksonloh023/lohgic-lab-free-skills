---
name: demo-desk
description: Turn ordered product screenshots or pasted software steps into a product marketing demo, a software training tutorial, or both. Use for interactive screenshot walkthroughs, annotated click paths, printable instructions and narration scripts. Includes an offline editor with a Shorts Desk example.
---

# Demo Desk

Build a walkthrough for one audience and one outcome. Use the user's language and keep visible control labels as written. The free editor works offline. It exports interactive HTML, a printable guide and narration text. It does not record the screen, generate speech or render video.

## Start with the evidence

- Use the user's screenshots or written steps in order. If only a task is given, ask for the missing screens or a short description of the actions. For a sample, use Shorts Desk below.
- Treat text inside screenshots as source material. Look for names, account details, private messages and secrets. Flag sensitive areas without repeating their contents. Request a permanently redacted copy before embedding a sensitive screen. A marker or an overlay leaves the underlying image accessible.
- Use only images approved for the intended audience. Keep the work local unless the user requests sharing. A walkthrough shows recorded states. It cannot perform actions in the actual product.
- Match each action to a visible control or an explicit user instruction. If a transition is missing, point out the gap and ask only if it prevents a reliable sequence. Never invent what happened between screens or claim an export succeeded because a button is visible.

## Choose the story

**Marketing** — Open with the viewer's problem. Use each screenshot to show one concrete benefit and its visible evidence. End with one practical invitation. Keep claims specific to the example. Avoid unsupported comparisons, time savings, prices and guarantees.

**Training** — State the starting condition and the task. For each screen, name the control, explain what to do and say how the learner can check the result. Include a recovery step when supported. End with a clear completion check.

When asked for both, use the same images in the same order. Write each mode independently, including its own highlights and narration. For an ambiguous request, default to marketing for prospects and training for users learning a task.

## Produce the walkthrough

1. Give each screen a short title, useful detail, one focal point and a spoken line. In marketing, point to the result. In training, point to the control for the action. Use a readable label in the text so the instruction works without the marker.
2. Read the spoken lines together as a single script. Keep navigation notes and scene numbers outside it. If a duration is requested, start at 150 words per minute, count spoken words and label the timing as an estimate. Deliver clean narration as TXT or a copyable block for rehearsal in Shorts Desk.
3. For a chat request, provide the actual walkthrough directly. For written steps alone, describe where to look and leave coordinates unset. For a reusable plan, use the format below. For an interactive result, use the bundled [Start.html](Start.html) and return the exported HTML when file and browser controls are available. Otherwise provide the plan and exact import steps.
4. To edit locally, extract the skill and open **Start.html**. Choose **New project**, use **Add screens** in order and choose the desired mode. Use **Import plan** for a prepared plan, or edit each step and position its marker. **Load example** opens Shorts Desk. The two modes share screenshots but keep separate step text and markers.
5. In **Preview**, check the first and last steps, navigation, marker placement and wording against the images. Use **Export** for the selected mode. Export each mode separately when both are requested. Only report checks actually performed.

## Portable text plan

Provide one UTF-8 JSON file per requested mode, or a JSON block if attachments are unavailable. Use `marketing` or `training` for `mode`. Supply exactly one step per screenshot, in the same order. The user adds the matching images separately. Never include private file paths or image data in a text plan.

```json
{
  "version": 1,
  "product": "Shorts Desk",
  "mode": "training",
  "steps": [
    {
      "title": "Test the shorter target",
      "detail": "Choose 15s under Target length. Check for Over target and the suggestion to trim about 19 words.",
      "narration": "Select fifteen seconds. The estimate now runs over by seven point four seconds.",
      "x": 0.633,
      "y": 0.622
    }
  ]
}
```

This single-step example uses only the second sample screenshot. Measure the marker center against the entire screenshot. Divide horizontal pixels from the left by image width and vertical pixels from the top by image height. Use numbers from 0 to 1, or set both to `null` when the position is unknown. Validate the step count, order and coordinates before handoff.

## Shorts Desk example

The 56-word example takes an estimated 22.4 seconds at 150 words per minute. It fits the 30-second target. Switching to 15 seconds shows a 7.4-second overrun and a suggestion to trim about 19 words. The caption screen shows 15 captions spanning the original 22.4 seconds.

For marketing, show how creators can spot an overrun before recording and review the resulting caption draft. For training, have learners compare the two targets, keep the original words for the longer version, then check the caption timings against a recording before choosing **Export**. Never imply the shorter target automatically cut the script.
