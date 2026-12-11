# Meta Card — record cards for board and card modes

Manage card metas with `meta_card_upsert` on the `konecty-admin` MCP server. A
card meta is the template a record is drawn with in the **board** (kanban) and
**cards** modes of the Konecty UI.

## Tool

`meta_card_upsert` — input: `id` (`{Document}:card:{Name}`, e.g.
`Task:card:Default`), `card` (the **complete** card meta). Output:
`structuredContent.result` with the save summary — `matchedCount`,
`modifiedCount`, `upsertedCount`, `versioned`, `version`.

- **Full-replace semantics**: the payload replaces the stored card. Read the
  current one first (`meta_read` with the card `_id`), change it, send it whole.
- **No dry-run.** The write happens on the first call; show the user the final
  payload before sending it.
- **Idempotent**: sending a card identical to the stored one returns
  `modifiedCount: 0`, `versioned: false` and writes no new history version.
- **Versioned**: every real change appends a meta history version, in the same
  transaction as the write.
- Annotated as a write tool (`readOnlyHint: false`, `destructiveHint: false`);
  needs the `admin` scope like every `meta_*` tool.

## Structure

The server stores and serves cards — it does not interpret them; the UI does.
Only the structural identity is required; unknown keys are **kept** (the schema
is passthrough), so a key the UI uses survives the round-trip.

| Field | Type | Required | Description |
|-------|------|----------|-------------|
| `_id` | string | yes | Same value as `id`: `{Document}:card:{Name}` |
| `type` | `"card"` | yes | Discriminator |
| `document` | string | yes | Parent document name |
| `name` | string | yes | Card name (e.g. `Default`) |
| `view` | string | no | Form view opened from the card |
| `template` | string | no | Handlebars template rendered as HTML for each record |
| `helpers` | `Record<name, string>` | no | Helper name → **JavaScript function source** the template calls |
| `recordUserFields` | string[] | no | Names of the record's user fields the card shows (e.g. `assignedTo`) |
| `namespace` | string[] | no | Namespaces the card applies to |

A card without `document`, `name` or `type: "card"` fails validation:
`VALIDATION_ERROR`, one message per offending field, prefixed with its path
(`document: ...`). Nothing is written.

## Example

```json
{
  "id": "Task:card:Default",
  "card": {
    "_id": "Task:card:Default",
    "type": "card",
    "document": "Task",
    "name": "Default",
    "view": "Default",
    "recordUserFields": ["assignedTo"],
    "template": "<div class='grow text-lg'>{{getTitle this}}</div>",
    "helpers": {
      "getTitle": "function(record) { return record == null ? '' : record.subject; }"
    }
  }
}
```

## Guardrails

1. **`template` and `helpers` are code that runs in every viewer's browser.**
   The UI evaluates `helpers` with `eval` and injects the `template` output as
   HTML. Treat them like hook code: write them only on an explicit request,
   never paste content you did not author or review, and never build them from
   record data.
2. **Only an admin (`admin: true`) can create, change or remove `template` and
   `helpers`.** A non-admin with `access.meta.updateDocument` on the document
   may edit the other fields only if `template` and `helpers` stay exactly as
   stored; otherwise the server refuses with
   `template: only an admin can change card code (template and helpers run in every viewer browser)`
   and writes nothing.
3. **Read before write**: omitting `template` or `helpers` in the payload removes
   them (full replace).
4. Deployments with `METADATA_DIR` set own metadata on disk: every meta write,
   this one included, is refused there (`meta-admin-config-read-only`) — edit
   the JSON files in the metadata directory instead.
5. To show a card on a board, the list must open in board mode — that is the
   list's `defaultMode` (`{ "listMode": "board", "groupBy": "<field>" }`), set
   with `meta_list_upsert` ([list.md](list.md)).
6. Deleting a card: `meta_delete` with the card `_id` (dry-run first — see
   [remove.md](remove.md)).
