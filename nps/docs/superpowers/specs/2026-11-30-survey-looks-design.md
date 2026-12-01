# Survey looks — Design

Date: 2026-11-30. Status: approved in chat.

## Goal

Let a survey match the site it is embedded in. First use: PlayDynasty, an arcade-style football game whose pixel font and neon colors clash with the default Beacon look.

## Design

- New column `surveys.look` (string, default `default`, not null). Migration `0004`.
- Allowed looks are a fixed list in code, `SURVEY_LOOKS = {"default": "Default", "arcade": "Arcade"}`. Looks are CSS presets in `embed.css`; admins choose a name, never write CSS, so nothing can be injected.
- Admin survey form: a "Survey look" dropdown. Saving an unknown value fails with "Choose a survey look."
- `/embed` and `/s/{slug}` render the survey with `class="look-<name>"` on `<body>` (alongside `standalone`). The arcade look also loads the Press Start 2P font. An unknown stored value renders as `default`.
- The name is `look`, not `theme`, because "themes" already means the AI comment themes (`app/themes.py`).

## Arcade look

Navy card (`#0b0b1e`), square corners, 3px blue border (`#3db8ff`) with a soft glow; question in pink (`#ff3d9a`) Press Start 2P, uppercase; small light labels; score buttons with yellow (`#ffe23d`) borders, the selected one filled yellow; navy comment box with a blue border; yellow-bordered Submit; yellow thank-you text. On narrow screens the score buttons shrink so 0-10 fit on one row.

## Testing

- Admin: creating a survey with `look=arcade` saves it; an unknown look is rejected with 400; the form shows the dropdown with the current value selected.
- Public: `/embed` and `/s/{slug}` for an arcade survey include `look-arcade` and the Press Start 2P font link; a default survey includes `look-default` and no pixel font.
- Browser: the PlayDynasty survey over the game's play hub and end screen.
