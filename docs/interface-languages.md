# Interface language previews

In builds with the language menu, open **Accessibility → Language**. English is
available throughout. The German, Spanish, French, Brazilian Portuguese, and Arabic previews translate common controls
and their keyboard help. Text that does not have a translation stays in English.
The system-language option uses a supported locale when available and otherwise
falls back to English. Reports, experiment data, and CLI commands are unchanged.

To add a language, add a locale and self-name to the catalog in
`laserlab/localization.py`. Add translated labels and control hints separately.
Keep identifiers such as `image-set` and `matched_control` unchanged in the saved
data; translate only the words people see. For a right-to-left interface, add or
verify its direction. Keep file paths left to right. Mark a language as a preview
until someone fluent has reviewed the visible workflow, keyboard shortcuts, and
screen-reader wording.
