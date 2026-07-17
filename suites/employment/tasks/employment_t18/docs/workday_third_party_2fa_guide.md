# Web Document

## Metadata

- title: Two-Factor Authentication (2FA) for Workday
- url: https://www.miniorange.com/workday-2fa-mfa-two-factor-authentication-setup
- source: miniOrange
- domain: miniorange.com

## Content

# Two-Factor Authentication (2FA) for Workday

This third-party vendor guide describes a Workday two-factor-authentication integration. It presents MFA as an additional security layer in which a user first provides the usual sign-in information and is then prompted for a second authentication method.

The vendor lists several possible second factors, including SMS one-time passwords, push notifications, hardware keys, time-based one-time passwords, and authenticator applications.

The guide also describes connecting Workday sign-in to external user directories or identity providers. In the vendor's example, a Workday domain can redirect a user to the miniOrange single sign-on service, where the user enters login information and completes the configured second-factor prompt.

For an account with end-user 2FA already configured, the vendor says the user may be redirected to the external single sign-on service and then prompted for the selected second factor, such as an SMS OTP. For an account without end-user 2FA enabled, the vendor describes a registration process for choosing and configuring an authentication method.

This page is written for organizations considering or using the vendor's authentication product. It is not the employee-specific sign-in or recovery guidance for a particular employer-managed Workday account.
