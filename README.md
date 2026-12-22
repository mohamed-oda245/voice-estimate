# Voice note to a line-item estimate

A technician talks for twenty seconds on the lift. This turns that into one line per problem, each with a severity, a price, and a customer decision per line.

**Demo:** https://mohamed-oda245.github.io/voice-estimate/ press the button, edit the transcript, approve lines, watch the advisor rule fire above 500. Invented numbers, labelled as invented on the page.

![The demo page: a technician's note, the parsed lines and the advisor rule](voice-estimate-demo.png)

## What is here and what is not

The honest split matters more than the demo.

- **Transcription is not here.** Turning recorded speech into text is a separate step, and a free one exists (Whisper runs on CPU). It is deliberately not wired in, so the demo starts from text.
- **Structuring is here, and it is rules, not a model.** A part vocabulary and a price book decide the line and the price; the technician's own words decide the colour: worn, leaking, cracked, broken are red, due and soon are yellow, fine and checks out are green. If the technician describes a fault in words the vocabulary does not hold, the line is dropped rather than guessed at.
- **That is the key blocker.** Doing this properly, where any phrasing becomes a correct line, needs a model, and a model needs a key we do not hold. The README says so instead of pretending the rules are the product.

## Rules

- One line per part. The same part mentioned twice appears once.
- A part not in the vocabulary is ignored, never priced at zero.
- Green lines are never billable.
- Nothing is charged until the customer approves that line.
- The total above 500 puts every approved line into advisor review before the customer sees it.
- A declined line sets a callback thirty days out.
- One nudge forty-five minutes after the estimate, never a second.

## Evidence

```
python3 -m unittest test_parser -v     # 17 tests, all passing
```

## What it does not do

- It does not listen to audio.
- It does not understand arbitrary phrasing; it matches a vocabulary.
- Prices come from an invented price book, not from a supplier.
- It sends nothing to the customer; approval here is on screen.
- It has no vehicle history, so "declined in March, now leaking" is out of reach without the workshop's system.

## Licence

MIT, Copyright (c) 2026 Mohamed Ouda. See `LICENSE`.
