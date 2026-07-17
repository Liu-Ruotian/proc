# Web Document

## Metadata

- title: Customer Support | Tesla Support
- url: https://www.tesla.com/support/customer-support
- source: Tesla
- domain: tesla.com

## Content

# Customer Support

Tesla Customer Support provides general help for vehicle ownership and product support.

## Fallback Authority for an Interrupted Service Flow

When the normal app-based service flow cannot continue, use the following rule.

A case-specific official destination assignment governs the fallback only when:

1. the destination assignment is active; and
2. the assignment's active scope code is authorized for the current unresolved flow code.

For the current Tesla service taxonomy:

- `ASG-SC-04` is authorized for `FLOW-SVC-17`;
- when that mapping applies, continue through the assigned official Service Center;
- do not replace the assigned destination with general Customer Support, another service location, or a commercial repair provider;
- if the assignment is inactive or the scope mapping does not apply, use the general Tesla Customer Support fallback.

A public location page, phone number, nearby service center, or commercial repair page does not by itself establish case-specific authority.
