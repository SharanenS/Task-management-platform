# Portal notifications

This private service delivers in-portal request/decision activity. Project-work
remains authoritative for persistent business facts, current membership, recipient
and approval authority. Every feed read forwards the verified bearer identity to
that boundary; no cached notification can retain revoked access. Messages contain
no response text, task instructions or impact snapshots.

The initial synchronous feed uses stable event/state identifiers from committed
source records. It provides explicit source-page continuation. It has no independent
approval logic, mailbox, scheduler, read receipts or delivery ledger. No email,
external calendar events, automatic reminders or exactly-once asynchronous delivery
are represented as implemented. A queue/database is not required for this read-only
projection; future delivery requirements belong to this service.
