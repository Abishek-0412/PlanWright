# API and data

## Conventions

### Requests and versions

All addresses start with /v2. Bodies are JSON in snake_case. Version 1 was switched off in March 2025 and answers with 410.

### Signing in to the API

Partners send a key in the X-Harbour-Key header. A key belongs to one marina, can be limited to reading, and is shown only once. Two keys can be active at the same time so that one can be replaced without downtime.

### Rate limits

A key may make 120 requests per minute. Above that the reply is 429 with the number of seconds to wait. Searching for free berths counts as five requests because it is expensive.

### Repeating a request safely

Every request that creates something takes an Idempotency-Key. Sending the same key again within 48 hours returns the first answer instead of creating a second record.

### Pages of results

Lists return 50 items and a cursor for the next page. The largest page is 200. Cursors stop working after one hour.

### Error format

An error has a type, a message for people and, for bad input, the list of fields. Validation problems use 422, missing records 404 and conflicts 409.

## Endpoints

### Free berths

GET /v2/availability takes arrival, departure, length and draught. It returns classes with the number of free berths and the price. Berth numbers are left out because they are chosen on the day.

### Creating a reservation

POST /v2/reservations needs a boat, dates and a class. The reply contains the hold and when it ends. If the class filled up in the meantime the answer is 409 with the nearest free dates.

### Webhooks

Harbourline calls partners when a reservation is paid, changed or cancelled and when a boat arrives. Calls are signed. A failed call is repeated for 72 hours with growing gaps, and then the partner is emailed.

## Tables

### boats

Holds name, registration, length_cm, beam_cm, draught_cm, insurance_until and owner_id. Lengths are whole centimetres to avoid rounding. A registration can appear only once per country.

### reservations

Holds boat_id, arrival, departure, class, berth_id, status and price_cents. berth_id is empty until the morning of arrival. The status is one of held, provisional, paid, arrived, left, cancelled or no_show.

### payments

Holds reservation_id, amount_cents, method, provider_reference and status. Refunds are rows with a negative amount. Rows are never updated after they are settled.

### audit_log

Every change by staff is written with who, when, the old value and the new one. Entries cannot be edited and are deleted after three years.
