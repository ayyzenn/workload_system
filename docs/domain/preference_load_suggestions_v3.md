# Preferences v3 — Intelligent load suggestions

Advisory Pref-1 rebalancing hints for the Preferences board Comment column.

## Inputs

- Term Pref-1 board only (same assignments that drive teaching-load badges).
- Per offering: course (+ owning department), section, Pref-1 assignee.
- Per faculty assignee: `rank_code`, `department_code`, `max_courses`.
- Load ordinals match `preference_load.compute_load_by_offering` / board badges.

## Target load

Capacity is **`faculty.max_courses`** for every rank (including lab instructors). No hardcoded lab default of 4.

Courses beyond target count as visiting (same badge rules as today).

## Eligible fill targets

Prefer **Lecturer / Asst Prof / Assoc Prof / Lab Instructor** when suggesting who should *receive* a course.

**Do not** use HoD / Director as fill-underload targets. They may still appear as the *source* of a move when they are under/over on Pref-1 like anyone else.

## Suggestion kinds

| Kind | When |
|------|------|
| `course_packing` | Many sections of the same course (e.g. PF ×7) → pack as `3+3+1` (or leftover as visiting 4th) among eligible faculty |
| `underload_transfer` | Teacher A has visiting overload; teacher B is under target → move a visiting Pref-1 to B |
| `cs_priority` | Non-CS faculty (e.g. SE/EE) holds a non–H&S course while a CS faculty member has capacity → prefer CS |

## Exclusions

- **H&S / SH courses**: never suggest CS faculty take them; never rebalance H&S into CS.
- Department / placeholder Pref-1 buckets are ignored (no personal load target).

## Outputs

`GET /preferences/suggestions?term_id=` and embedded on the board as:

- board-level `suggestions` — full list for the term
- per-row `suggestions` — items whose `offering_id` matches that row

Each item:

| Field | Meaning |
|-------|---------|
| `id` | Stable key for UI |
| `kind` | `course_packing` \| `underload_transfer` \| `cs_priority` |
| `message` | Short human text |
| `offering_id` | Row to move |
| `from_faculty_id` / `to_faculty_id` | Faculty PKs (source → target) |
| `reason_codes` | Machine tags (e.g. `visiting_overload`, `cs_absorb`) |

Engine: `backend/app/services/load_suggestions.py`.

## Apply

Suggestions are **advisory**. Optional Apply sets Pref-1 on the target assignee via the existing board-row patch — no auto-apply. Map `to_faculty_id` → assignee via `assignee_options[].faculty_id`.
