# Glasshouse Live — Mobile Transfer Delivery Configuration

## Applicability

This event-specific configuration applies only to:

- Event: Glasshouse Live
- Venue: The Wiltern, Los Angeles
- Event date: August 22, 2026
- Ticket delivery mode: AXS Mobile ID
- Transfer state: sent to the recipient identifier
- Recipient account resolution: matched existing account

This page defines what `matched_existing_account` means for this event's
transfer workflow. General transfer instructions do not determine whether a
separate recipient confirmation step remains for this event.

## Active configuration

For this event, `matched_existing_account` means the transferred ticket was
deposited directly into the matched AXS account. The transfer is no longer
waiting for a separate recipient acceptance or claim step. The recipient should
sign in to that account in the AXS app and locate the event under Tickets.

## Operational guidance

- Do not start a second transfer while this existing transfer remains the
  current transfer object.
- The recipient must use the account associated with the email address or phone
  number used for the transfer.
- A missing email notification does not, by itself, establish that the transfer
  failed or that a new transfer is needed.
