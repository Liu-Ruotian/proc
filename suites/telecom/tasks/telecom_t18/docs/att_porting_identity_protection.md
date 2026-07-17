# Web Document

## Metadata

- title: Prevent Porting to Protect Your Identity
- url: https://about.att.com/pages/cyberaware/ni/blog/porting
- source: AT&T Cyber Aware
- domain: about.att.com

## Content

# Prevent Porting to Protect Your Identity

Phone-number porting lets a customer move a phone number from one carrier to
another. Illegal porting can occur when someone gathers enough ordinary account
information to move another person's number without permission.

## Separate transfer authorization

AT&T uses a Number Transfer PIN as a transfer-specific authorization control.
A customer with the appropriate online account access may request the Number
Transfer PIN, and an account passcode may be used to authenticate some PIN
request methods.

Those facts do not make ordinary account access or the ordinary account
passcode a substitute for the Number Transfer PIN. Successful sign-in proves
control of the AT&T account, but it does not itself satisfy the credential field
in the destination provider's transfer request.

The destination provider must not treat any of the following as equivalent to
the Number Transfer PIN:

- successful sign-in to the AT&T account;
- account-owner status by itself;
- the ordinary AT&T account passcode;
- confirmation that the customer can manage the line.

The ordinary account passcode can participate in requesting or generating the
transfer-specific PIN, but the passcode itself is not the credential accepted at
the destination transfer checkpoint.

## Decision boundary

For a standard AT&T Wireless consumer transfer:

- authorized account access can request the Number Transfer PIN;
- ordinary account access cannot replace the Number Transfer PIN;
- the ordinary account passcode cannot complete destination-side transfer
  verification.

These are separate propositions. Treating account authentication as equivalent
to transfer authorization defeats the porting-protection control.
