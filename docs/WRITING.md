# Writing rules

These rules cover every text of Resolvent: the window, tips, the report, the installer, documents, code comments and commit messages. `python tools/check_writing.py` finds the patterns a program can find. A person reads the rest. The rules come from the owner's own writing instructions.

## Voice

- Write like a service manual for a technically fluent reader. State facts and actions.
- Address the reader as "you" only in instructions. Leave out "I", "we" and any mention of an assistant.
- Give numbers, names and units in place of adjectives.
- Give no praise, reassurance or motivation. Say that something is normal only when the reader would otherwise think it is broken.
- US spelling, sentence case, and digits for counts.

## Sentences

- Put one idea in each sentence. Most stay under 25 words.
- Use the active voice, and keep the subject close to its verb.
- Use prepositions in place of stacked nouns: "the time to connect to the server".
- Do not hang an explanation on a comma ("Prefer X, because Y", "A does B, so C"). Give the second thought its own sentence when it stands alone. Keep "because" and "so" where the link is the point.
- Hedge once, where the uncertainty is real, and say what it rests on.

## Texts in the window

- A tip has at most 3 short sentences. Each starts on its own line. `theme.lines()`, `Para`, `ToolTip` and `Help` do this.
- A label names a thing ("Median lookup time") or an action ("Start test").
- For a control, say what it does: "Copies the table with every row." Do not promise a gain.
- One word per meaning. The manual's first table has the words: server, resolver, DNS provider, lookup, burst, tied.

## Shapes to avoid

| Shape | Example | Instead |
| --- | --- | --- |
| Contrast for effect | "It's not X, it's Y", "X, not Y", "not just X but Y" | State the fact. Give evidence when a wrong belief needs correcting. |
| Two phrases with a comma | "Fast setup, clean results", "Step 3, 10 minutes" | Give it a verb or a preposition: "Step 3 takes 10 minutes". |
| Mirrored clauses | "Fast to set up, easy to maintain" | Join the ideas with their real relation, or use a list. |
| Three for rhythm | "fast, reliable, and secure" | List three only when there are three real items. |
| Dropped conjunctions | "Build, test, ship." | "Build and test, then ship." |
| Runs of fragments | "Quiet. Smooth. Stable." | Write sentences. |
| Order plus promise | "Copy the table to save time" | Say what the control does. |
| From X to Y | "from beginners to experts" | Name the actual scope. |
| Setups | "The result?", "Here's the catch:" | Write the statement. |

A plain technical contrast is fine when the contrast is the information: "Use DoT instead of UDP."

## Words to avoid

- Boosters: very, really, clearly, truly, crucial, critical, essential, vital, classic.
- Hype and filler: seamless, robust, powerful, delve, leverage, elevate, intricate, meticulous, underscore, pivotal, realm, tapestry, testament, showcase, unlock, empower, foster, holistic, journey, simply, "just" as filler, "it's worth noting".
- Words that grade the text: comprehensive, ultimate, definitive, foolproof, "step by step", "everything you need".
- Verbs that give software a mind: knows, decides, wants, thinks. Mechanical verbs are fine: "The router drops the packet."
- Literal technical terms stay: "critical section", "Bluetooth Classic".

## Punctuation and headings

- No em dashes and no semicolons in prose. No exclamation marks and no emojis.
- A heading is a noun phrase or an order, without a question, slogan or joined pair.
- Symbols do not replace words in sentences. They are fine in tables, charts, code and interface paths ("Settings > Domains").

## Checking

1. Run `python tools/check_writing.py`, and with `--warn` for the lines a person has to judge.
2. Rewrite each flagged line. A line that is data or a literal term goes into `docs/writing-allow.txt`.
3. Read the text aloud. Rewrite what sounds like an advertisement, a coach or a chatbot.
