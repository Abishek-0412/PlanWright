# Corner Library API and data

The backend is a Node service with PostgreSQL. All endpoints return JSON and use the member's session cookie.

## Loans table

`loans`: `id`, `copy_id`, `member_id`, `checked_out_at`, `due_on` (date), `returned_at` (null while open). `due_on` defaults to 14 days after checkout.

## Reservations table

`reservations`: `id`, `title_id`, `member_id`, `created_at`, `status` (`waiting`, `ready`, `collected`, `expired`).

## Member endpoints

- `GET /api/me/loans` returns open loans with title, author and `due_on`
- `POST /api/me/reservations` reserves a title
- `DELETE /api/me/reservations/:id` cancels a reservation

## Errors

Errors use `{ "error": { "code", "message" } }`. Rule violations return 409. A member asking for someone else's record gets 404.

## Reminder job

Runs daily at 07:00 branch time. It selects open loans by `due_on` and records each email in `reminders_sent` so none is sent twice.

## Backups

The database is backed up every night and kept for 30 days.
